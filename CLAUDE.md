# CLAUDE.md — scouting-platform

Plataforma de datos de fútbol con dos productos encima:
1. **Buscador de jugadores**: encuentra jugadores parecidos a uno dado o que cumplan un perfil, con filtros de posición, edad, valor de mercado y liga.
2. **Simulador de liga**: simula el resto de temporada (Monte Carlo) y mide el impacto de escenarios como la lesión de un jugador clave.

Es un proyecto personal para aprender y para explicarlo en vídeos (TikTok/YouTube). **Entender cada pieza es tan importante como que funcione.**

## Cómo quiero que trabajes conmigo

- **Plan antes que código.** Ante una tarea no trivial, propón primero el enfoque, los archivos que vas a tocar y por qué. No implementes hasta que lo apruebe.
- **Explica el porqué.** En cada decisión de diseño, explica qué alternativas había y por qué eliges esa. Si introduces un concepto nuevo (estadístico, de ML o de arquitectura), explícalo brevemente con un ejemplo de fútbol.
- **Pasos pequeños.** Un cambio acotado cada vez, que se pueda revisar en un diff.
- **Tú implementas, yo superviso.** Escribe tú el código de todo el proyecto. Yo reviso, entiendo y decido.
- **Piezas clave = explicación a fondo.** En el modelo de partido (Poisson/Dixon-Coles), el RAPM, la búsqueda por similitud, el Monte Carlo y el modelo de proyección entre categorías, implementa por partes pequeñas y, en cada una, explica qué se hace, por qué y cómo funciona: la intuición, las matemáticas justas y cómo se traduce al código. No hace falta hacerme preguntas ni esperar mis respuestas para avanzar.
- **Sé crítico.** Si una idea mía es mala o sobreingenierizada, dímelo y explica por qué.
- **Nunca inventes datos ni APIs.** Si no sabes qué devuelve una fuente o una librería, compruébalo o dilo.

## Arquitectura

Monolito modular en un monorepo. Los módulos se comunican por interfaces claras para poder extraerlos más adelante si hace falta. Nada de microservicios por ahora.

```
scouting-platform/
├── core/            # núcleo compartido: configuración + vocabulario canónico (Competition, Season)
├── data_platform/   # una carpeta por capa: sources/ (descargan) → raw/ → clean/ → entities/ → db/
├── features/        # métricas por 90', percentiles por posición, ajuste por liga, vectores
├── scouting/        # búsqueda por similitud (pgvector) + capa LLM
├── simulation/      # modelo de partido, impacto por jugador (RAPM), Monte Carlo, escenarios
├── api/             # FastAPI: api/ → services/ → repositories/ → domain/
├── web/             # Next.js
├── infra/           # scripts de Postgres, CI
├── docs/            # plan detallado y documentación de diseño
└── compose.yaml     # servicios locales (PostgreSQL + pgvector)
```

Flujo de datos: fuentes (football-data.co.uk, actas de la RFEF; StatsBomb Open Data para experimentos; ver `docs/sources_audit.md`) → ingesta con adaptadores → raw en su formato original (inmutable) → clean en Parquet → limpieza + resolución de entidades → PostgreSQL (+ pgvector) → buscador y simulador → API → web.

### Dependencias entre módulos
- `core` lo puede importar cualquiera; `core` no importa nada del proyecto. Contiene solo configuración y vocabulario canónico: sin red, sin disco y sin lógica de negocio.
- `data_platform` es el único módulo que **escribe** en la base de datos y es el dueño del esquema.
- `features`, `scouting` y `simulation` **leen** de la base de datos; no importan código interno de `data_platform`.
- `api` solo llama a los *services* de `scouting` y `simulation`.
- Dentro de cada módulo, `__main__.py` es la raíz de composición: el único sitio que crea objetos concretos y los conecta. El resto recibe sus dependencias, lo que permite testear sin red ni base de datos.
- Los tests reflejan la estructura del código (`tests/core/`, `tests/data_platform/raw/`…), con `__init__.py` en cada carpeta.

