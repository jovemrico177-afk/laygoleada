"""
models.py
---------
Estruturas de dados usadas para transportar informação entre o motor de
filtro, o cálculo financeiro e o frontend (via JSON/SSE).
"""

from pydantic import BaseModel
from typing import Optional
from datetime import datetime


class MatchOddsSnapshot(BaseModel):
    """Odd Back atual do favorito no mercado Match Odds."""
    selection_name: str
    back_price: float
    is_home: bool


class LayGoleadaSnapshot(BaseModel):
    """Odd de Lay no mercado de resultado elástico / goleada."""
    market_name: str          # ex: "Correct Score", "Over/Under 3.5 Goals", "Any Unquoted"
    selection_name: str       # ex: "AH 4-0 or higher", "Over 3.5", "Any Unquoted"
    lay_price: float


class TeamStats(BaseModel):
    """
    Estatísticas de suporte (NÃO vêm da Betfair).
    Populadas por um StatsProvider externo — ver stats_provider.py.
    """
    team_name: str
    expected_goals_for: float
    expected_goals_against: float
    last_n_scorelines: list[str]      # ex: ["2-1", "1-0", "0-0", "3-1", "1-1"]
    had_elastic_result: bool          # True se algum jogo recente teve goleada elástica


class MatchContext(BaseModel):
    event_id: str
    event_name: str
    competition_name: str
    kickoff_utc: datetime
    in_play: bool


class Opportunity(BaseModel):
    """Representa um jogo que passou em TODOS os critérios do filtro."""
    match: MatchContext
    favorite: MatchOddsSnapshot
    lay_goleada: LayGoleadaSnapshot
    combined_expected_goals: float
    home_favorite: bool
    low_scoring_league_flag: bool
    liability_for_target_profit: float
    commission_pct: float
    target_profit: float
    badge: str  # "🟢 TOP LAY GOLEADA" | "🟡 ATENÇÃO" etc.
    generated_at: datetime


class FilterConfig(BaseModel):
    """Configuração ajustável em runtime pelo dashboard."""
    fav_odd_min: float = 1.20
    fav_odd_max: float = 1.65
    lay_odd_min: float = 1.05
    lay_odd_max: float = 1.22
    max_expected_goals: float = 2.8
    commission_pct: float = 5.0
    target_profit: float = 100.0
