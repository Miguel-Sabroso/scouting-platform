# Auditoría de fuentes de datos (Fase 1, paso 1)

Fecha de la auditoría: 2026-11-30 / 2026-12-01.

Objetivo: saber qué da realmente cada fuente, cómo se accede y qué permiten sus condiciones de uso **antes** de diseñar tablas o escribir adaptadores.

Leyenda de verificación:
- ✅ **Verificado**: comprobado directamente (respuesta real de la fuente o texto legal leído completo).
- 🟡 **Indirecto**: sale de fuentes secundarias (blogs, repositorios de terceros, buscadores); hay que confirmarlo.
- ❓ **Sin verificar**: no se pudo comprobar.

> Las condiciones de uso son texto legal. Aquí se resume lo que dicen y cómo se interpreta, pero no es asesoramiento jurídico.

---

## 1. Resumen ejecutivo

1. **Understat está caído** ✅. Desde ~3 de noviembre de 2026 todas sus URLs (incluidas las de datos) devuelven una página estática "We will come back soon", sin fecha de vuelta. Era nuestra fuente de xG por jugador y partido. No se puede contar con ella.
2. **No hay ahora mismo ninguna fuente gratuita de xG por partido para LaLiga o Segunda que sea utilizable**:
   - FBref perdió las estadísticas avanzadas en enero de 2026 (Opta cortó el acuerdo) 🟡.
   - FotMob tiene xG, pero sus condiciones prohíben la extracción automatizada masiva, sin excepción no comercial ✅ (leídas por un subagente).
   - StatsBomb Open Data solo tiene LaLiga **completa** en 2015/16; el resto de temporadas son solo partidos del Barça ✅.
3. **Transfermarkt** (valores, contratos, lesiones, historial de clubes) es la fuente más difícil:
   - Su `robots.txt` declara una licencia RSL que prohíbe todo uso para IA (`ai-all`) ✅.
   - Según fuentes secundarias, sus términos prohíben el acceso automatizado 🟡.
   - El acceso automático desde aquí está bloqueado ✅.
4. **football-data.co.uk** es la gran buena noticia ✅. Ofrece CSV gratuitos de LaLiga (`SP1`) y Segunda (`SP2`) con resultados, tiros, córners, tarjetas y cuotas de apertura y **cierre** de varias casas. Cubre todo lo que necesita el simulador v1 y la comparación con las casas de apuestas.
5. **Actas oficiales de la RFEF** (`resultados.rfef.es`): cubren desde Primera División hasta Segunda Federación, con histórico desde 2003 🟡. Podrían ser la fuente oficial de **alineaciones, cambios, goles y tarjetas** (y de ahí, los minutos), incluso para LaLiga y Segunda. Falta ver el formato de un acta concreta.

**Consecuencia:** la Fase 1 tal como está escrita (xG + valores de mercado + lesiones para LaLiga y Segunda) **no se puede completar hoy con fuentes gratuitas y limpias**. La sección 4 propone cómo ajustar el plan.

---

## 2. Fuente por fuente

### 2.1 Understat

| Aspecto | Resultado |
|---|---|
| Estado | ✅ Caído desde ~2026-11-03. Cualquier URL devuelve una página de 26.719 bytes con el texto "We will come back soon". Varios proyectos en GitHub documentan la caída; ninguno conoce la fecha de vuelta ni la causa. |
| Cobertura (histórica) | 🟡 5 grandes ligas + Rusia, desde 2014/15. **No cubre Segunda.** |
| Datos (históricos) | 🟡 xG/xA por tiro, jugador y partido; xG de equipo. Sin fecha de nacimiento. |
| Condiciones de uso | 🟡 No hay términos publicados. Según un tercero, en 2018 su soporte dijo por correo que los datos se pueden usar con fines no comerciales. No es una licencia formal. |
| Veredicto | ❌ **No usable** mientras siga caída. Si vuelve, se reevalúa (sin términos formales, es una zona gris de bajo riesgo para uso no comercial). |

### 2.2 Transfermarkt

| Aspecto | Resultado |
|---|---|
| Datos | 🟡 Valores de mercado, plantillas, contratos (fin de contrato), lesiones, historial de traspasos, fecha de nacimiento, alineaciones y minutos por partido. Cubre hasta categorías bajas, aunque con menos detalle cuanto más abajo. |
| Acceso | ✅ El acceso automatizado desde esta sesión está bloqueado (la herramienta de lectura web no puede conectar con sus dominios). |
| `robots.txt` | ✅ Enlaza `license.xml`, una licencia RSL que dice `<prohibits type="usage">ai-all</prohibits>`: prohíbe cualquier uso de su contenido para IA. Además bloquea por nombre una larga lista de bots de IA y de SEO. |
| Términos | 🟡 Según un blog de terceros, la sección 11.1 de sus condiciones prohíbe acceder o copiar contenido con bots, spiders, screen scraping u otros procesos automatizados. **No leído directamente.** |
| Otras notas | Los valores de mercado son estimaciones propias de su comunidad; los perfiles incluyen datos personales. |
| Veredicto | 🔴 **No usar con extracción automatizada.** El proyecto es justamente un uso "de IA" (búsqueda por similitud, LLM), así que la licencia RSL le afecta de lleno. Alternativas en la sección 4. |