### Principios
- **Patrón adaptador para fuentes:** cada fuente implementa la interfaz `Source`. Cambiar o añadir una fuente no toca el resto del sistema.
- **Raw inmutable:** lo descargado se guarda tal cual. Toda transformación se puede repetir sin volver a descargar.
- **Pasos idempotentes:** ejecutar dos veces da el mismo resultado (upserts, nada de duplicados).
- **IDs canónicos:** todo jugador, equipo y partido se referencia por nuestro ID, nunca por el de una fuente. El mapeo vive en `player_id_map`.
- **El LLM nunca toca los números:** solo traduce texto a una consulta estructurada (validada con Pydantic) y redacta explicaciones a partir de datos reales.
- **Medir antes de complicar:** un parámetro nuevo del simulador entra solo si mejora el backtest (RPS, log loss). Una pieza de infraestructura entra solo si resuelve un problema real.
- **Sin fuga de datos:** en el backtesting, cada predicción usa solo los datos disponibles en ese momento.
- **Datos de no profesionales con cuidado:** antes de incorporar una fuente de categorías no profesionales (RFEF, federaciones territoriales), revisar sus condiciones de uso y la protección de datos (RGPD), sobre todo para lo que se publique en vídeos.

## Stack y convenciones

- **Idioma:** código, identificadores, docstrings, comentarios y mensajes de commit en inglés. CLAUDE.md, documentación de diseño y conversación en español. Las etiquetas visibles en la web (posiciones, roles) pueden ir en español mediante un catálogo.
- Python 3.12+, dependencias con `uv`.
- Calidad: `ruff` (lint + formato), `mypy` en modo estricto, `pytest`. Todo pasa por `pre-commit` y por CI (GitHub Actions).
- Tipado en todas las funciones públicas; modelos de dominio con dataclasses o Pydantic.
- Configuración con `pydantic-settings` y variables de entorno. **Nunca** credenciales en el código; `.env` en `.gitignore`.
- Base de datos: PostgreSQL + pgvector en Docker; migraciones con Alembic.
- Datos analíticos: Polars. Raw en el formato original de la fuente; clean y siguientes en Parquet.
- Scraping responsable: pausas entre peticiones, caché local, reintentos con backoff y respeto a las condiciones de uso de cada fuente.
- Tests: unitarios para la lógica (sin BD) y tests de calidad de datos en cada carga.
- **Git:** una rama por paso del plan, merge local a `main` con `--ff-only` y push (sin PRs). **Los commits los hago yo:** Claude no ejecuta `git commit`; propone un mensaje de una sola línea que resuma lo importante, sin `Co-Authored-By` ni ninguna atribución a Claude.

## Comandos

```bash
Copy-Item .env.example .env # una vez por clon; ajustar valores
docker compose up -d        # levanta PostgreSQL + pgvector (compose.yaml en la raíz)
uv sync                     # instala dependencias
uv run pre-commit install   # engancha los hooks a git (una vez por clon)
uv run pre-commit run --all-files   # pasa todos los hooks a mano
uv run pytest               # tests
uv run ruff check . && uv run mypy .
uv run python -m data_platform fetch-raw   # descarga raw de football-data (2012/13 → actual) a data/raw/
uv run python -m data_platform clean       # raw → tablas limpias en Parquet en data/clean/ (matches, team_stats, odds)
uv run python -m data_platform check-teams # comprueba que todo nombre de equipo tiene ID canónico
uv run alembic upgrade head                 # aplica las migraciones a la base de datos local
uv run python -m data_platform load        # carga referencia + tablas limpias en Postgres y pasa los checks de calidad
uv run alembic revision --autogenerate -m "..."  # nueva migración a partir de data_platform/db/schema.py (revisarla siempre)
uv run pytest -m "not db"                   # solo tests sin base de datos
uv run python -m simulation fixtures --competition ES1   # partidos jugados y restantes de la temporada
```
(Actualizar esta sección según se añadan comandos.)

