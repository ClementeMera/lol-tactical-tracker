"""Motor de análisis táctico, iconos Data Dragon y coaching de League of Legends."""

from __future__ import annotations

import statistics
from collections import defaultdict
from datetime import datetime, timezone
from typing import Any, Optional

from src.coach import build_global_coaching, evaluate_match_coaching
from src.riot_client import DEFAULT_DDRAGON_VERSION, build_champion_icon_url

QUEUE_NAMES: dict[int, str] = {
    400: "Normal Draft",
    420: "Ranked Solo/Duo",
    430: "Normal Blind",
    440: "Ranked Flex",
    450: "ARAM",
    490: "Quickplay",
    700: "Clash",
    1700: "Arena",
}

ROLE_MAP: dict[str, str] = {
    "TOP": "TOP",
    "JUNGLE": "JUNGLE",
    "MIDDLE": "MID",
    "MID": "MID",
    "BOTTOM": "ADC",
    "BOT": "ADC",
    "CARRY": "ADC",
    "UTILITY": "SUPPORT",
    "SUPPORT": "SUPPORT",
}


def _normalize_role(participant: dict[str, Any], game_mode: str) -> str:
    if game_mode == "ARAM":
        return "ARAM"
    raw_pos = (
        participant.get("teamPosition")
        or participant.get("individualPosition")
        or participant.get("lane")
        or ""
    ).upper()
    return ROLE_MAP.get(raw_pos, "FLEX")


def _find_player_participant(
    match: dict[str, Any],
    puuid: str,
    game_name: str = "",
    tag_line: str = "",
) -> Optional[dict[str, Any]]:
    participants = match.get("info", {}).get("participants", [])
    for p in participants:
        if p.get("puuid") == puuid:
            return p
    if game_name:
        target_name = game_name.strip().lower()
        target_tag = tag_line.strip().lower()
        for p in participants:
            if (
                str(p.get("riotIdGameName", "")).strip().lower() == target_name
                and (not target_tag or str(p.get("riotIdTagline", "")).strip().lower() == target_tag)
            ):
                return p
    return None


def _compute_tactical_tags(
    participant: dict[str, Any],
    role: str,
    kp: float,
    cs_per_min: float,
    dpm: float,
    vspm: float,
    team_damage_share: float,
) -> list[str]:
    """Genera etiquetas tácticas automáticas para una partida individual."""
    tags: list[str] = []
    challenges = participant.get("challenges") or {}

    kills = int(participant.get("kills", 0))
    deaths = int(participant.get("deaths", 0))
    assists = int(participant.get("assists", 0))
    control_wards = int(participant.get("visionWardsBoughtInGame", 0))
    obj_damage = int(participant.get("damageDealtToObjectives", 0))
    turrets = int(participant.get("turretTakedowns", 0))
    first_blood = bool(participant.get("firstBloodKill") or participant.get("firstBloodAssist"))
    early_lead = bool(challenges.get("earlyLaningPhaseGoldExpAdvantage", 0))

    vision_threshold = 1.75 if role == "SUPPORT" else 1.15
    if vspm >= vision_threshold or control_wards >= 3:
        tags.append("Control de Visión")

    if first_blood or early_lead:
        tags.append("Impacto Temprano")

    if kp >= 65.0:
        tags.append("Alta Participación")

    if dpm >= 780.0 or team_damage_share >= 28.0:
        tags.append("Carry de Daño")

    if obj_damage >= 14000 or turrets >= 3:
        tags.append("Presión de Objetivos")

    if role not in ("SUPPORT", "ARAM") and cs_per_min >= 7.2:
        tags.append("Farmeo Sólido")

    if deaths <= 1 and (kills + assists) >= 6:
        tags.append("Inmortal")

    if not tags:
        if deaths >= 6 and not participant.get("win", False):
            tags.append("Bajo Presión")
        elif kp >= 50.0:
            tags.append("Juego en Equipo")
        else:
            tags.append("Ritmo Estándar")

    return tags[:3]