### 2.3 StatsBomb Open Data

| Aspecto | Resultado |
|---|---|
| Acceso | ✅ JSON en GitHub (`statsbomb/open-data`): eventos, alineaciones y, en algunos partidos, datos 360. |
| LaLiga | ✅ **2015/16 completa** (380 partidos, 20 equipos). Del resto de temporadas (2004/05–2020/21) solo hay partidos del Barça; por ejemplo, 2018/19 tiene 34 partidos y 2020/21, 35. Hay xG por tiro. |
| Segunda | ✅ No hay. |
| Licencia | ✅ Leída entera (*User Agreement*, versión del 8 de septiembre de 2023): <br>• Uso para análisis e investigación; **las conclusiones se pueden publicar**. <br>• **No se pueden redistribuir los datos** a terceros (1.2.1) ni explotarlos comercialmente, tampoco los análisis derivados (1.2.2). <br>• **Hay que acreditar cualquier publicación con el logo de StatsBomb** (1.4). <br>• Piden registrarse con nombre y email en su web (2.2). |
| Veredicto | 🟢 **Usable**, pero limitada: sirve para experimentos didácticos (por ejemplo, xG frente a goles en LaLiga 2015/16, o un vídeo sobre xG) y como banco de pruebas del modelo de eventos. **No sirve como fuente principal.** Atención: si los vídeos se monetizan, la cláusula 1.2.2 (nada de explotación comercial de los análisis) es una zona gris. |

### 2.4 FBref

| Aspecto | Resultado |
|---|---|
| Estado | 🟡 Perdió xG, pases progresivos, acciones de creación de tiro, etc. el 20 de enero de 2026, cuando Opta (Stats Perform) cortó el acuerdo y exigió borrar los datos. Mantiene resultados y estadísticas básicas. |
| Acceso | ✅ Su `robots.txt` devuelve 403 a peticiones automáticas. |
| Veredicto | ⚪ **Descartada** para estadísticas avanzadas. Para datos básicos hay alternativas mejores (football-data.co.uk, actas de la RFEF). Queda confirmado lo que ya decía el plan. |

### 2.5 football-data.co.uk

| Aspecto | Resultado |
|---|---|
| Acceso | ✅ CSV directos por temporada: `https://www.football-data.co.uk/mmz4281/{AAAA}/SP1.csv` (LaLiga) y `SP2.csv` (Segunda). Se descargó `2526/SP2.csv`: 462 partidos, la temporada completa (22 equipos × 21). |
| Columnas | ✅ Fecha y hora, equipos, goles al descanso y finales, tiros y tiros a puerta, faltas, córners, amarillas y rojas, y cuotas 1X2, más/menos 2,5 goles y hándicap asiático de varias casas (Bet365, Pinnacle, Betfair Exchange…), **con columnas de cierre** (`PSCH`, `PSCD`, `PSCA`, `AvgCH`…). |
| Datos por jugador | ✅ No tiene. |
| Condiciones de uso | ✅ No tiene página de términos, solo un aviso de responsabilidad (`disclaimer.php`): no garantizan que los datos sean correctos y no se responsabilizan de pérdidas en apuestas. Nada prohíbe descargar ni usar los CSV. Uso respetuoso: cada temporada cerrada se descarga una sola vez, con pausas entre peticiones, y los CSV no se suben al repo. |
| Cobertura comprobada (2026-12-02) | ✅ LaLiga: tiros desde 2005/06, cierre de Pinnacle de 2012/13 a 2025/26, cierre medio de todas las casas desde 2019/20. Segunda: cierre de Pinnacle desde 2012/13, tiros desde 2017/18. **2026/27: xG de equipo (`HxG`/`AxG`) en todos los partidos de las dos ligas, pero sin cuotas de Pinnacle.** Segunda 2012/13 tiene 464 filas en vez de 462: son dos filas vacías al final del archivo (2013/14 tiene una), y la limpieza las descarta. |
| Calidad comprobada en la limpieza (2026-12-03) | ✅ Fechas en `dd/mm/yy` hasta 2017/18 y en `dd/mm/yyyy` desde 2018/19. Las cuotas de cierre de Pinnacle **terminan en enero de 2026** (media temporada 2025/26). En 5 de ~12.000 partidos, las cuotas medias tienen un margen imposible (de −27 % a +34 %): son errores de la fuente. Margen medio: Pinnacle 2,7 %, media del mercado 6,1 %. |
| Calidad comprobada al cargar en la base de datos (2026-12-18) | ✅ Las restricciones de Postgres detectaron dos errores más: 2 cuotas de Pinnacle a 0 (Barcelona-Girona, 2025/26; es la forma de la fuente de decir "sin cuota") y 1 fila con más tiros a puerta que tiros (Burgos en Huesca, 2024/25: 7 de 5). La limpieza las trata como datos ausentes y las cuenta. |
| Veredicto | 🟢 **Fuente principal para el simulador v1** (resultados) y para la referencia de las casas de apuestas (cuotas de cierre). Es una descarga de archivos, no scraping. |

