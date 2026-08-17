"""
config.py
---------
Centraliza todas as configurações da aplicação, lidas de variáveis de
ambiente (.env). Nunca coloque credenciais direto no código.
"""

from pydantic_settings import BaseSettings
from pydantic import Field


class Settings(BaseSettings):
    # --- Credenciais da Betfair ---
    betfair_username: str = Field(..., description="E-mail/usuário da conta Betfair")
    betfair_password: str = Field(..., description="Senha da conta Betfair")
    betfair_app_key: str = Field(..., description="Application Key (obtida no Betfair Developer Program)")

    # Login por certificado (recomendado pela Betfair para apps não-interativos)
    betfair_cert_file: str = Field(default="./certs/client-2048.crt")
    betfair_cert_key_file: str = Field(default="./certs/client-2048.key")

    # --- Parâmetros do algoritmo (podem ser sobrescritos via API em runtime) ---
    fav_odd_min: float = 1.20
    fav_odd_max: float = 1.65
    lay_odd_min: float = 1.05
    lay_odd_max: float = 1.22
    max_expected_goals: float = 2.8
    lookback_games: int = 5
    goleada_threshold_goals: int = 4  # a partir de quantos gols consideramos "goleada elástica"

    # --- Comissão padrão da Betfair (ajustável no dashboard) ---
    default_commission_pct: float = 5.0

    # --- Polling ---
    poll_interval_seconds: int = 15  # intervalo entre varreduras do mercado
    competitions_filter: list[str] = []  # vazio = todas; ou IDs/nomes de ligas específicas

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


settings = Settings()
