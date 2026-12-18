# Plan de actuación: plataforma de IA aplicada al fútbol

## Visión general

Vamos a construir una sola plataforma de datos de fútbol con dos productos encima: un buscador de jugadores y un simulador de liga que mide el impacto de las lesiones. Los dos comparten jugadores, partidos, minutos, valores de mercado y lesiones, así que cada fuente de datos nueva mejora ambos a la vez.

## Principios de arquitectura

- **Monolito modular, no microservicios.** Cada módulo tiene una responsabilidad y se comunica por interfaces claras. Si algo necesita escalar por separado, se extrae sin reescribir.
- **Datos raw inmutables.** Lo descargado se guarda tal cual; toda transformación se puede repetir sin volver a descargar.
- **Pasos idempotentes.** Ejecutar un paso dos veces da el mismo resultado, así se pueden automatizar y orquestar sin miedo.
- **Medir antes de complicar.** Un parámetro o una pieza nueva entra solo si mejora una métrica (backtest, calidad de búsqueda) o resuelve un cuello de botella real.
- **El LLM nunca inventa números.** Traduce texto a consultas y explica resultados; los datos salen siempre de la base de datos.

## Objetivo de producto: el ciclo semanal

La plataforma debe acabar funcionando sola cada semana:

```
nuevos resultados → fetch-raw → clean → load → checks de calidad → simulación de la temporada → foto guardada → gráficos y vídeo
```

- **Resultados:** football-data.co.uk ya actualiza la temporada en curso dos veces por semana, y `fetch-raw` solo guarda una versión nueva si cambió. Para resultados no hace falta otra API.
- **Lo que sí pedirá una API** (API-Football o similar, con licencia verificada): calendario con fechas, alineaciones y minutos (1b) y lesiones actuales (1c y Fase 5). Entrará como un adaptador más detrás de `Source`.
- **Escenarios a demanda** sobre la foto de cada jornada: "¿y si se lesiona X?" (Fase 5), "¿y si ficha Y?" (Fase 6).
- **Dónde se ejecuta:** mientras la base de datos esté solo en local, con una tarea programada en el propio ordenador. GitHub Actions no puede llegar a una base de datos local. Cuando haya servidor (despliegue de la Fase 3), con una tarea programada allí. Es el paso 9 de la Fase 1, que se hace cuando el simulador ya produzca algo que merezca automatizarse.

Cada fase añade una pieza a este ciclo; ninguna lo rediseña.

## Cómo usar este plan

- Las fases van en orden: cada una deja algo funcionando y sirve de base a la siguiente.
- Cada fase tiene objetivo, pasos, conceptos que hay que entender, criterio de terminado y vídeos que salen de ella.
- No se pasa de fase hasta cumplir el criterio de terminado y poder explicar cada concepto con tus palabras. Ese es también el guion de los vídeos.

---

## Fase 0 · Preparación del entorno

**Objetivo:** un repositorio listo donde cualquier pieza nueva encaja sin improvisar estructura.

**Pasos**
1. Crear el monorepo en GitHub con las carpetas del anexo. ✅
2. Gestor de entorno y dependencias de Python: `uv` (rápido, con lockfile reproducible). ✅
3. Calidad de código: `ruff` (lint + formato), `mypy` (tipos) y `pytest`, enganchados con `pre-commit`. ✅
4. `compose.yaml` con PostgreSQL + extensión pgvector. ✅
5. Configuración por variables de entorno con `pydantic-settings` (nada de credenciales en el código; `.env` en `.gitignore`). ✅
6. CI en GitHub Actions: lint + tipos + tests en cada push. ✅
7. README con cómo arrancar el proyecto. ✅

**Conceptos que entender:** monorepo vs varios repos, por qué fijar dependencias con lockfile, contenedores y volúmenes de Docker, integración continua.

**Terminado cuando:** `docker compose up` levanta Postgres, los tests (aunque sean de prueba) pasan en CI y el repo se clona y arranca en otra máquina sin pasos manuales.