### 2.6 Actas de la RFEF

| Aspecto | Resultado |
|---|---|
| Dónde | 🟡 `rfef.es/es/federacion/actas` enlaza a `resultados.rfef.es` (sistema `pnfg`), con listados por jornada para Primera División, Segunda División, Primera Federación (grupos 1-2) y Segunda Federación (grupos 1-5). Histórico desde 2003 en `historicoactas.rfef.es`. |
| Tercera Federación (Aragón) | ❓ No aparece en `rfef.es`. Seguramente la publica la federación territorial. `futbolaragon.com` no se pudo leer (respuesta vacía). |
| Formato y contenido de un acta | ❓ Sin verificar: falta abrir un acta concreta para ver si trae alineaciones, cambios con minuto, goles y tarjetas, y si es HTML o PDF. |
| Aviso legal de `rfef.es` | 🟡 Solo prohíbe reproducir **contenido audiovisual** sin autorización. No dice nada sobre datos, actas ni acceso automatizado. |
| `robots.txt` | ✅ `rfef.es`: no bloquea las rutas de contenido. ❓ `resultados.rfef.es`: sin verificar. 🟡 `futbolaragon.com`: `User-agent: *` / `Disallow: /`, es decir, **prohíbe todo a los rastreadores genéricos**. |
| Protección de datos | ❓ Pendiente. En categorías no profesionales, publicar estadísticas nominales de jugadores en vídeos requiere un análisis RGPD (base legítima, interés público, minimización). |
| Veredicto | 🟡 **Prometedora** como fuente oficial de alineaciones y minutos desde Primera División hasta Segunda Federación. Siguiente paso: abrir un acta real. La federación aragonesa, con `Disallow: /`, **no se puede rastrear** sin permiso. |

### 2.7 Otras fuentes de xG revisadas

| Fuente | Resultado |
|---|---|
| FotMob | ✅ (subagente) Sus términos (`tos.txt`, 22 de octubre de 2026) prohíben "the use of automatic services (robots, spiders, etc.)" para la recuperación sistemática o masiva de datos, **sin excepción no comercial**, y la reutilización o redistribución de su contenido. 🔴 No usable. |
| Sofascore | ❓ El cuerpo de sus términos no se pudo leer en dos intentos (la página carga el texto de forma que no llega). 🟡 La documentación de un scraper de terceros cita su FAQ: no licencian acceso a su API "por acuerdos con sus proveedores de datos". Es el mismo patrón que FBref: no son dueños de las estadísticas avanzadas. Aunque hay muchos scrapers comerciales, eso no indica que esté permitido. 🔴 Tratar como no usable salvo que sus términos digan lo contrario. |
| FootyStats | ❓ Responde 403. Parece ofrecer CSV de Segunda con xG, pero no se ha podido verificar si son gratuitos, sus columnas ni sus condiciones. |

### 2.8 Plataformas profesionales: Wyscout, StatsBomb de pago y Opta

| Fuente | Resultado |
|---|---|
| Hudl Wyscout | 🟡 Plataforma de vídeo y datos para clubes. Suscripción anual por niveles (Copper, Mercury, Gold, Diamond). Copper y Mercury se contratan online, con límites de minutos de vídeo al mes; Gold y Diamond, "Request a quote". **No publica precios.** El acceso masivo a datos se vende aparte ("Wyscout Data API"). No se encontró acceso para estudiantes o particulares. Sus condiciones generales no se pudieron leer (el PDF redirige). |
| Hudl StatsBomb (de pago) | 🟡 Eventos detallados (más de 3.400 por partido) en más de 300 competiciones, por API o en archivos. Solo "contacta con ventas"; no se menciona acceso académico ni individual. |
| Opta / Stats Perform | ❓ Su página de precios y licencias responde 403. Es un proveedor para empresas. |

**Veredicto:** 🔴 técnicamente son las mejores fuentes, pero están pensadas para clubes y empresas, con precio a medida, y nada indica que haya una vía para un proyecto personal. Se descartan para el MVP.

### 2.9 APIs de pago al alcance de un particular