## Plan por fases

El plan detallado (pasos, conceptos, criterios de terminado) está en `docs/PLAN.md`. Resumen:

0. **Entorno:** monorepo, herramientas, Docker, CI.
1. **Plataforma de datos mínima** (LaLiga y Segunda): 1a) partidos, resultados y cuotas (football-data.co.uk) y resolución de equipos; 1b) jugadores y minutos (actas de la RFEF) y resolución de jugadores; 1c) valores, contratos, lesiones y xG, bloqueado hasta tener una fuente con permiso. Orden: 1a → Fase 2 → 1b → Fase 3. Después, 1ª/2ª/3ª RFEF (empezando por Aragón) y ligas extranjeras.
2. **Simulador v1:** Poisson + Dixon-Coles con goles (tiros y xG solo si mejoran el backtest y hay fuente), decaimiento temporal, backtesting walk-forward, Monte Carlo con incertidumbre de parámetros, promoción de ascenso en Segunda.
3. **Buscador MVP:** features, pgvector, perfiles de rol, API, web, UMAP precalculado.
4. **Capa LLM:** lenguaje natural → consulta estructurada + explicaciones.
5. **Simulador v2:** RAPM con prior, profundidad de plantilla, escenarios de lesión con números aleatorios comunes.
6. **Proyección entre categorías:** "¿cuántos goles metería X en el equipo Y?" con un modelo bayesiano jerárquico entrenado con saltos reales + modelo de minutos + simulación de temporada. Siempre rangos, nunca un número.
7. **Escalado:** solo según aparezcan problemas reales.
8. **Datos propios con visión por computador (futuro):** 3ª RFEF de Aragón a partir de vídeo.

No se pasa de fase hasta cumplir su criterio de terminado y que yo pueda explicar cada concepto con mis palabras.

## Decisiones tomadas

- **Niveles de datos por competición** (completo / intermedio / básico), guardados en el modelo de datos desde el principio. Hoy LaLiga y Segunda son "intermedio" (resultados, estadísticas de equipo, cuotas, alineaciones y minutos) y las RFEF "básico" (actas). Ninguna llega a "completo" hasta que haya xG o eventos con permiso.
- **Fuentes:** solo fuentes cuyas condiciones permitan nuestro uso. Nada de scraping de Transfermarkt, FotMob, Sofascore ni plataformas que lo prohíban. Pagar una API no da derecho a guardar ni publicar sus datos: hace falta que su licencia lo permita o un consentimiento escrito.
- **Sin valor de mercado en el MVP** mientras no haya fuente con permiso: los filtros usan edad, minutos y categoría.
- **Fuentes del MVP** (`docs/sources_audit.md`, sección 7): football-data.co.uk para resultados, estadísticas de equipo y cuotas; StatsBomb Open Data para gráficos de eventos y experimentos. Jugadores y minutos (1b): API-Football (términos leídos: permite guardar datos, sin atribución; la responsabilidad frente a los titulares de derechos es nuestra) o actas de la RFEF, según lo que muestre la cobertura real con una cuenta gratuita. No se usan scrapers de FBref ni de Transfermarkt (worldfootballR, soccerdata).
- **Reglas de publicación (vídeos, redes, web):** se publican resultados **derivados** de nuestros modelos (probabilidades, rankings, gráficos, cifras sueltas), nunca conjuntos de datos crudos; nada de vender datos; no usar escudos, logos ni fotos de jugadores servidos por APIs (usar gráficos propios y nombres); citar la fuente cuando la licencia lo exija (StatsBomb: logo obligatorio).
- **El simulador usa nuestro modelo:** las probabilidades o predicciones de terceros (casas de apuestas, APIs) son solo referencia para medirnos, nunca una entrada.
- **Búsqueda entre categorías:** por defecto, datos crudos + contexto del equipo (puesto, % de goles del equipo, penaltis); la categoría es un filtro explícito; la similitud solo usa métricas compartidas y muestra un nivel de confianza. Nada de coeficientes fijos entre categorías en el MVP; un ajuste opcional (con rangos) puede llegar más tarde.
- **Sin valor de mercado en categorías bajas:** filtrar por edad, fin de contrato, si está libre y categoría. *Pendiente de verificar la fuente* de fin de contrato y situación de libre por debajo de 1ª RFEF.