**Vídeo:** "Así preparo un proyecto de IA como en una empresa" (corto, opcional; sirve de presentación de la serie).

---

## Fase 1 · Plataforma de datos mínima

**Objetivo:** LaLiga y Segunda, varias temporadas en PostgreSQL, con cada equipo y jugador identificado de forma única entre fuentes.

**Alcance por incrementos.** La auditoría de fuentes ([`docs/sources_audit.md`](sources_audit.md)) cambió el plan: Understat está caído, no hay xG gratuito y utilizable, y Transfermarkt no se puede automatizar. La Fase 1 se organiza en torno a lo que sí existe:

- **1a · Partidos, resultados y cuotas** de LaLiga y Segunda con football-data.co.uk: varias temporadas, estadísticas de equipo (tiros, córners, tarjetas) y cuotas de cierre. Aquí se construye toda la tubería (adaptador, raw, limpieza, carga) con el caso más sencillo, y se resuelven los **equipos**. Esto desbloquea entero el simulador v1.
- **1b · Jugadores y minutos** con las actas oficiales de la RFEF: alineaciones, cambios, goles y tarjetas, de donde salen los minutos. Aquí entra la resolución de entidades de **jugadores**. Antes de empezar hay que verificar el formato de un acta real.
- **1c · Valores de mercado, contratos, lesiones y xG.** Bloqueado hasta tener una fuente con permiso (consentimiento escrito de Sportmonks o Transfermarkt, o que Understat vuelva). El MVP funciona sin ellos.

**Orden con las demás fases:** 1a → **Fase 2** (el simulador v1 solo necesita resultados y cuotas) → 1b → Fase 3. La regla de no pasar de fase se aplica por incremento: la Fase 2 empieza cuando 1a cumple su criterio de terminado.

Después, 1ª, 2ª y 3ª RFEF (empezando por el grupo de Aragón) y ligas extranjeras. El modelo de datos guarda desde el principio el **nivel de datos** de cada competición:

| Nivel | Categorías | Datos disponibles |
|---|---|---|
| Completo | Ninguna de forma sostenible hoy (solo LaLiga 2015/16 vía StatsBomb) | Eventos, xG, métricas de pase y defensa |
| Intermedio | LaLiga, Segunda | Resultados, estadísticas de equipo, cuotas, alineaciones y minutos |
| Básico | 1ª y 2ª RFEF; 3ª RFEF si aparece fuente | Actas: minutos, titularidades, goles, tarjetas |

Una competición sube de nivel cuando aparece una fuente con permiso; el modelo de datos no cambia.

**Pasos**
1. **Auditar las fuentes antes de programar.** ✅ Hecho: ver [`docs/sources_audit.md`](sources_audit.md), con la lista de comprobaciones pendientes (formato de las actas de la RFEF, condiciones de football-data.co.uk, permisos de Sportmonks y Transfermarkt, RGPD).
2. **Diseñar el modelo canónico:** `competitions` (con su nivel de datos), `seasons`, `teams`, `team_id_map`, `matches`, `match_odds` y `match_team_stats` (1a); `players`, `player_id_map` y `player_match_stats` (1b); `market_values`, `contracts` e `injuries` (1c, solo cuando haya fuente). Cada tabla se crea en el incremento que la usa. Migraciones con Alembic (la primera activa también la extensión `vector`).
3. **Interfaz de fuente (patrón adaptador):** una clase abstracta `Source` con `fetch_players()`, `fetch_matches()`, etc. y una implementación por fuente.
4. **Ingesta a raw:** guardar lo descargado sin tocar en Parquet, particionado por fuente/temporada/fecha. Respetar límites: pausas entre peticiones, caché local, reintentos.
5. **Limpieza y normalización:** tipos, nombres de equipos unificados, posiciones mapeadas a un catálogo propio.
6. **Resolución de entidades:** en 1a, equipos (por ejemplo, "Ath Madrid" en football-data frente a "Club Atlético de Madrid" en las actas), con una tabla de alias revisada a mano. En 1b, jugadores entre temporadas y competiciones, por nombre aproximado (`rapidfuzz`) + club + temporada, y fecha de nacimiento si el acta la trae. Los casos dudosos van a un CSV de revisión manual que el pipeline respeta en la siguiente ejecución.
7. **Carga en Postgres con upserts** (idempotente).
8. **Validación de datos:** tests que comprueben, por ejemplo, que la suma de minutos de un equipo por partido ronda 990 o que no hay jugadores sin ID canónico.
9. **Automatizar la actualización semanal** con GitHub Actions o cron.

