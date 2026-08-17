"""
market_filters.py
------------------
Implementa a lógica descrita nos critérios do usuário:

1. Favorito evidente: odd Back do Match Odds entre fav_odd_min e fav_odd_max.
2. Teto de odd para o Lay Goleada: odd Lay entre lay_odd_min e lay_odd_max.
3. Perfil under: xG combinado <= max_expected_goals.
4. Sem goleada elástica (>= goleada_threshold_goals) nos últimos N jogos
   de nenhuma das duas equipes.
5. Flags especiais: favorito jogando fora, ou liga historicamente de
   poucos gols (lista configurável).

Este módulo é puro (não faz chamadas de rede) — recebe dados já
buscados pelo betfair_client e pelo stats_provider, e devolve uma lista
de `Opportunity` para os jogos aprovados.
"""

from datetime import datetime, timezone
from .models import (
    MatchContext, MatchOddsSnapshot, LayGoleadaSnapshot,
    TeamStats, Opportunity, FilterConfig,
)
from .calculations import compute_operation

# Ligas historicamente defensivas / de poucos gols — ajuste livremente.
LOW_SCORING_LEAGUES = {
    "brasileirao serie b", "brasileirao serie c",
    "ligue 2", "serie b", "eredivisie 2",
    "primeira liga 2", "greek super league 2",
}


def _has_elastic_result(stats: TeamStats, threshold: int) -> bool:
    """Confere se algum placar recente teve gols marcados >= threshold."""
    for score in stats.last_n_scorelines:
        try:
            gf, ga = score.split("-")
            if int(gf) >= threshold or int(ga) >= threshold:
                return True
        except ValueError:
            continue
    return stats.had_elastic_result


def evaluate_match(
    match: MatchContext,
    favorite: MatchOddsSnapshot,
    lay_goleada: LayGoleadaSnapshot,
    home_stats: TeamStats | None,
    away_stats: TeamStats | None,
    config: FilterConfig,
) -> Opportunity | None:
    """
    Aplica todos os critérios em sequência (short-circuit). Retorna None
    se o jogo não passar em algum critério, ou um Opportunity completo
    (com os cálculos financeiros já prontos) se passar em todos.
    """

    # --- Critério 1: odd do favorito dentro da faixa ---
    if not (config.fav_odd_min <= favorite.back_price <= config.fav_odd_max):
        return None

    # --- Critério 2: odd do Lay Goleada dentro do teto de segurança ---
    if not (config.lay_odd_min <= lay_goleada.lay_price <= config.lay_odd_max):
        return None

    # --- Critério 3 e 4: exigem estatísticas externas (ver stats_provider.py) ---
    # Fail-safe: sem dados de qualquer um dos dois times, não aprova.
    if home_stats is None or away_stats is None:
        return None

    combined_xg = round(
        (home_stats.expected_goals_for + home_stats.expected_goals_against) / 2
        + (away_stats.expected_goals_for + away_stats.expected_goals_against) / 2,
        2,
    )
    # Média combinada esperada de gols do CONFRONTO (não da carreira das
    # equipes) — aproximação simples: média dos xG ofensivo/defensivo
    # combinados dos dois lados. Ajuste a fórmula conforme sua fonte de
    # dados fornecer xG específico do confronto (mais preciso).
    if combined_xg > config.max_expected_goals:
        return None

    if _has_elastic_result(home_stats, threshold=4) or _has_elastic_result(away_stats, threshold=4):
        return None

    # --- Critério 5: flags de atenção (não eliminam o jogo, só destacam) ---
    home_favorite = favorite.is_home
    league_is_low_scoring = match.competition_name.strip().lower() in LOW_SCORING_LEAGUES
    away_favorite_flag = not home_favorite  # "favorito jogando fora" = alerta

    badge = "🟢 TOP LAY GOLEADA"
    if away_favorite_flag or league_is_low_scoring:
        badge = "🟡 TOP LAY GOLEADA (atenção)"

    # --- Cálculo financeiro ---
    op = compute_operation(
        lay_odds=lay_goleada.lay_price,
        target_net_profit=config.target_profit,
        commission_pct=config.commission_pct,
    )

    return Opportunity(
        match=match,
        favorite=favorite,
        lay_goleada=lay_goleada,
        combined_expected_goals=combined_xg,
        home_favorite=home_favorite,
        low_scoring_league_flag=league_is_low_scoring,
        liability_for_target_profit=op["liability"],
        commission_pct=config.commission_pct,
        target_profit=config.target_profit,
        badge=badge,
        generated_at=datetime.now(timezone.utc),
    )
