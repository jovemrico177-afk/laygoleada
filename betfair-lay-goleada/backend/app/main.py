"""
main.py
-------
Ponto de entrada da API. Expõe:

- GET  /api/opportunities   -> lista as oportunidades aprovadas atualmente
- GET  /api/config          -> retorna a configuração atual do filtro
- POST /api/config          -> atualiza a configuração (sliders do dashboard)
- GET  /events              -> stream SSE com novas oportunidades em tempo real

Rodar com:
    uvicorn app.main:app --reload --port 8000
"""

import json
import logging
import asyncio
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse

from .alert_engine import engine
from .models import FilterConfig

logging.basicConfig(level=logging.INFO)

app = FastAPI(title="Lay Goleada Radar")

# Em produção, restrinja allow_origins ao domínio do seu frontend.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
async def startup():
    await engine.start()


@app.on_event("shutdown")
async def shutdown():
    await engine.stop()


@app.get("/api/opportunities")
async def get_opportunities():
    """Snapshot atual (útil para popular a tela ao dar F5)."""
    return list(engine.current_opportunities.values())


@app.get("/api/config")
async def get_config():
    return engine.config


@app.post("/api/config")
async def set_config(config: FilterConfig):
    engine.update_config(config)
    return {"status": "ok", "config": config}


@app.get("/events")
async def sse_events():
    """
    Server-Sent Events: cada nova oportunidade aprovada é empurrada
    para o frontend assim que o motor de filtro a encontra, sem
    necessidade de F5 nem polling do lado do cliente.
    """
    async def event_generator():
        async for item in engine.event_stream():
            yield f"data: {json.dumps(item)}\n\n"
            await asyncio.sleep(0)  # cede o loop

    return StreamingResponse(event_generator(), media_type="text/event-stream")


@app.get("/health")
async def health():
    return {"status": "ok"}