**Conceptos que entender:** capas raw/clean/serving, idempotencia, upsert, por qué Parquet es columnar, resolución de entidades y por qué un fallo ahí contamina todo lo de encima.

**Terminado cuando** (por incremento, y en todos reejecutar el pipeline no duplica nada):
- **1a:** puedes consultar en SQL el resultado, las estadísticas de equipo y las cuotas de cierre de cualquier partido de LaLiga o Segunda de las temporadas cargadas, con equipos identificados por nuestro ID.
- **1b:** puedes consultar en SQL los minutos, goles y tarjetas de cualquier jugador de LaLiga o Segunda en una sola query, y los minutos de cada equipo por partido cuadran (~990 más el descuento).
- **1c:** cuando exista fuente, la misma query añade valor de mercado y lesiones.

**Vídeos:** "De dónde saco los datos para analizar fútbol (y por qué es lo más difícil)"; "El problema de que un jugador tenga 3 nombres distintos".

---

## Fase 2 · Simulador de liga v1

**Objetivo:** probabilidades de título, Champions y descenso (en Segunda: ascenso directo, promoción y descenso) para el resto de temporada, con una precisión medida contra temporadas pasadas.

**Pasos**
0. **Partidos restantes:** se deducen sin fuente nueva. En un doble round-robin, la temporada son todas las parejas (local, visitante), así que restantes = todas − jugadas. Con un modelo de ratings fijos el orden no cambia el resultado de la simulación. Las fechas solo hacen falta si el modelo pasa a ser secuencial (ver paso 4) o para las lesiones de la Fase 5.
1. **Modelo base de Poisson:** parámetros de ataque y defensa por equipo + ventaja de local; goles esperados de cada equipo = exp(ataque propio − defensa rival + local).
2. **Corrección Dixon-Coles** para los marcadores bajos (0-0, 1-0, 0-1, 1-1).
3. **Más señal que los goles:** el v1 se entrena con **goles**, como el Dixon-Coles original (1997). Después se prueba en el backtest si añadir tiros y tiros a puerta (de football-data) mejora el RPS. El xG entra igual, como mezcla de xG y goles con el peso decidido en el backtest, solo si aparece una fuente con permiso (ver auditoría).
4. **Decaimiento temporal:** peso exponencial para que los partidos recientes cuenten más; la vida media también se elige en el backtest. **Experimento de racha:** probar en el backtest si una variable de forma reciente (por ejemplo, puntos en los últimos 5 partidos frente a lo esperado) aporta algo más allá del decaimiento temporal. Si mejora el RPS, la simulación pasa a ser **secuencial** (actualiza el estado partido a partido) y se incorpora una fuente de calendario con fechas.
5. **Backtesting walk-forward:** recorrer temporadas pasadas jornada a jornada usando solo los datos disponibles en cada momento. Métricas: RPS y log loss.
6. **Referencia externa:** comparar con las probabilidades implícitas de las cuotas de cierre de las casas de apuestas.
7. **Monte Carlo:** simular el resto de temporada 10.000+ veces, muestreando también la incertidumbre de los parámetros (bootstrap o un modelo bayesiano en PyMC). Aplicar los desempates reales de LaLiga (enfrentamientos directos). Para Segunda, simular también la promoción de ascenso (3º a 6º) y que un filial no puede subir a la división de su primer equipo.
8. **Salidas:** probabilidad de cada posición final, distribución de puntos y probabilidad de cada partido. Cada simulación se guarda como **foto** (fecha, jornada, versión del modelo), para poder comparar jornada tras jornada sin recalcular el pasado.
9. **Visualización:** barras de probabilidades y evolución jornada a jornada.

