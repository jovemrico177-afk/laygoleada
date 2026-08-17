"""
stats_provider.py
------------------
A API da Betfair fornece odds e mercados, mas NÃO fornece estatísticas
como "gols esperados (xG)" ou "histórico de placares". Para os
critérios 3 e 4 do filtro (xG combinado <= 2.8 e ausência de goleada
elástica nos últimos 5 jogos), você precisa de uma fonte externa.

Este módulo define uma interface (`StatsProvider`) para que você plugue
a API que preferir (API-Football, Understat, SofaScore, Opta, etc.)
sem precisar mexer no algoritmo de filtro.

Por padrão, vem com um `MockStatsProvider` que retorna dados neutros —
troque por uma implementação real antes de usar em produção.
"""

from abc import ABC, abstractmethod
from .models import TeamStats


class StatsProvider(ABC):
    @abstractmethod
    async def get_team_stats(self, team_name: str, competition_name: str) -> TeamStats | None:
        """
        Deve retornar um TeamStats com:
        - expected_goals_for / expected_goals_against (médias recentes)
        - last_n_scorelines (últimos N placares, N = settings.lookback_games)
        - had_elastic_result (True se algum desses jogos teve >= goleada_threshold_goals)

        Retorne None se não houver dados suficientes — o algoritmo de
        filtro trata "sem dados" como "não aprovar automaticamente"
        (fail-safe: melhor perder uma oportunidade do que entrar sem
        informação suficiente).
        """
        raise NotImplementedError


class MockStatsProvider(StatsProvider):
    """
    Implementação de exemplo/placeholder. Retorna estatísticas fixas
    apenas para permitir que o pipeline rode ponta a ponta em modo de
    demonstração. SUBSTITUA por uma integração real antes de usar com
    dinheiro de verdade.
    """

    async def get_team_stats(self, team_name: str, competition_name: str) -> TeamStats | None:
        # TODO: substituir por chamada real a uma API de estatísticas.
        # Exemplo de integração real (pseudocódigo):
        #
        #   resp = await httpx_client.get(
        #       f"https://api-football-v1.p.rapidapi.com/v3/teams/statistics",
        #       params={"team": team_id, "league": league_id, "season": season},
        #       headers={"x-apisports-key": settings.stats_api_key},
        #   )
        #   data = resp.json()["response"]
        #   return TeamStats(
        #       team_name=team_name,
        #       expected_goals_for=data["goals"]["for"]["average"]["total"],
        #       expected_goals_against=data["goals"]["against"]["average"]["total"],
        #       last_n_scorelines=[...],
        #       had_elastic_result=...,
        #   )
        return TeamStats(
            team_name=team_name,
            expected_goals_for=1.2,
            expected_goals_against=1.0,
            last_n_scorelines=["1-0", "2-1", "0-0", "1-1", "2-0"],
            had_elastic_result=False,
        )


# Instância usada pelo resto da aplicação. Troque aqui quando tiver uma
# implementação real (ex: `stats_provider = ApiFootballProvider(...)`).
stats_provider: StatsProvider = MockStatsProvider()
