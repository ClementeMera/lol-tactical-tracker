"""Motor de coaching táctico por partida y plan de mejora global para League of Legends."""

from __future__ import annotations

from typing import Any

# Referencias competitivas realistas por rol (SoloQ intermedio-alto)
ROLE_BENCHMARKS: dict[str, dict[str, float]] = {
    "TOP": {
        "cs_low": 5.8,
        "cs_good": 7.4,
        "vspm_low": 0.75,
        "vspm_good": 1.15,
        "kp_low": 42.0,
        "kp_good": 60.0,
        "gpm_high": 420.0,
        "obj_low": 6500.0,
        "dpm_good": 700.0,
    },
    "JUNGLE": {
        "cs_low": 5.3,
        "cs_good": 6.6,
        "vspm_low": 0.95,
        "vspm_good": 1.35,
        "kp_low": 55.0,
        "kp_good": 70.0,
        "gpm_high": 410.0,
        "obj_low": 13500.0,
        "dpm_good": 620.0,
    },
    "MID": {
        "cs_low": 5.5,
        "cs_good": 7.3,
        "vspm_low": 0.85,
        "vspm_good": 1.25,
        "kp_low": 50.0,
        "kp_good": 66.0,
        "gpm_high": 430.0,
        "obj_low": 6500.0,
        "dpm_good": 760.0,
    },
    "ADC": {
        "cs_low": 6.2,
        "cs_good": 7.8,
        "vspm_low": 0.75,
        "vspm_good": 1.10,
        "kp_low": 52.0,
        "kp_good": 66.0,
        "gpm_high": 440.0,
        "obj_low": 8000.0,
        "dpm_good": 800.0,
    },
    "SUPPORT": {
        "cs_low": 0.0,
        "cs_good": 99.0,
        "vspm_low": 1.55,
        "vspm_good": 2.15,
        "kp_low": 56.0,
        "kp_good": 72.0,
        "gpm_high": 320.0,
        "obj_low": 2500.0,
        "dpm_good": 360.0,
    },
    "ARAM": {
        "cs_low": 0.0,
        "cs_good": 99.0,
        "vspm_low": 0.0,
        "vspm_good": 99.0,
        "kp_low": 62.0,
        "kp_good": 78.0,
        "gpm_high": 650.0,
        "obj_low": 2500.0,
        "dpm_good": 1100.0,
    },
    "FLEX": {
        "cs_low": 5.5,
        "cs_good": 7.2,
        "vspm_low": 0.85,
        "vspm_good": 1.25,
        "kp_low": 50.0,
        "kp_good": 65.0,
        "gpm_high": 420.0,
        "obj_low": 7000.0,
        "dpm_good": 720.0,
    },
}

RESOURCE_CATALOG: dict[str, dict[str, str]] = {
    "coach_curtis": {
        "id": "coach_curtis",
        "title": "Coach Curtis — Fundamentos de Mid, Trading y Revisión de Partidas",
        "author": "Coach Curtis",
        "platform": "YouTube · Gratis",
        "url": "https://www.youtube.com/@CoachCurtis",
        "focus_tag": "Oleadas y Tracking",
    },
    "alois_nl": {
        "id": "alois_nl",
        "title": "AloisNL — Gestión de Oleadas, Level-Up Timers y Presión Lateral",
        "author": "AloisNL",
        "platform": "YouTube · Gratis",
        "url": "https://www.youtube.com/@AloisNL",
        "focus_tag": "Oleadas y Objetivos",
    },
    "broken_by_concept": {
        "id": "broken_by_concept",
        "title": "Broken By Concept — Consistencia Competitiva y Proceso de Mejora",
        "author": "Curtis & Nathan",
        "platform": "YouTube / Podcast · Gratis",
        "url": "https://www.youtube.com/@BrokenByConcept",
        "focus_tag": "Consistencia y Disciplina",
    },
    "virkayu": {
        "id": "virkayu",
        "title": "Virkayu — Tracking del Jungla Enemigo, Tempo y Control de Objetivos",
        "author": "Virkayu",
        "platform": "YouTube · Gratis",
        "url": "https://www.youtube.com/@Virkayu",
        "focus_tag": "Jungla y Objetivos",
    },
    "summonerschool": {
        "id": "summonerschool",
        "title": "r/summonerschool — Guías de Macrojuego, Visión y Revisiones",
        "author": "Comunidad r/summonerschool",
        "platform": "Reddit · Gratis",
        "url": "https://www.reddit.com/r/summonerschool/",
        "focus_tag": "Macro y Comunidad",
    },
    "ugg": {
        "id": "ugg",
        "title": "U.GG — Matchups, Runas, Builds y Spikes de Poder por Parche",
        "author": "U.GG",
        "platform": "Herramienta Web · Gratis",
        "url": "https://u.gg/",
        "focus_tag": "Builds y Matchups",
    },
    "leagueofgraphs": {
        "id": "leagueofgraphs",
        "title": "League of Graphs — Comparativa de CS/min, Visión y Mapas de Calor",
        "author": "League of Graphs",
        "platform": "Analítica Web · Gratis",
        "url": "https://www.leagueofgraphs.com/",
        "focus_tag": "Métricas y Visión",
    },
}


