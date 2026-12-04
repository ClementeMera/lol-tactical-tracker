"""Servidor FastAPI para LoL Tactical Tracker (multi-región con LAS por defecto)."""

from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv
from fastapi import FastAPI, Header, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from src.database import init_db, seed_demo_data
from src.metrics import analyze_player_matches
from src.riot_client import (
    REGION_CONFIG,
    PlayerNotFoundError,
    RiotAPIError,
    RiotAPIKeyError,
    RiotClient,
    normalize_region,
)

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
    description="Analizador de rendimiento táctico y coaching para League of Legends.",
    version="2.0.0",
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
def health_check() -> dict[str, object]:
    """Endpoint ligero para comprobar que el servicio está activo."""
    return {
        "status": "ok",
        "default_region": "LAS",
        "supported_regions": list(REGION_CONFIG.keys()),
    }


@app.get("/api/player/{game_name}/{tag_line}")
def get_player_analytics(
    game_name: str,
    tag_line: str,
    count: int = Query(default=15, ge=1, le=30, description="Cantidad de partidas a analizar (1-30)."),
    region: str = Query(default="LAS", description="Servidor/Región: LAS, LAN, BR, NA o EUW."),
    x_riot_api_key: Optional[str] = Header(default=None, alias="X-Riot-Api-Key"),
) -> dict:
    """Obtiene y analiza partidas recientes, iconos oficiales Data Dragon y coaching táctico."""
    resolved_region = normalize_region(region)
    client = RiotClient(api_key=x_riot_api_key, region=resolved_region)

    try:
        result = client.fetch_player_matches(
            game_name=game_name,
            tag_line=tag_line,
            count=count,
        )
    except PlayerNotFoundError as exc:
        raise HTTPException(
            status_code=404,
            detail=(
                f"No se encontró el invocador '{game_name}#{tag_line}' en el servidor {resolved_region}. "
                "Verifica el Nombre#TAG y la región seleccionada."
            ),
        ) from exc
    except RiotAPIKeyError as exc:
        raise HTTPException(
            status_code=403,
            detail={
                "code": "API_KEY_REQUIRED",
                "message": str(exc),
                "hint": (
                    "Genera una clave gratuita en https://developer.riotgames.com/ y pégala en tu archivo .env "
                    "(RIOT_API_KEY=...) o en el botón 'API Key temporal' de la barra superior. "
                    "Los perfiles ya guardados en caché SQLite y el modo Demo siguen disponibles."
                ),
            },
        ) from exc
    except RiotAPIError as exc:
        raise HTTPException(
            status_code=503,
            detail=str(exc),
        ) from exc

    profile = result["profile"]
    ddragon_version = result["ddragon_version"]
    analytics = analyze_player_matches(
        matches=result["matches"],
        puuid=profile["puuid"],
        game_name=profile["game_name"],
        tag_line=profile["tag_line"],
        ddragon_version=ddragon_version,
    )

    return {
        "player": {
            "game_name": profile["game_name"],
            "tag_line": profile["tag_line"],
            "riot_id": f"{profile['game_name']}#{profile['tag_line']}",
            "puuid": profile["puuid"],
            "region": profile.get("region", resolved_region),
            "profile_icon_id": profile["profile_icon_id"],
            "profile_icon_url": profile["profile_icon_url"],
            "summoner_level": profile["summoner_level"],
            "ddragon_version": ddragon_version,
        },
        "source": result["source"],
        "notice": result["notice"],
        **analytics,
    }


# Servir el frontend estático en la raíz "/" después de registrar las rutas /api
if FRONTEND_DIR.exists():
    app.mount("/", StaticFiles(directory=str(FRONTEND_DIR), html=True), name="frontend")
