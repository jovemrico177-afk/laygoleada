# Radar Lay Goleada

Dashboard + backend para monitorar em tempo real oportunidades de **Lay
Goleada** na Betfair Exchange, com base em:

1. Favorito evidente (odd Back do Match Odds entre 1.20–1.65)
2. Teto de odd para o Lay Goleada (1.05–1.22)
3. Perfil under (xG combinado ≤ 2.8) — **requer fonte de estatísticas externa**
4. Sem goleada elástica (4+ gols) nos últimos 5 jogos — **idem**
5. Flags de atenção: favorito fora de casa, liga historicamente defensiva

## ⚠️ Aviso importante sobre estatísticas (xG e histórico)

A API-NG da Betfair fornece **odds e mercados**, não estatísticas de
jogo. Os critérios 3 e 4 do filtro dependem de uma fonte externa (API-
Football, Understat, SofaScore, Opta, etc.). O projeto já vem com uma
interface pronta para isso em `backend/app/stats_provider.py`
(`StatsProvider`), com uma implementação **mock** (dados fixos) para
você testar o pipeline de ponta a ponta. **Troque o `MockStatsProvider`
por uma integração real antes de usar com dinheiro de verdade** — do
contrário, os critérios 3 e 4 sempre usarão os mesmos números fictícios.

## ⚠️ Aviso sobre risco

Este é um software de **apoio à decisão**, não um sistema de apostas
automatizado nem uma garantia de lucro. Lay em mercados de goleada
ainda carrega risco de responsabilidade (liability) real. Teste
exaustivamente em modo de observação antes de operar com dinheiro,
comece com valores baixos, e note que odds e disponibilidade de
mercado mudam rapidamente — o valor calculado no dashboard pode não
ser mais o valor disponível no momento de executar a aposta na
Betfair.

---

## 1. Pré-requisitos na Betfair

1. Conta ativa na Betfair Exchange.
2. **Application Key**: crie em https://developer.betfair.com/ (programa
   gratuito "Application Keys" — você recebe uma Delayed App Key
   imediatamente; a Live App Key exige aprovação).
3. **Certificado SSL para login não-interativo** (recomendado para
   bots/serviços que rodam sozinhos, sem você digitar login toda hora):
   ```bash
   openssl req -x509 -newkey rsa:2048 -keyout client-2048.key -out client-2048.crt -days 365 -nodes
   ```
   Depois faça upload do `client-2048.crt` na sua conta Betfair em
   **My Account > Security Settings > API Certificate Login**.
   Guarde `client-2048.crt` e `client-2048.key` numa pasta `certs/`
   dentro de `backend/`.

## 2. Rodando o backend

```bash
cd backend
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate

pip install -r requirements.txt

cp .env.example .env
# edite o .env com seu usuário, senha, app key e caminho dos certificados

mkdir certs
# coloque client-2048.crt e client-2048.key dentro de backend/certs/

uvicorn app.main:app --reload --port 8000
```

Verifique se subiu: abra `http://localhost:8000/health` — deve
retornar `{"status":"ok"}`.

## 3. Rodando o frontend

O frontend é um único arquivo HTML estático (Tailwind via CDN, sem
build). Basta abrir `frontend/index.html` no navegador, ou servir com
qualquer servidor estático:

```bash
cd frontend
python -m http.server 5500
```

Depois acesse `http://localhost:5500`. Se seu backend estiver em outra
URL/porta, ajuste a constante `API_BASE` no topo do `<script>` de
`index.html`.

## 4. Conectando estatísticas reais

Edite `backend/app/stats_provider.py`:

```python
class ApiFootballProvider(StatsProvider):
    async def get_team_stats(self, team_name, competition_name):
        # chame sua API de estatísticas aqui e monte um TeamStats
        ...

stats_provider: StatsProvider = ApiFootballProvider()
```

## 5. Estrutura do projeto

```
backend/
  app/
    config.py          # configurações via .env
    models.py           # modelos Pydantic (Opportunity, FilterConfig, etc.)
    betfair_client.py    # login + chamadas REST à API-NG da Betfair
    stats_provider.py    # interface plugável de estatísticas externas
    calculations.py      # liability e lucro líquido com comissão
    market_filters.py    # algoritmo central do filtro Lay Goleada
    alert_engine.py       # loop de polling + fila de eventos para SSE
    main.py               # FastAPI: endpoints REST + /events (SSE)
  requirements.txt
  .env.example
frontend/
  index.html            # dashboard (Tailwind + JS puro, EventSource/SSE)
```

## 6. Próximos passos sugeridos

- Trocar polling REST pela **Stream API** da Betfair
  (`betfairlightweight.streaming`) para reduzir latência e uso de cota.
- Persistir oportunidades e resultados históricos num banco (Postgres/
  SQLite) para acompanhar taxa de acerto do filtro ao longo do tempo.
- Adicionar autenticação no dashboard se for expor a aplicação fora da
  sua máquina local.
- Ajustar `market_type_codes` em `betfair_client.py` conforme os
  mercados de goleada realmente oferecidos variam por liga/país — vale
  inspecionar `list_market_catalogue` manualmente para a liga que você
  quer operar antes de travar os códigos em produção.