def evaluate_match_coaching(
    match_item: dict[str, Any],
    participant: dict[str, Any],
) -> list[dict[str, str]]:
    """Genera entre 2 y 3 consejos tácticos concretos y accionables para una partida."""
    role = match_item["role"]
    bench = ROLE_BENCHMARKS.get(role, ROLE_BENCHMARKS["FLEX"])

    duration_min = max(match_item["duration_seconds"] / 60.0, 1.0)
    kills = match_item["kills"]
    deaths = match_item["deaths"]
    assists = match_item["assists"]
    kda = match_item["kda"]
    kp = match_item["kp"]
    cs_per_min = match_item["cs_per_min"]
    dpm = match_item["dpm"]
    vspm = match_item["vspm"]
    gpm = match_item["gpm"]
    dmg_share = match_item["team_damage_share"]
    win = match_item["win"]

    control_wards = int(participant.get("visionWardsBoughtInGame", 0))
    obj_damage = int(participant.get("damageDealtToObjectives", 0))
    turrets = int(participant.get("turretTakedowns", 0))
    deaths_per_10 = (deaths / duration_min) * 10.0

    improvements: list[tuple[int, dict[str, str]]] = []
    strengths: list[tuple[int, dict[str, str]]] = []

    # 1. Muertes + baja visión (riesgo de ganks / face-check sin información)
    if role != "ARAM" and deaths >= 5 and vspm < bench["vspm_low"]:
        improvements.append(
            (
                100,
                {
                    "type": "improve",
                    "category": "Visión y Tracking",
                    "title": "Exceso de muertes con mapa a oscuras",
                    "detail": (
                        f"Sufriste {deaths} muertes con {vspm:.2f} VSPM y {control_wards} Control Wards "
                        f"en {duration_min:.0f} min. Coloca wards profundos en entradas de jungla antes de empujar "
                        f"y rastrea el primer clear del jungla rival (min 3:15–3:30) para evitar ganks evitables."
                    ),
                },
            )
        )
    elif role != "ARAM" and (vspm < bench["vspm_low"] or (duration_min >= 24 and control_wards == 0)):
        improvements.append(
            (
                75,
                {
                    "type": "improve",
                    "category": "Control de Visión",
                    "title": "Denegación de visión insuficiente alrededor de objetivos",
                    "detail": (
                        f"Cerraste con {vspm:.2f} VSPM y {control_wards} Control Wards en {duration_min:.0f} min. "
                        "Compra al menos 1 Control Ward cada dos recalls y prepáralo 45 segundos antes de "
                        "Dragón o Barón para forzar face-checks del rival."
                    ),
                },
            )
        )
    elif role != "ARAM" and vspm >= bench["vspm_good"]:
        strengths.append(
            (
                80,
                {
                    "type": "strength",
                    "category": "Control de Visión",
                    "title": "Dominio de información en el mapa",
                    "detail": (
                        f"Aportaste {vspm:.2f} VSPM ({match_item['vision_score']} pts, {control_wards} Control Wards), "
                        "permitiendo rotaciones seguras y preparación superior en objetivos neutrales."
                    ),
                },
            )
        )

    # 2. Gestión de oleadas y CS/min (especialmente líneas solitarias y ADC/Jungla)
    if role in ("TOP", "MID", "ADC", "FLEX") and cs_per_min < bench["cs_low"]:
        improvements.append(
            (
                92,
                {
                    "type": "improve",
                    "category": "Gestión de Oleadas",
                    "title": "Pérdida de CS en transición al mid game",
                    "detail": (
                        f"Tu promedio cayó a {cs_per_min:.2f} CS/min ({match_item['cs']} CS en {duration_min:.0f} min). "
                        "Revisa tus back timings (vuelve a base tras estrellar oleadas de cañón) y recoge "
                        "oleadas en líneas laterales tras el minuto 14 antes de agruparte sin objetivo activo."
                    ),
                },
            )
        )
    elif role == "JUNGLE" and cs_per_min < bench["cs_low"]:
        improvements.append(
            (
                88,
                {
                    "type": "improve",
                    "category": "Secuencia de Jungla",
                    "title": "Baja eficiencia de farmeo entre ganks",
                    "detail": (
                        f"Registraste {cs_per_min:.2f} CS/min en jungla ({match_item['cs']} CS). "
                        "Limpia tus campamentos en secuencia antes de forzar jugadas de bajo porcentaje para "
                        "mantener ventaja de experiencia y nivel sobre el jungla enemigo."
                    ),
                },
            )
        )
    elif role not in ("SUPPORT", "ARAM") and cs_per_min >= bench["cs_good"]:
        strengths.append(
            (
                84,
                {
                    "type": "strength",
                    "category": "Gestión de Oleadas",
                    "title": "Ingreso constante de oro por farmeo",
                    "detail": (
                        f"Mantuviste {cs_per_min:.2f} CS/min ({match_item['cs']} CS), asegurando tus picos de "
                        "objetos de forma consistente sin depender solo de asesinatos."
                    ),
                },
            )
        )

    # 3. Conversión de ventaja en objetivos / torres
    if (
        role not in ("SUPPORT", "ARAM")
        and (gpm >= bench["gpm_high"] or kills >= 6)
        and (obj_damage < bench["obj_low"] or turrets <= 1)
    ):
        improvements.append(
            (
                90,
                {
                    "type": "improve",
                    "category": "Conversión de Objetivos",
                    "title": "Ventaja de oro poco convertida en mapa",
                    "detail": (
                        f"Generaste {gpm:.0f} oro/min ({kills} kills), pero solo {obj_damage:,} de daño a objetivos "
                        f"y {turrets} derribo(s) de torre. Tras ganar prioridad o una pelea, rota inmediatamente a "
                        "placas, torres o Larvas/Dragón en lugar de perseguir kills sin recompensa."
                    ).replace(",", "."),
                },
            )
        )
    elif role != "ARAM" and (obj_damage >= bench["obj_low"] * 2.0 or turrets >= 3):
        strengths.append(
            (
                86,
                {
                    "type": "strength",
                    "category": "Presión de Objetivos",
                    "title": "Excelente conversión de ventaja en estructuras",
                    "detail": (
                        f"Aportaste {obj_damage:,} de daño a objetivos y {turrets} derribo(s) de torre, "
                        "acelerando el cierre de la partida y abriendo el mapa para tu equipo."
                    ).replace(",", "."),
                },
            )
        )

    # 4. Disciplina de muertes en mid/late game
    if deaths >= 6 or (duration_min >= 25 and deaths_per_10 >= 2.1):
        improvements.append(
            (
                85,
                {
                    "type": "improve",
                    "category": "Disciplina de Muertes",
                    "title": "Muertes costosas en mid/late game",
                    "detail": (
                        f"Acumulaste {deaths} muertes ({deaths_per_10:.1f} cada 10 min). En partidas de "
                        f"{duration_min:.0f} min cada muerte cede objetivos mayores: evita extenderte en líneas "
                        "laterales sin visión ni Destello y respeta la línea de amenaza del CC rival."
                    ),
                },
            )
        )
    elif deaths <= 2 and (kills + assists) >= 7:
        strengths.append(
            (
                88,
                {
                    "type": "strength",
                    "category": "Disciplina de Muertes",
                    "title": "Posicionamiento limpio y bajo riesgo",
                    "detail": (
                        f"Terminaste {kills}/{deaths}/{assists} ({kda:.2f} KDA), manteniendo presencia constante "
                        "en el mapa y negando oro de recompensas (shutdowns) al equipo enemigo."
                    ),
                },
            )
        )

    # 5. Participación en peleas y daño
    if kp < bench["kp_low"]:
        improvements.append(
            (
                78,
                {
                    "type": "improve",
                    "category": "Participación en Peleas",
                    "title": "Baja presencia en las escaramuzas clave",
                    "detail": (
                        f"Tu participación en kills fue de {kp:.1f}% (referencia en {role}: ≥{bench['kp_low']:.0f}%). "
                        "Sincroniza tus recalls 50 segundos antes de cada objetivo neutral para llegar primero "
                        "al río y asegurar ventaja posicional."
                    ),
                },
            )
        )
    elif kp >= bench["kp_good"] or (dpm >= bench["dpm_good"] and dmg_share >= 26.0):
        strengths.append(
            (
                82,
                {
                    "type": "strength",
                    "category": "Impacto en Peleas",
                    "title": "Motor ofensivo en escaramuzas",
                    "detail": (
                        f"Participaste en el {kp:.1f}% de las kills con {dpm:.0f} DPM ({dmg_share:.1f}% del daño "
                        "total de tu equipo), marcando el ritmo de las teamfights."
                    ),
                },
            )
        )

    improvements.sort(key=lambda item: item[0], reverse=True)
    strengths.sort(key=lambda item: item[0], reverse=True)

    selected: list[dict[str, str]] = []
    if win:
        # En victoria: 1 fortaleza destacada + 1 o 2 oportunidades concretas para seguir escalando
        if strengths:
            selected.append(strengths[0][1])
        for _, item in improvements[:2]:
            selected.append(item)
        if len(selected) < 2 and len(strengths) > 1:
            selected.append(strengths[1][1])
    else:
        # En derrota: hasta 2 áreas críticas de mejora + 1 fortaleza (si existió) o 3ra mejora
        for _, item in improvements[:2]:
            selected.append(item)
        if strengths:
            selected.append(strengths[0][1])
        elif len(improvements) > 2:
            selected.append(improvements[2][1])

    # Garantizar siempre al menos 2 consejos concretos
    if len(selected) < 2:
        fallback_tip = (
            {
                "type": "improve",
                "category": "Tempo y Macrojuego",
                "title": "Ajusta tus tiempos de recall antes de objetivos",
                "detail": (
                    f"En esta partida ({duration_min:.0f} min, {gpm:.0f} oro/min, {kp:.1f}% KP), busca gastar "
                    "tu oro 45–60 segundos antes de Dragón o Barón para llegar con picos de ítems completos."
                ),
            }
            if len(improvements) == 0
            else {
                "type": "strength",
                "category": "Ritmo de Partida",
                "title": "Métricas equilibradas en tu rol",
                "detail": (
                    f"Mantuviste un balance estable en {role} ({kda:.2f} KDA, {cs_per_min:.2f} CS/min, "
                    f"{vspm:.2f} VSPM). Enfócate en repetir los aciertos de fase temprana."
                ),
            }
        )
        selected.append(fallback_tip)

    return selected[:3]


