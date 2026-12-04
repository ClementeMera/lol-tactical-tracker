"""Cliente HTTP para Riot Games API (Account-V1, Summoner-V4, Match-V5) y Data Dragon CDN."""

from __future__ import annotations

import logging
import os
import re
import time
from typing import Any, Optional
from urllib.parse import quote

import requests
from dotenv import load_dotenv

from src.database import (
    DEMO_GAME_NAME,
    DEMO_PROFILE_ICON_ID,
    DEMO_PUUID,
    DEMO_SUMMONER_LEVEL,
    DEMO_TAG_LINE,
    get_cached_match,
    get_cached_matches_for_puuid,
    get_metadata,
    get_profile_by_riot_id,
    init_db,
    save_match,
    seed_demo_data,
    set_metadata,
    upsert_profile,
)

load_dotenv()

logger = logging.getLogger(__name__)

DDRAGON_VERSIONS_URL = "https://ddragon.leagueoflegends.com/api/versions.json"
DDRAGON_CDN_BASE = "https://ddragon.leagueoflegends.com/cdn"
DEFAULT_DDRAGON_VERSION = "15.6.1"
DDRAGON_CACHE_TTL_SECONDS = 6 * 3600

PLACEHOLDER_KEYS = {"", "RGAPI-tu-clave-aqui", "tu-clave-aqui"}

REGION_CONFIG: dict[str, dict[str, str]] = {
    "LAS": {"platform": "la2", "routing": "americas", "label": "LAS"},
    "LAN": {"platform": "la1", "routing": "americas", "label": "LAN"},
    "BR": {"platform": "br1", "routing": "americas", "label": "BR"},
    "NA": {"platform": "na1", "routing": "americas", "label": "NA"},
    "EUW": {"platform": "euw1", "routing": "europe", "label": "EUW"},
}

CHAMPION_DDRAGON_OVERRIDES: dict[str, str] = {
    "fiddlesticks": "Fiddlesticks",
    "wukong": "MonkeyKing",
    "monkeyking": "MonkeyKing",
    "nunu": "Nunu",
    "nunu&willump": "Nunu",
    "renata": "Renata",
    "renataglasc": "Renata",
    "ksante": "KSante",
    "kaisa": "Kaisa",
    "khazix": "Khazix",
    "velkoz": "Velkoz",
    "chogath": "Chogath",
    "kogmaw": "KogMaw",
    "reksai": "RekSai",
    "belveth": "Belveth",
    "leblanc": "Leblanc",
    "drmundo": "DrMundo",
    "masteryi": "MasterYi",
    "missfortune": "MissFortune",
    "tahmkench": "TahmKench",
    "twistedfate": "TwistedFate",
    "xinzhao": "XinZhao",
    "aurelionsol": "AurelionSol",
    "jarvaniv": "JarvanIV",
    "leesin": "LeeSin",
}

_MEMORY_DDRAGON_CACHE: dict[str, Any] = {"version": None, "fetched_at": 0.0}


def normalize_region(region: Optional[str]) -> str:
    """Normaliza el código de servidor a una región soportada (LAS por defecto)."""
    code = (region or "LAS").strip().upper()
    return code if code in REGION_CONFIG else "LAS"


def normalize_champion_name(champion_name: str) -> str:
    """Normaliza el nombre del campeón de Match-V5 al identificador exacto de Data Dragon."""
    raw = (champion_name or "").strip()
    if not raw:
        return "Ekko"
    compact_key = re.sub(r"[^a-z0-9&]", "", raw.lower())
    if compact_key in CHAMPION_DDRAGON_OVERRIDES:
        return CHAMPION_DDRAGON_OVERRIDES[compact_key]
    return re.sub(r"[^A-Za-z0-9]", "", raw)


def build_profile_icon_url(version: str, profile_icon_id: int) -> str:
    """Construye la URL oficial del icono de perfil en Data Dragon."""
    safe_id = int(profile_icon_id) if profile_icon_id else 29
    return f"{DDRAGON_CDN_BASE}/{version}/img/profileicon/{safe_id}.png"


def build_champion_icon_url(version: str, champion_name: str) -> str:
    """Construye la URL oficial del icono cuadrado de campeón en Data Dragon."""
    normalized = normalize_champion_name(champion_name)
    return f"{DDRAGON_CDN_BASE}/{version}/img/champion/{normalized}.png"