def _compute_performance_score(
    kda: float,
    kp: float,
    cs_per_min: float,
    dpm: float,
    vspm: float,
    gpm: float,
    role: str,
    win: bool,
) -> float:
    """Calcula un puntaje táctico compuesto (0-100) por partida para medir consistencia."""
    kda_score = min(100.0, (kda / 5.5) * 100.0)
    kp_score = min(100.0, (kp / 75.0) * 100.0)
    cs_target = 2.0 if role == "SUPPORT" else 7.5
    cs_score = min(100.0, (cs_per_min / cs_target) * 100.0)
    dpm_target = 350.0 if role == "SUPPORT" else 800.0
    dpm_score = min(100.0, (dpm / dpm_target) * 100.0)
    vspm_target = 1.9 if role == "SUPPORT" else 1.3
    vspm_score = min(100.0, (vspm / vspm_target) * 100.0)
    gpm_target = 310.0 if role == "SUPPORT" else 460.0
    gpm_score = min(100.0, (gpm / gpm_target) * 100.0)

    raw_score = (
        kda_score * 0.25
        + kp_score * 0.18
        + cs_score * 0.15
        + dpm_score * 0.18
        + vspm_score * 0.10
        + gpm_score * 0.10
        + (4.0 if win else 0.0)
    )
    return round(max(0.0, min(100.0, raw_score)), 1)


def _consistency_rating(index: float) -> str:
    if index >= 80.0:
        return "Élite"
    if index >= 65.0:
        return "Sólida"
    if index >= 45.0:
        return "Moderada"
    return "Volátil"