**Conceptos que entender:** distribución de Poisson, máxima verosimilitud, por qué los tiros y el xG suelen predecir mejor que los goles (más señal y menos azar), sobreajuste, validación walk-forward y fuga de datos (data leakage), qué mide el RPS, Monte Carlo e incertidumbre de parámetros.

**Terminado cuando:** el backtest de al menos dos temporadas da un RPS estable y conoces la distancia frente a las casas de apuestas. Cada parámetro añadido tiene su mejora documentada.

**Vídeos:** "He simulado LaLiga 10.000 veces" (recurrente cada jornada); "¿Mi modelo predice mejor que las casas de apuestas?"; "Qué es el xG y por qué miente menos que los goles".

---

## Fase 3 · Buscador de jugadores MVP

**Objetivo:** una web donde eliges un jugador o un perfil, pones filtros (posición, edad, minutos, liga; valor máximo cuando haya fuente) y obtienes los jugadores más parecidos con su comparación visual.

> Con las fuentes actuales (actas: minutos, goles, tarjetas), las métricas por jugador son pocas. Hasta que aparezca una fuente de eventos o xG con permiso, el buscador tendrá perfiles más pobres: el paso 1 se adapta a las métricas disponibles y se muestra el nivel de confianza.

**Pasos**
1. **Catálogo de métricas por posición:** 15–25 métricas relevantes para cada grupo (porteros, centrales, laterales, mediocentros, extremos, delanteros).
2. **Pipeline de features:** estadísticas por 90 minutos con mínimo de minutos (por ejemplo 900), ponderación temporal entre temporadas y percentiles dentro de cada posición.
3. **Comparación entre ligas y categorías:** sin coeficientes fijos. Los percentiles se calculan dentro de cada categoría y la categoría es un filtro explícito (ver *Búsqueda entre categorías* más abajo). Un ajuste estimado a partir de jugadores que han cambiado de liga llega más tarde y de forma opcional, apoyándose en el modelo de traducción de la Fase 6.
4. **Vectores en pgvector:** una tabla `player_vectors` (jugador, temporada, posición, vector) con un índice HNSW. Filtros y similitud en una sola consulta SQL.
5. **Perfiles de rol:** vectores de pesos (lateral ofensivo, lateral defensivo, pivote, box-to-box…) que se aplican antes de calcular la similitud.
6. **Evaluación de la búsqueda:** casos de prueba con parecidos que cualquier analista aceptaría; si el buscador no los encuentra, algo falla. Revisión cualitativa de resultados.
7. **API con FastAPI en capas** (`api` → `services` → `repositories` → `domain`): endpoints `/players/search`, `/players/{id}/similar`, `/players/{id}`.
8. **Mapa 2D precalculado con UMAP** en el pipeline (coordenadas guardadas en BD, no calculadas en cada petición).
9. **Web en Next.js:** buscador, filtros, sliders de pesos, radar comparativo y mapa de jugadores.
10. **Despliegue del MVP** en un VPS con Docker Compose.

### Búsqueda entre categorías (cuando se añadan las RFEF)

- **Datos crudos con contexto, por defecto.** Se muestran las estadísticas reales del jugador junto a su categoría y el contexto de su equipo: puesto en la tabla, porcentaje de los goles del equipo que marca, si lanza los penaltis. El club decide.
- **Categoría como filtro explícito.** El usuario elige en qué categorías buscar (por ejemplo, 1ª y 2ª RFEF) y se compara dentro de ese rango.
- **Similitud solo sobre métricas compartidas** y un indicador de confianza según cuántas haya: con 6 métricas, el resultado es una pista para ir a verle, no un veredicto.
- **Sin valor de mercado en categorías bajas:** el filtro de precio se sustituye por edad, fin de contrato, si está libre y categoría actual.
- **Ajuste por categoría, opcional y más adelante:** un interruptor para ordenar con ajuste, mostrando un rango y no un número exacto. Se activa solo si convence.

