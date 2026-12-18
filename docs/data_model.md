# Modelo de datos (contrato público)

Este documento es el **contrato** entre quien escribe la base de datos (`data_platform`) y quien la lee (`simulation`, `scouting`, `features`, `api`). Los lectores escriben su propio SQL contra estas tablas y columnas, sin importar código de `data_platform`.

**Reglas del contrato**
- La fuente de verdad del esquema es `data_platform/db/schema.py`. Todo cambio necesita una migración de Alembic y actualizar este documento en el mismo commit.
- Añadir una tabla o una columna que admita nulos no rompe a nadie. Renombrar o borrar sí: hay que avisarlo aquí y adaptar a los lectores en el mismo cambio.
- Las reglas de calidad viven también en la base de datos (`CHECK`), así que los datos que lees ya las cumplen.

Migración actual: `c783fc3b2a00` (tablas de 1a + vista de cuotas validadas + `competitions.teams_per_season`).

**Cómo se rellena:** `uv run alembic upgrade head` y después `uv run python -m data_platform load`. La carga es idempotente (*upserts*) y va en una sola transacción. Al terminar ejecuta las comprobaciones de calidad (`data_platform/db/quality.py`).

---

## Convenciones

| Concepto | Formato | Ejemplo |
|---|---|---|
| Competición | Código propio | `ES1` (LaLiga), `ES2` (Segunda) |
| Temporada | Año de inicio (entero) | `2025` = 2025/26 |
| Equipo | Slug legible y estable | `real-madrid`, `real-madrid-b` |
| Partido | `<competición>-<temporada>-<local>-<visitante>` | `ES1-2025-real-madrid-getafe` |
| Fechas y horas | `date` y `time` (hora local de inicio) | `2025-09-20`, `21:00` |

Los IDs son **deterministas**: reconstruir la base de datos desde cero da los mismos IDs.

---

## `competitions`

| Columna | Tipo | Nulo | Descripción |
|---|---|---|---|
| `competition_id` | text | PK | Código propio (`ES1`) |
| `name` | text | no | Nombre |
| `country` | text | no | ISO 3166-1 alfa-2 (`ES`) |
| `tier` | smallint | no | Nivel: 1 = primera división (≥ 1) |
| `data_level` | text | no | `complete` (eventos, xG), `intermediate` o `basic` (solo actas) |
| `teams_per_season` | smallint | sí | Tamaño de la liga (doble round-robin: n·(n−1) partidos). Lo usa el simulador para deducir los partidos restantes. Nulo si el formato no es una liga fija |

## `teams`

| Columna | Tipo | Nulo | Descripción |
|---|---|---|---|
| `team_id` | text | PK | Slug (`a-z`, `0-9`, `-`) |
| `name` | text | no | Nombre para mostrar |
| `parent_team_id` | text → `teams` | sí | Primer equipo de un filial (`real-madrid` para `real-madrid-b`). Un filial no puede jugar en la misma división que su primer equipo. |

## `team_aliases`

Cómo llama cada fuente a cada equipo. Se carga desde `data_platform/reference/team_aliases.csv`.

| Columna | Tipo | Nulo | Descripción |
|---|---|---|---|
| `source` | text | PK | Fuente (`football_data`) |
| `alias` | text | PK | Nombre tal como lo escribe la fuente (`Ath Madrid`) |
| `team_id` | text → `teams` | no | Nuestro equipo |

## `matches`

Un partido de liga. Clave natural única: (`competition_id`, `season`, `home_team_id`, `away_team_id`).

| Columna | Tipo | Nulo | Descripción |
|---|---|---|---|
| `match_id` | text | PK | Determinista (ver convenciones) |
| `competition_id` | text → `competitions` | no | |
| `season` | smallint | no | Año de inicio (1900–2100) |
| `match_date` | date | no | |
| `kickoff_time` | time | sí | Solo cuando la fuente la da (football-data desde 2019/20) |
| `home_team_id`, `away_team_id` | text → `teams` | no | Siempre distintos |
| `status` | text | no | `played` o `scheduled` |
| `home_goals`, `away_goals` | smallint | sí | Obligatorios si `played`, nulos si `scheduled`; ≥ 0 |
| `home_goals_ht`, `away_goals_ht` | smallint | sí | Al descanso; nunca mayores que los finales |
| `source` | text | no | Fuente de la que se cargó la fila |