| | Sportmonks | API-Football (api-sports) | football-data.org |
|---|---|---|---|
| Verificación | ✅ (subagente: precios, documentación y términos leídos) | 🟡 Su web responde 403 a lecturas automáticas; datos de buscador | ✅ (subagente: precios y cobertura) |
| Precio | Starter **29 €/mes** (24 €/mes en anual), 5 ligas a elegir. Prueba de 14 días con tarjeta. Historial de más de 3 temporadas: 29 € de pago único. | Gratis: 100 peticiones/día, "acceso a toda la API". Pro alrededor de 19 $/mes (dato de terceros). | Gratis: 12 competiciones, sin alineaciones. "Deep Data" desde 29 €/mes (alineaciones, cambios, goleadores, tarjetas). Estadísticas de equipo: +15 €/mes. Cuotas: +15 €/mes. |
| LaLiga / Segunda | ✅ Las dos (IDs 564 y 567) | 🟡 Sin confirmar | LaLiga sí; Segunda aparece en la tabla, pero sin confirmar en qué plan |
| xG | ✅ Add-on (xG Basic): de equipo por partido, y xG/xGoT por jugador. **Solo desde 2024/25** y "sin garantía". Precio contradictorio entre páginas (de 15 a 19 €/mes). | ❓ Sin confirmar | ❌ No |
| Lesiones | ✅ Incluidas ("sidelined") | ❓ Sin confirmar | ❌ No |
| Valor de mercado | ❌ No encontrado (sí traspasos) | ❓ | ❌ |
| Fecha de nacimiento | ✅ `date_of_birth` | ❓ | ❓ |
| Minutos por jugador | 🟡 Cambios con su minuto en los eventos; campo de minutos sin confirmar | ❓ | 🟡 Alineaciones y cambios en Deep Data |
| **Licencia** | ✅ **Muy restrictiva.** Art. 6.2: prohibida la "reproduction, transfer, distribution, or storage" de los datos sin consentimiento escrito. Art. 6.3: solo uso "personal and non-commercial", y la "publication" de sus materiales necesita consentimiento previo por escrito. | ❓ No leída | ❓ No leída |

**Lectura de Sportmonks:** pagar **no da derecho** a guardar los datos en nuestra base de datos ni a publicarlos en vídeos. Las dos cosas necesitan consentimiento escrito. Es la lección general de esta sección: con estas APIs se paga por *acceder*, no por *publicar*.

### 2.10 Proveedores para después del MVP: Opta y STATSCORE (2026-12-03)

Revisados como posibles fuentes de xG, lesiones y estadísticas avanzadas de jugador una vez terminado el MVP.

| | Opta (Stats Perform) | STATSCORE SportsAPI |
|---|---|---|
| Empresa | Stats Perform, Londres | STATSCORE sp. z o.o., Katowice (Polonia). Su política de privacidad menciona servidores de LSports. ✅ |
| Clientes | ✅ Sus FAQ de precios: productos pensados "for organisations rather than individual use". Dicen trabajar con startups y organizaciones pequeñas. | 🟡 Casas de apuestas y medios (resumen de su página de producto). |
| Cobertura | 🟡 Proveedor de referencia de eventos y xG (por eso FBref perdió esas métricas en 2026). Licencia por competición, país o nivel de datos ✅. Cobertura de Segunda y RFEF no comprobada. | Más de 1.000 ligas de fútbol, en cuatro niveles ✅: **STARTER** (calendario, resultados, clasificación), **EDGE** (alineaciones, goleadores, estadísticas básicas de jugador), **ELITE** (detalle del partido, formaciones, árbitro), **LEGEND** (xG, lesiones y sanciones, traspasos, valoraciones, alineaciones previstas, acciones defensivas). LaLiga aparece en LEGEND. |
| Histórico | ❓ | ❓ La lista de cobertura se llama "2026_27"; puede que solo sea la temporada actual. |
| Precio | ❓ No publicado; presupuesto a medida. Un competidor (Sportmonks) lo sitúa desde ~250 €/mes 🟡. | ❓ "No hay lista de precios" a propósito. Una de sus páginas habla de "desde 1.000 €" 🟡 (resumen de buscador, sin verificar). |
| Prueba gratis | ❌ No mencionada. | 🟡 Su política de privacidad menciona una "FREE TRIAL delivery", sin condiciones. |
| Licencia | 🟡 Contrato marco con "Work Orders" que fijan lo licenciado y su uso; prohíbe redistribuir. El anexo de Opta Graphics prohíbe dar acceso a terceros, sublicenciar y quitar avisos de propiedad. No hay términos públicos para un uso como el nuestro. | ❓ No se encontraron términos públicos sobre guardar, publicar o atribución. |
| Contacto | Formulario en `statsperform.com/contact`. | Formulario de ventas en `statscore.com/contact`; correo `cst@statscore.com` (citado en su blog). |