## Estado actual

- Fase 0: **cerrada**.
- Fase actual: **1**. Paso 1 (auditoría de fuentes) en `docs/sources_audit.md`.
- Hallazgos clave: Understat caído desde ~2026-11-03; no hay xG gratuito y utilizable; Transfermarkt no es automatizable (licencia RSL `ai-all`, términos); football-data.co.uk cubre resultados y cuotas de LaLiga y Segunda; las actas de la RFEF son la candidata para alineaciones y minutos.
- Plan reordenado (1a → Fase 2 → 1b → Fase 3; simulador v1 con goles).
- 1a en marcha (5 pasos): 1a.1 descarga a raw ✅; 1a.2 limpieza ✅ (30 temporadas → `matches`, `team_stats`, `odds`); 1a.3 equipos ✅ (75 nombres → 74 equipos); 1a.4 esquema y Alembic ✅ (6 tablas, contrato en `docs/data_model.md`); 1a.5 carga ✅ (12.100 partidos, 24.200 filas de estadísticas, 75.792 cuotas; vista `match_odds_1x2_valid`; checks de calidad en verde). **1a terminado**.
- Fase 2 en marcha (plan en `docs/PLAN.md`): 2.1 lectura de datos y partidos restantes ✅ (deducidos: todas las parejas − jugadas; LaLiga 2026/27: 241 restantes); siguiente, 2.2 modelo de Poisson (pieza clave: explicación a fondo).
- `simulation` lee la base de datos con SQL propio en `simulation/data/` y no importa `data_platform`; sus tests insertan datos con SQL plano. Los fixtures de base de datos compartidos están en `tests/conftest.py`.
- Alembic: el autogenerado no detecta `CHECK` nuevos; hay que añadirlos a mano en la migración.
- Reglas de limpieza descubiertas al cargar: cuota ≤ 1 en la fuente = "sin cuota" (se descarta); más tiros a puerta que tiros = ambos desconocidos. Las dos se cuentan en el informe de `clean`.
- Base de datos: esquema en `data_platform/db/schema.py` (SQLAlchemy Core) con reglas `CHECK`; migraciones en `data_platform/db/migrations/`. `match_id` determinista (`ES1-2025-real-madrid-getafe`). Los tests `@pytest.mark.db` usan una base `scouting_test` propia; en local se saltan si no hay Postgres, en CI son obligatorios.
- Pregunta abierta para la Fase 2: fuente del calendario de partidos por jugar (el esquema ya admite `status = 'scheduled'`).
- Equipos: IDs canónicos legibles (`real-madrid`), en `data_platform/reference/teams.csv` (con `parent_team_id` para los filiales) y `team_aliases.csv` (nombre en cada fuente → ID), revisados a mano y versionados en git. Un nombre desconocido para el pipeline con sugerencias; nunca se adivina.
- Cuotas: solo de cierre, 1X2 y más/menos 2,5, de Pinnacle y la media. Los 5 conjuntos con margen imposible se quedan en `match_odds` y la vista `match_odds_1x2_valid` los excluye.
- Raw en el formato original (CSV) con un `.meta.json` al lado; Parquet a partir de la capa clean.
- En paralelo (lo hace el usuario): pedir por correo consentimiento a Sportmonks y Transfermarkt; verificar en el navegador un acta real de la RFEF.
