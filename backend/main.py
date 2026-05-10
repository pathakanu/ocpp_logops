"""Urjza Ops Intelligence — FastAPI backend."""
import logging
import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.config import settings
from backend.routers import anomalies, chargers, events, ingest, transactions, ws

# LangSmith tracing — must be set before any langchain import
if settings.langchain_tracing_v2 and settings.langchain_api_key:
    os.environ["LANGCHAIN_TRACING_V2"] = "true"
    os.environ["LANGCHAIN_API_KEY"] = settings.langchain_api_key
    os.environ["LANGCHAIN_ENDPOINT"] = settings.langchain_endpoint
    os.environ["LANGCHAIN_PROJECT"] = settings.langchain_project

logging.basicConfig(level=logging.INFO, format="%(asctime)s [backend] %(levelname)s %(message)s")
logger = logging.getLogger(__name__)

app = FastAPI(
    title="Urjza Ops Intelligence",
    version="0.2.0",
    description="EV Fleet Intelligence Platform — M2 anomaly classifier (shadow mode)",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(ingest.router)
app.include_router(chargers.router)
app.include_router(events.router)
app.include_router(anomalies.router)
app.include_router(transactions.router)
app.include_router(ws.router)


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.on_event("startup")
async def startup():
    logger.info(
        "backend started — db=%s llm=%s langsmith=%s",
        settings.database_url.split("@")[-1],
        settings.llm_provider,
        "on" if settings.langchain_tracing_v2 else "off",
    )