**Veredicto:** 🔴 para el MVP, 🟡 para después. Las dos venden a empresas, con precio a medida, y lo que se puede publicar lo fija un contrato, no unos términos públicos: el mismo problema que Sportmonks, pero más caro. STATSCORE es la que más merece un correo, porque su nivel LEGEND trae justo lo que nos falta (xG, lesiones, traspasos) y menciona una prueba gratuita. Opta deja claro en su web que no está pensada para particulares.

**Siguiente paso:** correo a STATSCORE (sección 5, punto 10) preguntando por uso personal hoy (vídeos de resultados derivados) y un posible uso comercial con clubes más adelante, precio de cada etapa, prueba gratuita, histórico y permiso para guardar los datos.

---

## 3. Qué fuente cubre qué dato (hoy)

| Dato | LaLiga | Segunda | 1ª/2ª RFEF | 3ª RFEF (Aragón) |
|---|---|---|---|---|
| Resultados y calendario | 🟢 football-data | 🟢 football-data | 🟡 actas RFEF | ❓ |
| Cuotas de cierre | 🟢 football-data | 🟢 football-data | — | — |
| Tiros y córners de equipo | 🟢 football-data | 🟢 football-data | — | — |
| Alineaciones, cambios y minutos | 🟡 actas RFEF | 🟡 actas RFEF | 🟡 actas RFEF | ❓ |
| Goles y tarjetas por jugador | 🟡 actas RFEF | 🟡 actas RFEF | 🟡 actas RFEF | ❓ |
| xG por partido o jugador | 🔴 nada utilizable (solo StatsBomb 2015/16) | 🔴 | 🔴 | 🔴 |
| Eventos detallados | 🟢 StatsBomb (2015/16 y Barça) | — | — | — |
| Valor de mercado, contratos, lesiones | 🔴 Transfermarkt (no automatizable) | 🔴 | 🔴 | 🔴 |
| Fecha de nacimiento | 🔴 Transfermarkt / ❓ actas | ❓ | ❓ | ❓ |

---

## 4. Recomendación

### 4.1 Reordenar la Fase 1 en torno a lo que sí existe

- **1a · Partidos y resultados de LaLiga y Segunda** con football-data.co.uk: varias temporadas, con cuotas de cierre. Esto **desbloquea entero el simulador v1** (Fase 2), que solo necesita resultados y cuotas.
- **1b · Jugadores y minutos** con las actas de la RFEF (si el formato lo permite): alineaciones, cambios, goles y tarjetas. Aquí entra la resolución de entidades de verdad: nombres de jugadores y equipos entre las actas y football-data.
- **1c · Valores de mercado, contratos y lesiones**: bloqueado por Transfermarkt. Pendiente de una de las opciones de 4.3.

### 4.2 El simulador v1 empieza con goles, no con xG

El modelo original de Dixon-Coles (1997) se entrenaba con **goles**, así que el simulador v1 funciona sin xG. El plan ya dice "medir antes de complicar": el xG pasa a ser una mejora *opcional* que entra solo si aparece una fuente y mejora el backtest. Los tiros y tiros a puerta de football-data se pueden probar como señal intermedia, porque también se miden en el backtest.

### 4.3 Opciones para valores de mercado, lesiones y xG (decisión pendiente)

Lo que dice la sección 2.9: **ninguna API asequible da valores de mercado**, que en la práctica solo tiene Transfermarkt. Sportmonks sí da xG (desde 2024/25) y lesiones por unos 45-50 €/mes, pero su licencia exige consentimiento escrito para guardar y publicar los datos.

1. **Pedir consentimiento escrito a Sportmonks** para un uso personal no comercial con publicación en vídeos. Si lo dan, cubre xG (solo 2024/25 en adelante) y lesiones por unos 45-50 €/mes. Si no responden o dicen que no, se descarta.
2. **Pedir permiso por escrito a Transfermarkt.** Es la única vía para valores de mercado y contratos. Puede no haber respuesta.
3. **Esperar a que Understat vuelva**, solo para el xG de LaLiga. Incierto.
4. **Prescindir del valor de mercado en el MVP** y filtrar por edad, minutos y categoría. Ya está previsto así para las categorías bajas.

**Recomendación:** opción 4 por defecto, y lanzar 1 y 2 en paralelo, porque escribir un correo no cuesta nada. Nada de lo bloqueado impide empezar 1a (football-data) ni el simulador v1 con goles. Si alguna respuesta llega positiva, el patrón adaptador permite añadir la fuente sin tocar el resto.

### 4.4 Tabla de niveles de datos: corrección

Hoy, **ninguna competición llega al nivel "Completo"** (eventos y xG) de forma sostenible: solo LaLiga 2015/16 vía StatsBomb. Propuesta provisional:

