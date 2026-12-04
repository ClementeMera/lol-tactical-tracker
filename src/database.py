"""Gestión de base de datos SQLite para cachear perfiles, partidas y metadatos de Data Dragon."""

from __future__ import annotations

import json
import sqlite3
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator, Optional

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
DB_PATH = DATA_DIR / "matches_cache.db"

DEMO_GAME_NAME = "EKKO ARCANE MVP"
DEMO_TAG_LINE = "0000"
DEMO_PUUID = "demo-ekko-arcane-mvp-0000-las-puuid"
DEMO_REGION = "LAS"
DEMO_PROFILE_ICON_ID = 5064
DEMO_SUMMONER_LEVEL = 248


@contextmanager
def get_connection(db_path: Path = DB_PATH) -> Iterator[sqlite3.Connection]:
    """Crea, gestiona y cierra limpiamente una conexión SQLite."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(db_path: Path = DB_PATH) -> None:
    """Inicializa y migra las tablas de caché de perfiles, partidas y metadatos."""
    with get_connection(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS profiles (
                puuid TEXT PRIMARY KEY,
                game_name TEXT NOT NULL,
                tag_line TEXT NOT NULL,
                region TEXT NOT NULL DEFAULT 'LAS',
                profile_icon_id INTEGER NOT NULL DEFAULT 29,
                summoner_level INTEGER NOT NULL DEFAULT 1,
                updated_at TEXT NOT NULL
            )
            """
        )

        # Migración segura para bases de datos existentes
        existing_cols = {
            row["name"] for row in conn.execute("PRAGMA table_info(profiles)").fetchall()
        }
        if "region" not in existing_cols:
            conn.execute("ALTER TABLE profiles ADD COLUMN region TEXT NOT NULL DEFAULT 'LAS'")
        if "profile_icon_id" not in existing_cols:
            conn.execute(
                "ALTER TABLE profiles ADD COLUMN profile_icon_id INTEGER NOT NULL DEFAULT 29"
            )
        if "summoner_level" not in existing_cols:
            conn.execute(
                "ALTER TABLE profiles ADD COLUMN summoner_level INTEGER NOT NULL DEFAULT 1"
            )

        conn.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_profiles_riot_id
            ON profiles (game_name COLLATE NOCASE, tag_line COLLATE NOCASE)
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS matches (
                match_id TEXT NOT NULL,
                puuid TEXT NOT NULL,
                json_data TEXT NOT NULL,
                created_at TEXT NOT NULL,
                PRIMARY KEY (match_id, puuid)
            )
            """
        )
        conn.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_matches_puuid
            ON matches (puuid, created_at DESC)
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS app_metadata (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )


def get_metadata(
    key: str,
    max_age_seconds: Optional[int] = None,
    db_path: Path = DB_PATH,
) -> Optional[str]:
    """Obtiene un valor de metadatos cacheado en SQLite, validando opcionalmente su vigencia."""
    with get_connection(db_path) as conn:
        row = conn.execute(
            "SELECT value, updated_at FROM app_metadata WHERE key = ?",
            (key,),
        ).fetchone()
    if not row:
        return None
    if max_age_seconds is not None:
        try:
            updated = datetime.fromisoformat(row["updated_at"])
            age = (datetime.now(timezone.utc) - updated).total_seconds()
            if age > max_age_seconds:
                return None
        except ValueError:
            return None
    return str(row["value"])


def set_metadata(key: str, value: str, db_path: Path = DB_PATH) -> None:
    """Guarda o actualiza un valor de metadatos en SQLite."""
    now_iso = datetime.now(timezone.utc).isoformat()
    with get_connection(db_path) as conn:
        conn.execute(
            """
            INSERT INTO app_metadata (key, value, updated_at)
            VALUES (?, ?, ?)
            ON CONFLICT(key) DO UPDATE SET
                value = excluded.value,
                updated_at = excluded.updated_at
            """,
            (key, value, now_iso),
        )


def upsert_profile(
    puuid: str,
    game_name: str,
    tag_line: str,
    region: str = "LAS",
    profile_icon_id: Optional[int] = None,
    summoner_level: Optional[int] = None,
    db_path: Path = DB_PATH,
) -> dict[str, Any]:
    """Guarda o actualiza un perfil de jugador en el caché SQLite."""
    now_iso = datetime.now(timezone.utc).isoformat()
    clean_name = game_name.strip()
    clean_tag = tag_line.strip()
    clean_region = (region or "LAS").strip().upper()

    with get_connection(db_path) as conn:
        existing = conn.execute(
            "SELECT profile_icon_id, summoner_level FROM profiles WHERE puuid = ?",
            (puuid,),
        ).fetchone()

        resolved_icon = (
            int(profile_icon_id)
            if profile_icon_id is not None
            else (int(existing["profile_icon_id"]) if existing else 29)
        )
        resolved_level = (
            int(summoner_level)
            if summoner_level is not None
            else (int(existing["summoner_level"]) if existing else 1)
        )

        # Si existía un perfil demo previo para el mismo Riot ID y llega uno real,
        # eliminamos la entrada demo para evitar ambigüedades al buscar por Riot ID.
        if puuid != DEMO_PUUID:
            conn.execute(
                """
                DELETE FROM profiles
                WHERE puuid = ?
                  AND game_name = ? COLLATE NOCASE
                  AND tag_line = ? COLLATE NOCASE
                """,
                (DEMO_PUUID, clean_name, clean_tag),
            )

        conn.execute(
            """
            INSERT INTO profiles (
                puuid, game_name, tag_line, region, profile_icon_id, summoner_level, updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(puuid) DO UPDATE SET
                game_name = excluded.game_name,
                tag_line = excluded.tag_line,
                region = excluded.region,
                profile_icon_id = excluded.profile_icon_id,
                summoner_level = excluded.summoner_level,
                updated_at = excluded.updated_at
            """,
            (
                puuid,
                clean_name,
                clean_tag,
                clean_region,
                resolved_icon,
                resolved_level,
                now_iso,
            ),
        )

    return {
        "puuid": puuid,
        "game_name": clean_name,
        "tag_line": clean_tag,
        "region": clean_region,
        "profile_icon_id": resolved_icon,
        "summoner_level": resolved_level,
        "updated_at": now_iso,
    }


def get_profile_by_riot_id(
    game_name: str,
    tag_line: str,
    region: Optional[str] = None,
    db_path: Path = DB_PATH,
) -> Optional[dict[str, Any]]:
    """Busca un perfil en caché por game_name y tag_line (priorizando región si se indica)."""
    clean_name = game_name.strip()
    clean_tag = tag_line.strip()
    clean_region = region.strip().upper() if region else None

    with get_connection(db_path) as conn:
        if clean_region:
            row = conn.execute(
                """
                SELECT puuid, game_name, tag_line, region, profile_icon_id, summoner_level, updated_at
                FROM profiles
                WHERE game_name = ? COLLATE NOCASE
                  AND tag_line = ? COLLATE NOCASE
                ORDER BY
                  CASE WHEN region = ? COLLATE NOCASE THEN 0 ELSE 1 END,
                  CASE WHEN puuid = ? THEN 1 ELSE 0 END,
                  updated_at DESC
                LIMIT 1
                """,
                (clean_name, clean_tag, clean_region, DEMO_PUUID),
            ).fetchone()
        else:
            row = conn.execute(
                """
                SELECT puuid, game_name, tag_line, region, profile_icon_id, summoner_level, updated_at
                FROM profiles
                WHERE game_name = ? COLLATE NOCASE
                  AND tag_line = ? COLLATE NOCASE
                ORDER BY CASE WHEN puuid = ? THEN 1 ELSE 0 END, updated_at DESC
                LIMIT 1
                """,
                (clean_name, clean_tag, DEMO_PUUID),
            ).fetchone()
    return dict(row) if row else None


def get_profile_by_puuid(
    puuid: str,
    db_path: Path = DB_PATH,
) -> Optional[dict[str, Any]]:
    """Busca un perfil en caché por PUUID."""
    with get_connection(db_path) as conn:
        row = conn.execute(
            """
            SELECT puuid, game_name, tag_line, region, profile_icon_id, summoner_level, updated_at
            FROM profiles
            WHERE puuid = ?
            """,
            (puuid,),
        ).fetchone()
    return dict(row) if row else None


def save_match(
    match_id: str,
    puuid: str,
    match_data: dict[str, Any],
    db_path: Path = DB_PATH,
) -> None:
    """Guarda el JSON completo de una partida asociado a un PUUID."""
    now_iso = datetime.now(timezone.utc).isoformat()
    payload = json.dumps(match_data, ensure_ascii=False)
    with get_connection(db_path) as conn:
        conn.execute(
            """
            INSERT INTO matches (match_id, puuid, json_data, created_at)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(match_id, puuid) DO UPDATE SET
                json_data = excluded.json_data,
                created_at = excluded.created_at
            """,
            (match_id, puuid, payload, now_iso),
        )


def get_cached_match(
    match_id: str,
    db_path: Path = DB_PATH,
) -> Optional[dict[str, Any]]:
    """Obtiene una partida cacheada por su match_id si ya existe en SQLite."""
    with get_connection(db_path) as conn:
        row = conn.execute(
            """
            SELECT json_data
            FROM matches
            WHERE match_id = ?
            LIMIT 1
            """,
            (match_id,),
        ).fetchone()
    if not row:
        return None
    return json.loads(row["json_data"])


def get_cached_matches_for_puuid(
    puuid: str,
    limit: int = 15,
    db_path: Path = DB_PATH,
) -> list[dict[str, Any]]:
    """Retorna hasta `limit` partidas cacheadas de un jugador ordenadas por fecha desc."""
    with get_connection(db_path) as conn:
        rows = conn.execute(
            """
            SELECT json_data
            FROM matches
            WHERE puuid = ?
            """,
            (puuid,),
        ).fetchall()

    matches = [json.loads(r["json_data"]) for r in rows]
    matches.sort(
        key=lambda m: int(m.get("info", {}).get("gameCreation", 0)),
        reverse=True,
    )
    return matches[:limit]


def _build_demo_match(
    index: int,
    base_timestamp_ms: int,
    spec: dict[str, Any],
) -> dict[str, Any]:
    """Construye una partida con esquema realista Match-V5 de Riot (región LAS / LA2)."""
    match_id = f"LA2_1498765{400 + index:03d}"
    duration_sec = int(spec["duration_min"] * 60)
    game_creation = (
        base_timestamp_ms
        - (15 - index) * 7 * 3600 * 1000
        - (index % 3) * 1800 * 1000
    )
    win = bool(spec["win"])
    player_team_id = 100 if index % 2 == 0 else 200
    enemy_team_id = 200 if player_team_id == 100 else 100

    kills = spec["kills"]
    deaths = spec["deaths"]
    assists = spec["assists"]
    team_kills = spec["team_kills"]
    enemy_kills = spec["enemy_kills"]
    lane_cs = spec["lane_cs"]
    jungle_cs = spec["jungle_cs"]
    damage = spec["damage"]
    vision_score = spec["vision_score"]
    control_wards = spec["control_wards"]
    gold = spec["gold"]
    obj_damage = spec["obj_damage"]
    turrets = spec["turrets"]
    first_blood = spec.get("first_blood", False)
    first_blood_assist = spec.get("first_blood_assist", False)
    role = spec["role"]
    champion = spec["champion"]
    queue_id = spec.get("queue_id", 420)

    duration_min = duration_sec / 60.0
    kp = min(1.0, (kills + assists) / max(1, team_kills))

    ally_roles = [r for r in ["TOP", "JUNGLE", "MIDDLE", "BOTTOM", "UTILITY"] if r != role]
    enemy_roles = ["TOP", "JUNGLE", "MIDDLE", "BOTTOM", "UTILITY"]
    ally_champs = ["Aatrox", "LeeSin", "Jinx", "Thresh", "Gnar", "Vi", "Kaisa", "Nautilus"]
    enemy_champs = ["Darius", "Viego", "Orianna", "Caitlyn", "Leona", "Sylas", "Graves", "Lux"]

    remaining_ally_kills = max(0, team_kills - kills)
    ally_kill_shares = [0.22, 0.25, 0.38, 0.15]

    participants: list[dict[str, Any]] = []
    participant_puuids: list[str] = [DEMO_PUUID]

    participants.append(
        {
            "puuid": DEMO_PUUID,
            "riotIdGameName": DEMO_GAME_NAME,
            "riotIdTagline": DEMO_TAG_LINE,
            "summonerName": DEMO_GAME_NAME,
            "championName": champion,
            "teamPosition": role,
            "individualPosition": role,
            "teamId": player_team_id,
            "win": win,
            "kills": kills,
            "deaths": deaths,
            "assists": assists,
            "totalMinionsKilled": lane_cs,
            "neutralMinionsKilled": jungle_cs,
            "totalDamageDealtToChampions": damage,
            "visionScore": vision_score,
            "wardsPlaced": max(4, int(vision_score * 0.42)),
            "wardsKilled": max(1, int(vision_score * 0.22)),
            "visionWardsBoughtInGame": control_wards,
            "goldEarned": gold,
            "damageDealtToObjectives": obj_damage,
            "turretTakedowns": turrets,
            "firstBloodKill": first_blood,
            "firstBloodAssist": first_blood_assist,
            "challenges": {
                "killParticipation": round(kp, 3),
                "damagePerMinute": round(damage / duration_min, 1),
                "goldPerMinute": round(gold / duration_min, 1),
                "visionScorePerMinute": round(vision_score / duration_min, 2),
                "laneMinionsFirst10Minutes": spec.get("cs10", 68 if role != "JUNGLE" else 12),
                "earlyLaningPhaseGoldExpAdvantage": 1 if spec.get("early_lead", False) else 0,
            },
        }
    )

    for idx, ally_role in enumerate(ally_roles):
        a_puuid = f"demo-ally-{index}-{idx}"
        participant_puuids.append(a_puuid)
        a_kills = round(remaining_ally_kills * ally_kill_shares[idx])
        a_dmg = int(damage * (0.72 if ally_role != "UTILITY" else 0.34))
        participants.append(
            {
                "puuid": a_puuid,
                "riotIdGameName": f"LASAlly{idx + 1}",
                "riotIdTagline": "LAS",
                "championName": ally_champs[(index + idx) % len(ally_champs)],
                "teamPosition": ally_role,
                "individualPosition": ally_role,
                "teamId": player_team_id,
                "win": win,
                "kills": a_kills,
                "deaths": max(1, round(enemy_kills / 5)),
                "assists": max(2, round(team_kills * 0.35)),
                "totalMinionsKilled": 165 if ally_role != "UTILITY" else 32,
                "neutralMinionsKilled": 95 if ally_role == "JUNGLE" else 8,
                "totalDamageDealtToChampions": a_dmg,
                "visionScore": 44 if ally_role == "UTILITY" else 22,
                "visionWardsBoughtInGame": 4 if ally_role == "UTILITY" else 1,
                "goldEarned": int(gold * (0.88 if ally_role != "UTILITY" else 0.62)),
                "damageDealtToObjectives": 5200,
                "turretTakedowns": 1,
                "firstBloodKill": False,
                "firstBloodAssist": False,
            }
        )

    for idx, e_role in enumerate(enemy_roles):
        e_puuid = f"demo-enemy-{index}-{idx}"
        participant_puuids.append(e_puuid)
        e_kills = max(0, round(enemy_kills / 5))
        participants.append(
            {
                "puuid": e_puuid,
                "riotIdGameName": f"LASRival{idx + 1}",
                "riotIdTagline": "LAS",
                "championName": enemy_champs[(index + idx) % len(enemy_champs)],
                "teamPosition": e_role,
                "individualPosition": e_role,
                "teamId": enemy_team_id,
                "win": not win,
                "kills": e_kills,
                "deaths": max(1, round(team_kills / 5)),
                "assists": max(1, round(enemy_kills * 0.35)),
                "totalMinionsKilled": 170 if e_role != "UTILITY" else 30,
                "neutralMinionsKilled": 90 if e_role == "JUNGLE" else 6,
                "totalDamageDealtToChampions": int(
                    damage * (0.78 if e_role != "UTILITY" else 0.35)
                ),
                "visionScore": 42 if e_role == "UTILITY" else 20,
                "visionWardsBoughtInGame": 3 if e_role == "UTILITY" else 1,
                "goldEarned": int(gold * 0.85),
                "damageDealtToObjectives": 4800,
                "turretTakedowns": 1,
                "firstBloodKill": False,
                "firstBloodAssist": False,
            }
        )

    return {
        "metadata": {
            "dataVersion": "2",
            "matchId": match_id,
            "participants": participant_puuids,
        },
        "info": {
            "gameCreation": game_creation,
            "gameDuration": duration_sec,
            "gameMode": "CLASSIC",
            "gameType": "MATCHED_GAME",
            "platformId": "LA2",
            "queueId": queue_id,
            "participants": participants,
            "teams": [
                {
                    "teamId": player_team_id,
                    "win": win,
                    "objectives": {"champion": {"kills": team_kills}},
                },
                {
                    "teamId": enemy_team_id,
                    "win": not win,
                    "objectives": {"champion": {"kills": enemy_kills}},
                },
            ],
        },
    }


def seed_demo_data(force: bool = False, db_path: Path = DB_PATH) -> int:
    """Carga 15 partidas realistas de ejemplo para EKKO ARCANE MVP#0000 (región LAS)."""
    init_db(db_path)

    existing = get_cached_matches_for_puuid(DEMO_PUUID, limit=20, db_path=db_path)
    if existing and not force:
        if not get_profile_by_riot_id(DEMO_GAME_NAME, DEMO_TAG_LINE, db_path=db_path):
            upsert_profile(
                DEMO_PUUID,
                DEMO_GAME_NAME,
                DEMO_TAG_LINE,
                region=DEMO_REGION,
                profile_icon_id=DEMO_PROFILE_ICON_ID,
                summoner_level=DEMO_SUMMONER_LEVEL,
                db_path=db_path,
            )
        return 0

    upsert_profile(
        DEMO_PUUID,
        DEMO_GAME_NAME,
        DEMO_TAG_LINE,
        region=DEMO_REGION,
        profile_icon_id=DEMO_PROFILE_ICON_ID,
        summoner_level=DEMO_SUMMONER_LEVEL,
        db_path=db_path,
    )

    demo_specs: list[dict[str, Any]] = [
        {
            "champion": "Ekko", "role": "MIDDLE", "win": True, "duration_min": 29.4,
            "kills": 11, "deaths": 3, "assists": 8, "team_kills": 28, "enemy_kills": 19,
            "lane_cs": 212, "jungle_cs": 14, "damage": 26800, "vision_score": 31,
            "control_wards": 3, "gold": 13900, "obj_damage": 14800, "turrets": 4,
            "first_blood": True, "early_lead": True, "queue_id": 420,
        },
        {
            "champion": "Ekko", "role": "JUNGLE", "win": True, "duration_min": 31.8,
            "kills": 9, "deaths": 4, "assists": 13, "team_kills": 31, "enemy_kills": 24,
            "lane_cs": 28, "jungle_cs": 176, "damage": 24100, "vision_score": 43,
            "control_wards": 4, "gold": 13750, "obj_damage": 23500, "turrets": 3,
            "first_blood_assist": True, "early_lead": True, "queue_id": 420,
        },
        {
            "champion": "Sylas", "role": "MIDDLE", "win": False, "duration_min": 34.2,
            "kills": 6, "deaths": 7, "assists": 7, "team_kills": 22, "enemy_kills": 32,
            "lane_cs": 168, "jungle_cs": 8, "damage": 25400, "vision_score": 19,
            "control_wards": 0, "gold": 12800, "obj_damage": 3900, "turrets": 0,
            "queue_id": 420,
        },
        {
            "champion": "Ekko", "role": "MIDDLE", "win": True, "duration_min": 26.5,
            "kills": 13, "deaths": 1, "assists": 6, "team_kills": 27, "enemy_kills": 11,
            "lane_cs": 204, "jungle_cs": 12, "damage": 25900, "vision_score": 29,
            "control_wards": 3, "gold": 13600, "obj_damage": 16100, "turrets": 4,
            "first_blood": True, "early_lead": True, "queue_id": 420,
        },
        {
            "champion": "Ahri", "role": "MIDDLE", "win": True, "duration_min": 33.1,
            "kills": 7, "deaths": 2, "assists": 15, "team_kills": 30, "enemy_kills": 21,
            "lane_cs": 241, "jungle_cs": 9, "damage": 27200, "vision_score": 44,
            "control_wards": 5, "gold": 14100, "obj_damage": 9400, "turrets": 3,
            "first_blood_assist": True, "queue_id": 420,
        },
        {
            "champion": "Viego", "role": "JUNGLE", "win": False, "duration_min": 28.0,
            "kills": 5, "deaths": 6, "assists": 5, "team_kills": 23, "enemy_kills": 26,
            "lane_cs": 18, "jungle_cs": 124, "damage": 16200, "vision_score": 18,
            "control_wards": 1, "gold": 10800, "obj_damage": 8100, "turrets": 0,
            "queue_id": 420,
        },
        {
            "champion": "Ekko", "role": "JUNGLE", "win": True, "duration_min": 27.6,
            "kills": 10, "deaths": 2, "assists": 11, "team_kills": 29, "enemy_kills": 15,
            "lane_cs": 24, "jungle_cs": 168, "damage": 22300, "vision_score": 39,
            "control_wards": 4, "gold": 13100, "obj_damage": 24900, "turrets": 3,
            "first_blood": True, "early_lead": True, "queue_id": 420,
        },
        {
            "champion": "Ekko", "role": "MIDDLE", "win": False, "duration_min": 37.5,
            "kills": 8, "deaths": 6, "assists": 9, "team_kills": 26, "enemy_kills": 33,
            "lane_cs": 238, "jungle_cs": 14, "damage": 31400, "vision_score": 25,
            "control_wards": 1, "gold": 16200, "obj_damage": 4800, "turrets": 1,
            "queue_id": 420,
        },
        {
            "champion": "Diana", "role": "JUNGLE", "win": True, "duration_min": 25.2,
            "kills": 8, "deaths": 3, "assists": 10, "team_kills": 26, "enemy_kills": 14,
            "lane_cs": 20, "jungle_cs": 162, "damage": 20900, "vision_score": 33,
            "control_wards": 3, "gold": 11950, "obj_damage": 21800, "turrets": 3,
            "early_lead": True, "queue_id": 440,
        },
        {
            "champion": "Ekko", "role": "MIDDLE", "win": True, "duration_min": 30.8,
            "kills": 12, "deaths": 3, "assists": 9, "team_kills": 30, "enemy_kills": 20,
            "lane_cs": 234, "jungle_cs": 15, "damage": 29100, "vision_score": 37,
            "control_wards": 4, "gold": 14950, "obj_damage": 17300, "turrets": 4,
            "first_blood": True, "early_lead": True, "queue_id": 420,
        },
        {
            "champion": "Sylas", "role": "MIDDLE", "win": True, "duration_min": 29.0,
            "kills": 9, "deaths": 4, "assists": 12, "team_kills": 31, "enemy_kills": 22,
            "lane_cs": 185, "jungle_cs": 9, "damage": 26400, "vision_score": 24,
            "control_wards": 1, "gold": 13400, "obj_damage": 6100, "turrets": 1,
            "queue_id": 420,
        },
        {
            "champion": "Ahri", "role": "MIDDLE", "win": False, "duration_min": 32.4,
            "kills": 4, "deaths": 5, "assists": 11, "team_kills": 21, "enemy_kills": 28,
            "lane_cs": 166, "jungle_cs": 6, "damage": 22900, "vision_score": 41,
            "control_wards": 4, "gold": 12200, "obj_damage": 3800, "turrets": 0,
            "queue_id": 420,
        },
        {
            "champion": "Ekko", "role": "JUNGLE", "win": True, "duration_min": 24.8,
            "kills": 11, "deaths": 1, "assists": 9, "team_kills": 27, "enemy_kills": 9,
            "lane_cs": 19, "jungle_cs": 158, "damage": 21400, "vision_score": 36,
            "control_wards": 4, "gold": 12750, "obj_damage": 22600, "turrets": 4,
            "first_blood": True, "early_lead": True, "queue_id": 420,
        },
        {
            "champion": "Ekko", "role": "MIDDLE", "win": False, "duration_min": 35.6,
            "kills": 9, "deaths": 8, "assists": 8, "team_kills": 25, "enemy_kills": 34,
            "lane_cs": 182, "jungle_cs": 10, "damage": 28700, "vision_score": 21,
            "control_wards": 0, "gold": 14450, "obj_damage": 4200, "turrets": 1,
            "queue_id": 420,
        },
        {
            "champion": "Ekko", "role": "MIDDLE", "win": True, "duration_min": 28.9,
            "kills": 14, "deaths": 2, "assists": 10, "team_kills": 33, "enemy_kills": 17,
            "lane_cs": 226, "jungle_cs": 16, "damage": 31800, "vision_score": 40,
            "control_wards": 4, "gold": 15400, "obj_damage": 19200, "turrets": 5,
            "first_blood": True, "early_lead": True, "queue_id": 420,
        },
    ]

    now_ms = int(time.time() * 1000)
    inserted = 0
    for idx, spec in enumerate(demo_specs, start=1):
        match_data = _build_demo_match(idx, now_ms, spec)
        save_match(match_data["metadata"]["matchId"], DEMO_PUUID, match_data, db_path=db_path)
        inserted += 1

    return inserted