Índice: (`competition_id`, `season`, `match_date`), para leer una temporada en orden cronológico, que es lo que hace el backtest.

## `match_team_stats`

Una fila por equipo y partido.

| Columna | Tipo | Nulo | Descripción |
|---|---|---|---|
| `match_id` | text → `matches` | PK | Se borra con el partido |
| `team_id` | text → `teams` | PK | |
| `side` | text | no | `home` o `away` (único por partido) |
| `shots`, `shots_on_target` | smallint | sí | Tiros a puerta ≤ tiros |
| `corners`, `fouls`, `yellow_cards`, `red_cards` | smallint | sí | ≥ 0 |
| `xg` | double | sí | xG del equipo cuando la fuente lo tiene (football-data: solo 2026/27) |

Nulo significa **"la fuente no lo da"**, no cero.

## `match_odds`

Cuotas de **cierre** en formato largo: una fila por partido, casa, mercado y resultado.

| Columna | Tipo | Nulo | Descripción |
|---|---|---|---|
| `match_id` | text → `matches` | PK | Se borra con el partido |
| `bookmaker` | text | PK | `pinnacle` (hasta enero de 2026), `market_avg` (media del mercado, desde 2019/20) |
| `market` | text | PK | `1x2` o `ou_2.5` |
| `outcome` | text | PK | `home`/`draw`/`away` (1x2) u `over`/`under` (ou_2.5) |
| `price` | double | no | Cuota decimal (> 1) |

**Atención:** las cuotas se guardan tal cual las da la fuente, incluidos unos pocos partidos con márgenes imposibles. Para compararte con el mercado, usa la vista `match_odds_1x2_valid`, no esta tabla directamente. Las cuotas de 0 de la fuente (que significan "sin cuota") no llegan a la tabla: se descartan en la limpieza.

## Vista `match_odds_1x2_valid`

Cuotas de cierre 1X2 en una fila por partido y casa, **solo** cuando el margen es posible (*overround* entre 1,00 y 1,15). Hoy excluye 5 de 17.504 conjuntos, errores de la fuente.

| Columna | Tipo | Descripción |
|---|---|---|
| `match_id` | text | |
| `bookmaker` | text | `pinnacle` o `market_avg` |
| `home`, `draw`, `away` | double | Cuotas decimales |
| `overround` | double | `1/home + 1/draw + 1/away`. El margen de la casa es `overround − 1` |
| `prob_home`, `prob_draw`, `prob_away` | double | Probabilidades implícitas **sin margen** (reparto proporcional); suman 1 |

Es la referencia con la que se comparará el simulador en la Fase 2.

---

## Comprobaciones de calidad tras cada carga

| Comprobación | Bloquea | Regla |
|---|---|---|
| Forma de cada temporada | sí | Temporadas terminadas: n equipos, n·(n−1) partidos y 2·(n−1) por equipo (LaLiga: 20 / 380 / 38; Segunda: 22 / 462 / 42). Temporada en curso: nunca más de eso |
| Estadísticas por partido | sí | Exactamente 2 filas (local y visitante) por partido jugado |
| Conjuntos 1X2 completos | sí | Si una casa tiene cuota 1X2, tiene las tres |
| Cuotas con margen imposible | no (aviso) | Cuántos conjuntos excluye la vista |

El número de equipos por temporada sale de `data_platform/reference/competitions.csv`.

---

## Pendiente

- **Calendario de partidos por jugar:** el esquema ya admite `status = 'scheduled'`, pero aún no hay fuente verificada para el calendario. Se resolverá en la Fase 2.
- **1b:** `players`, `player_id_map` y `player_match_stats`.
