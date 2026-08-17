"""
alert_engine.py
----------------
Loop em background que:
1. Busca eventos de futebol (pré-jogo + ao vivo) na Betfair.
2. Para cada evento, busca odds do Match Odds e do mercado Lay Goleada.
3. Busca estatísticas externas (stats_provider) para os dois times.
4. Roda o algoritmo de filtro (market_filters.evaluate_match).
5. Publica as oportunidades aprovadas numa fila assíncrona, que o
   endpoint SSE (/events) consome para empurrar ao frontend em tempo real.

Observação sobre a API da Betfair: para "tempo real" de verdade em
produção, o ideal é usar a Stream API (betfairlightweight tem suporte
via `streaming`) em vez de polling REST puro, pois reduz latência e
uso de cota de requisições. Este exemplo usa polling por simplicidade
e clareza — a troca para streaming não muda o resto da arquitetura,
só a forma como get_market_book é alimentado.
"""

import asyncio
import logging
from datetime import datetime, timezone

from .betfair_client import BetfairClient
from .stats_provider import stats_provider
from .market_filters import evaluate_match
from .models import MatchContext, MatchOddsSnapshot, LayGoleadaSnapshot, FilterConfig
from .config import settings

logger = logging.getLogger("alert_engine")


class AlertEngine:
    def __init__(self):
        self.client = BetfairClient()
        self.config = FilterConfig(
            fav_odd_min=settings.fav_odd_min,
            fav_odd_max=settings.fav_odd_max,
            lay_odd_min=settings.lay_odd_min,
            lay_odd_max=settings.lay_odd_max,
            max_expected_goals=settings.max_expected_goals,
            commission_pct=settings.default_commission_pct,
            target_profit=100.0,
        )
        self.queue: asyncio.Queue = asyncio.Queue()
        self.current_opportunities: dict[str, dict] = {}  # market_id -> opportunity dict
        self._running = False

    def update_config(self, new_config: FilterConfig):
        """Chamado pela API REST quando o usuário mexe nos sliders do dashboard."""
        self.config = new_config

    async def start(self):
        self._running = True
        self.client.login()
        asyncio.create_task(self._keep_alive_loop())
        asyncio.create_task(self._poll_loop())

    async def stop(self):
        self._running = False
        self.client.logout()

    async def _keep_alive_loop(self):
        while self._running:
            await asyncio.sleep(3 * 60 * 60)  # a cada 3h
            try:
                self.client.keep_alive()
            except Exception:
                logger.exception("Falha no keep_alive, tentando novo login.")
                self.client.login()

    async def _poll_loop(self):
        while self._running:
            try:
                await self._scan_once()
            except Exception:
                logger.exception("Erro durante varredura de mercados.")
            await asyncio.sleep(settings.poll_interval_seconds)

    async def _scan_once(self):
        events_resp = self.client.list_soccer_events(in_play_only=False)
        event_ids = [e.event.id for e in events_resp]
        if not event_ids:
            return

        match_odds_markets = self.client.list_match_odds_markets(event_ids)
        goleada_markets = self.client.list_correct_score_or_overunder_markets(event_ids)

        # Agrupa mercados de goleada por evento para casar com o Match Odds
        goleada_by_event: dict[str, list] = {}
        for m in goleada_markets:
            goleada_by_event.setdefault(m.event.id, []).append(m)

        for mo_market in match_odds_markets:
            event = mo_market.event
            goleada_candidates = goleada_by_event.get(event.id, [])
            if not goleada_candidates:
                continue  # sem mercado de goleada disponível para este evento

            # Busca o book de preços do Match Odds
            mo_book = self.client.get_market_book([mo_market.market_id])
            if not mo_book:
                continue
            mo_runners = mo_book[0].runners

            # Identifica o favorito (menor odd Back) e se é mandante
            runner_defs = {r.selection_id: r.runner_name for r in mo_market.runners}
            favorite_runner = min(
                (r for r in mo_runners if r.ex and r.ex.available_to_back),
                key=lambda r: r.ex.available_to_back[0].price,
                default=None,
            )
            if favorite_runner is None:
                continue

            fav_price = favorite_runner.ex.available_to_back[0].price
            fav_name = runner_defs.get(favorite_runner.selection_id, "")
            is_home = fav_name.strip().lower() == event.name.split(" v ")[0].strip().lower()

            favorite_snapshot = MatchOddsSnapshot(
                selection_name=fav_name, back_price=fav_price, is_home=is_home
            )

            # Para cada mercado candidato a "Lay Goleada", pega a melhor odd Lay
            for goleada_market in goleada_candidates:
                book = self.client.get_market_book([goleada_market.market_id])
                if not book:
                    continue
                goleada_runner_defs = {r.selection_id: r.runner_name for r in goleada_market.runners}

                for runner in book[0].runners:
                    if not (runner.ex and runner.ex.available_to_lay):
                        continue
                    lay_price = runner.ex.available_to_lay[0].price
                    selection_name = goleada_runner_defs.get(runner.selection_id, "")

                    lay_snapshot = LayGoleadaSnapshot(
                        market_name=goleada_market.market_name,
                        selection_name=selection_name,
                        lay_price=lay_price,
                    )

                    match_ctx = MatchContext(
                        event_id=event.id,
                        event_name=event.name,
                        competition_name=getattr(mo_market, "competition", None).name
                        if getattr(mo_market, "competition", None) else "Desconhecida",
                        kickoff_utc=event.open_date,
                        in_play=event.open_date <= datetime.now(timezone.utc),
                    )

                    home_name, _, away_name = event.name.partition(" v ")
                    home_stats = await stats_provider.get_team_stats(home_name, match_ctx.competition_name)
                    away_stats = await stats_provider.get_team_stats(away_name, match_ctx.competition_name)

                    opportunity = evaluate_match(
                        match=match_ctx,
                        favorite=favorite_snapshot,
                        lay_goleada=lay_snapshot,
                        home_stats=home_stats,
                        away_stats=away_stats,
                        config=self.config,
                    )

                    if opportunity:
                        key = f"{goleada_market.market_id}:{runner.selection_id}"
                        payload = opportunity.model_dump(mode="json")
                        is_new = key not in self.current_opportunities
                        self.current_opportunities[key] = payload
                        await self.queue.put({"type": "new" if is_new else "update", "data": payload})

    async def event_stream(self):
        """Gerador consumido pelo endpoint SSE."""
        while True:
            item = await self.queue.get()
            yield item


engine = AlertEngine()