def get_latest_ddragon_version(timeout: int = 5) -> str:
    """Obtiene la última versión de Data Dragon usando caché en memoria y SQLite."""
    now = time.time()
    cached_mem = _MEMORY_DDRAGON_CACHE.get("version")
    if cached_mem and (now - _MEMORY_DDRAGON_CACHE.get("fetched_at", 0.0)) < DDRAGON_CACHE_TTL_SECONDS:
        return str(cached_mem)

    init_db()
    cached_db = get_metadata("ddragon_version", max_age_seconds=DDRAGON_CACHE_TTL_SECONDS)
    if cached_db:
        _MEMORY_DDRAGON_CACHE["version"] = cached_db
        _MEMORY_DDRAGON_CACHE["fetched_at"] = now
        return cached_db

    try:
        resp = requests.get(DDRAGON_VERSIONS_URL, timeout=timeout)
        if resp.status_code == 200:
            versions = resp.json()
            if isinstance(versions, list) and versions:
                latest = str(versions[0])
                set_metadata("ddragon_version", latest)
                _MEMORY_DDRAGON_CACHE["version"] = latest
                _MEMORY_DDRAGON_CACHE["fetched_at"] = now
                return latest
    except requests.RequestException as exc:
        logger.warning("No se pudo actualizar la versión de Data Dragon: %s", exc)

    fallback = get_metadata("ddragon_version") or DEFAULT_DDRAGON_VERSION
    _MEMORY_DDRAGON_CACHE["version"] = fallback
    _MEMORY_DDRAGON_CACHE["fetched_at"] = now
    return fallback


class RiotAPIError(Exception):
    """Error base del cliente de Riot API."""


class RiotAPIKeyError(RiotAPIError):
    """Clave de Riot API ausente, inválida o expirada (401/403)."""


class PlayerNotFoundError(RiotAPIError):
    """El invocador solicitado no existe ni en Riot API ni en el caché local."""


