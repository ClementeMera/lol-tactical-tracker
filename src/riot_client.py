"""Cliente HTTP para Riot Games API (Account-V1 y Match-V5, región Americas / LAS)."""

from __future__ import annotations

import logging
import os
import time
from typing import Any, Optional
from urllib.parse import quote

import requests
from dotenv import load_dotenv

from src.database import (
    DEMO_GAME_NAME,
    DEMO_PUUID,
    DEMO_TAG_LINE,
    get_cached_match,
    get_cached_matches_for_puuid,
    get_profile_by_riot_id,
    init_db,
    save_match,
    seed_demo_data,
    upsert_profile,
)

load_dotenv()

logger = logging.getLogger(__name__)

AMERICAS_BASE_URL = "https://americas.api.riotgames.com"
PLACEHOLDER_KEYS = {"", "RGAPI-tu-clave-aqui", "tu-clave-aqui"}


class RiotAPIError(Exception):
    """Error base del cliente de Riot API."""


class RiotAPIKeyError(RiotAPIError):
    """Clave de Riot API ausente, inválida o expirada (401/403)."""


class PlayerNotFoundError(RiotAPIError):
    """El invocador solicitado no existe ni en Riot API ni en el caché local."""


class RiotClient:
    """Cliente limpio para Riot API con manejo de rate limits y caché SQLite."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        timeout: int = 10,
        max_retries: int = 3,
    ) -> None:
        self.api_key = (api_key if api_key is not None else os.getenv("RIOT_API_KEY", "")).strip()
        self.timeout = timeout
        self.max_retries = max_retries
        self.session = requests.Session()
        init_db()

    @property
    def has_api_key(self) -> bool:
        """Indica si hay una API key configurada y distinta del placeholder."""
        return bool(self.api_key) and self.api_key not in PLACEHOLDER_KEYS

    def _headers(self) -> dict[str, str]:
        return {
            "X-Riot-Token": self.api_key,
            "Accept": "application/json",
        }

    def _request_json(self, url: str, params: Optional[dict[str, Any]] = None) -> Any:
        """Realiza una solicitud GET a Riot API manejando 429 Retry-After y 403."""
        if not self.has_api_key:
            raise RiotAPIKeyError("No hay una RIOT_API_KEY configurada en el archivo .env.")

        for attempt in range(1, self.max_retries + 1):
            try:
                response = self.session.get(
                    url,
                    headers=self._headers(),
                    params=params,
                    timeout=self.timeout,
                )
            except requests.RequestException as exc:
                if attempt == self.max_retries:
                    raise RiotAPIError(f"Error de red al consultar Riot API: {exc}") from exc
                time.sleep(1.0)
                continue

            if response.status_code == 200:
                return response.json()

            if response.status_code == 429:
                retry_after_raw = response.headers.get("Retry-After", "2")
                try:
                    wait_seconds = min(float(retry_after_raw), 10.0)
                except ValueError:
                    wait_seconds = 2.0
                logger.warning(
                    "Rate limit (429) de Riot API. Esperando %.1fs (intento %d/%d).",
                    wait_seconds,
                    attempt,
                    self.max_retries,
                )
                if attempt < self.max_retries:
                    time.sleep(wait_seconds)
                    continue
                raise RiotAPIError("Límite de peticiones de Riot API excedido (HTTP 429).")

            if response.status_code in (401, 403):
                raise RiotAPIKeyError(
                    "RIOT_API_KEY inválida o expirada (HTTP 403). Las claves de desarrollo expiran cada 24 horas."
                )

            if response.status_code == 404:
                raise PlayerNotFoundError("Recurso o invocador no encontrado en Riot API (HTTP 404).")

            if response.status_code >= 500 and attempt < self.max_retries:
                time.sleep(1.0)
                continue

            raise RiotAPIError(
                f"Error inesperado de Riot API (HTTP {response.status_code}): {response.text[:200]}"
            )

        raise RiotAPIError("No se pudo completar la consulta a Riot API tras varios reintentos.")

    def get_account_by_riot_id(self, game_name: str, tag_line: str) -> dict[str, Any]:
        """Consulta Account-V1 codificando espacios y caracteres especiales en la URL."""
        encoded_name = quote(game_name.strip(), safe="")
        encoded_tag = quote(tag_line.strip(), safe="")
        url = f"{AMERICAS_BASE_URL}/riot/account/v1/accounts/by-riot-id/{encoded_name}/{encoded_tag}"
        data = self._request_json(url)
        return upsert_profile(
            puuid=data["puuid"],
            game_name=data.get("gameName", game_name.strip()),
            tag_line=data.get("tagLine", tag_line.strip()),
        )

    def get_match_ids(self, puuid: str, count: int = 15, start: int = 0) -> list[str]:
        """Consulta los últimos IDs de partidas de un PUUID en Match-V5 (Americas/LAS)."""
        encoded_puuid = quote(puuid, safe="")
        url = f"{AMERICAS_BASE_URL}/lol/match/v5/matches/by-puuid/{encoded_puuid}/ids"
        return self._request_json(url, params={"start": start, "count": count})

    def get_match_detail(self, match_id: str, puuid: str) -> tuple[dict[str, Any], bool]:
        """Obtiene el detalle de una partida priorizando el caché SQLite.

        Retorna `(match_data, from_cache)`.
        """
        cached = get_cached_match(match_id)
        if cached is not None:
            # Asegura la relación (match_id, puuid) en caso de que la partida estuviera
            # cacheada bajo otro participante.
            save_match(match_id, puuid, cached)
            return cached, True

        encoded_match_id = quote(match_id, safe="")
        url = f"{AMERICAS_BASE_URL}/lol/match/v5/matches/{encoded_match_id}"
        match_data = self._request_json(url)
        save_match(match_id, puuid, match_data)
        return match_data, False

    @staticmethod
    def _is_demo_player(game_name: str, tag_line: str) -> bool:
        return (
            game_name.strip().lower() == DEMO_GAME_NAME.lower()
            and tag_line.strip().lower() == DEMO_TAG_LINE.lower()
        )

    def _fallback_from_cache(
        self,
        game_name: str,
        tag_line: str,
        count: int,
        reason: str,
    ) -> dict[str, Any]:
        """Intenta resolver la consulta usando datos cacheados en SQLite o datos demo."""
        profile = get_profile_by_riot_id(game_name, tag_line)
        if profile:
            cached_matches = get_cached_matches_for_puuid(profile["puuid"], limit=count)
            if cached_matches:
                is_demo = profile["puuid"] == DEMO_PUUID
                return {
                    "profile": profile,
                    "matches": cached_matches,
                    "source": "demo_cache" if is_demo else "cache_fallback",
                    "notice": reason,
                }

        if self._is_demo_player(game_name, tag_line):
            seed_demo_data()
            demo_profile = get_profile_by_riot_id(DEMO_GAME_NAME, DEMO_TAG_LINE)
            demo_matches = get_cached_matches_for_puuid(DEMO_PUUID, limit=count)
            if demo_profile and demo_matches:
                return {
                    "profile": demo_profile,
                    "matches": demo_matches,
                    "source": "demo_cache",
                    "notice": reason,
                }

        raise RiotAPIError(reason)

    def fetch_player_matches(
        self,
        game_name: str,
        tag_line: str,
        count: int = 15,
    ) -> dict[str, Any]:
        """Flujo completo: consulta Riot API con caché incremental y fallback automático."""
        clean_name = game_name.strip()
        clean_tag = tag_line.strip()
        safe_count = max(1, min(int(count), 30))

        # Si no hay API key configurada, usar caché SQLite (o demo para EKKO ARCANE MVP#0000)
        if not self.has_api_key:
            return self._fallback_from_cache(
                clean_name,
                clean_tag,
                safe_count,
                "Sin RIOT_API_KEY configurada: mostrando datos desde caché local SQLite (modo demo).",
            )

        try:
            profile = self.get_account_by_riot_id(clean_name, clean_tag)
            puuid = profile["puuid"]
            match_ids = self.get_match_ids(puuid, count=safe_count)

            matches: list[dict[str, Any]] = []
            fetched_live = 0
            served_from_cache = 0

            for match_id in match_ids:
                match_data, from_cache = self.get_match_detail(match_id, puuid)
                matches.append(match_data)
                if from_cache:
                    served_from_cache += 1
                else:
                    fetched_live += 1

            matches.sort(
                key=lambda m: int(m.get("info", {}).get("gameCreation", 0)),
                reverse=True,
            )

            notice = (
                f"Datos sincronizados con Riot API (Americas/LAS): "
                f"{fetched_live} partidas nuevas y {served_from_cache} desde caché SQLite."
            )
            return {
                "profile": profile,
                "matches": matches,
                "source": "riot_api",
                "notice": notice,
            }

        except RiotAPIKeyError as exc:
            logger.warning("Fallback por API key inválida/expirada: %s", exc)
            return self._fallback_from_cache(
                clean_name,
                clean_tag,
                safe_count,
                f"{exc} Mostrando datos desde caché local SQLite.",
            )
        except PlayerNotFoundError:
            # Si existiera en caché o es el invocador demo, intentar fallback; si no, 404 real
            profile = get_profile_by_riot_id(clean_name, clean_tag)
            if profile and get_cached_matches_for_puuid(profile["puuid"], limit=safe_count):
                return self._fallback_from_cache(
                    clean_name,
                    clean_tag,
                    safe_count,
                    "Invocador no encontrado en Riot API; mostrando última copia en caché SQLite.",
                )
            raise
        except RiotAPIError as exc:
            logger.warning("Fallback por error de Riot API: %s", exc)
            return self._fallback_from_cache(
                clean_name,
                clean_tag,
                safe_count,
                f"{exc} Se muestran los datos almacenados en caché SQLite.",
            )
