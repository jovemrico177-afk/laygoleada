"""
calculations.py
----------------
Matemática de uma aposta Lay na Betfair Exchange.

Conceitos:
- Ao fazer Lay, você aposta CONTRA um resultado. Se ele não acontecer,
  você ganha o "stake" (menos comissão). Se acontecer, você paga a
  "responsabilidade" (liability).
- Liability = stake * (odd - 1)
- A comissão da Betfair incide sobre o LUCRO líquido da sua conta no
  mercado (não sobre o stake), então para "lucro desejado líquido"
  precisamos back-calcular o stake bruto necessário.
"""


def stake_for_target_net_profit(lay_odds: float, target_net_profit: float, commission_pct: float) -> float:
    """
    Dado que a comissão é cobrada sobre o lucro líquido da conta, e que
    numa aposta Lay vencedora o "lucro" contábil no mercado é o stake em si,
    o valor líquido recebido é: stake * (1 - commission_pct/100).

    Para receber `target_net_profit` líquido, o stake bruto necessário é:
        stake = target_net_profit / (1 - commission_pct/100)

    (Isso assume que este é o único mercado/lucro na sua conta naquele
    dia — a comissão real da Betfair é calculada sobre o lucro
    agregado do dia por mercado, então em cenários com múltiplas
    apostas no mesmo mercado o valor pode variar ligeiramente.)
    """
    commission_factor = 1 - (commission_pct / 100)
    if commission_factor <= 0:
        raise ValueError("commission_pct inválida (deve ser < 100)")
    return round(target_net_profit / commission_factor, 2)


def liability(stake: float, lay_odds: float) -> float:
    """Responsabilidade (o que você paga se o Lay perder)."""
    return round(stake * (lay_odds - 1), 2)


def compute_operation(lay_odds: float, target_net_profit: float, commission_pct: float) -> dict:
    """
    Retorna o pacote completo de números para exibir no card do dashboard:
    stake necessário, responsabilidade e lucro líquido esperado.
    """
    stake = stake_for_target_net_profit(lay_odds, target_net_profit, commission_pct)
    liab = liability(stake, lay_odds)
    net_profit_if_win = round(stake * (1 - commission_pct / 100), 2)

    return {
        "stake": stake,
        "liability": liab,
        "net_profit_if_win": net_profit_if_win,
        "lay_odds": lay_odds,
        "commission_pct": commission_pct,
    }