**Conceptos que entender:** normalización por 90 minutos y percentiles, similitud del coseno, vecinos más cercanos y por qué HNSW es aproximado pero rápido, por qué pgvector y no una base de datos vectorial dedicada, reducción de dimensiones (UMAP), arquitectura en capas.

**Terminado cuando:** buscas "parecidos a X, menos de 25 años" (y "menos de 10 M€" si hay fuente de valores) y obtienes en menos de un segundo resultados que se pueden defender con el radar.

**Vídeos:** "Busco el sustituto de [estrella] por menos de 10 M€"; "El jugador más infravalorado de LaLiga según mi IA"; "Hago la planificación del Real Zaragoza con su presupuesto"; "Cómo encuentra la IA jugadores parecidos" (explicación del mapa 2D).

---

## Fase 4 · Búsqueda en lenguaje natural (capa LLM)

**Objetivo:** escribir "lateral izquierdo ofensivo, menor de 24, menos de 5 M€" y obtener resultados con una explicación de por qué encaja cada uno.

**Pasos**
1. **Esquema de consulta con Pydantic:** posición, perfil de rol, rangos de edad y valor, ligas y categorías, métricas destacadas (y, en categorías sin valor de mercado, fin de contrato y si está libre).
2. **Traducción texto → consulta** con un LLM usando salida estructurada (tool calling o JSON schema). Validar siempre el resultado; si no valida, reintentar o pedir aclaración.
3. **Reutilizar el servicio de búsqueda de la fase 3 sin tocarlo:** la capa LLM es solo un nuevo punto de entrada.
4. **Explicaciones:** pasar al LLM los datos reales de cada candidato (percentiles, valor, edad) y pedirle un resumen breve. Prohibido que añada cifras que no estén en la entrada.
5. **Abstracción del proveedor:** una interfaz `LLMClient` para poder cambiar de modelo sin tocar el resto.
6. **Evaluación:** un conjunto de 30–50 frases con la consulta esperada y medir el porcentaje de aciertos al cambiar prompt o modelo.
7. **Control de coste y latencia:** caché de consultas repetidas y límite de peticiones en la API pública.

**Conceptos que entender:** salida estructurada, por qué los LLM alucinan y cómo se acota, separación entre interpretación (LLM) y cálculo (base de datos), evaluación de prompts.

**Terminado cuando:** el 90 % o más de las frases de prueba se traducen bien y ninguna explicación contiene datos inventados.

**Vídeos:** "Le pido fichajes a mi IA como si fuera el director deportivo"; "Por qué no dejo que ChatGPT elija jugadores (y qué hago en su lugar)".

---

## Fase 5 · Simulador v2: jugadores y lesiones

**Objetivo:** simular escenarios como "Lamine Yamal se lesiona dos meses" y mostrar la diferencia en puntos y probabilidades frente a que juegue.

**Cómo funciona un escenario de lesión** (ejemplo: "X se lesiona 6 jornadas"):
1. **Qué partidos se pierde:** las fechas de la baja se cruzan con el calendario, así que se sabe contra qué rivales no juega. No es lo mismo perderse al Madrid y al Barça que a dos equipos de abajo.
2. **Quién le sustituye:** la profundidad de plantilla (paso 4) dice quién jugaría esos minutos y con qué probabilidad, según lo que pasó cuando X ya faltó otras veces.
3. **Cuánto se pierde:** la fuerza del equipo en esos partidos baja según la diferencia entre el impacto de X y el de su sustituto (paso 5). Si el suplente es casi igual de bueno, la baja apenas se nota.
4. **Muchas temporadas, no una:** se simula el resto de temporada 10.000 veces con X disponible y otras 10.000 sin él, con los mismos números aleatorios (paso 6). Salen **distribuciones**, no un único resultado: puntos esperados con su rango, probabilidad de cada posición final y la diferencia entre los dos escenarios.

Ejemplo de salida: "Sin X, el equipo pierde de media 2,1 puntos (entre 0 y 5 en el 80 % de las simulaciones), y su probabilidad de acabar entre los 4 primeros baja del 62 % al 51 %". Siempre aproximado y siempre con su rango.