def analyze_player_matches(
    matches: list[dict[str, Any]],
    puuid: str,
    game_name: str = "",
    tag_line: str = "",
    ddragon_version: str = DEFAULT_DDRAGON_VERSION,
) -> dict[str, Any]:
    """Procesa partidas Match-V5 y retorna KPIs, iconos, coaching por partida y plan global."""
    processed_matches: list[dict[str, Any]] = []

    for match in matches:
        info = match.get("info", {})
        metadata = match.get("metadata", {})
        duration_sec = int(info.get("gameDuration", 0))
        if duration_sec < 180 and len(matches) > 1:
            continue

        participant = _find_player_participant(match, puuid, game_name, tag_line)
        if not participant:
            continue

        duration_min = max(duration_sec / 60.0, 1.0)
        team_id = participant.get("teamId")
        team_members = [
            p for p in info.get("participants", []) if p.get("teamId") == team_id
        ]
        team_kills = sum(int(p.get("kills", 0)) for p in team_members)
        team_damage = sum(int(p.get("totalDamageDealtToChampions", 0)) for p in team_members)

        kills = int(participant.get("kills", 0))
        deaths = int(participant.get("deaths", 0))
        assists = int(participant.get("assists", 0))
        kda = round((kills + assists) / max(1, deaths), 2)
        kp = round(((kills + assists) / max(1, team_kills)) * 100.0, 1) if team_kills > 0 else 0.0

        cs = int(participant.get("totalMinionsKilled", 0)) + int(
            participant.get("neutralMinionsKilled", 0)
        )
        cs_per_min = round(cs / duration_min, 2)

        damage = int(participant.get("totalDamageDealtToChampions", 0))
        dpm = round(damage / duration_min, 1)
        team_damage_share = round((damage / max(1, team_damage)) * 100.0, 1)

        vision_score = int(participant.get("visionScore", 0))
        vspm = round(vision_score / duration_min, 2)
        control_wards = int(participant.get("visionWardsBoughtInGame", 0))

        gold = int(participant.get("goldEarned", 0))
        gpm = round(gold / duration_min, 1)
        objective_damage = int(participant.get("damageDealtToObjectives", 0))
        turret_takedowns = int(participant.get("turretTakedowns", 0))

        game_mode = str(info.get("gameMode", "CLASSIC"))
        queue_id = int(info.get("queueId", 0))
        queue_name = QUEUE_NAMES.get(queue_id, game_mode.title())
        role = _normalize_role(participant, game_mode)
        win = bool(participant.get("win", False))
        champion = str(participant.get("championName", "Unknown"))
        champion_icon_url = build_champion_icon_url(ddragon_version, champion)

        game_creation_ms = int(info.get("gameCreation", 0))
        if game_creation_ms > 0:
            dt = datetime.fromtimestamp(game_creation_ms / 1000.0, tz=timezone.utc)
            date_label = dt.strftime("%d/%m %H:%M")
            date_iso = dt.isoformat()
        else:
            date_label = "N/A"
            date_iso = ""

        tactical_tags = _compute_tactical_tags(
            participant=participant,
            role=role,
            kp=kp,
            cs_per_min=cs_per_min,
            dpm=dpm,
            vspm=vspm,
            team_damage_share=team_damage_share,
        )
        performance_score = _compute_performance_score(
            kda=kda,
            kp=kp,
            cs_per_min=cs_per_min,
            dpm=dpm,
            vspm=vspm,
            gpm=gpm,
            role=role,
            win=win,
        )

        match_entry: dict[str, Any] = {
            "match_id": metadata.get("matchId", ""),
            "timestamp": game_creation_ms,
            "date_label": date_label,
            "date_iso": date_iso,
            "queue_id": queue_id,
            "queue_name": queue_name,
            "duration_seconds": duration_sec,
            "duration_formatted": f"{duration_sec // 60}:{duration_sec % 60:02d}",
            "champion": champion,
            "champion_icon_url": champion_icon_url,
            "role": role,
            "win": win,
            "kills": kills,
            "deaths": deaths,
            "assists": assists,
            "kda": kda,
            "kp": kp,
            "cs": cs,
            "cs_per_min": cs_per_min,
            "damage": damage,
            "dpm": dpm,
            "team_damage_share": team_damage_share,
            "vision_score": vision_score,
            "vspm": vspm,
            "control_wards": control_wards,
            "gold": gold,
            "gpm": gpm,
            "objective_damage": objective_damage,
            "turret_takedowns": turret_takedowns,
            "performance_score": performance_score,
            "tactical_tags": tactical_tags,
        }
        match_entry["coaching_tips"] = evaluate_match_coaching(match_entry, participant)
        processed_matches.append(match_entry)

    processed_matches.sort(key=lambda m: m["timestamp"], reverse=True)
    total = len(processed_matches)

    if total == 0:
        empty_summary = {
            "total_matches": 0,
            "wins": 0,
            "losses": 0,
            "winrate": 0.0,
            "avg_kda": 0.0,
            "avg_kills": 0.0,
            "avg_deaths": 0.0,
            "avg_assists": 0.0,
            "avg_kp": 0.0,
            "avg_cs_per_min": 0.0,
            "avg_dpm": 0.0,
            "avg_vspm": 0.0,
            "avg_gpm": 0.0,
        }
        empty_consistency = {
            "index": 0.0,
            "std_dev": 0.0,
            "avg_performance_score": 0.0,
            "rating": "Sin datos",
        }
        return {
            "summary": empty_summary,
            "consistency": empty_consistency,
            "coaching": build_global_coaching(empty_summary, empty_consistency, [], []),
            "by_champion": [],
            "by_role": [],
            "evolution": [],
            "matches": [],
        }

    wins = sum(1 for m in processed_matches if m["win"])
    losses = total - wins
    winrate = round((wins / total) * 100.0, 1)

    total_kills = sum(m["kills"] for m in processed_matches)
    total_deaths = sum(m["deaths"] for m in processed_matches)
    total_assists = sum(m["assists"] for m in processed_matches)
    avg_kda = round((total_kills + total_assists) / max(1, total_deaths), 2)

    summary = {
        "total_matches": total,
        "wins": wins,
        "losses": losses,
        "winrate": winrate,
        "avg_kda": avg_kda,
        "avg_kills": round(total_kills / total, 1),
        "avg_deaths": round(total_deaths / total, 1),
        "avg_assists": round(total_assists / total, 1),
        "avg_kp": round(sum(m["kp"] for m in processed_matches) / total, 1),
        "avg_cs_per_min": round(sum(m["cs_per_min"] for m in processed_matches) / total, 2),
        "avg_dpm": round(sum(m["dpm"] for m in processed_matches) / total, 1),
        "avg_vspm": round(sum(m["vspm"] for m in processed_matches) / total, 2),
        "avg_gpm": round(sum(m["gpm"] for m in processed_matches) / total, 1),
    }

    scores = [m["performance_score"] for m in processed_matches]
    avg_perf = round(sum(scores) / total, 1)
    std_dev = round(statistics.pstdev(scores), 2) if total > 1 else 0.0
    consistency_index = round(max(0.0, min(100.0, 100.0 - (std_dev * 2.5))), 1)

    consistency = {
        "index": consistency_index,
        "std_dev": std_dev,
        "avg_performance_score": avg_perf,
        "rating": _consistency_rating(consistency_index),
    }

    champ_groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for m in processed_matches:
        champ_groups[m["champion"]].append(m)

    by_champion: list[dict[str, Any]] = []
    for champ, items in champ_groups.items():
        c_games = len(items)
        c_wins = sum(1 for x in items if x["win"])
        c_kills = sum(x["kills"] for x in items)
        c_deaths = sum(x["deaths"] for x in items)
        c_assists = sum(x["assists"] for x in items)
        by_champion.append(
            {
                "champion": champ,
                "champion_icon_url": build_champion_icon_url(ddragon_version, champ),
                "games": c_games,
                "wins": c_wins,
                "losses": c_games - c_wins,
                "winrate": round((c_wins / c_games) * 100.0, 1),
                "avg_kda": round((c_kills + c_assists) / max(1, c_deaths), 2),
                "avg_cs_per_min": round(sum(x["cs_per_min"] for x in items) / c_games, 2),
                "avg_dpm": round(sum(x["dpm"] for x in items) / c_games, 1),
                "avg_kp": round(sum(x["kp"] for x in items) / c_games, 1),
                "avg_vspm": round(sum(x["vspm"] for x in items) / c_games, 2),
                "avg_gpm": round(sum(x["gpm"] for x in items) / c_games, 1),
            }
        )
    by_champion.sort(key=lambda c: (-c["games"], -c["winrate"], -c["avg_kda"]))

    role_groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for m in processed_matches:
        role_groups[m["role"]].append(m)

    by_role: list[dict[str, Any]] = []
    for role_name, items in role_groups.items():
        r_games = len(items)
        r_wins = sum(1 for x in items if x["win"])
        r_kills = sum(x["kills"] for x in items)
        r_deaths = sum(x["deaths"] for x in items)
        r_assists = sum(x["assists"] for x in items)
        by_role.append(
            {
                "role": role_name,
                "games": r_games,
                "wins": r_wins,
                "losses": r_games - r_wins,
                "winrate": round((r_wins / r_games) * 100.0, 1),
                "avg_kda": round((r_kills + r_assists) / max(1, r_deaths), 2),
                "avg_cs_per_min": round(sum(x["cs_per_min"] for x in items) / r_games, 2),
                "avg_dpm": round(sum(x["dpm"] for x in items) / r_games, 1),
                "avg_kp": round(sum(x["kp"] for x in items) / r_games, 1),
                "avg_vspm": round(sum(x["vspm"] for x in items) / r_games, 2),
            }
        )
    by_role.sort(key=lambda r: (-r["games"], -r["winrate"]))

    coaching = build_global_coaching(summary, consistency, processed_matches, by_role)

    chronological = list(reversed(processed_matches))
    evolution = [
        {
            "label": f"P{idx} · {m['champion']}",
            "short_label": f"P{idx}",
            "champion": m["champion"],
            "champion_icon_url": m["champion_icon_url"],
            "role": m["role"],
            "win": m["win"],
            "kda": m["kda"],
            "cs_per_min": m["cs_per_min"],
            "dpm": m["dpm"],
            "kp": m["kp"],
            "performance_score": m["performance_score"],
            "date_label": m["date_label"],
        }
        for idx, m in enumerate(chronological, start=1)
    ]

    return {
        "summary": summary,
        "consistency": consistency,
        "coaching": coaching,
        "by_champion": by_champion,
        "by_role": by_role,
        "evolution": evolution,
        "matches": processed_matches,
    }