class RiotClient:
    """Cliente limpio para Riot API multi-región con Data Dragon y caché SQLite."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        region: str = "LAS",
        timeout: int = 10,
        max_retries: int = 3,
    ) -> None:
        raw_key = api_key if (api_key is not None and api_key.strip()) else os.getenv("RIOT_API_KEY", "")
        self.api_key = raw_key.strip()
        self.region = normalize_region(region)
        self.platform = REGION_CONFIG[self.region]["platform"]
        self.routing = REGION_CONFIG[self.region]["routing"]
        self.timeout = timeout
        self.max_retries = max_retries
        self.session = requests.Session()
        init_db()

    @property
    def routing_base_url(self) -> str:
        return f"https://{self.routing}.api.riotgames.com"

    @property
    def platform_base_url(self) -> str:
        return f"https://{self.platform}.api.riotgames.com"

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
            raise RiotAPIKeyError(
                "No hay una RIOT_API_KEY configurada. Obtén una clave en developer.riotgames.com "
                "y colócala en .env o en el campo de API Key temporal."
            )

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
                    "Tu RIOT_API_KEY expiró o es inválida (HTTP 403). Las claves de desarrollo "
                    "caducan cada 24 horas: genera una nueva en developer.riotgames.com."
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

    def get_summoner_by_puuid(self, puuid: str) -> dict[str, int]:
        """Consulta Summoner-V4 en la plataforma regional (ej. la2) para icono y nivel."""
        encoded_puuid = quote(puuid, safe="")
        url = f"{self.platform_base_url}/lol/summoner/v4/summoners/by-puuid/{encoded_puuid}"
        try:
            data = self._request_json(url)
            return {
                "profile_icon_id": int(data.get("profileIconId", 29)),
                "summoner_level": int(data.get("summonerLevel", 1)),
            }
        except RiotAPIKeyError:
            raise
        except RiotAPIError as exc:
            logger.warning(
                "Summoner-V4 no disponible para %s en %s: %s",
                puuid[:10],
                self.platform,
                exc,
            )
            return {}

    def get_account_by_riot_id(self, game_name: str, tag_line: str) -> dict[str, Any]:
        """Consulta Account-V1 y enriquece el perfil con Summoner-V4."""
        encoded_name = quote(game_name.strip(), safe="")
        encoded_tag = quote(tag_line.strip(), safe="")
        url = f"{self.routing_base_url}/riot/account/v1/accounts/by-riot-id/{encoded_name}/{encoded_tag}"
        data = self._request_json(url)
        puuid = data["puuid"]

        summoner_meta = self.get_summoner_by_puuid(puuid)
        return upsert_profile(
            puuid=puuid,
            game_name=data.get("gameName", game_name.strip()),
            tag_line=data.get("tagLine", tag_line.strip()),
            region=self.region,
            profile_icon_id=summoner_meta.get("profile_icon_id"),
            summoner_level=summoner_meta.get("summoner_level"),
        )

    def get_match_ids(self, puuid: str, count: int = 15, start: int = 0) -> list[str]:
        """Consulta los últimos IDs de partidas de un PUUID en Match-V5."""
        encoded_puuid = quote(puuid, safe="")
        url = f"{self.routing_base_url}/lol/match/v5/matches/by-puuid/{encoded_puuid}/ids"
        return self._request_json(url, params={"start": start, "count": count})

    def get_match_detail(self, match_id: str, puuid: str) -> tuple[dict[str, Any], bool]:
        """Obtiene el detalle de una partida priorizando el caché SQLite."""
        cached = get_cached_match(match_id)
        if cached is not None:
            save_match(match_id, puuid, cached)
            return cached, True

        encoded_match_id = quote(match_id, safe="")
        url = f"{self.routing_base_url}/lol/match/v5/matches/{encoded_match_id}"
        match_data = self._request_json(url)
        save_match(match_id, puuid, match_data)
        return match_data, False

    @staticmethod
    def _is_demo_player(game_name: str, tag_line: str) -> bool:
        return (
            game_name.strip().lower() == DEMO_GAME_NAME.lower()
            and tag_line.strip().lower() == DEMO_TAG_LINE.lower()
        )

    def _attach_visual_assets(self, profile: dict[str, Any], version: str) -> dict[str, Any]:
        icon_id = int(profile.get("profile_icon_id") or DEMO_PROFILE_ICON_ID)
        level = int(profile.get("summoner_level") or DEMO_SUMMONER_LEVEL)
        enriched = dict(profile)
        enriched["profile_icon_id"] = icon_id
        enriched["summoner_level"] = level
        enriched["region"] = normalize_region(profile.get("region") or self.region)
        enriched["profile_icon_url"] = build_profile_icon_url(version, icon_id)
        return enriched

    def _fallback_from_cache(
        self,
        game_name: str,
        tag_line: str,
        count: int,
        reason: str,
        version: str,
        is_key_error: bool = False,
    ) -> dict[str, Any]:
        """Resuelve la consulta desde SQLite o modo demo si Riot API no está disponible."""
        profile = get_profile_by_riot_id(game_name, tag_line, region=self.region)
        if profile:
            cached_matches = get_cached_matches_for_puuid(profile["puuid"], limit=count)
            if cached_matches:
                is_demo = profile["puuid"] == DEMO_PUUID
                return {
                    "profile": self._attach_visual_assets(profile, version),
                    "matches": cached_matches,
                    "source": "demo_cache" if is_demo else "cache_fallback",
                    "notice": reason,
                    "ddragon_version": version,
                }

        if self._is_demo_player(game_name, tag_line):
            seed_demo_data()
            demo_profile = get_profile_by_riot_id(DEMO_GAME_NAME, DEMO_TAG_LINE)
            demo_matches = get_cached_matches_for_puuid(DEMO_PUUID, limit=count)
            if demo_profile and demo_matches:
                return {
                    "profile": self._attach_visual_assets(demo_profile, version),
                    "matches": demo_matches,
                    "source": "demo_cache",
                    "notice": reason,
                    "ddragon_version": version,
                }

        if is_key_error:
            raise RiotAPIKeyError(reason)
        raise RiotAPIError(reason)

    def fetch_player_matches(
        self,
        game_name: str,
        tag_line: str,
        count: int = 15,
    ) -> dict[str, Any]:
        """Flujo completo: consulta Riot API con Data Dragon, caché incremental y fallback."""
        clean_name = game_name.strip()
        clean_tag = tag_line.strip()
        safe_count = max(1, min(int(count), 30))
        ddragon_version = get_latest_ddragon_version()

        if not self.has_api_key:
            return self._fallback_from_cache(
                clean_name,
                clean_tag,
                safe_count,
                (
                    "Sin RIOT_API_KEY activa: mostrando datos desde caché local SQLite. "
                    "Para consultar perfiles nuevos, pega tu clave de developer.riotgames.com."
                ),
                ddragon_version,
                is_key_error=True,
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
                f"Sincronizado con Riot API ({self.region} · {self.routing}): "
                f"{fetched_live} partidas nuevas y {served_from_cache} desde caché SQLite."
            )
            return {
                "profile": self._attach_visual_assets(profile, ddragon_version),
                "matches": matches,
                "source": "riot_api",
                "notice": notice,
                "ddragon_version": ddragon_version,
            }

        except RiotAPIKeyError as exc:
            logger.warning("Fallback por API key inválida/expirada: %s", exc)
            return self._fallback_from_cache(
                clean_name,
                clean_tag,
                safe_count,
                f"{exc} Mostrando perfil guardado en caché SQLite.",
                ddragon_version,
                is_key_error=True,
            )
        except PlayerNotFoundError:
            profile = get_profile_by_riot_id(clean_name, clean_tag, region=self.region)
            if profile and get_cached_matches_for_puuid(profile["puuid"], limit=safe_count):
                return self._fallback_from_cache(
                    clean_name,
                    clean_tag,
                    safe_count,
                    "Invocador no encontrado en Riot API; mostrando última copia en caché SQLite.",
                    ddragon_version,
                )
            raise
        except RiotAPIError as exc:
            logger.warning("Fallback por error de Riot API: %s", exc)
            return self._fallback_from_cache(
                clean_name,
                clean_tag,
                safe_count,
                f"{exc} Se muestran los datos almacenados en caché SQLite.",
                ddragon_version,
            )