**Datos que necesita:** alineaciones y minutos por partido (1b) para saber quién juega y quién sustituye. Funciona con goles, pero con xG o tiros por jugador sería bastante más preciso.

**Pasos**
1. **Datos de presencia en el campo:** quién estaba en el campo en cada tramo del partido (stints), a partir de alineaciones y cambios.
2. **Impacto por jugador con RAPM:** regresión ridge de la diferencia de xG por tramo (o de goles si no hay xG; es mucho más ruidoso y habrá que medir si da algo útil) sobre los jugadores presentes (+1 equipo local, −1 visitante). Ridge porque en fútbol los jugadores casi siempre coinciden y sin regularizar los coeficientes salen disparatados.
3. **Prior con estadísticas individuales:** que el RAPM parta de un rating basado en las métricas de la fase 3, para estabilizar a los jugadores con pocos minutos.
4. **Profundidad de plantilla:** para cada posición, quién juega cuando falta el titular, sacado de los partidos en que estuvo ausente.
5. **Fuerza del equipo por partido** = base del equipo + Σ (impacto del jugador − impacto de su sustituto) × minutos esperados. Conectar con el modelo de la fase 2.
6. **Escenarios:** una entidad `Scenario` con ausencias (jugador, desde, hasta). El motor simula escenario base y alternativo con la misma semilla aleatoria en cada iteración (números aleatorios comunes).
7. **Lesiones reales:** cargar las bajas actuales para que la simulación base ya las tenga en cuenta. Depende de 1c: sin fuente con permiso, las bajas se introducen a mano en el escenario.
8. **Otros factores, solo si mejoran el backtest:** días de descanso y partidos europeos entre semana, rotaciones, fichajes de invierno, prior para recién ascendidos.
9. **Visualización de escenarios:** probabilidades enfrentadas con y sin el jugador, distribuciones de puntos superpuestas y la caída de probabilidad partido a partido durante la baja.

**Conceptos que entender:** plus-minus y por qué en fútbol es tan ruidoso, regularización ridge, priors, nivel de reemplazo, números aleatorios comunes y por qué sin ellos la comparación mezcla lesión y azar.

**Terminado cuando:** el backtest con lesiones mejora (o al menos no empeora) al de la fase 2, y los impactos por jugador tienen sentido futbolístico al revisarlos.

**Vídeos:** "¿Cuántos puntos vale Lamine Yamal? Lo he medido"; "Si se lesiona [jugador], ¿quién gana la Liga?"; "Los jugadores más imprescindibles de LaLiga".

---

## Fase 6 · Proyección de jugadores entre categorías

**Objetivo:** responder "¿cuántos goles metería [jugador] en [equipo]?" con una distribución de goles simulada y un rango honesto, no con un número.

**Pasos**
1. **Dataset de saltos:** jugadores que cambiaron de categoría o liga, con sus estadísticas antes y después (cada fila: temporada en origen → temporada en destino). Los saltos se detectan con las actas de la RFEF de varias temporadas (el mismo jugador aparece en otra competición), gracias a la resolución de entidades de 1b; el historial de clubes de Transfermarkt solo si hay permiso.
2. **Modelo de traducción:** predice el ritmo del jugador en destino (goles por 90; tiros o xG por 90 donde existan) a partir de su ritmo en origen, edad, peso en los goles de su equipo, nivel de ambos equipos y de ambas categorías. Regresión bayesiana jerárquica (PyMC): tira hacia la media cuando hay pocos datos y da la incertidumbre de serie.
3. **Modelo de minutos:** probabilidad de ser titular y minutos esperados en el equipo destino, según la competencia en su posición (profundidad de plantilla de la Fase 5).
4. **Simulación de temporada:** con el motor de la Fase 2, en cada partido el equipo genera ocasiones según su fuerza y la del rival, y el jugador recibe su parte según su papel y sus minutos. 10.000 temporadas.
5. **Salida:** distribución de goles (mediana e intervalo del 80 %) y comparación con los delanteros actuales del equipo.
6. **Validación temporal:** entrenar con temporadas antiguas y predecir saltos más recientes. Comprobar la calibración: ¿el 80 % de los casos reales cae dentro del intervalo del 80 %?
7. **Categorías básicas:** desde 2ª y 3ª RFEF solo hay goles y pocos saltos directos a Segunda, así que se proyecta de una categoría a la siguiente y se muestran rangos anchos.

