# scouting-platform

[![CI](https://github.com/Miguel-Sabroso/scouting-platform/actions/workflows/ci.yml/badge.svg)](https://github.com/Miguel-Sabroso/scouting-platform/actions/workflows/ci.yml)

Plataforma de datos de fútbol con dos productos encima:

1. **Buscador de jugadores**: encuentra jugadores parecidos a uno dado o que cumplan un perfil, con filtros de posición, edad, valor de mercado y liga.
2. **Simulador de liga**: simula el resto de temporada con Monte Carlo y mide el impacto de escenarios como la lesión de un jugador clave.

Los dos comparten la misma base de datos (jugadores, partidos, minutos, valores de mercado y lesiones), así que cada fuente nueva mejora ambos a la vez.

> **Estado:** Fase 1 (plataforma de datos), auditoría de fuentes. Todavía no hay datos ni modelos.

## Requisitos

- [Docker Desktop](https://www.docker.com/products/docker-desktop/) (o Docker Engine con Compose v2)
- [uv](https://docs.astral.sh/uv/getting-started/installation/), que también instala la versión de Python correcta
- git

No hace falta instalar Python a mano.

## Puesta en marcha

```bash
git clone https://github.com/Miguel-Sabroso/scouting-platform.git
cd scouting-platform

cp .env.example .env          # Windows PowerShell: Copy-Item .env.example .env
docker compose up -d --wait   # PostgreSQL 18 + pgvector en localhost:5432
uv sync                       # Python 3.12 + dependencias exactas de uv.lock
uv run pre-commit install     # hooks de calidad en cada commit
uv run pytest                 # comprobación: todo debería pasar
```

Las credenciales de la base de datos viven solo en `.env`, que git ignora. `POSTGRES_PASSWORD` solo se aplica la primera vez que se crea el volumen de datos: si la cambias después, cámbiala también dentro de Postgres (`ALTER USER ...`).

## Desarrollo

| Comando | Qué hace |
|---|---|
| `uv run pytest` | Tests |
| `uv run pre-commit run --all-files` | ruff (lint + formato), mypy estricto, `uv lock --check` e higiene de archivos |
| `uv add <paquete>` / `uv add --dev <paquete>` | Añade una dependencia y actualiza `uv.lock` |
| `docker compose stop` | Para la base de datos sin borrar datos |
| `docker compose down -v` | **Borra** la base de datos (contenedor y volumen) |

CI (GitHub Actions) ejecuta los mismos hooks y los tests en cada push.

## Arquitectura

Monolito modular: un solo proyecto Python cuyos módulos se comunican por interfaces claras, para poder extraerlos más adelante si hiciera falta.

```
scouting-platform/
├── core/            # configuración compartida (pydantic-settings)
├── data_platform/   # adaptadores por fuente, ingesta raw, normalización, resolución de entidades
├── features/        # métricas por 90', percentiles por posición, ajuste por liga, vectores
├── scouting/        # búsqueda por similitud (pgvector) + capa LLM
├── simulation/      # modelo de partido, impacto por jugador (RAPM), Monte Carlo, escenarios
├── api/             # FastAPI
├── web/             # Next.js
├── infra/           # scripts de Postgres
└── compose.yaml     # servicios locales
```

Flujo de datos: fuentes (Understat, Transfermarkt, StatsBomb Open Data) → raw en Parquet (inmutable) → limpieza y resolución de entidades → PostgreSQL + pgvector → buscador y simulador → API → web.

## Hoja de ruta

- [x] **0. Entorno**: monorepo, herramientas, Docker, CI
- [ ] **1. Plataforma de datos mínima**: LaLiga y Segunda, 2-3 temporadas, resolución de entidades
- [ ] **2. Simulador v1**: Poisson + Dixon-Coles con xG, backtesting walk-forward, Monte Carlo
- [ ] **3. Buscador MVP**: features, pgvector, perfiles de rol, API y web
- [ ] **4. Capa LLM**: lenguaje natural → consulta estructurada + explicaciones
- [ ] **5. Simulador v2**: impacto por jugador (RAPM) y escenarios de lesión
- [ ] **6. Proyección entre categorías**: "¿cuántos goles metería X en el equipo Y?", siempre en rangos
- [ ] **7. Escalado**: solo cuando aparezcan problemas reales
- [ ] **8. Visión por computador** (futuro): datos propios de 3ª RFEF a partir de vídeo

Plan detallado en [`docs/PLAN.md`](docs/PLAN.md).
