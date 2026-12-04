# LoL Tactical Tracker (Región LAS)

Aplicación web full-stack para analizar el rendimiento táctico de invocadores de **League of Legends** en la región **LAS** (`americas.api.riotgames.com`), construida con **Python**, **FastAPI**, **SQLite** y un frontend minimalista en **HTML, CSS, JavaScript y Chart.js**.

---

## Características principales

- **Integración con Riot Games API (Account-V1 y Match-V5)**: resuelve cualquier `Nombre#TAG` (incluyendo nombres con espacios como `EKKO ARCANE MVP#0000`) y descarga el historial reciente de partidas.
- **Caché local con SQLite (`data/matches_cache.db`)**: almacena perfiles y JSON completos de partidas para evitar consultas repetidas y proteger tu cuota de peticiones.
- **Resiliencia y Modo Demo automático**: maneja rate limits (`429 Retry-After`), claves expiradas (`403`) y errores de red con fallback transparente al caché local. Si no hay API Key válida, precarga 15 partidas realistas de ejemplo para **`EKKO ARCANE MVP#0000`**.
- **Motor de métricas tácticas (`src/metrics.py`)**:
  - Winrate, KDA promedio, Kill Participation (`KP%`), `CS/min`, Daño por minuto (`DPM`), Visión por minuto (`VSPM`) y Oro por minuto (`GPM`).
  - **Índice de Consistencia (0–100)** calculado a partir de la desviación estándar del puntaje de rendimiento entre partidas.
  - Desglose por **campeón** y por **rol**, además de **etiquetas tácticas automáticas** por partida (*Control de Visión*, *Impacto Temprano*, *Alta Participación*, *Carry de Daño*, *Presión de Objetivos*, *Farmeo Sólido*, *Inmortal*).
- **Dashboard oscuro e interactivo**: KPIs, gráfico de evolución de KDA y CS/min, gráfico de rendimiento por campeón y tabla filtrable de historial.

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
│   └── matches_cache.db  # Base de datos SQLite generada automáticamente
├── frontend/
│   ├── index.html        # Estructura del dashboard web
│   ├── style.css         # Tema oscuro táctico responsivo
│   └── app.js            # Consumo de API y gráficos con Chart.js (CDN)
└── src/
    ├── __init__.py
    ├── database.py       # Capa SQLite + seed_demo_data()
    ├── riot_client.py    # Cliente Riot API (Account-V1 / Match-V5) + caché/fallback
    └── metrics.py        # Cálculo de KPIs, consistencia y etiquetas tácticas
```

---

## Cómo obtener una Riot API Key

1. Ingresa al [Riot Developer Portal](https://developer.riotgames.com/) e inicia sesión con tu cuenta de Riot.
2. En el panel principal (**Dashboard**), copia tu **Development API Key** (comienza con `RGAPI-...`).
   - *Nota:* Las claves de desarrollo de Riot expiran cada **24 horas**; cuando expire, solo vuelve al portal para regenerarla y actualizar `.env`.
3. Crea tu archivo `.env` a partir de `.env.example`:

```bash
cp .env.example .env
```

4. Reemplaza el valor en `.env`:

```env
RIOT_API_KEY=RGAPI-tu-clave-real-aqui
```

---

## Instalación y ejecución

Se recomienda usar un entorno virtual de Python 3.10+.

### En Windows (PowerShell)

```powershell
cd lol-tactical-tracker
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn main:app --reload
```

### En Linux / macOS

```bash
cd lol-tactical-tracker
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --reload
```

Una vez iniciado el servidor, abre en tu navegador:

- **Dashboard Web:** http://127.0.0.1:8000/
- **Documentación interactiva (Swagger UI):** http://127.0.0.1:8000/docs

---

## Cómo funciona el modo caché y demo (`EKKO ARCANE MVP#0000`)

1. **Con `RIOT_API_KEY` válida:**
   - Al buscar un invocador (`GET /api/player/{game_name}/{tag_line}?count=15`), el servidor consulta `Account-V1` y `Match-V5` en `https://americas.api.riotgames.com`.
   - Cada partida descargada se guarda en `data/matches_cache.db`. En consultas posteriores, las partidas ya existentes se leen desde SQLite sin consumir llamadas extra a Riot API.
2. **Sin `RIOT_API_KEY` o con clave expirada (`HTTP 403`):**
   - El cliente activa el **fallback automático al caché SQLite**.
   - Si consultas **`EKKO ARCANE MVP#0000`** (o pulsas el botón rápido **"Analizar EKKO ARCANE MVP#0000"**), la función `seed_demo_data()` carga automáticamente **15 partidas realistas en formato Match-V5 (región LAS / `LA2`)** para que puedas explorar todas las métricas, gráficos y etiquetas tácticas de inmediato.
   - Si ya habías consultado otros jugadores anteriormente cuando tu clave estaba vigente, también podrás seguir viendo sus datos cacheados aunque la clave expire.

---

## Endpoints de la API

| Método | Ruta | Descripción |
| :--- | :--- | :--- |
| `GET` | `/` | Sirve la interfaz web de `frontend/`. |
| `GET` | `/api/health` | Verifica el estado del servicio. |
| `GET` | `/api/player/{game_name}/{tag_line}?count=15` | Devuelve métricas agregadas, consistencia, desglose por campeón/rol, serie de evolución e historial táctico (`count` entre 1 y 30). |