**Conceptos que entender:** aprendizaje supervisado con datos reales, regresión a la media, modelos jerárquicos y shrinkage, sesgo de selección (solo suben los que han rendido bien), calibración de intervalos.

**Terminado cuando:** las proyecciones de saltos pasados están calibradas y el error es menor que el de una referencia simple (por ejemplo, un coeficiente medio por categoría).

**Vídeos:** "¿Cuántos goles metería [delantero de 1ª RFEF] en el Real Zaragoza?"; "Mi modelo predijo X goles para [fichaje]: ¿acertó?" (seguimiento durante la temporada); "El delantero de 3ª RFEF de Aragón que más proyecta".

---

## Fase 7 · Escalado y producción

**Objetivo:** pasar de pocas ligas a muchas sin reescribir nada, y que la plataforma funcione sola y de forma fiable.

Cada paso se hace solo cuando aparece el problema que resuelve:
- **Más ligas y temporadas** → añadir competiciones al catálogo; si las fuentes gratuitas se quedan cortas, un adaptador nuevo para una API de pago.
- **Pipelines con dependencias entre sí** → migrar los jobs a Prefect o Dagster (los pasos ya son funciones idempotentes, así que la migración es mecánica).
- **Tráfico en la web** → caché con Redis y resultados precalculados para las búsquedas más frecuentes.
- **Simulaciones lentas** → vectorizar con NumPy, paralelizar y precalcular la simulación base tras cada jornada.
- **Fallos silenciosos** → logs estructurados, alertas si un pipeline falla y tests de calidad de datos en cada carga.
- **Mejores vectores** → sustituir los percentiles por embeddings aprendidos (autoencoder); solo cambia cómo se calcula el vector, no la arquitectura.
- **Una pieza que necesita escalar por separado** → extraerla a su propio servicio detrás de la misma interfaz.

**Conceptos que entender:** observabilidad, caché e invalidación, orquestación, cuándo sí tiene sentido separar un servicio.

**Vídeos:** "Mi IA ya analiza X ligas: así la he escalado"; retrospectiva de la serie.

---

## Fase 8 · Datos propios con visión por computador (futuro)

**Objetivo:** generar datos detallados (tiros, pases, posiciones) en categorías donde nadie los tiene, empezando por la 3ª RFEF de Aragón, a partir de vídeos de partidos.

**Líneas de trabajo:** detección y seguimiento de jugadores y balón (YOLO + tracking), proyección al campo 2D, detección de eventos básicos (tiros, goles), y acuerdos con clubes locales para acceder a sus grabaciones (con sus permisos y los de protección de datos resueltos). Entraría como una fuente más detrás de la interfaz `Source`. Solo se aborda con las fases anteriores estables: es lo que crearía datos que nadie más tiene.

---

## Anexo · Arquitectura de referencia

Los datos bajan de las fuentes a una única base PostgreSQL; buscador, simulador y proyección leen de ella y se exponen por la misma API.

### Estructura del repositorio

```
scouting-platform/
├── core/            # configuración compartida (pydantic-settings)
├── data_platform/   # adaptadores, ingesta raw, normalización, IDs
├── features/        # métricas por 90', percentiles, vectores
├── scouting/        # búsqueda por similitud + capa LLM
├── simulation/      # modelo de partido, RAPM, Monte Carlo, proyección
├── api/             # FastAPI (api, services, repositories, domain)
├── web/             # Next.js
├── infra/           # scripts de Postgres, CI
├── docs/            # este plan y documentación de diseño
└── compose.yaml     # servicios locales (PostgreSQL + pgvector)
```