| Nivel | Qué es hoy | Competiciones |
|---|---|---|
| Intermedio | Resultados, estadísticas de equipo, cuotas, alineaciones y minutos | LaLiga, Segunda |
| Básico | Actas: minutos, goles, tarjetas | 1ª y 2ª RFEF; 3ª RFEF si aparece fuente |

El modelo de datos mantiene los tres niveles, para cuando aparezca una fuente de xG.

---

## 5. Pendiente de verificar

| # | Qué | Cómo |
|---|---|---|
| 1 | Formato y contenido de un acta de `resultados.rfef.es` (Primera o Segunda) | Abrir un acta en el navegador |
| 2 | `robots.txt` y condiciones de `resultados.rfef.es` | Navegador |
| 3 | Términos de Transfermarkt (sección 11.1) | Leerlos en el navegador (el acceso automático está bloqueado) |
| 4 | Condiciones de football-data.co.uk | Leer sus notas y condiciones |
| 5 | FootyStats y Sofascore: condiciones y precios | Navegador |
| 6 | Dónde publica la federación aragonesa las actas de 3ª RFEF | Navegador |
| 7 | API-Football: precios, cobertura de Segunda, xG, lesiones y licencia (su web bloquea las lecturas automáticas) | Navegador |
| 8 | Análisis RGPD para datos nominales de no profesionales | Antes de cargar cualquier dato de RFEF |
| 9 | Consentimiento escrito de Sportmonks y de Transfermarkt para guardar y publicar datos | Correo del usuario (opciones 1 y 2 de 4.3) |
| 10 | STATSCORE: precio, prueba gratuita, histórico y permiso para guardar datos y publicar resultados derivados (sección 2.10) | Correo del usuario |

---

## 6. Revisión de una recomendación externa (2026-12-02)

Una recomendación recibida por otra vía proponía este MVP de bajo coste: **API-Football** (vía RapidAPI) para lesiones, alineaciones, cuotas y predicciones; **Sportmonks** (plan gratuito o de 29 €); **worldfootballR / soccerdata** para extraer de FBref métricas avanzadas y de Transfermarkt valores y lesiones; y **StatsBomb Open Data** para gráficos. Revisión punto por punto:

| Afirmación | Valoración |
|---|---|
| "worldfootballR / soccerdata extraen de FBref xG, xA, acciones de creación de tiro y presiones de decenas de ligas" | 🔴 **Desactualizado.** FBref perdió esas métricas en enero de 2026 (sección 2.4). Las librerías solo pueden extraer lo que la web muestra. Además, worldfootballR es un paquete **de R**, no de Python; el equivalente en Python es `soccerdata`. |
| "…y de Transfermarkt valores de mercado y lesiones: datos abiertos" | 🔴 **No son datos abiertos.** Son *scrapers*: extraen la web de Transfermarkt, cuyos términos prohíben el acceso automatizado y cuya licencia RSL prohíbe los usos de IA (sección 2.2). Que una librería lo haga fácil no lo convierte en permitido. Choca con la decisión de CLAUDE.md "solo fuentes cuyas condiciones permitan nuestro uso". |
| "Sportmonks plan gratuito (2 ligas)" | 🟡 El plan gratuito no se pudo confirmar. Hay indicios de que solo cubre ligas como la danesa y la escocesa, **no LaLiga**. Y en cualquier plan, sus términos exigen consentimiento escrito para guardar y publicar datos (sección 2.9). |
| "API-Football: gratis 100 peticiones/día o ~19 $/mes; más de 1.100 ligas, lesiones, alineaciones, estadísticas por jugador, cuotas" | 🟡 **Plausible, pero sin verificar.** Su web bloquea la lectura automática. El buscador confirma el plan gratuito de 100 peticiones/día con "acceso a toda la API". **No se ha leído su licencia**, y es lo que decide si se puede guardar y publicar, igual que con Sportmonks. Es la candidata que más merece verificarse (sección 7). |
| "Usar las predicciones y probabilidades de API-Football para alimentar el Monte Carlo" | 🔴 **Desvirtúa el proyecto.** El simulador tiene que usar *nuestro* modelo. Las probabilidades de terceros sirven como **referencia contra la que medirnos** (Fase 2, paso 6), y para eso ya tenemos las cuotas de cierre de football-data.co.uk. |
| "StatsBomb Open Data para mapas de tiros y pases en los vídeos" | 🟢 Correcto, con las condiciones de la sección 2.3: logo de StatsBomb obligatorio, no redistribuir los datos y nada de explotación comercial de los análisis. Solo LaLiga 2015/16 completa y partidos del Barça. |
| "Lesión: diferencial de puntos y xG del equipo con y sin el jugador en 2 años, y ajustar la fuerza en el Monte Carlo" | 🟡 **Sirve como borrador, no como método.** Es un *on/off split* y tiene tres problemas: (1) **confusión**, porque los partidos sin el jugador no son al azar (rotaciones ante rivales flojos, varias bajas a la vez, cambios de entrenador); (2) **muestra pequeña**, porque 10 partidos sin Rodri dan un diferencial casi todo ruido; (3) **falsa precisión**, porque "del 68 % al 41 %" esconde un intervalo enorme. Es justo lo que corrige la Fase 5: RAPM con prior, nivel de reemplazo y números aleatorios comunes. Como versión 0 vale si se enseña con su incertidumbre. Y sin fuente de xG solo se puede hacer con goles. |
| "No hace falta entrenar una red neuronal para el MVP" | 🟢 De acuerdo. El plan nunca lo propuso: Dixon-Coles, ridge y modelos bayesianos. |
| "Métricas visualmente atractivas (xG, pases progresivos, mapas de calor)" | 🟡 El objetivo es razonable, pero esas métricas necesitan **datos de eventos**, que hoy solo tenemos de StatsBomb (limitado). Lo que se puede enseñar a coste cero son las **simulaciones y probabilidades**, que salen de nuestro modelo y de datos de resultados. |

