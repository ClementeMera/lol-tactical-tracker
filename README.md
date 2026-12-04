# LoL Tactical Tracker (Multi-Región · LAS por defecto)

Aplicación web full-stack para analizar rendimiento táctico, visualizar activos oficiales de **Data Dragon** y recibir **coaching personalizado por partida** en **League of Legends**, construida con **Python**, **FastAPI**, **SQLite** y un frontend moderno con **HTML, CSS, JavaScript y Chart.js**.

---

## Características principales

- **Buscador multi-región y perfiles recientes**: analiza cualquier `Nombre#TAG` en **LAS** (por defecto), **LAN**, **BR**, **NA** o **EUW**, guarda tus últimos 5 perfiles buscados en `localStorage` como accesos rápidos e incluye un botón de **API Key temporal en sesión** (`X-Riot-Api-Key`) por si tu clave de `.env` expiró.
- **Activos oficiales de Data Dragon CDN**:
  - Obtiene y cachea automáticamente la última versión del parche desde `https://ddragon.leagueoflegends.com/api/versions.json`.
  - Consulta `Summoner-V4` para recuperar `profileIconId` y `summonerLevel`, guardándolos en SQLite.
  - Muestra iconos circulares de invocador con nivel e iconos cuadrados de campeones normalizados (`FiddleSticks` → `Fiddlesticks`, etc.).
- **Motor de Coaching Táctico (`src/coach.py`)**:
  - Evalúa cada partida según rol (`TOP`, `JUNGLE`, `MID`, `ADC`, `SUPPORT`) y duración, generando **2 a 3 consejos concretos y accionables** basados en tus números reales (gestión de oleadas y CS/min, visión y Control Wards, conversión a torres/objetivos, disciplina de muertes en mid/late game y participación en peleas).
  - Construye un **Plan de Mejora Global** con los 3 hábitos prioritarios para tus próximas partidas.
  - Cura automáticamente **guías y recursos gratuitos** (Coach Curtis, AloisNL, Broken By Concept, Virkayu, `r/summonerschool`, `u.gg` y `leagueofgraphs.com`) según tus debilidades detectadas.
- **Caché local con SQLite (`data/matches_cache.db`) y Modo Demo**:
  - Cachea perfiles y JSON completos de partidas para ahorrar peticiones a Riot API.
  - Maneja rate limits (`429 Retry-After`) y claves expiradas (`403`) con fallback automático a SQLite y precarga de 15 partidas realistas para **`EKKO ARCANE MVP#0000`**.

---

## Arquitectura del proyecto

```text
lol-tactical-tracker/
├── .env.example          # Plantilla de variables de entorno
├── .gitignore            # Ignora .env, __pycache__/, *.db, .venv/
├── main.py               # Servidor FastAPI + archivos estáticos + API REST
├── requirements.txt      # Dependencias Python
├── README.md
├── data/
│   └── matches_cache.db  # Base de datos SQLite (perfiles, partidas y versión Data Dragon)
├── frontend/
│   ├── index.html        # Dashboard moderno con buscador, coaching y acordeón por partida
│   ├── style.css         # Estética glassmorphism oscura inspirada en el cliente de LoL
│   └── app.js            # Consumo de API, localStorage, API Key temporal y Chart.js
└── src/
    ├── __init__.py
    ├── database.py       # Capa SQLite + migraciones + seed_demo_data()
    ├── riot_client.py    # Account-V1, Summoner-V4, Match-V5 y Data Dragon CDN
    ├── coach.py          # Coaching táctico por partida, plan global y recursos curados
    └── metrics.py        # KPIs, consistencia, iconos y desgloses por campeón/rol
```

---

## Cómo obtener una Riot API Key

1. Ingresa al [Riot Developer Portal](https://developer.riotgames.com/) e inicia sesión con tu cuenta de Riot.
2. Copia tu **Development API Key** (`RGAPI-...`).
   - *Nota:* Las claves de desarrollo caducan cada **24 horas**. Puedes renovarla en `.env` o pegarla directamente en el botón **API Key** de la barra superior para usarla en tu sesión actual.
3. Crea `.env` desde `.env.example`:

```bash
cp .env.example .env
```

```env
RIOT_API_KEY=RGAPI-tu-clave-real-aqui
```

---

## Instalación y ejecución

### En Windows (PowerShell)

```powershell
cd lol-tactical-tracker
python -m pip install -r requirements.txt
python -m uvicorn main:app --reload
```

### En Linux / macOS

```bash
cd lol-tactical-tracker
python3 -m pip install -r requirements.txt
python3 -m uvicorn main:app --reload
```

Abre en tu navegador:

- **Dashboard Web:** http://127.0.0.1:8000/
- **Documentación OpenAPI (Swagger):** http://127.0.0.1:8000/docs

---

## Endpoints de la API

| Método | Ruta | Descripción |
| :--- | :--- | :--- |
| `GET` | `/` | Sirve el dashboard web de `frontend/`. |
| `GET` | `/api/health` | Estado del servicio y regiones soportadas (`LAS`, `LAN`, `BR`, `NA`, `EUW`). |
| `GET` | `/api/player/{game_name}/{tag_line}?count=15&region=LAS` | Devuelve perfil con iconos Data Dragon, nivel, racha, KPIs, consistencia, coaching por partida, plan global y recursos. Acepta el header opcional `X-Riot-Api-Key`. |