def _compute_streak(matches: list[dict[str, Any]]) -> dict[str, Any]:
    """Calcula la racha actual (victorias o derrotas consecutivas más recientes)."""
    if not matches:
        return {"type": "none", "count": 0, "label": "Sin racha"}
    first_win = bool(matches[0]["win"])
    count = 0
    for m in matches:
        if bool(m["win"]) == first_win:
            count += 1
        else:
            break
    if first_win:
        noun = "Victoria" if count == 1 else "Victorias"
        return {"type": "win", "count": count, "label": f"Racha: {count} {noun}"}
    noun = "Derrota" if count == 1 else "Derrotas"
    return {"type": "loss", "count": count, "label": f"Racha: {count} {noun}"}


def _curate_resources(focus_keys: list[str], primary_role: str) -> list[dict[str, str]]:
    """Selecciona guías y herramientas gratuitas curadas según debilidades detectadas."""
    ordered_ids: list[tuple[str, str]] = []

    def add_resource(res_id: str, why: str) -> None:
        if not any(existing_id == res_id for existing_id, _ in ordered_ids):
            ordered_ids.append((res_id, why))

    for key in focus_keys:
        if key == "cs":
            add_resource(
                "alois_nl",
                "Recomendado para pulir gestión de oleadas, back timings y farmeo lateral tras el minuto 14.",
            )
            add_resource(
                "coach_curtis",
                "Ideal para estructurar la fase de líneas y no perder súbditos al rotar en mid game.",
            )
        elif key == "vision":
            add_resource(
                "leagueofgraphs",
                "Permite comparar tu VSPM, wards por minuto y mapas de calor frente a jugadores de tu liga.",
            )
            add_resource(
                "virkayu",
                "Explica patrones de pathing enemigo para colocar wards profundos y predecir ganks.",
            )
        elif key == "objectives":
            add_resource(
                "alois_nl",
                "Muestra paso a paso cómo convertir prioridad de línea en placas, torres y presión de mapa.",
            )
            add_resource(
                "virkayu",
                "Profundiza en setups de Dragón, Larvas y Barón sin regalar peleas desfavorables.",
            )
        elif key in ("deaths", "consistency"):
            add_resource(
                "broken_by_concept",
                "Referencia en metodología de revisión de muertes, disciplina mental y consistencia en SoloQ.",
            )
        elif key == "kp":
            add_resource(
                "coach_curtis",
                "Enseña a leer estados de oleada para llegar primero a escaramuzas en río y jungla.",
            )

    if primary_role == "JUNGLE":
        add_resource(
            "virkayu",
            "Contenido especializado en tu rol principal (JUNGLE): tempo, secuenciación y objetivos.",
        )
    elif primary_role == "MID":
        add_resource(
            "coach_curtis",
            "Referente directo para tu rol principal (MID): trading, control del río y transiciones.",
        )
    elif primary_role == "TOP":
        add_resource(
            "alois_nl",
            "Especializado en tu rol principal (TOP): fundamentos de oleadas, freeze y splitpush.",
        )

    # Complementar con comunidad y herramientas gratuitas clave
    add_resource(
        "summonerschool",
        "Comunidad gratuita de análisis táctico, preguntas de macrojuego y revisión de VODs.",
    )
    add_resource(
        "ugg",
        "Consulta rápida de matchups, runas óptimas y builds ganadoras actualizadas cada parche.",
    )
    add_resource(
        "leagueofgraphs",
        "Útil para auditar tus estadísticas por campeón frente al percentil de tu división.",
    )
    add_resource(
        "broken_by_concept",
        "Marco de trabajo sostenible para mantener consistencia y foco en bloques de partidas.",
    )

    curated: list[dict[str, str]] = []
    for res_id, why in ordered_ids[:6]:
        base = RESOURCE_CATALOG[res_id]
        curated.append({**base, "why_recommended": why})
    return curated