**Conclusión:** de la recomendación se queda StatsBomb (como ya estaba) y **verificar API-Football**. Se descartan worldfootballR/soccerdata y el plan gratuito de Sportmonks.

## 7. Fuentes del MVP

| Para qué | Fuente | Estado |
|---|---|---|
| Resultados, estadísticas de equipo y cuotas de cierre (1a y Fase 2) | football-data.co.uk | 🟢 Elegida. Pendiente de leer sus condiciones antes de la primera descarga. |
| Gráficos de eventos para vídeos (mapas de tiros), experimentos con xG | StatsBomb Open Data | 🟢 Elegida, con sus condiciones. |
| Jugadores, alineaciones y minutos (1b) | API-Football **o** actas de la RFEF | 🟡 Se decide al llegar a 1b, comparando la licencia y los datos de API-Football con el formato real de las actas. |
| Lesiones, valores y xG (1c) | Ninguna por ahora | 🔴 Bloqueado. API-Football podría cubrir lesiones si su licencia lo permite. |

**Lo que se sabe de API-Football (2026-12-02):**
- ✅ Ya no está en RapidAPI: su ficha devuelve "API not found". Se contrata directamente.
- ✅ Su web y la de API-SPORTS (`api-sports.io`) bloquean la lectura automática con una verificación anti-bots, que tampoco pasa en el navegador integrado.
- 🟡 Según resúmenes de buscador de sus términos: los datos vienen de socios ("partners"); está prohibido revenderlos; y la distribución en apuestas, televisión, fantasy o "cualquier distribución en medios masivos" puede requerir licencias adicionales de los titulares de derechos. **Hay que leer esa cláusula:** decide si publicar en TikTok/YouTube está cubierto.
- 🟡 Otros proyectos que la usan muestran una atribución en cada página; no se ha confirmado si es obligatoria.

**Términos de API-Football leídos** ✅ (texto completo pegado por el usuario; `api-football.com/terms` y `api-sports.io/terms` son idénticos, última actualización 21 de mayo de 2025, ley francesa):

| Tema | Qué dice | Lectura |
|---|---|---|
| Reventa | "it is prohibited to resell this data to third parties… you cannot directly sell the data we provide". Los datos son para crear "applications, websites, fantasy soccer games etc." | 🟢 No nos afecta: no vamos a vender datos. |
| Guardar los datos | No hay ninguna cláusula que lo prohíba. | 🟢 A diferencia de Sportmonks, guardarlos en nuestra base de datos no está prohibido. |
| Atribución | No se exige. | 🟢 |
| Publicar | "We do not provide a 'license' for the use and publication of the data… Any license or permission to publish the data must be requested by the user from the competent authorities." Además, algunos datos pueden tener derechos de terceros (ligas, federaciones) y es responsabilidad del usuario obtener las autorizaciones. | 🟡 **No lo prohíben, pero tampoco lo autorizan:** pasan al usuario la responsabilidad frente a los titulares de derechos (LaLiga, RFEF…). |
| Medios masivos | La distribución en apuestas, televisión, fantasy o "any mass media distribution may require additional licenses from the relevant rights holders". | 🟡 Un canal personal de TikTok o YouTube no parece "televisión" ni "medio masivo" en el sentido habitual, pero el término no está definido. Zona gris. |
| Reclamaciones | Si un titular de derechos (liga, federación) se queja del uso que hace un cliente, pueden suspender la cuenta al momento y sin reembolso. | 🟡 Riesgo asumible para un proyecto personal: el peor caso es perder el acceso. |
| Logos e imágenes | Se entregan solo "for identification and descriptive purposes"; API-Football no tiene derechos sobre ellos y su uso puede requerir licencia de los titulares. | 🔴 **No usar escudos ni fotos de jugadores de la API en los vídeos.** |
| Plan gratuito | Acceso a todos los endpoints, pero "limited in terms of available data", y lo pueden cambiar sin aviso. | ❓ Hay que ver qué temporadas incluye. |
| Pago | En su panel: prepago, sin reembolso. Los términos aún mencionan RapidAPI, pero allí ya no aparece. | Contratar, si hace falta, en `dashboard.api-football.com`. |

