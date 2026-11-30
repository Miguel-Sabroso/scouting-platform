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
├── core/            # configuración (pydantic-settings) compartida por todos los módulos
├── data_platform/   # adaptadores por fuente, ingesta raw, normalización, resolución de entidades
├── features/        # métricas por 90', percentiles por posición, ajuste por liga, vectores
├── scouting/        # búsqueda por similitud (pgvector) + capa LLM
├── simulation/      # modelo de partido, impacto por jugador (RAPM), Monte Carlo, escenarios
├── api/             # FastAPI: api/ → services/ → repositories/ → domain/
├── web/             # Next.js
├── infra/           # scripts de Postgres, CI
├── docs/            # plan detallado y documentación de diseño
└── compose.yaml     # servicios locales (PostgreSQL + pgvector)
```

Flujo de datos: fuentes (Understat, Transfermarkt, StatsBomb Open Data) → ingesta con adaptadores → raw en Parquet (inmutable) → limpieza + resolución de entidades → PostgreSQL (+ pgvector) → buscador y simulador → API → web.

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
- Datos analíticos: Polars o pandas; almacenamiento raw en Parquet.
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
```
(Actualizar esta sección según se añadan comandos.)

## Plan por fases

El plan detallado (pasos, conceptos, criterios de terminado) está en `docs/PLAN.md`. Resumen:

0. **Entorno:** monorepo, herramientas, Docker, CI.
1. **Plataforma de datos mínima:** 1a) LaLiga completa de principio a fin, 2-3 temporadas, resolución de entidades; 1b) añadir Segunda (prueba del patrón adaptador y de los niveles de datos). Después, 1ª/2ª/3ª RFEF (empezando por Aragón) y ligas extranjeras.
2. **Simulador v1:** Poisson + Dixon-Coles con xG, decaimiento temporal, backtesting walk-forward, Monte Carlo con incertidumbre de parámetros.
3. **Buscador MVP:** features, pgvector, perfiles de rol, API, web, UMAP precalculado.
4. **Capa LLM:** lenguaje natural → consulta estructurada + explicaciones.
5. **Simulador v2:** RAPM con prior, profundidad de plantilla, escenarios de lesión con números aleatorios comunes.
6. **Proyección entre categorías:** "¿cuántos goles metería X en el equipo Y?" con un modelo bayesiano jerárquico entrenado con saltos reales + modelo de minutos + simulación de temporada. Siempre rangos, nunca un número.
7. **Escalado:** solo según aparezcan problemas reales.
8. **Datos propios con visión por computador (futuro):** 3ª RFEF de Aragón a partir de vídeo.

No se pasa de fase hasta cumplir su criterio de terminado y que yo pueda explicar cada concepto con mis palabras.

## Decisiones tomadas

- **Niveles de datos por competición** (completo / intermedio / básico), guardados en el modelo de datos desde el principio. En 2ª y 3ª RFEF solo hay datos de actas.
- **Búsqueda entre categorías:** por defecto, datos crudos + contexto del equipo (puesto, % de goles del equipo, penaltis); la categoría es un filtro explícito; la similitud solo usa métricas compartidas y muestra un nivel de confianza. Nada de coeficientes fijos entre categorías en el MVP; un ajuste opcional (con rangos) puede llegar más tarde.
- **Sin valor de mercado en categorías bajas:** filtrar por edad, fin de contrato, si está libre y categoría. *Pendiente de verificar la fuente* de fin de contrato y situación de libre por debajo de 1ª RFEF.

## Estado actual

- Fase actual: **0**. Pasos 0.1–0.5 hechos (esqueleto, pre-commit, Docker + settings, CI, README). Falta que el usuario dé la fase por cerrada.
- Siguiente paso: Fase 1, paso 1: auditar las fuentes (qué da cada una y sus condiciones de uso) antes de programar.
- Pendiente de verificar en la auditoría: si Understat (u otra fuente gratuita y con condiciones de uso compatibles) da xG de Segunda, y de dónde salen las actas de RFEF.
