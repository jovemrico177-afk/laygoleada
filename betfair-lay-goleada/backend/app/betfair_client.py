"""
betfair_client.py
------------------
Encapsula login (via certificado SSL) e chamadas à API-NG da Betfair
usando a biblioteca `betfairlightweight`.

Login por certificado é o método recomendado pela Betfair para
aplicações não-interativas (bots/serviços rodando 24/7), pois a sessão
pode ser mantida e renovada via keep-alive sem reinserir usuário/senha
a cada expiração.

Documentação oficial: https://developer.betfair.com/en/docs/
"""

import logging
import betfairlightweight
from betfairlightweight import filters as bf_filters

from .config import settings

logger = logging.getLogger("betfair_client")


class BetfairClient:
    def __init__(self):
        self.trading = betfairlightweight.APIClient(
            username=settings.betfair_username,
            password=settings.betfair_password,
            app_key=settings.betfair_app_key,
            certs=self._certs_path(),
        )
        self._logged_in = False

    def _certs_path(self):
        # betfairlightweight espera o diretório que contém os arquivos .crt/.key
        import os
        return os.path.dirname(settings.betfair_cert_file)

    def login(self):
        """Autentica via certificado e abre sessão."""
        self.trading.login()
        self._logged_in = True
        logger.info("Login na Betfair realizado com sucesso.")

    def keep_alive(self):
        """
        O session token da Betfair expira após ~4h (ou 20 min de
        inatividade). Chame isso periodicamente (ex: a cada 3-4h) num
        job em background para não perder a sessão.
        """
        self.trading.keep_alive()

    def logout(self):
        self.trading.logout()
        self._logged_in = False

    # ------------------------------------------------------------------
    # Descoberta de eventos e mercados
    # ------------------------------------------------------------------

    def list_soccer_events(self, in_play_only: bool = False):
        """Lista eventos de futebol (pré-jogo + ao vivo, conforme flag)."""
        market_filter = bf_filters.market_filter(
            event_type_ids=["1"],  # 1 = Soccer no catálogo da Betfair
            in_play_only=in_play_only,
            market_type_codes=["MATCH_ODDS"],
        )
        return self.trading.betting.list_events(filter=market_filter)

    def list_match_odds_markets(self, event_ids: list[str]):
        """Retorna os mercados Match Odds (1X2) para os eventos informados."""
        market_filter = bf_filters.market_filter(
            event_ids=event_ids,
            market_type_codes=["MATCH_ODDS"],
        )
        return self.trading.betting.list_market_catalogue(
            filter=market_filter,
            market_projection=["RUNNER_DESCRIPTION", "EVENT", "COMPETITION"],
            max_results=200,
        )

    def list_correct_score_or_overunder_markets(self, event_ids: list[str]):
        """
        Retorna mercados candidatos para "Lay Goleada":
        - CORRECT_SCORE (para localizar "Any Unquoted" / placares elásticos)
        - OVER_UNDER_XX (para ex: Over/Under 3.5 ou 4.5 gols)
        Ajuste os market_type_codes conforme os mercados realmente
        oferecidos pela Betfair para a liga em questão (variam por país).
        """
        market_filter = bf_filters.market_filter(
            event_ids=event_ids,
            market_type_codes=["CORRECT_SCORE", "OVER_UNDER_35", "OVER_UNDER_45"],
        )
        return self.trading.betting.list_market_catalogue(
            filter=market_filter,
            market_projection=["RUNNER_DESCRIPTION", "EVENT"],
            max_results=200,
        )

    def get_market_book(self, market_ids: list[str]):
        """
        Retorna o livro de preços (odds Back/Lay atuais) para os
        market_ids informados. Use price_data=EX_BEST_OFFERS para pegar
        as melhores odds disponíveis sem sobrecarregar o payload.
        """
        price_projection = bf_filters.price_projection(
            price_data=["EX_BEST_OFFERS"]
        )
        return self.trading.betting.list_market_book(
            market_ids=market_ids,
            price_projection=price_projection,
        )
