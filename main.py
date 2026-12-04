"""Servidor FastAPI para LoL Tactical Tracker (región LAS)."""

from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from src.database import init_db, seed_demo_data
from src.metrics import analyze_player_matches
from src.riot_client import PlayerNotFoundError, RiotAPIError, RiotClient

load_dotenv()

PROJECT_ROOT = Path(__file__).resolve().parent
FRONTEND_DIR = PROJECT_ROOT / "frontend"


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Inicializa la base de datos SQLite y precarga datos demo si no hay API key."""
    init_db()
    client = RiotClient()
    if not client.has_api_key:
        seed_demo_data()
    yield


app = FastAPI(
    title="LoL Tactical Tracker",
    description="Analizador de rendimiento táctico para League of Legends (región LAS).",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health_check() -> dict[str, str]:
    """Endpoint ligero para comprobar que el servicio está activo."""
    return {"status": "ok", "region": "LAS (americas)"}


@app.get("/api/player/{game_name}/{tag_line}")
def get_player_analytics(
    game_name: str,
    tag_line: str,
    count: int = Query(default=15, ge=1, le=30, description="Cantidad de partidas a analizar (1-30)."),
) -> dict:
    """Obtiene y analiza las partidas recientes de un invocador en formato Riot ID."""
    client = RiotClient()

    try:
        result = client.fetch_player_matches(
            game_name=game_name,
            tag_line=tag_line,
            count=count,
        )
    except PlayerNotFoundError as exc:
        raise HTTPException(
            status_code=404,
            detail=f"No se encontró el invocador '{game_name}#{tag_line}' en la región Americas/LAS.",
        ) from exc
    except RiotAPIError as exc:
        raise HTTPException(
            status_code=503,
            detail=str(exc),
        ) from exc

    profile = result["profile"]
    analytics = analyze_player_matches(
        matches=result["matches"],
        puuid=profile["puuid"],
        game_name=profile["game_name"],
        tag_line=profile["tag_line"],
    )

    return {
        "player": {
            "game_name": profile["game_name"],
            "tag_line": profile["tag_line"],
            "riot_id": f"{profile['game_name']}#{profile['tag_line']}",
            "puuid": profile["puuid"],
            "region": "LAS",
        },
        "source": result["source"],
        "notice": result["notice"],
        **analytics,
    }


# Servir el frontend estático en la raíz "/" después de registrar las rutas /api
if FRONTEND_DIR.exists():
    app.mount("/", StaticFiles(directory=str(FRONTEND_DIR), html=True), name="frontend")