def build_global_coaching(
    summary: dict[str, Any],
    consistency: dict[str, Any],
    matches: list[dict[str, Any]],
    by_role: list[dict[str, Any]],
) -> dict[str, Any]:
    """Construye el Plan de Mejora Global (3 focos prioritarios), racha y recursos curados."""
    streak = _compute_streak(matches)
    if not matches:
        return {
            "primary_role": "FLEX",
            "streak": streak,
            "global_plan": [],
            "resources": _curate_resources(["consistency"], "FLEX"),
        }

    primary_role = by_role[0]["role"] if by_role else "FLEX"
    bench = ROLE_BENCHMARKS.get(primary_role, ROLE_BENCHMARKS["FLEX"])

    total = len(matches)
    avg_deaths = summary["avg_deaths"]
    avg_cs = summary["avg_cs_per_min"]
    avg_vspm = summary["avg_vspm"]
    avg_kp = summary["avg_kp"]
    avg_obj = sum(m.get("objective_damage", 0) for m in matches) / total
    avg_control_wards = sum(m.get("control_wards", 0) for m in matches) / total
    avg_turrets = sum(m.get("turret_takedowns", 0) for m in matches) / total
    consistency_idx = consistency["index"]

    candidates: list[tuple[float, dict[str, str]]] = []

    # 1. Disciplina de muertes
    death_gap = max(0.0, avg_deaths - 3.8) * 24.0
    candidates.append(
        (
            death_gap,
            {
                "focus_key": "deaths",
                "category": "Disciplina de Muertes",
                "title": "Reducir muertes evitables en mid y late game",
                "metric_current": f"{avg_deaths:.1f} muertes / partida",
                "metric_target": "Objetivo: ≤ 3.8 muertes",
                "action_plan": (
                    "Al revisar tus partidas, clasifica cada muerte tras el minuto 14: si ocurrió sin "
                    "visión o con el jungla desaparecido, fija una regla de no cruzar el río sin información."
                ),
            },
        )
    )

    # 2. Gestión de oleadas / CS (solo si el rol farmea)
    if primary_role not in ("SUPPORT", "ARAM"):
        cs_target = bench["cs_good"] - 0.5
        cs_gap = max(0.0, cs_target - avg_cs) * 28.0
        candidates.append(
            (
                cs_gap,
                {
                    "focus_key": "cs",
                    "category": "Gestión de Oleadas y Farmeo",
                    "title": "Sostener tu economía más allá de la fase de líneas",
                    "metric_current": f"{avg_cs:.2f} CS/min promedio",
                    "metric_target": f"Objetivo en {primary_role}: ≥ {cs_target:.1f} CS/min",
                    "action_plan": (
                        "Practica estrellar la oleada antes de cada recall y asigna siempre una línea "
                        "lateral entre objetivos para evitar los minutos muertos en mid sin farmear."
                    ),
                },
            )
        )

    # 3. Visión y Control Wards
    if primary_role != "ARAM":
        vspm_target = bench["vspm_good"] - 0.1
        vision_gap = max(0.0, vspm_target - avg_vspm) * 75.0 + max(0.0, 2.2 - avg_control_wards) * 14.0
        candidates.append(
            (
                vision_gap,
                {
                    "focus_key": "vision",
                    "category": "Control de Visión",
                    "title": "Aumentar visión proactiva y Control Wards",
                    "metric_current": f"{avg_vspm:.2f} VSPM · {avg_control_wards:.1f} Control Wards/p",
                    "metric_target": f"Objetivo: ≥ {vspm_target:.2f} VSPM y 2+ Control Wards",
                    "action_plan": (
                        "Adopta el hábito de comprar un Control Ward en cada recall con oro sobrante "
                        "y colocar wards profundos en el cuadrante donde aparecerá el siguiente objetivo."
                    ),
                },
            )
        )

    # 4. Conversión de ventaja en objetivos y torres
    if primary_role not in ("SUPPORT", "ARAM"):
        obj_target = bench["obj_low"] * 1.35
        obj_gap = max(0.0, (obj_target - avg_obj) / max(1.0, obj_target)) * 70.0 + max(0.0, 2.0 - avg_turrets) * 12.0
        candidates.append(
            (
                obj_gap,
                {
                    "focus_key": "objectives",
                    "category": "Conversión a Objetivos",
                    "title": "Transformar prioridad y kills en torres y neutrales",
                    "metric_current": f"{avg_obj:,.0f} daño a obj. · {avg_turrets:.1f} torres/p".replace(",", "."),
                    "metric_target": f"Objetivo: ≥ {obj_target:,.0f} daño a objetivos".replace(",", "."),
                    "action_plan": (
                        "Tras cada kill o ventaja de vida en línea, pregúntate qué estructura u objetivo "
                        "puedes reclamar en los próximos 20 segundos antes de volver a base."
                    ),
                },
            )
        )

    # 5. Participación en peleas (KP%)
    kp_target = bench["kp_good"] - 4.0
    kp_gap = max(0.0, kp_target - avg_kp) * 2.4
    candidates.append(
        (
            kp_gap,
            {
                "focus_key": "kp",
                "category": "Impacto y Rotaciones",
                "title": "Sincronizar rotaciones con los momentos clave del equipo",
                "metric_current": f"{avg_kp:.1f}% Kill Participation",
                "metric_target": f"Objetivo en {primary_role}: ≥ {kp_target:.0f}% KP",
                "action_plan": (
                    "Revisa el temporizador de Dragón y Larvas con 60 segundos de antelación para empujar "
                    "tu oleada primero y llegar con ventaja numérica a la pelea."
                ),
            },
        )
    )

    # 6. Consistencia entre partidas
    consistency_gap = max(0.0, 80.0 - consistency_idx) * 1.4
    candidates.append(
        (
            consistency_gap,
            {
                "focus_key": "consistency",
                "category": "Consistencia Competitiva",
                "title": "Reducir picos de volatilidad entre partidas",
                "metric_current": f"Índice {consistency_idx:.1f}/100 (Desv. {consistency['std_dev']:.1f})",
                "metric_target": "Objetivo: ≥ 80/100",
                "action_plan": (
                    "Concentra tu pool en 2 o 3 campeones principales y juega bloques cortos de 3 partidas "
                    "con una breve pausa tras derrotas intensas para estabilizar tu toma de decisiones."
                ),
            },
        )
    )

    candidates.sort(key=lambda item: item[0], reverse=True)
    top_three = candidates[:3]
    priority_labels = ["Prioridad Alta", "Prioridad Media", "Refuerzo Clave"]

    global_plan: list[dict[str, str]] = []
    focus_keys: list[str] = []
    for idx, (_score, entry) in enumerate(top_three):
        focus_keys.append(entry["focus_key"])
        global_plan.append(
            {
                "priority": priority_labels[idx],
                **entry,
            }
        )

    resources = _curate_resources(focus_keys, primary_role)

    return {
        "primary_role": primary_role,
        "streak": streak,
        "global_plan": global_plan,
        "resources": resources,
    }