**Conclusión:** API-Football es la fuente **más permisiva** de las revisadas: deja guardar, no exige atribución y no prohíbe publicar. Lo que no hace es *concederte* derechos que no tiene: la responsabilidad frente a LaLiga o la RFEF es tuya. Con las reglas de publicación de CLAUDE.md (resultados derivados, nada de datos crudos, ni logos ni fotos) el riesgo es bajo. **Es apta para 1b**, si sus datos lo confirman.

**Verificación pendiente de API-Football** (antes de 1b, con una cuenta gratuita que crea el usuario y su endpoint `leagues`, que devuelve la cobertura por temporada): licencia y términos (guardar datos, publicar en vídeos, atribución, uso comercial), los de RapidAPI si se contrata por ahí, cobertura de Segunda y desde qué temporada, y si da minutos por jugador y partido, lesiones y xG.

---

## Fuentes consultadas

- Understat: respuesta directa de `understat.com` (página de mantenimiento) y el informe de la caída en [solopredict.com/blog/is-understat-down](https://solopredict.com/blog/is-understat-down) y [tommaso-quatraro/schieraxi#756](https://github.com/tommaso-quatraro/schieraxi/issues/756).
- Uso no comercial de Understat (2018, de segunda mano): [ewenme/understatr README](https://github.forks.workers.dev/ewenme/understatr/blob/master/README.Rmd).
- FBref: [Awful Announcing](https://awfulannouncing.com/soccer/sports-reference-pulls-advanced-data-agreement-violation-dispute.html), [The IX](https://www.theixsports.com/the-ix-soccer/fbrefs-loss-advanced-stats-womens-soccer-data-accessibility/).
- StatsBomb: [statsbomb/open-data](https://github.com/statsbomb/open-data) (`competitions.json`, `matches/11/*.json`, `LICENSE.pdf`).
- Transfermarkt: `robots.txt` y `license.xml` (lectura directa); cláusula 11.1 de segunda mano en [hproxy.com](https://hproxy.com/blog/proxies-for-transfermarkt).
- FotMob: `https://www.fotmob.com/tos.txt`.
- football-data.co.uk: `spainm.php` y `mmz4281/2526/SP2.csv` (lectura directa).
- RFEF: `rfef.es/es/federacion/actas`, `rfef.es/es/aviso-legal`, `rfef.es/robots.txt`, `futbolaragon.com/robots.txt`.
- FootyStats (no accesible): [footystats.org/spain/segunda-division/datasets](https://footystats.org/spain/segunda-division/datasets).
- Sofascore: términos no legibles; FAQ citado por terceros en [Apify](https://apify.com/scrapesmith/sofascore-scraper.md).
- Wyscout: [precios de Hudl Wyscout](https://hudl.com/products/wyscout/pricing), [términos de Hudl para España](https://www.hudl.com/legal/suppliers/terms-spain). StatsBomb de pago: [hudl.com/products/statsbomb](https://www.hudl.com/products/statsbomb).
- Sportmonks: [precios](https://www.sportmonks.com/football-api/plans-pricing), [xG](https://www.sportmonks.com/football-api/xg-data/), [términos](https://www.sportmonks.com/terms-of-service/), documentación en `docs.sportmonks.com`.
- API-Football: [precios](https://www.api-football.com/pricing) (no legible de forma automática), [guía de inicio](https://www.api-football.com/news/post/how-to-get-started-with-api-football-the-complete-beginners-guide).
- football-data.org: `football-data.org/pricing` y `/coverage`.
- Opta / Stats Perform: [FAQ de precios y licencias](https://www.statsperform.com/faqs/stats-perform-faqs-pricing-licensing/), [anexo de Opta Graphics](https://www.statsperform.com/legal/opta-graphics-addendum/), [contrato marco (versión china, vía buscador)](https://www.statsperform.com/master-licence-agreement-chinese/), [contacto](https://www.statsperform.com/contact/); estimación de precio de [Sportmonks](https://www.sportmonks.com/football-api/alternatives/opta/).
- STATSCORE: [cobertura de fútbol](https://www.statscore.com/coverage/sportsapi/football/), [SportsAPI](https://www.statscore.com/products/sportsapi), [página para apuestas y medios](https://www.statscore.com/?p=4096), [política de privacidad](https://www.statscore.com/?page_id=2335), [contacto](https://www.statscore.com/contact), [blog con `cst@statscore.com`](https://blog.statscore.com/?p=1649).
