# Pokémon Football Sim — versión estable .NET 2.0.0

Esta rama contiene la primera versión estable C# de Pokémon Football Sim (nombre de rama `v2-dotnet-stable1.0`). Consulta [la documentación de .NET](dotnet/README.md) y [las notas de despliegue y recuperación](dotnet/RELEASE-2.0.0.md). El código y la documentación Python 1.17.0 se conservan íntegros a continuación; para la aplicación Python sigue utilizando `main`.

# Ligas Pokémon — Johto + Kanto + Hoenn + Sinnoh + Teselia + Kalos + Alola + Galar + Paldea (v1.17.0 — Ciclo de vida, recuperación y expansión femenina de Johto)

Aplicación local FastAPI + SQLAlchemy + SQLite. No necesita servicios externos una vez instaladas las dependencias.

## Inicio (Windows / PowerShell)
1. Clona el repositorio privado o descomprime el ZIP de la versión en una carpeta NUEVA.

   `git clone https://github.com/Frank94co/PokemonFootballSim.git` (si tienes acceso al repositorio).
2. Abre PowerShell allí:
```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn api:app --host 127.0.0.1 --port 8000
```
3. Abre http://127.0.0.1:8000/paldea (Paldea), http://127.0.0.1:8000/galar (Galar), http://127.0.0.1:8000/alola (Alola), http://127.0.0.1:8000/kalos (Kalos), http://127.0.0.1:8000/teselia (Teselia), http://127.0.0.1:8000/sinnoh (Sinnoh), http://127.0.0.1:8000/hoenn (Hoenn), http://127.0.0.1:8000/kanto (Kanto) o http://127.0.0.1:8000/ (Johto).
4. Pulsa «Inicializar federación» en cada región que todavía no tenga datos.

Linux:
```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m uvicorn api:app --host 127.0.0.1 --port 8000
```

## Base de datos existente
Por defecto, se crea football_league.db en el directorio de ejecución. Para probar una base anterior de Johto/Kanto/Hoenn/Sinnoh, **cierra la aplicación original y copia** la BD en la carpeta nueva ANTES de iniciar esta versión. No trabajes sobre la única copia. El arranque crea las tablas nuevas y agrega columnas opcionales en SQLite, sin borrar registros. No se necesita reinicializar las federaciones existentes. Inicializa únicamente las federaciones que aún no estén inicializadas (Alola si vienes de v1.5). También se admite la variable FOOTBALL_DB_URL (SQLite); no se ha probado una migración PostgreSQL. No uses scripts de demos antiguos que eliminan la BD.
Los equipos antiguos de Johto tienen club_id nulo: la nueva estructura institucional se aplica a Kanto, Hoenn, Sinnoh, Teselia y Kalos; normalizar el historial de Johto requerirá un paso de datos separado.

## Kanto
- 554 equipos masculinos: 6 divisiones, con 1, 1, 2, 5, 10 y 20 grupos.
- 44 femeninos: 3 divisiones, 1, 1 y 2 grupos.
- 580 instituciones, 12 filiales masculinos, 6 secciones femeninas dentro de instituciones masculinas.
- 14.950 jugadores ficticios; 7.774 partidos iniciales de liga. Las copas se sortean al simular la temporada.
- Copa masculina: 542 elegibles (los 12 filiales excluidos); 29 equipos elegibles de D1/D2 pasan a ronda de 64. Copa femenina: 44. Localía inferior, final neutral y desempate con prórroga aproximada y penaltis.
- Resolución de ascensos y descensos, promociones a ida/vuelta y reagrupación geográfica prioritaria con cupos fijos; si un grupo excede capacidad se redistribuye.
- Supercopa a partir del año siguiente al de inicio. Doblete: subcampeón de Copa.
- Gestión: simulación por división o todas las divisiones y Copa de la rama seleccionada. Esperar a que termine antes de cerrar temporada. El cierre conserva las plazas, genera calendario y copa de la temporada siguiente.
- No se incluyen todavía fundaciones dinámicas, finanzas, fichajes, expansión automática de la pirámide, mapas, clasificación internacional ni bloqueo de cupos por territorio. Los nombres del catálogo son provisionales.

## Hoenn

| División | Masculina | Femenina |
|---|---|---|
| 1 | 1 × 18 | 1 × 12 |
| 2 | 1 × 18 | 1 × 12 |
| 3 | 3 × 12 | 3 × 10 |
| 4 | 6 × 12 | — |
| 5 | 12 × 12 | — |
| 6 | 18 × 12 | — |

- 504 equipos masculinos y 54 femeninos, 538 instituciones, 14 filiales masculinos y 6 secciones femeninas; 13.950 jugadores y 6.294 partidos iniciales de liga.
- Férrica, Portual y Calagua son los principales polos; Arrecípolis cuenta con Real Arrecípolis y Atlético Salamence (D3 grupo 3, ataque 78, defensa 75 y plantilla reforzada; ascensos no predeterminados).
- D1/D2: dos ascensos y descensos directos; los puestos elegibles siguientes de D2 disputan semifinales y final de ascenso a ida y vuelta, y el ganador enfrenta al equipo de D1 inmediatamente por encima de los descendidos.
- D2/D3: tres descensos directos y tres campeones de grupo ascienden. Los siguientes elegibles de D3 juegan un triangular neutral (puntos, diferencia de gol, goles a favor, rendimiento previo en liga); su vencedor enfrenta al siguiente equipo de D2 a ida y vuelta.
- D3/D4: seis ascensos/descensos; D4/D5: doce; D5/D6: dieciocho (doce últimos y peor penúltimo de cada pareja territorial). Las obligaciones de filiación tienen prioridad y pueden ajustar las plazas deportivas.
- Femenina: intercambio de dos equipos D1/D2 y de tres D2/D3; no hay filiales femeninos.
- Copa masculina de 490 equipos elegibles. 32 de D1/D2 entran en ronda de 64; preliminar de 202 partidos y tres rondas clasificatorias. Copa femenina de 54. Supercopa masculina y femenina.
- D3: tres macrozonas; D4: seis demarcaciones (Occidental, Septentrional, Central, Meridional, Oriental, Insular); D5: dos grupos por demarcación; D6: tres. La asignación favorece la demarcación y ciudad, pero permite desbordamiento a grupos cercanos si no se pueden conservar los cupos locales. Los catálogos y la configuración están separados del motor de simulación.
- Consulta los resultados de las promociones y triangular en la pestaña Movimientos después del cierre anual.

## Sinnoh

| División | Masculina | Femenina |
|---|---|---|
| 1 | 1 × 18 | 1 × 14 |
| 2 | 2 × 16 | 2 × 12 |
| 3 | 4 × 16 | 4 × 10 |
| 4 | 8 × 12 | — |
| 5 | 16 × 12 | — |
| 6 | 32 × 12 | — |

- 786 equipos masculinos, 78 femeninos, 844 instituciones, 15 filiales masculinos, cinco secciones femeninas, 21.600 futbolistas y 9.944 partidos iniciales de liga.
- Primera única; a partir de Segunda los grupos se dividen en Oeste y Este. Cuatro descensos masculinos de Primera y dos ascensos de cada grupo de Segunda. En mujeres, dos descensos y un ascenso por grupo.
- En las divisiones inferiores sube un equipo elegible por grupo. El descenso por arrastre mantiene los cupos fijos de cada vertiente excepto la última división (Sexta masculina y Tercera femenina). Se priorizan los últimos de grupo, luego penúltimos y siguientes, comparando puntos, diferencia de goles y goles por partido. Los filiales forzados tienen prioridad; si es necesario se compensan con ascensos adicionales del mismo lado.
- El motor distribuye los equipos resultantes de la última categoría de cada lado tan uniformemente como sea posible, con calendarios de ida y vuelta y jornadas de descanso si el grupo es impar. No cruza el Monte Corona para llenar plazas. Si a largo plazo no se pueden mantener suficientes equipos elegibles o al menos dos por grupo, el cierre se cancela: no hay todavía expansión/contracción automática del número de grupos.
- Puntaneva: desde Gestión, al cerrar temporada, se puede seleccionar su adscripción del próximo año (Oeste o Este; por defecto se mantiene). La primera rama que cierre fija la adscripción para ambas; si la otra intenta elegir una diferente se rechaza. El mérito deportivo se mide en los grupos de la temporada que termina y se contabiliza el efecto del cambio en el siguiente curso. El histórico se mantiene en TeamSeason.side. Su césped artificial proporciona un 6 % adicional en la tasa de gol esperada del local frente a visitantes de otras ciudades; sin ventaja adicional en sede neutral.
- Copa masculina de 771 participantes iniciales: sólo primeros equipos; los elegibles de D1/D2 entran en la ronda de 128. Copa femenina: 78, 77 encuentros. Sorteo abierto desde las preliminares, localía de categoría inferior y final neutral.
- Supercopa: campeón de liga, campeón y subcampeón de Copa, representante mejor clasificado de Primera de la vertiente opuesta al campeón de Liga que no esté clasificado. Si hay doblete o duplicidad, se completa el cupo con el mejor equipo de Primera no clasificado. Semifinales: campeón Liga vs subcampeón Copa y campeón Copa vs representante territorial (con sustitutos en su plaza). Una final. Alternancia neutral Jubileo (años pares), Corazón (impares). Se usa la adscripción histórica del año clasificatorio.
- SD Blissey, SD Chansey y SD Happiny son el primer equipo, B y C de una misma institución. Se respetan también las demás cadenas evolutivas seleccionadas. Atlético Infernape y Sporting Staraptor arrancan en Tercera con ataque/defensa 79/74 y 77/76, respectivamente, y plantillas reforzadas; no hay ascensos prefijados.
- Catálogo reproducible con generate_sinnoh.py. Los nombres de los clubes no definidos manualmente se generaron mediante combinaciones ficticias de nombres y localidades. Las sedes artificiales se modelan de manera simplificada por ciudad, no como un sistema general de estadios.

## Teselia

| División | Masculina | Femenina |
|---|---|---|
| 1 | 1 × 20 | 1 × 18 |
| 2 | 1 × 20 | 1 × 18 |
| 3 | 4 × 14 | 4 × 12 |
| 4 | 8 × 14 | 8 × 12 |
| 5 | 16 × 14 | 16 × 12 |
| 6 | 32 × 14 | 24 × 12 |

- 880 equipos masculinos, 660 femeninos, 1.444 instituciones activas, 56 filiales (30 masculinos: 20 B y 10 C; 26 femeninos: 18 B y 8 C), 40 secciones femeninas compartidas, 38.500 futbolistas y 19.156 partidos de liga iniciales.
- Las dos primeras divisiones son teselianas; cuatro macrozonas desde Tercera y ocho demarcaciones desde Cuarta. Los grupos respetan preferencia geográfica con capacidad fija y permiten desbordamiento a zonas cercanas. No hay una frontera rígida como en Sinnoh.
- D1/D2: tres descensos directos, dos ascensos directos más ganador del playoff (semifinales ida/vuelta, final neutral única). Los filiales inelegibles ceden la posición al siguiente equipo disponible.
- D2/D3: cuatro ascensos/descensos. D3/D4: ocho. D4/D5: dieciséis. D5/D6: 32 masculinos, 24 femeninos (última de cada grupo y peor penúltima de cada pareja territorial). Sube el mejor equipo elegible de cada grupo inferior. Las obligaciones de filiación pueden modificar las plazas.
- Copa: 850 equipos elegibles masculinos y 634 femeninos; se excluyen todos los filiales. Los equipos de primera y segunda elegibles entran en ronda de 128. 849/633 partidos en las copas iniciales, localía inferior y final neutral.
- Supercopa a cuatro: campeón y subcampeón de Liga, campeón y subcampeón de Copa. Las duplicidades se cubren con los mejores equipos de Primera no clasificados. Dos semifinales y final, sede neutral común para ambas ramas durante el mismo fin de semana de enero.
- Ladrillo: 13:00 en todos los partidos que involucren sus equipos, también de visitante y en Copa. Los restantes partidos teselianos se programan a las 19:00 por defecto; la Supercopa femenina empieza a las 15:00 (salvo restricción de Ladrillo).
- Precedencia de filiación en ambas ramas: si un B o C debe descender por debajo de Sexta desaparece, conserva el historial y es reemplazado por un equipo independiente del mismo territorio y género; su plantilla queda libre.
- Clubes con proyectos especiales: Porcelana FC (masculino dominante, femenino en Segunda), Mayólica Queens y Deportivo Lilligant (potencias femeninas), Aero Club Archeops (ambas ramas D2 y filiales D4), Real Hormigón (D2, histórico), Atlético Emboar y Sporting Vidriera (D3), Atlético Chandelure (D4), CD Concordia (D5), UD Nueva Teja (D6).
- El Real Club Deportivo Teja es una institución inactiva archivada con última división 2 y referencia desde UD Nueva Teja. No se han inventado resultados históricos; la nueva entidad no hereda plazas ni estadísticas. El vínculo está persistido en Club.predecessor_club_id. No se simulan aún deudas, quiebras ni refundaciones dinámicas.
- Catálogo reproducible con generate_teselia.py. Las valoraciones deportivas de los proyectos ambiciosos están reforzadas sin ascensos predeterminados. Los nombres no definidos expresamente son ficticios generados de forma determinista. La organización universitaria se representa por denominación institucional, sin un motor específico de edad, becas o finanzas.

## Reglas compartidas de Kanto, Hoenn, Sinnoh y Teselia

**Desaparición de filiales:** si un filial masculino (o femenino en Teselia) debe descender fuera de Sexta, se desactiva y conserva sus registros históricos. Sus jugadores pasan a ser agentes libres; se admite un club independiente pequeño de la misma ciudad, género y demarcación, con 25 jugadores nuevos. La plaza y los cupos se mantienen y la nueva institución participa en Copa. Si no hay suficientes clubes elegibles para compensar ascensos o surge otro conflicto de filiación, se cancela el cierre sin guardar cambios. Los nombres de las nuevas instituciones se generan una vez; refundación voluntaria y fichajes quedan pendientes. Los equipos B y C pueden compartir institución, nunca categoría con su superior. El motor excluye filiales inelegibles de las plazas de ascenso; los criterios de reasignación son provisionales.

La aplicación es local, sin autenticación ni protección para un despliegue público. Usa un solo proceso Uvicorn. No lances operaciones simultáneas sobre las federaciones. Los sorteos y simulaciones utilizan aleatoriedad, no resultados predeterminados.

## Pruebas
```bash
python -m pip install httpx
python -m unittest -v test_kanto test_descenso_filial
python -m unittest -v test_hoenn
python -m unittest -v test_sinnoh
python -m unittest -v test_sinnoh_arrastre
python -m unittest -v test_teselia
python -m unittest -v test_teselia_filial
```
Ejecuta los comandos en procesos distintos. Las pruebas crean una BD temporal, prueban aislamiento de federaciones y simulan las competiciones. Se eliminan al final.

## Verificación realizada

18 pruebas automatizadas superadas: cuatro de Kanto, cuatro de Hoenn, cinco de Sinnoh y cinco de Teselia (ciclos completos de ambas ramas, copas y supercopas, horario diurno, convivencia de cinco federaciones y desaparición forzada de un filial femenino). Se comprobó una migración aditiva SQLite desde v1.3 preservando un club preexistente. No se ha probado una base histórica real del usuario ni la interfaz en un navegador completo.


## Kalos (v1.5)

- 594 equipos masculinos (A/B: 18; C: 3×14; D: 6×14; E: 12×12; F: 24×12).
- 114 femeninos (A/B: 12; C: 3×10; D: 6×10).
- 669 instituciones activas iniciales, 22 filiales (16 M, 6 F), 686 primeros equipos en ambas ramas.
- 22 poblaciones, seis del anime; nombres franceses para los clubes y topónimos bilingües en el catálogo.
- Étoile d'Illumis, Olympique de Batisques, AS Florges, Stade Aegislash, AS Delphox, JS Mozheim y los proyectos acordados: Étoile Rouge, Cercle Sportif, US Lucario, SC Porygon (Naria), US Nouveau Cromlac'h.
- A masculina: 2 ascensos/descensos directos. Los siguientes tres elegibles de B juegan 4.º–5.º y vencedor–3.º a partido único en casa del mejor clasificado; luego ida y vuelta contra el 16.º de A. B–C: 3; C–D: 6; D–E: 12; E–F: 24. Femenino: 2, 3 y 6 ascensos/descensos.
- Solo B femeninos, nunca C. La desaparición de un filial forzado fuera de la última división conserva el historial y admite un primer equipo local en F masculina o D femenina. Los arrastres tienen prioridad y se compensan con ascensos cuando exceden los cupos normales.
- Copa absoluta: todos los primeros equipos. Preliminares por macrozona con cuotas proporcionales y ajuste de redondeos; A/B entran en el cuadro de 128 masculino o 32 femenino. Sorteo abierto en el cuadro final. Localía del inferior hasta cuartos, semifinales neutrales y final en Illumis (M) / Batisques (F).
- Tres copas territoriales por rama, para D–F masculina y C–D femenina. Finales en sedes rotatorias; no alteran los ascensos. Los filiales quedan excluidos en todas las copas. La interfaz permite consultarlas tras simular la temporada completa.
- Trophée des Champions (Supercopa): campeón de A contra campeón de Copa; subcampeón de A si hay doblete.
- Las agrupaciones conservan cupos fijos y priorizan distrito de origen; los excedentes se reasignan a grupos cercanos cuando es indispensable.
- Los clubes no especificados se generan de forma determinista a partir de nombres franceses. La historia, propiedad de Naria y metas de proyectos aparecen como metadatos; no se simulan presupuestos, cambios de propietario ni un ascenso garantizado.
- API: /api/kalos/*, incluye GET /api/kalos/territorial/{year}?gender=M|F. Página /kalos. Catálogo CSV/JSON y generador generate_kalos.py.

Pruebas de Kalos: python test_kalos.py y python test_kalos_filial.py (ejecutar por separado, así cada suite usa su propia BD). Los tests de federaciones anteriores se conservan.

Validación v1.5: las cinco pruebas nuevas de Kalos superadas (inicialización, ciclo femenino, ciclo masculino, coexistencia con Kanto y desaparición del filial femenino). Se comprobó sintaxis JavaScript con Node. Las pruebas de regresión previas no se volvieron a ejecutar en su totalidad; no se ha ensayado el navegador completo ni la base de datos real del usuario.

## Alola (v1.6)
- 28 equipos (22 M, 6 F), 24 instituciones, sin filiales. Tres asociaciones (Melemele 8, Akala 8, Ula-Ula 6); Poni Seafarers y Æther FC pertenecen administrativamente a Akala. No hay liga de Poni, ascensos ni descensos.
- Cuatro campeonatos con tabla: tres ligas insulares masculinas a ida y vuelta y una liga femenina interinsular a ida y vuelta. Los 28 equipos conservan su asociación en la temporada siguiente.
- Campeonato absoluto M: campeones insulares y campeón absoluto anterior. Si este último gana su isla, se clasifica el subcampeón de esa isla. En el primer año la asociación que recibe la plaza adicional se determina por año % 3 (Melemele, Akala, Ula-Ula), ya que Manalo no pertenece a una liga propia.
- Copa M: tres copas insulares abiertas a todos los equipos de sus respectivas ligas, y fase absoluta de cuatro a partido único, con los mismos criterios de acceso aplicados a los resultados coperos. Copa F: seis equipos, dos exentos de cuartos por sorteo. No hay Supercopa inaugural; las dos supercopas de la temporada siguiente enfrentan campeón absoluto (M) o campeón de liga (F) y de copa, sustituyendo a este por el subcampeón de liga si hay doblete.
- Estadio Manalo como sede neutral de semifinales y finales absolutas masculinas, final femenina y supercopas. Finales locales neutrales en ciudad de cada isla. Las jornadas de liga comienzan el primer sábado de marzo y el calendario alterna copas locales entre semana y fases absolutas en julio/agosto. Se conserva la aproximación del simulador: las ligas se calculan en bloque antes de las copas, aunque sus fechas reflejen el calendario previsto. No se simulan subvenciones, transportes ni economía.
- Doce competiciones maestras, diez temporadas el primer año (no supercopas), doce en los posteriores; 202 partidos la primera temporada y 204 en las siguientes.
- API propia /api/alola/status, /seed, /simulate, /resolve, /season/{year}, /team/{id}, /match/{id}; página /alola con clasificaciones, resultados, goleadores, inscritos, campeones, detalles y cierre de temporada.
- Catálogo CSV y JSON: 24 instituciones y 28 equipos con sedes e inscripción insular separadas. La recuperación de Po y la adscripción de Æther y Poni a Akala son decisiones de diseño.

### Corrección importante del calendario en v1.6
Se corrigió el emparejamiento circular en season_manager.py, seed_johto.py y seed_femenino.py: un equipo podía aparecer dos veces por jornada y omitir otro rival. Los calendarios nuevos tienen exactamente una aparición por jornada (o descanso en grupos impares) y cada rival recibe las mismas visitas y localías. El cambio no altera partidos previamente guardados en tu SQLite, incluso si aún están pendientes. Para temporadas antiguas, conservar una copia antes de considerar una regeneración; no se ejecuta ninguna reparación destructiva automática.

Pruebas nuevas: python test_alola.py (cinco; incluye dos temporadas completas, clasificación del defensor, duplicados, calendario y convivencia con Kanto) y python test_fixtures.py (tres; incluye tamaños pares/impares, dos y cuatro vueltas y Johto masculino/femenino). Ejecutar las suites por separado.

Validación v1.6: 15 pruebas superadas: 5 Alola, 3 calendario, 3 Kanto y 4 Kalos. Se comprobó sintaxis JS de la página de Alola. No se han repetido todas las suites de las restantes federaciones ni se ha probado la base histórica del usuario o la interfaz en navegador completo.

## Galar (v1.7)

Pirámides absolutas sin filiales ni equipos de formación (los equipos de academias quedan fuera del simulador y de todas las copas). 1.592 equipos, 1.575 instituciones. Diez niveles M (20; 24; 24; 24; 24; 2×22; 4×22; 8×20; 16×18; 32×16) y seis F (12; 12; 2×12; 4×12; 8×12; 16×12). Los nombres de las competiciones tienen espíritu británico.

| Frontera masculina | Ascensos directos + promoción | Descensos del nivel superior |
|---|---|---|
| 1–2 y 2–3 | 2 + 1 | 3 |
| 3–4 | 3 + 1 | 4 |
| 4–5 | 1 + 1 | 2 |
| 5–6 | campeón y ganador de promoción por grupo inferior | 4 |
| 6–7, 7–8, 8–9, 9–10 | campeón y ganador de promoción por grupo inferior | 4 por grupo |

Promociones profesionales: cuatro equipos, semifinales a ida y vuelta y final neutral en Puntera. National League y North/South: seis equipos, rondas preliminares 4.º–7.º y 5.º–6.º, semifinales con 2.º y 3.º contra sus respectivos ganadores y final neutral. En categorías regionales, cuatro equipos y partidos únicos en casa del mejor clasificado. Femenino: dos directos de Championship y campeón de cada grupo de los niveles siguientes; dos descensos por grupo. El cierre reasigna grupos de forma territorial, completando cupos fijos con el menor desplazamiento entre índices de grupo preferido.

- FA Cup masculina: 1.208 equipos; los 1.116 de D5–D10 disputan las previas hasta quedar 32; entran los 48 de D3–D4 (primera ronda de 80), segunda de 40; a los 20 supervivientes se suman los 44 de D1–D2 (tercera ronda de 64). FA Cup femenina: 384; los 24 de D1–D2 entran en el cuadro de 64.
- League Cup M (92, D1–D4), League Trophy (48, D3–D4), FA Trophy (316, D5–D8), FA Vase (800, D9–D10). League Cup F (24, D1–D2). A partido único, con localía del equipo de categoría inferior y finales neutrales en Puntera. FA Trophy y FA Vase tienen finales el mismo fin de semana (viernes y domingo).
- Community Shield M/F: campeón de la liga y de la FA Cup anterior; subcampeón liguero si hay doblete. Las ligas juegan los sábados y las copas otros días. Las promociones se disputan en diciembre. Como en el motor previo, la simulación procesa competiciones por bloques, no en orden cronológico estricto.
- El catálogo conserva la crisis de Coalossal Wanderers, la escisión de Motostoke People's, el ascenso del Falinks Athletic, el declive de Circhester Rovers y la investigación abierta de Dragapult City, sin prejuzgar la resolución ni anular títulos automáticamente. El proyecto y las historias son metadatos; no hay sistema financiero ni de sanciones automáticas. Villa Helada dispone de un equipo con césped artificial (dato descriptivo, sin efecto especial en el motor).
- Los equipos no detallados individualmente son generados con nombres de clubes de estilo británico y sedes existentes en la región. La denominación de los distritos y los niveles es ficticia; no se introducen poblaciones nuevas. Catálogo CSV/JSON editable antes de la primera inicialización.
- API: /api/galar/*; página /galar; /api/galar/territorial/{year}?gender=M|F expone las copas adicionales. No requiere cambiar la estructura de la base de datos de v1.6. La inicialización no elimina ni modifica las otras regiones.
- Pruebas: python test_galar.py (inicialización, ciclos completos femenino y masculino, convivencia con Alola, tamaños, copas, calendario y promociones). Ejecutar aparte de las otras suites.

Validación v1.7: cuatro pruebas integrales de Galar superadas (234,753 segundos), incluidas ambas temporadas completas, copas, 210 partidos de promoción masculinos, nuevos grupos, Community Shield y convivencia con Alola. Tres pruebas de calendario superadas. Se comprobaron las rutas de Galar, navegación, nombres de grupo y sintaxis JavaScript de las páginas compartidas, Johto y Alola. No se han repetido todas las suites de las otras regiones ni se ha probado la base histórica del usuario o un navegador completo.

## Paldea (v1.8)

692 equipos activos iniciales, 646 instituciones activas y 25 filiales (16 masculinos y 9 femeninos); además, se conserva la institución desaparecida histórica del CD Cahíz. Nombres consensuados y clubes ficticios restantes generados reproduciblemente. El CD Pawmot es independiente; no existe un FC Honradez ni una escisión del FC Leudal.

| Rama | Niveles | Distribución |
|---|---|---|
| M | 6 | 1×20, 1×22, 2×18, 4×16, 8×16, 16×14 |
| F | 5 | 1×16, 1×14, 2×12, 4×12, 8×12 |

- Primera–Segunda (M): 2 directos y vencedor de promoción de cuatro equipos; descenso de los últimos tres. Por cada grupo inferior en las demás fronteras M, ascienden campeón elegible y ganador de promoción de otros cuatro; los cuatro últimos de cada grupo superior descienden. En Segunda F, campeona elegible y ganadora del playoff de cuatro; en las restantes, campeonas elegibles de cada grupo. Dos descensos por grupo F.
- Las promociones de entrada a Primera son a ida y vuelta, con mejor clasificado en casa en la vuelta y penaltis si hay empate global. El resto de promociones son a partido único en casa del mejor clasificado (decisión de implementación). Las plazas de filiales no elegibles corren a los siguientes. Los arrastres tienen prioridad, con ascensos compensatorios si exceden el cupo normal. El filial que saldría de la última categoría desaparece, conserva historial y libera a sus jugadores; se admite un club independiente de su territorio.
- Equipos B desde Segunda y C (M) desde Primera Federación; C depende del B. Los filiales de cualquier rama quedan vetados en las copas.
- Copa de Paldea (M/F): todos los primeros equipos; D1 y D2 entran en cuadro de 64, junto a los supervivientes de las preliminares. Semifinales M a ida y vuelta; las restantes eliminatorias a partido único con localía de la categoría inferior; final neutral. Copa Federación M/F: primeros equipos de D3–D5, previas en ocho demarcaciones (cuatro plazas por demarcación si hay suficientes inscritos, redistribución si no); cuadro de 32. Final neutral.
- Supercopa M/F: campeón/subcampeón de liga y campeón/subcampeón de Copa; si hay duplicidades, se incorpora el siguiente mejor clasificado liguero hasta cuatro. Semifinales y final neutrales en enero; no existe en el primer curso. Las sedes neutrales rotan entre cuatro ciudades de Paldea.
- La temporada 2025 representa agosto de 2025 a junio de 2026; las ligas D1–D2 comienzan en agosto, las otras en septiembre; las ligas juegan los sábados, las copas en martes/miércoles, Supercopa en jueves, promociones en junio. No hay pausas de vacaciones ni reorganización cronológica del simulador por bloques.
- FC Leudal: corrupción deportiva e institucional, influencia indebida en designaciones arbitrales durante décadas y discurso antimesetario de supuesta influencia federativa del Meseta. No se presuponen sanciones y no se manipulan resultados. Su sección femenina se modela con una brecha de talento elevada (factor continuo de rating aplicado a toda la rama femenina de Paldea, sin marcadores programados). La política de contratación local de Athletic Hozkailu es un metadato, no una regla de mercado (el sistema no simula contratación).
- Ruta /paldea, API /api/paldea/*; la opción Copa Federación usa /api/paldea/territorial/{year}?gender=M|F. Navegación desde todas las regiones. Catálogo CSV/JSON y generador generate_paldea.py. El proyecto no incluye datos históricos de partidos ni trofeos de las entidades antes de la primera temporada, solo contexto narrativo; las simulaciones crean resultados nuevos.
- No se modifica el esquema de datos; guardar copia de la base de versiones previas antes de actualizar. Las simulaciones usan un solo escritor SQLite, por lo que una federación grande puede tardar varios minutos.
- Pruebas: python test_paldea.py y python test_paldea_filial.py (se ejecutan por separado).

Validación v1.8: cuatro pruebas integrales (inicialización, ciclo F, ciclo M y coexistencia con Alola), seguidas de dos pruebas de inicialización y ciclo femenino sobre el motor final con mayor brecha de talento. Una prueba de desaparición administrativa y tres de calendario también superadas. Se verificó la sintaxis Python y JavaScript. No se han repetido todas las suites regionales ni se ha probado el SQLite real del usuario o un navegador completo.

## FIFP — competiciones internacionales (v1.9)

Acceso: http://127.0.0.1:8000/fifp (enlace FIFP en la navegación).
Las nueve federaciones regionales permanecen independientes. Se añade una tabla
de ediciones internacionales, sin modificar resultados ni plantillas domésticas.
Para actualizar desde v1.8, sigue la sección Base de datos existente.

### Clubes

| Competición | Masculina | Femenina |
|---|---:|---:|
| Champions League | 32 | 24 |
| International League | 32 | 24 |
| Conference League | 32 | — |
| Supercopa Mundial | 2 | 2 |

* Arranca en 2026 (o el año seleccionado) una vez cerradas deportivamente las
  ligas y las copas de las nueve federaciones de la campaña precedente.
  La interfaz identifica las federaciones pendientes. No es necesario haber
  ejecutado el cierre administrativo si ya están completos todos los resultados.
* La clasificación es por la liga regional precedente y el campeón de Copa;
  sin filiales y sin doble participación en torneos de una misma edición.
  Alola utiliza su campeonato absoluto e insular. Si es necesario completar
  plazas, se toman los mejores elegibles de las divisiones inferiores.
* Los campeones de Champions e International obtienen plaza en Champions;
  el de Conference, en International. Las plazas están sujetas a los cupos
  regionales; si dos campeones tienen una sola plaza, se reasigna una plaza
  de otra federación, sin variar el número de participantes.
* Cuatro bombos, grupos de cuatro sin clubes de la misma federación.
  Ida y vuelta; clasifican los dos primeros (y los cuatro mejores terceros
  en femenino). Octavos, cuartos, semifinales a ida y vuelta, final neutral.
  No hay regla de gol visitante; empate global resuelto por penaltis.
* Supercopa entre los campeones de Champions e International de la edición
  precedente; no se inventa un partido en el primer año.
* Coeficiente regional móvil de cinco campañas: resultados, bonificaciones
  por fases y ponderación de competición, dividido por participantes. Las
  campañas no simuladas se cubren inicialmente con un coeficiente provisional
  que va desapareciendo. Los clubes reciben puntos para los bombos futuros.

### Selecciones

* Copa Mundial masculina y femenina: nueve selecciones, tres grupos de tres
  en sede neutral, semifinales entre campeones de grupo y mejor segundo,
  final. Cada cuatro años a partir de la primera edición simulada.
* Liga de Naciones masculina y femenina: tres ligas de tres participantes,
  ida y vuelta, ascenso y descenso de un equipo por frontera, cada dos años.
* Convocatorias de 23 jugadores según nacionalidad, género, posición y
  atributos (3 porteros, 8 defensas, 8 medios, 4 delanteros). Requiere
  inicializar las nueve federaciones. La edición conserva la convocatoria.
* Clasificación Elo independiente por género: resultados posteriores al
  punto de partida ficticio, con ponderación por tipo de torneo.
* Palmarés inicial parcial: se cargan solamente los títulos históricos
  concretos establecidos; no se inventan temporadas ni resultados pasados.
  Paldea es la campeona mundial vigente al comienzo en las dos ramas.

### Alcance y pruebas

Los resultados se guardan por edición, rama y año. Una edición existente
se devuelve sin resimularla. La primera edición de cada competición se
puede elegir; las siguientes respetan su periodicidad. No se generan
todavía eventos individuales de los partidos internacionales, conflictos de
calendario global, mercado, lesiones ni envejecimiento de jugadores.
El calendario internacional no modifica el calendario regional.

```bash
python -m unittest test_fifp_engine test_fixtures
python test_fifp.py
```

Las pruebas de integración usan SQLite temporal, los catálogos reales
de las nueve federaciones, y clasificaciones y finales domésticas de
prueba para no simular previamente cada temporada completa.

## v1.9.1 — Centro de partidos y playoffs

- Ficha de partido común para las nueve federaciones: marcador, competición,
  fase, fecha, estadio cuando se conoce, estado y cronología por equipo.
  Incidencias traducidas, dorsales y jugador sustituido cuando constan.
- Nueva pestaña **Playoffs** para Johto y las siete pirámides regionales
  convencionales. Selecciona la temporada que acaba de finalizar (en Paldea,
  el año inicial de la campaña) y la rama masculina/femenina. Filtra por
  división de referencia y abre cada partido pulsando su marcador.
- Las idas y vueltas se agrupan mediante el vínculo persistido entre partidos.
  Se muestran global, ganador y criterio de desempate; una ficha permite
  saltar al otro partido de la serie. El triangular de Hoenn conserva sus
  partidos individuales; su clasificación no se infiere de un desempate
  histórico no registrado.
- Al cerrar una temporada regional, la interfaz abre sus playoffs y mantiene
  seleccionado el año que acaba de concluir. En Alola no hay ascensos ni
  descensos: sus eliminatorias se consultan en cada competición.
- Compatible con bases existentes: no es necesaria una migración ni volver
  a simular. En antiguos playoffs de Johto no se guardaban las incidencias
  individuales; se recuperan los marcadores, pero no se inventan eventos.
  Los nuevos playoffs de Johto sí guardan los eventos.
- Los torneos FIFP mantienen su propia interfaz; no generan eventos
  individuales por ahora.

Prueba de regresión: `python test_match_center.py`. Usa una base temporal
con partidos de prueba de Paldea y Johto, no la base del usuario.

## v1.9.2 — Identidad visual común

La navegación, selector de federación, filtros, tablas, tarjetas, pestañas
y ficha de partido comparten un diseño claro y adaptable a pantallas pequeñas.
Cada federación tiene su propia interpretación cromática, inspirada en la
pareja de juegos de origen:

| Federación | Inspiración | Colores |
|---|---|---|
| Kanto | Rojo y Azul | rojo / azul |
| Johto | Oro y Plata | dorado / plateado |
| Hoenn | Rubí y Zafiro | rubí / zafiro |
| Sinnoh | Diamante y Perla | azul diamante / rosa perla |
| Teselia | Negro y Blanco | grafito / blanco |
| Kalos | X e Y | azul / carmesí |
| Alola | Sol y Luna | naranja solar / índigo |
| Galar | Espada y Escudo | cian / magenta carmesí |
| Paldea | Escarlata y Púrpura | escarlata / violeta |
| FIFP | identidad internacional | azul / blanco |

El selector común y las marcas tipográficas son originales, no logotipos de
los juegos. Johto conserva su motor y sus vistas de datos, pero reemplaza
la antigua barra lateral por filtros superiores; Alola mantiene sus
campeonatos insulares, y FIFP sus controles internacionales. No se cambian
el esquema SQLite ni las reglas de competición. Los estilos y fuentes
del sistema se cargan localmente: ya no se solicitan Google Fonts.

Para actualizar, descomprime el nuevo ZIP y conserva una copia de
`football_league.db`. Reinicia Uvicorn; si el CSS anterior sigue en
caché, recarga la página. Pruebas: `python test_federation_ui.py`.

## v1.9.3 — Copas y procedencia de los rivales

- Las copas regionales, copas adicionales y supercopas muestran el nombre
  de la categoría de local y visitante (en Alola, su campeonato insular).
  Se consulta la inscripción liguera en la temporada del partido, no su
  división actual. Si no existe ese dato histórico, se indica que la
  categoría no está registrada. Se muestra también en la ficha del partido.
- Las rondas se presentan por orden de generación mediante una lista
  ordenada, con las etiquetas que ya existían en las anotaciones internas.
  Se eliminan los prefijos numéricos de ronda o fecha de la presentación.
  En Galar se utiliza el nombre oficial dentro del universo: Galar FA Cup
  o Women's FA Cup. La final queda abierta y diferenciada visualmente,
  con el campeón al principio de la copa. Los resultados y sorteos
  anteriores no se alteran.
- En la FIFP, cada club muestra su federación de procedencia en los
  resultados, las tablas de grupos y el campeón, a partir de los
  participantes archivados de la edición.
- La actualización no requiere migración ni resimular ninguna copa.
  Conserva el archivo football_league.db.
- Prueba adicional: python test_cup_display.py.

## v1.9.4 — Simulación global desde la FIFP

En `/fifp`, seleccionar **Curso doméstico** y pulsar **Simular todo**. La
operación solicita confirmación y corre en segundo plano; el navegador muestra
la fase, la cantidad de etapas finalizadas y el registro. No hace falta mantener
la pestaña abierta mientras el servidor siga ejecutándose.

- Se inicializan las federaciones que no existan y la rama femenina de Johto si
  todavía no se ha creado. Si una federación ya tiene otros cursos, pero no el
  seleccionado, se muestra el error en lugar de rescribir sus datos.
- Se juegan todas las divisiones, copas y supercopas del curso doméstico en ambas
  ramas, incluidos el sistema insular de Alola y las copas adicionales de
  Galar, Kalos y Paldea. En un curso inaugural no hay supercopa doméstica.
- Después se disputan los clubes internacionales FIFP del año siguiente: por
  ejemplo, el curso doméstico 2025 clasifica a la FIFP 2026. Mundiales (cada
  cuatro años) y Liga de Naciones (cada dos) respetan sus ediciones archivadas;
  si no existe ninguna, se inauguran con ese año. Las competiciones anuales
  FIFP no permiten saltar ediciones.
- Se cierran todas las temporadas, incluidos los playoffs de ascenso y descenso,
  y se deja el calendario siguiente listo sin disputarlo. Puntaneva conserva
  su adscripción anterior salvo que ya se haya establecido otra. Se conserva
  la estructura femenina de Johto y el formato insular de Alola.
- Las ediciones y los resultados ya guardados se conservan; puede reintentarse
  el mismo curso si se detiene. Las etapas que no llegaron a guardar la
  transacción se vuelven a ejecutar. No se intenta reconstruir cuadros
  inconsistentes. El estado visual del trabajo está en memoria, no persiste
  tras reiniciar el servidor, pero los resultados confirmados sí.
- Usar una sola instancia de Uvicorn (sin varios workers) sobre la base SQLite.
  El bloqueo de escritura compartido impide ejecutar otra simulación, seed o
  cierre manual mientras se ejecuta la global. Una base grande puede tardar
  bastante; reservar espacio y hacer una copia de seguridad antes de comenzar.

API: `POST /api/fifp/global/simulate` con `{"year":2025,"seed":2026}`, y
`GET /api/fifp/global/status` para consultar el progreso. La semilla se utiliza
en las competiciones internacionales; los simuladores domésticos mantienen su
propio comportamiento aleatorio.

Pruebas: `python -m unittest test_global_simulation` (orden, periodicidad,
bloqueo, recuperación, simulación real de Alola), además de los tests
de FIFP, centro de partidos e interfaz. Las pruebas de módulos que modifican
la URL de base de datos deben ejecutarse en procesos separados.

## v1.9.5 — Clasificaciones y cuadros con identidad gráfica común

Todas las federaciones y la FIFP comparten `league-ui.js` y `federation.css`.
Johto conserva sus funciones propias y su paleta oro/plata, pero utiliza el
mismo componente de clasificación, las mismas etiquetas, los mismos
marcadores de resultados y el mismo diseño para cuadros y campeones.
El resto de regiones conserva sus colores de marca.

Código semántico, idéntico en las nueve regiones:

- Dorado: campeón (o líder provisional con asterisco).
- Azul: Champions League; naranja: International League;
  turquesa: Conference League (solo masculino).
- Verde: ascenso; violeta: playoff de ascenso / clasificación.
- Ámbar: promoción de permanencia; rojo: descenso o pérdida de plaza.
- El asterisco y borde discontinuo identifican una proyección. Las marcas
  son acumulables y tienen texto, sin depender exclusivamente del color.

La clasificación internacional de un curso Y corresponde a la edición Y+1,
con prioridad absoluta a los participantes de la edición archivada.
Si aún no hay edición, se proyectan los cupos con las mismas reglas de
coeficientes, copa regional y campeones internacionales vigentes que el
motor FIFP. Si faltan tablas suficientes (o el campeonato absoluto
masculino de Alola), se informa que está pendiente, en vez de inventar
clasificados. Una proyección no garantiza el cupo.

Antes de cerrar un curso, las marcas de ascenso, descenso y playoff son
zonas deportivas orientativas: los criterios administrativos o territoriales,
las restricciones de filiales y los resultados de promociones pueden
alterarlas. Cuando se cierran los cursos se leen directamente las
inscripciones del siguiente año; las fases de playoffs se leen de los
partidos guardados. Alola no tiene ascensos y descensos: sus participantes
del campeonato absoluto se marcan al quedar inscritos.

La tabla en móvil permite desplazamiento horizontal, manteniendo visibles
posición y equipo. Los cuadros de eliminatorias muestran sus finales
abiertas por defecto. No se modifica ni regenera la base de datos:
los cambios son de lectura/presentación y no alteran los motores de
competición.

Pruebas: `test_table_status`, `test_fifp_engine`, `test_match_center`,
`test_cup_display`, `test_federation_ui`, `test_global_simulation`,
`test_alola` y prueba de inicialización/aislamiento Kanto-Johto. Ejecutar
los módulos con bases temporales en procesos separados. Se verificó
también una Primera de Kanto simulada (cupos proyectados). Los scripts
JavaScript superaron la comprobación de sintaxis y renderizado básico;
la prueba visual en navegador quedó pendiente por falta del ejecutable
Chromium en el entorno.

## v1.9.6 — Reforma de la pirámide masculina de Johto

Actualización incremental: copia estos archivos sobre la instalación 1.9.5 **sin sustituir la base de datos**.
Haz copia de seguridad del archivo SQLite antes de actualizar. La tabla nueva de configuración se crea al arrancar.
La aplicación elige el primer curso masculino sin partidos jugados como comienzo; si el actual ya comenzó,
el inicio se aplaza al siguiente. En el selector lateral de Johto se puede cambiar el inicio antes de disputar
el primer curso de transición. El cierre no permite sobrescribir un curso existente.

| Curso relativo al inicio | D1 | D2 | D3 | D4 | D5 | D6 |
|---|---:|---:|---:|---:|---:|---:|
| Inicio | 10 | 10 | 20 | 30 | 60 | 162 |
| +1 | 12 | 12 | 22 | 30 | 60 | 156 |
| +2 | 14 | 14 | 24 | 30 | 54 | 156 |
| +3 | 16 | 16 | 24 | 30 | 54 | 152 |
| +4 | 18 | 18 | 24 | 30 | 54 | 148 |
| +5 y siguientes | 20 | 20 | 24 | 30 | 54 | 144 |

La estructura definitiva tiene 1, 1, 2, 3, 6 y 9 grupos respectivamente.
D1/D2: ida y vuelta; D3: 33 jornadas y corte 1–6 / 7–12, cinco jornadas adicionales,
con puntos conservados; D4 y D5: cuatro vueltas; D6: dos vueltas.
El curso intermedio de D3 con grupos de 11 tiene cuatro vueltas y 40 partidos por club.
Los grupos de transición de D6 pueden tener tamaños distintos; comparaciones entre grupos por
puntos, diferencia y goles por partido, finalmente identificador estable. Los grupos se reorganizan
por afinidad al grupo anterior; no se inventan coordenadas de las ciudades.
Los playoffs son a dos partidos, con ventaja al mejor clasificado si empatan en el global,
siguiendo el criterio histórico del motor Johto.
Las eliminatorias y marcas de clasificación se reflejan en los cuadros existentes.
La copa y el sistema femenino de Johto se mantienen.

FIFP: la vía liguera parte únicamente de la máxima categoría (Alola conserva su clasificación insular).
Durante la transición de Johto, como máximo el 65% de Primera obtiene plaza por liga.
Copa y campeones internacionales vigentes mantienen sus vías independientes. Vacantes imposibles
se reasignan por coeficientes sin alterar el número de participantes de cada torneo.
Las ediciones internacionales archivadas no se recalculan. Las proyecciones de tablas son provisionales.
La simulación global usa las mismas reglas que la simulación regional.

Pruebas: python -m unittest test_johto_reform.ReformTest test_fifp_engine test_table_status test_fixtures test_match_center

## v1.9.7 — Identidad histórica y filiales de Johto

Actualización incremental sobre 1.9.6. Antes de actualizar, haz una copia de
`football_league.db`. Mantén la base de datos existente y reemplaza los archivos de
la aplicación, incluido `catalogo_historico_johto.json`.

El catálogo contiene las 292 entradas masculinas entregadas por el usuario: localidad,
colores cuando constan, notas, correcciones de nombres, referencias Pokémon, proyectos
y rivalidades. No se inventa un palmarés histórico ni fechas o estadios ausentes.
La pestaña **Clubes de Johto** permite localizar cualquier equipo por nombre, ciudad,
Pokémon o proyecto. La ficha incorpora sus datos, rivales y relaciones entre equipos;
los clásicos y derbis se identifican en el calendario y el detalle de cada partido.

Al iniciar sobre una partida de la semilla original, se asignan claves estables por
orden de creación verificado frente al catálogo original. Se conservan IDs, jugadores,
resultados, temporadas y ediciones FIFP archivadas. Las correcciones de nombres se
reflejan también en las vistas de partidos antiguos que consultan la entidad actual.
Si la lista local no coincide con la semilla original, no se fuerza una migración:
se informa en la consola. En una partida nueva, los tres grandes reciben un suelo de
rating inicial (CA Trigal 91/88; Deportivo Olívico y Sporting Dragonite 87/85).
No se cambian retrospectivamente ratings iniciales de partidas existentes.

16 filiales comparten ficha de institución con sus primeros equipos: 276 clubes
independientes y 292 equipos masculinos inscritos al comienzo. Se interpretan las
referencias CD Gligar y CA Remolino del Excel como CA Gligar y CA Islas Remolino.
No se admiten filiales en nuevas Copas ni por vía internacional. Un cuadro de Copa
sin partidos jugados sustituye a los filiales manteniendo la cantidad de plazas y
preferentemente su categoría; una Copa ya empezada conserva sus participantes.
En los cierres de la reforma, los candidatos no elegibles son saltados en ascensos
y playoffs. La estructura anterior conserva su formato de playoff y aplica las
correcciones administrativas al cierre. Los filiales deben quedar en categoría
inferior al primer equipo. Por descenso administrativo se compensa una vacante con
el mejor candidato elegible de la división inferior. Si un filial debe quedar por
debajo de Sexta se desactiva sin eliminar sus partidos ni jugadores. La primera
vacante real da paso a Lugia FC, de Escarlata, en Sexta. Si se producen más vacantes
se admiten nuevas instituciones con denominaciones provisionales identificables;
nunca se crea un club simplemente para provocar una desaparición.

El desarrollo deportivo actúa una vez por cierre ordinario: Malva genera un nuevo
prospecto de 18 años que sustituye al suplente activo de menor valoración, manteniendo
el registro del jugador anterior. Los clubes con proyecto reciben un incremento
anual moderado en ataque y defensa (+1,2 Radio Trigal; +2 Fauces; +2,5 Corona Dorada)
hasta sus respectivos topes de desarrollo (80, 82, 84), además de una mejora de
overall de medio incremento en los jugadores activos. No existe aún un módulo
económico de presupuestos, transferencias o propiedad: esos incrementos son una
aproximación deportiva, no una garantía de ascenso. El resto de federaciones y el
fútbol femenino permanecen intactos.

Pruebas: `python -m unittest test_johto_catalog test_johto_reform.ReformTest test_fifp_engine test_table_status test_match_center test_global_simulation`.

## v1.9.8 — Generador regional de nombres de futbolistas

Las plantillas masculinas y femeninas, los clubes de sustitución y los nuevos
canteranos de Johto utilizan los repertorios de `player_names.py`. No se necesita
instalar ninguna dependencia adicional.

| Federación | Inspiración de los nombres |
|---|---|
| Kanto, Johto, Hoenn, Sinnoh | Japonesa (transcripción en alfabeto latino) |
| Teselia | Estadounidense |
| Alola | Hawaiana en aproximadamente 80 % de los casos y estadounidense en 20 % |
| Kalos | Francesa |
| Galar | Británica (incluye nombres ingleses, escoceses, galeses y otros) |
| Paldea | Española (también vasca, catalana y gallega; aproximadamente 35 % con dos apellidos) |

Los porcentajes son preferencias creativas, no datos demográficos. El generador
evita homónimos exactos en una misma plantilla; entre equipos sí pueden existir.
La nacionalidad sigue siendo la región ficticia, no el país real de inspiración.
Las estadísticas y los calendarios de una partida existente se conservan.
En una inicialización desde cero las tiradas aleatorias pueden variar respecto a
versiones anteriores incluso con la misma semilla. No cambia el motor deportivo.

### Si ya tienes una partida y quieres cambiar sus nombres antiguos

La actualización normal NO cambia el nombre de ningún jugador existente. Si
prefieres convertir nombres antiguos en tu base actual sin perder resultados,
cierra Uvicorn y copia tu `football_league.db` a la carpeta de esta versión.
Antes de inicializar federaciones nuevas, ejecuta desde el entorno virtual:

```powershell
python migrate_player_names.py
```

Este diagnóstico identifica pares exactos del antiguo repertorio y muestra
cuántos cambiarían por federación y rama, con ejemplos, sin editar la BD.
Si quieres proceder:

```powershell
python migrate_player_names.py --apply
```

Se crea automáticamente una copia SQLite antes de modificar nada. La conversión
es única por base y solo cambia `players.first_name` y `players.last_name`:
no cambia IDs, clubes, habilidades, nacionalidades, marcadores ni eventos.
Los nombres históricos domésticos se mostrarán con el nombre nuevo porque
los eventos consultan el jugador por ID. Los snapshots inmutables ya guardados
por FIFP mantienen el nombre original; las ediciones nuevas tendrán el nombre nuevo.
La detección es heurística: un nombre personalizado que coincida exactamente con
el repertorio antiguo (especialmente en Paldea) también puede resultar convertido.
Los jugadores libres se identifican por nacionalidad y repertorio de rama, si es
inequívoco. No se deben convertir bases nuevas que ya usan los repertorios nuevos.
Para otra ruta SQLite añade `--db "ruta/a/football_league.db"` a ambos comandos.
Esta utilidad es exclusivamente SQLite; no se ejecuta al arrancar la API.

Pruebas específicas: `python -m unittest test_player_names`.

## v1.9.9 — Gestión de clubes, cantera, traspasos y FIFP

### Instalación y compatibilidad
Con el servidor cerrado, copia la base SQLite existente a la carpeta extraída de
la nueva versión previa copia de seguridad. No reinicialices federaciones.
En el arranque se crean cinco tablas nuevas, sin modificar tablas previas.
La gestión empieza en el próximo cierre deportivo; no inventa contabilidad
para temporadas ya cerradas. No requiere nuevas dependencias.

### Gestión de clubes
Acceso desde el menú de las federaciones y desde las fichas de equipos:
`/gestion`. Permite consultar financiación, plantilla activa, cantera,
movimientos y el mercado por federación, rama y año de incorporación.

- Moneda: créditos ficticios. El saldo inicial, TV, taquilla, patrocinio,
  premios según rendimiento liguero, gastos de salarios y operación, coste
  de academia, ingresos por ventas y gastos de compras se registran por equipo
  y curso. Los importes dependen de categoría y región, con un ajuste para
  fútbol femenino de Teselia/Paldea. Corona Dorada tiene un patrocinio superior.
  Los gastos pueden provocar deuda; el equipo con saldo insuficiente no compra.
  Por ahora los filiales y secciones tienen cuentas separadas (no hay
  consolidación institucional, insolvencia, crédito bancario ni financiación
  internacional automática).
- Se asignan fechas de nacimiento ficticias coherentes a futbolistas antiguos
  sin ellas cuando se procesa su primera temporada. Hay progresión anual de
  jóvenes, declive de veteranos, retirada a los 35 años y sustitución por cantera.
  Jóvenes de 15–17 años ingresan en la academia (más en categorías altas y Malva);
  se desarrollan hacia su potencial y a los 18 se evalúa su incorporación.
  El proyecto previo especial de Malva sigue vigente.
- Se registra un mercado automático anual de compras entre primeros equipos
  de la misma federación y género, hasta una compra o venta por equipo.
  Los clubes buscan suplentes de mayor nivel, pagan al vendedor, conservan
  la nacionalidad y el identificador del jugador, liberan una plaza y el vendedor
  repone con un juvenil. Athletic Club Hozkailu no realiza compras externas:
  se abastece de su cantera. No hay aún cesiones, agentes libres negociables,
  contratos multianuales, cláusulas, negociación manual ni traspasos interregionales.
  Se estima salario y valor de mercado sin pretender datos económicos reales.
- El proceso se ejecuta dentro de la transacción de cierre, tras promociones y
  playoffs y antes de disputar el curso próximo, incluyendo el cierre global.
  Una marca única por federación/rama/curso evita la doble contabilidad.
  Si el curso siguiente ya estaba disputándose, no se alteran sus plantillas.
  En Johto femenino se procesa al preparar el siguiente curso si la liga
  anterior está terminada. Los resultados y eventos conservan sus referencias;
  los goleadores de Johto se agrupan ahora por el equipo del evento, no por
  el club actual. Los dorsales históricos domésticos siguen siendo los
  del registro actual del jugador, una limitación del motor anterior.

### FIFP
- Tablas completas por grupo o liga, con PJ, G, E, P, GF, GC, DG, Pts y estados
  de clasificación; diseño de ancho completo y desplazamiento horizontal
  cuando la pantalla es estrecha.
- Pulsa el marcador de cualquier partido para la ficha técnica. Las **nuevas**
  ediciones archivan plantillas, alineaciones, suplentes, goles, tarjetas
  amarillas y sustituciones coherentes con los marcadores; la cronología se
  genera con un RNG independiente (no modifica resultados ni desempates).
  No se simulan estadísticas avanzadas como xG o posesión.
- Pulsa un nombre en la clasificación, partido o lista de participantes para
  consultar su ficha en la edición, resultados, plantilla archivada y acceso
  a gestión actual del club. Selecciones conservan sus convocatorias.
- Las ediciones previas solo muestran datos que realmente se guardaron:
  resultado, fase, fecha, sede registrada, tanda/global cuando corresponda
  y convocatorias nacionales si existían. No se recrean incidencias históricas.
- No se han efectuado pruebas visuales en un teléfono Android físico.

Pruebas: `python -m unittest test_management test_global_simulation test_fifp_engine test_match_center test_player_names`.

## v1.10.0 — Contratos, agentes libres y mercado interregional

### Compatibilidad con v1.9.9
Con el servidor apagado, copia tu base `football_league.db` a la carpeta de la
nueva versión tras conservar una copia de seguridad. Se añaden tres tablas
(`player_contracts`, `free_agents`, `international_market_cycles`) e índices.
No se borran los resultados ni se recalculan ediciones FIFP archivadas.
La primera vez que se cierra un curso con este módulo se crean contratos
para las plantillas existentes. No se inventan acuerdos de cursos cerrados.
Se recuperan bajas antiguas explícitamente registradas por v1.9.9 cuando
se procesa su federación; no se reactivan jugadores retirados ni bajas sin
un registro que permita distinguirlas.

### Contratos y carrera
- Se generan acuerdos de 2 a 4 temporadas (más cortos cerca de los 35 años).
  La fecha final almacenada es exclusiva: 2026–2029 cubre 2026, 2027 y 2028.
- El salario anual queda fijado durante el acuerdo; se contabiliza al cierre
  en vez de recalcularlo a partir de la valoración actual. Los nuevos acuerdos
  consideran nivel, división, federación y rama.
- Se renuevan acuerdos vencidos, salvo que un suplente de bajo rendimiento
  quede libre; como máximo una baja natural de este tipo por equipo y curso.
  Si es posible se incorpora un agente libre de la misma federación, y si
  no se cubre con la cantera. Las ventas y nuevas incorporaciones generan
  un acuerdo nuevo. Se conserva el identificador del jugador y su nacionalidad.
- La rescisión anticipada cuesta el 25 % del salario anual por cada temporada
  pendiente; se registra en gastos de operación y en el importe de la baja.
  Al vencer un contrato o retirarse no se paga rescisión. Los agentes libres
  pueden volver a fichar hasta antes de cumplir 35 años. Los filiales
  desaparecidos liberan sus jugadores al cerrar sus cuentas.
- La ficha del jugador muestra los acuerdos conservados, renovaciones, bajas,
  fichajes y su historial de clubes. Los eventos domésticos conservan el
  identificador y equipo del evento. Las camisetas históricas todavía
  consultan el dorsal actual, una limitación anterior.

### Ventana interregional
- Se ejecuta automáticamente tras los 17 cierres domésticos del botón
  de simulación global (una etapa por rama). También puedes ir a
  `/gestion`, introducir el año de incorporación, elegir la rama y comprobar
  o ejecutar manualmente la ventana. Ejemplo: año de incorporación 2026
  equivale al cierre del curso 2025.
- Para abrirla deben haberse inicializado al menos dos federaciones de esa
  rama, todas deben haber cerrado el mismo curso con gestión económica y
  ninguna puede haber comenzado el siguiente. Se guarda un marcador único
  por rama y curso y no se repite. No se reabre una ventana ya cerrada aunque
  posteriormente se añadan federaciones. La ventana manual devuelve el
  motivo si no se puede ejecutar; la simulación global omite ventanas que
  no sean válidas y las señala en el registro.
- Los compradores pertenecen a las tres primeras categorías y tienen
  saldo suficiente. Pueden firmar agentes libres procedentes de otra región
  o adquirir un suplente de otra federación del mismo nivel o categoría
  inferior, siempre dentro de la misma rama. Masculino y femenino son
  completamente independientes. Solo primeros equipos y una operación
  internacional (compra/venta/fichaje libre) por club en esa ventana.
  No se revenden futbolistas recién adquiridos en el mercado doméstico.
  Los clubes con cinco o más extranjeros no incorporan otro mediante esta
  ventana. Es una regla provisional del simulador, no un límite reglamentario
  universal. Athletic Club Hozkailu sigue sin comprar fuera de su cantera.
- El precio se carga al comprador y se abona al vendedor; se actualizan el
  saldo y el cierre contable del curso. El vendedor cubre el puesto con un
  juvenil. El comprador libera una plaza, pagando rescisión si corresponde.
  Un fichaje libre tiene precio de traspaso cero. Las plantillas mantienen
  sus posiciones y dorsales únicos. No se alteran los marcadores ni las
  plantillas FIFP que ya se disputaron (la FIFP del flujo global antecede
  al mercado).
- No hay cesiones, negociación manual individual, cláusulas de rescisión
  negociadas, quiebras, refundaciones económicas ni cuentas consolidadas
  por institución; se mantienen como siguientes etapas.

### Pantalla de gestión
Se amplían las columnas de salario y último curso contractual, el directorio
de agentes libres, la clasificación de mercados (doméstico, interregional,
libre), y la ficha de carrera al pulsar el nombre en plantilla o mercado.

Pruebas: `python -m unittest test_management test_contract_market test_global_simulation test_descenso_filial test_fifp_engine test_match_center test_player_names`.

## v1.11.0 — Cesiones y economía institucional

Actualización aditiva de SQLite: copiar primero la base de datos existente y conservarla al actualizar los archivos Python/HTML. Al iniciar `api.py` se crean las nuevas tablas y los campos de las cuentas anuales. No se recalculan cursos cerrados ni ediciones FIFP archivadas.

### Cesiones
- Automáticas al cierre doméstico, para el curso siguiente. Jugadores de hasta 23 años, no titulares, cedidos por un equipo de divisiones 1–3 a uno de categoría inferior de la misma federación y rama. Queda un mínimo de dos jugadores de esa posición en el propietario.
- Un movimiento por equipo y curso, sin opción de compra ni tarifa; ambos clubes pagan el 50 % del salario (el propietario asume el redondeo). El contrato permanece en el propietario y debe cubrir también el regreso. La inscripción deportiva, y por tanto las convocatorias, pasa al receptor.
- Se permite una plantilla temporal de 24/26 jugadores. La fuerza de los equipos recibe un ajuste temporal, que se revierte al regresar. El cierre devuelve al jugador antes de gestionar contratos, academia y fichajes; se contabiliza exactamente la parte de salario que correspondió a cada lado.
- No se ceden filiales ni clubes vinculados entre sí, ni al Athletic Club Hozkailu. Los dos equipos con cesión vigente quedan fuera de los traspasos interregionales durante esa ventana, para preservar la inscripción y el contrato.
- Consultar la pestaña Cesiones, la plantilla, la carrera individual y el mercado de Gestión. Las cesiones interregionales, opciones de compra y cesiones de media temporada quedan pendientes.

### Economía institucional
- Las cuentas de cada equipo se mantienen separadas. La revisión institucional reúne secciones masculinas, femeninas y filiales que comparten club. Espera los cierres de todas las ramas participantes de ese año. Si una rama ya cerró un curso posterior, la revisión histórica se registra como diferida y no altera sus cuentas ni saldos actuales. Los saldos de secciones activas y las deudas de secciones retiradas se muestran consolidados.
- Tipos iniciales: asociación de socios por defecto, propiedad privada (Naria/SC Porygon, JS Mozheim y determinados clubes de Galar) y magnates (Corona Dorada). El capital disponible de propietarios es finito; los aportes al equipo se contabilizan de forma explícita. Los nombres y reservas genéricas son supuestos del simulador, no una conclusión sobre corrupción o sanciones deportivas.
- Interés anual ficticio del 5 % sobre saldo inicial negativo (descubierto). Saldo neto negativo: endeudado; dos cierres seguidos: administración económica (bloqueo de compras permanentes y de nuevas cesiones recibidas). La revisión guarda una fotografía del cierre doméstico; el saldo consolidado actual incorpora también las operaciones interregionales posteriores.
- Tras tres cierres negativos consecutivos y deuda de al menos la mitad del presupuesto de referencia, un club independiente de una sola sección, situado en la última división (si esta es segunda o inferior), puede disolverse. Si el nuevo curso ya comenzó, si tiene una cesión vigente o compromisos ajenos a liga/copa, se conserva en administración. Una refundación independiente adquiere una plaza territorial equivalente, con nueva identidad, fundación, plantilla y presupuesto básico. Las deudas, resultados, títulos y contratos pasados se quedan en el club anterior; los jugadores salen al mercado libre cuando corresponde.
- No se automatizan todavía compraventas de propietarios, sanciones por corrupción, descensos administrativos en categorías superiores ni liquidación de instituciones multisección: requieren reglamentos distintos. Las desapariciones administrativas de filiales mantienen su regla anterior.
- En Gestión > Institución: propietario, reserva disponible, situación, deuda neta, secciones, revisión anual y vínculo con el predecesor. En Economía se distinguen aportes e intereses.

Pruebas específicas: `python -m unittest test_institution_loans`. Para ejecutar también contratos, mercado y gestión: `python -m unittest test_institution_loans test_management test_contract_market`.

## v1.12.0 — Economía comercial, asistencia e instalaciones

Actualización aditiva de SQLite. Cierra Uvicorn y conserva una copia de la BD antes de actualizar. El módulo se aplica al próximo cierre, no recontabiliza cursos anteriores. Las partidas antiguas conservan los importes previos (los nuevos conceptos tienen valor cero hasta el primer cierre con esta versión).

- **Reputación y afición:** se inicializan de forma diferenciada según división, rama, tamaño, fuerza del equipo y región. La reputación evoluciona por resultados por partido, ascensos, descensos y premios internacionales; la afición evoluciona gradualmente. No se usan datos reales de población.
- **Aforo y taquilla:** cada sección tiene un aforo estimado, no un catastro físico compartido. Se calculan entradas vendidas utilizando afición, prestigio, rival, derbi, tipo de encuentro y ruido reproducible por partido. La ocupación nunca supera el aforo. En liga ordinaria el local se queda la recaudación; copas y promociones 60/40, neutral 50/50, con redondeo a favor del local. Se registra asistencia en cada partido doméstico terminado al cerrar el curso; no se inventa asistencia de cursos cerrados antes de esta versión.
- **Patrocinio:** contratos de 2–3 temporadas, anualidad fija y bono pactado por ascenso o al menos 2,1 puntos por partido. Empresas ficticias; se distinguen tamaño, reputación y el proyecto Corona Dorada. La permanencia del contrato permite ingresos superiores/inferiores a la división actual hasta vencimiento.
- **Ingresos:** TV diferenciada por referencia de división y desempeño, premios ligueros normalizados por puntos por partido, premio de copas, comercial/merchandising y FIFP. El premio FIFP se contabiliza una sola vez por edición/club, en el cierre doméstico Y para la edición Y+1 conforme al flujo global. Si una edición elegible se simula más tarde, se abona en el siguiente cierre; no se abonan ediciones anteriores a la activación del perfil comercial. Se excluyen las competiciones de selecciones. Los premios y los ingresos internacionales son importes convencionales, no datos reales.
- **Costes:** salarios, operaciones, cantera, compras, intereses, desplazamientos domésticos (tarifa estimada por localía distinta, sin distancias geográficas exactas), mantenimiento y capital de infraestructura. La remuneración mínima nueva baja a 120 créditos para permitir categorías semiprofesionales/amateur; contratos existentes mantienen su salario hasta renegociación, y la división determina la referencia.
- **Infraestructura:** estado del estadio, aforo, instalaciones de entrenamiento y cantera (1–8). Se deteriora el estado del estadio; si hay excedente, después de reservar liquidez, se autoriza como máximo un proyecto anual: renovación, ampliación, entrenamiento o cantera. No se financia inversión con deuda adicional; la administración económica impide proyectos. Entrenamiento y cantera aportan beneficios moderados al crecimiento de jóvenes. No modifica resultados disputados. Las instalaciones son asignaciones simuladas por sección, no estadios físicamente vinculados entre ramas.
- **Gestión > Comercial e instalaciones:** reputación, aficionados, aforo, estado del estadio, niveles, contratos de patrocinio, historial de asistencia e inversiones, ingresos FIFP. La pestaña Economía desglosa los nuevos conceptos y la ficha de un partido muestra espectadores cuando ya se han registrado.
- **Límites:** quedan pendientes el mercado de derechos televisivos negociados, construcción de estadios plurianual, préstamos bancarios con amortización, depósitos, impuestos, valoración patrimonial y presupuestos gestionados manualmente. La aproximación económica de largo plazo requiere calibración con muchas temporadas, y el simulador sigue usando un único escritor SQLite.

Pruebas: `python -m unittest test_commercial_economy test_management test_institution_loans test_contract_market test_match_center`.


## v1.13.0 — Endeudamiento, propiedad y control financiero

Actualización compatible con SQLite 1.12.0: se añaden cuatro tablas y tres columnas a cuentas anuales, con cero en registros existentes. El próximo cierre aplica las reglas nuevas, sin recalcular cierres ni cambiar resultados o inscripciones históricas. Antes de actualizar, cierra Uvicorn y respalda tu BD.

- **Financiación:** préstamos bancarios automáticos de hasta tres años, interés fijo ficticio del 7 % anual sobre el capital pendiente y amortización lineal (principal dividido por tres, redondeado). Se conceden solo a primeros equipos activos con déficit temporal de hasta un cuarto de su presupuesto de referencia, ingresos suficientes, resultado operativo razonable y sin mora, embargo previo o problemas reiterados. Límite por institución: mitad del presupuesto de referencia; no se superpone otro préstamo al mismo equipo. El descubierto anterior sigue devengando 5 % sobre saldo inicial negativo.
- **Cuotas:** se cobran primero intereses pendientes más los del curso, después principal. Si la tesorería no alcanza, se registra lo impagado sin contarlo como pago ni crear dinero. No hay interés compuesto sobre intereses vencidos. Los mercados y proyectos reservan las cuotas previstas; la deuda está separada del resultado operativo y del efectivo. La liquidación conserva créditos impagados como históricos y no los transmite a la refundación.
- **Propiedad:** si un propietario privado o magnate agota su reserva y el club acumula problemas, puede entrar un grupo inversor local ficticio. Solo si la deuda es manejable (hasta dos presupuestos de referencia) y han pasado cinco cursos desde la última compra. El comprador aporta capital finito (reserva inicial de dos presupuestos, aporte inmediato máximo de medio presupuesto); no cambian la identidad, las plantillas, el historial ni el pasivo. No se venden automáticamente instituciones de socios. No se simula precio de las acciones, corrupción deportiva ni negociación de compraventa.
- **Control federativo:** revisión anual consolidada al finalizar todas las ramas de una institución. Advertencia por masa salarial superior al 85 % de ingresos, pérdida operativa superior al 20 % del presupuesto de referencia, tesorería negativa, mora o deuda bancaria superior a un presupuesto. Mora, deuda bancaria superior a un presupuesto o reiteración de advertencias por salarios/pérdidas/caja suponen embargo. Los ingresos incluyen premios, pero no venta de jugadores, aportes ni crédito. Se bloquean nuevas incorporaciones externas (fichajes, agentes libres, nuevas cesiones recibidas), no renovaciones ni cantera; las inversiones comerciales también se restringen. El mercado doméstico utiliza la revisión previa; las cesiones y el interregional consultan la última disponible. Se levanta al superar los incumplimientos en una nueva revisión. No hay sanciones deportivas automáticas ni exclusión FIFP.
- **Insolvencia:** dos cierres consecutivos con caja negativa o mora implican administración; tres y deuda neta suficientemente alta pueden activar la refundación existente, solo en el último escalón y con todas las salvaguardas anteriores (sin cambiar partidos disputados). Las ramas desfasadas no se ajustan retrospectivamente.
- **Interfaz:** Gestión > Crédito y control muestra préstamos, pagos, mora, cambios de dueño y revisiones. El directorio de Control financiero federativo filtra la última revisión por región y estado, consolidando ramas. Economía muestra flujo de caja con desembolsos, amortización e intereses pagados.

Son reglas comunes ficticias, sujetas a posterior calibración y adaptación regional. No se incluyen todavía impuestos, construcción plurianual, depósitos, compraventas manuales, control de corrupción ni simulación de bancos como entidades independientes.

Pruebas: `python -m unittest test_financial_control test_institution_loans test_management test_commercial_economy test_contract_market`.

## v1.14.0 — Laboratorio longitudinal FIFP

En **FIFP → Laboratorio de simulación** se pueden iniciar experimentos desde
2025, sin leer ni modificar la partida principal. El laboratorio usa procesos
Python independientes y bases SQLite nuevas. Cada repetición usa una semilla
consecutiva; el motor conserva sus semillas internas deterministas (mercado,
patrocinios, etc.). Los experimentos regionales incluyen ambas ramas y el
calendario doméstico; los mundiales ejecutan el coordinador global, incluyendo
FIFP y las ventanas interregionales.

- Evolución por rama, región y división: balances, ingresos, costes, salarios,
  traspasos, deuda bancaria, asistencia y aportes.
- Campeones, movimientos de categoría, cantera, mercado, control federativo,
  propiedad, refundaciones y clubes destacados.
- Auditoría de cuentas, partidos pendientes y distribución de taquilla.
- Descarga de JSON completo y CSV económico, también con resultados parciales.

### Uso desde consola (pruebas largas)

```bash
python simulation_lab.py --region ALO --seasons 20 --seed 2026 --runs 3
python simulation_lab.py --region JHT --seasons 50 --seed 2026
python simulation_lab.py --region ALL --seasons 10 --seed 2026 --keep-db
```

Máximo CLI: 50 cursos, 10 repeticiones. Resultados en una carpeta única bajo
`benchmarks/results/`, configurable con `--output`. Las bases son temporales
salvo `--keep-db` (pueden ser grandes); no se elimina historial dentro de una
simulación. `--timeout` (segundos, predeterminado 14400) y `--disk-gb` (12 GiB)
ajustan límites del proceso. Los errores quedan en el informe de consola.

### Si se publica la aplicación

La web limita cada ensayo regional a 20 cursos acumulados y tres
repeticiones, o dos cursos mundiales sin repeticiones; un proceso a la vez por
instancia de servidor, una hora de ejecución y 2 GiB de archivos temporales
por proceso. El límite de almacenamiento se verifica periódicamente, no es
una cuota de sistema operativo. Los informes web temporales se consultan con
un identificador privado y caducan en una hora (máximo ocho trabajos).
Para deshabilitar nuevas pruebas: `FIFP_LAB_ENABLED=0`.
**Antes de abrir al público:** configurar autenticación y límites de peticiones
también para las demás APIs de escritura, cuotas de CPU/memoria/disco a nivel
de contenedor, HTTPS y supervisión. Usar un único worker de Uvicorn para el
laboratorio; la coordinación de concurrencia no se comparte entre procesos.
No es un servicio de cómputo distribuido ni un sistema persistente de trabajos.

## v1.15.0 — Presupuestos dinámicos y equilibrio económico

Actualización aditiva: crea la tabla `season_budgets` y algunos índices SQLite.
No recalcula cierres anteriores ni modifica cláusulas de contratos vigentes.
Cerrar Uvicorn y guardar una copia de la partida antes de actualizar.

- Los presupuestos del próximo curso se calculan a partir de ingresos recurrentes (taquilla, TV, patrocinio y comercial), ajustados a la nueva categoría, costes previsibles, liquidez y servicio de deuda. Premios extraordinarios, ventas, aportes y préstamos no son ingresos recurrentes previstos.
- El objetivo salarial es un límite de planificación, no una orden de rescindir contratos. Las renovaciones e incorporaciones tienen salarios según calidad, edad, rol y presupuesto. Los contratos vigentes, incluso si exceden el objetivo, se respetan; las nuevas compras no pueden empeorar un exceso de compromisos.
- Entre una y tres oportunidades de compra doméstica por club y curso, condicionadas por la reserva y el presupuesto; hasta dos ventas de suplentes, nunca mover dos veces al mismo jugador en esa ventana. Los costes de traspaso responden a la categoría vendedora, con acceso a suplentes de una división superior. Las filiales no compran/venden, Hozkailu mantiene su filosofía y los embargos bloquean nuevas incorporaciones externas.
- Las ventanas interregionales conservan sus límites de participación y respetan el presupuesto restante cuando existe; las cesiones verifican la liquidez, el servicio de deuda y el objetivo salarial. En partidas antiguas sin presupuesto registrado, la ventana interregional preserva el comportamiento previo.
- Los gastos de mantenimiento crecen con instalaciones y aforo, y los proyectos cuestan según su escala física; la inversión puede utilizar excedentes acumulados sin consumir la reserva. La demanda depende de la división y la base de seguidores evoluciona gradualmente (no hay reducción artificial del estadio al descender).
- El crédito de circulante puede concederse a clubes con caja positiva insuficiente tras un shock documentado, o con un déficit transitorio manejable. Se mantienen el interés, amortización, controles, prohibición de financiar filiales y condiciones de solvencia; no es un rescate ilimitado.
- Gestión > Economía incluye el plan del curso siguiente. El laboratorio exporta los nuevos límites, relación caja/ingresos, inversión, mantenimiento, desembolsos y pagos bancarios; distingue traspasos de indemnizaciones en el mercado. El proceso hijo usa UTF-8 también en Windows.
- Índices para el historial y el acceso a cuentas, movimientos, partidos y contratos. La mejora de duración debe medirse en ensayos largos; no se elimina historial.

Estas fórmulas son una primera calibración del universo ficticio, no precios ni regulación del futbol real. Comparar semillas y regiones antes de establecer objetivos de equilibrio a largo plazo. Para repetir la referencia:

```bash
python simulation_lab.py --region JHT --seasons 25 --seed 2026
```

Pruebas: `python -m unittest test_dynamic_budget test_management test_contract_market test_commercial_economy test_financial_control test_institution_loans test_simulation_lab`.

## v1.15.1 — Estabilidad del laboratorio en Windows

La comunicación del laboratorio reintenta las escrituras atómicas si un lector
o Windows bloquea temporalmente el archivo. Un bloqueo persistente del progreso
solo deja una advertencia; el informe de resultados sigue siendo obligatorio
y el último informe válido se preserva. El límite de disco tolera archivos
temporales reemplazados durante el escaneo. No requiere migrar la base de datos.
Los experimentos previos no se reanudan automáticamente; repetir con la misma semilla.

## v1.16.0 — Formaciones y sostenibilidad económica

- Acta doméstica de cada partido nuevo: once titular, banquillo, dorsal, nombre
  y posición registrados antes de simular. Selección por posiciones y fuerza
  entre siete esquemas (4-4-2, 4-3-3, 4-5-1, 3-5-2, 3-4-3, 5-3-2, 5-4-1).
  Si falta una plantilla completa, se muestran los disponibles, sin inventar roles.
  No se reconstruyen alineaciones domésticas de partidos anteriores; las actas
  internacionales ya archivadas conservan su XI. El esquema es descriptivo:
  el modelo de goles sigue usando ataque/defensa del equipo, no tácticas detalladas.
- Visor compartido, con formaciones lado a lado en escritorio y apiladas en móvil.
  Incluye liga, copa, playoffs, supercopas, clubes FIFP y selecciones con acta archivada.
  Los dorsales de los eventos domésticos nuevos se consultan desde el acta.
- Mercados femeninos independientes por región: demanda, aforo de nuevos clubes,
  taquilla, TV, patrocinio nuevo y comercial. Teselia y Paldea conservan su
  referencia fuerte; contratos vigentes y aforos ya construidos no se recortan.
- Gastos operativos y cantera según categoría y nivel de instalaciones;
  mantenimiento/renovación más costosos; imprevistos de operación reproducibles
  (2,5 % de probabilidad por sección/curso, contabilizados dentro de operación).
  Dividendos limitados a propietarios privados solventes, sin deuda ni aportes
  de rescate, con reserva y beneficio; se contabilizan aparte de gastos ordinarios.
- Laboratorio: concentración de caja positiva en los tres equipos con mayor caja
  por categoría, dividendos, imprevistos, censo de inscritos/libres/canteranos,
  edad y nivel medios al inicio del siguiente curso; identificación nominal de
  crisis, controles, cambios de dueño y refundaciones. JSON y pantalla web; CSV
  conserva las filas por categoría y añade los nuevos indicadores monetarios.
- Migración SQLite aditiva (columnas de acta y contabilidad, índices); respalda
  la base con la aplicación detenida. La información de cursos previos no se
  recalcula. Las actas nuevas aumentan el tamaño del historial; no se elimina.
  Los parámetros económicos requieren validar con varias regiones y semillas.

Pruebas: `python -m unittest test_match_lineups test_sustainability test_simulation_lab test_match_center test_fifp_engine`.

Para ejecutar todas las suites, usar `python run_tests.py`: cada módulo se
ejecuta en un proceso separado, porque varias pruebas regionales configuran
su propia base temporal al importar `api`. También admite nombres de módulos
como argumentos. `unittest discover` en un único proceso reutiliza el motor
global y puede intentar acceder a una base temporal ya eliminada.


## v1.17.0 — Ciclo de vida y expansión femenina de Johto

- Los agentes libres pueden abandonar el fútbol desde dos cursos sin contrato; a los seis cursos se retiran de la búsqueda activa. La edad, calidad y tiempo sin equipo modifican las probabilidades. Se mantienen sus identificadores, contratos y movimientos.
- Las vacantes reales intentan contratar agentes libres compatibles por posición, nivel y presupuesto antes de generar un canterano. Se limita la retroalimentación de calidad en las nuevas cohortes y el tamaño de las academias. Conserva el límite deportivo de retirada a los 35 años del motor previo.
- Quinta y categorías inferiores tienen costes de operación y referencias salariales reducidas; los clubes con caja negativa o embargo reducen operación, cantera e inversión. Las renovaciones usan el presupuesto de salario. Una liquidación puede aplazarse un único curso si la deuda está disminuyendo y el resultado operativo es positivo. No se borran deudas ni se introducen rescates ilimitados.
- Johto femenino mantiene los 8 clubes originales; al cierre deportivo completo añade dos clubes tras cada ventana de dos años en el último escalón (hasta 12). Tras cuatro años con capacidad completa puede abrir un escalón de ocho clubes; hasta seis divisiones nacionales en esta primera implementación. Dos ascensos y dos descensos entre divisiones ya existentes. 8 y 10 clubes juegan cuatro vueltas; 12 disputan tres vueltas más el split 6/6.
- Las secciones comparten institución con el masculino, pero no son filiales y mantienen tesorería y plantilla propias. Se exige que la institución matriz esté activa, solvente y tenga recursos para optar a fundar una sección. Cada tanda intenta alternar secciones e independientes; la aportación inicial es capital fundacional externo, no una deducción retroactiva del masculino. La geografía de las fundaciones usa localidades existentes y una preferencia por Malva.
- Copa femenina abierta a todos los inscritos, con exentos hasta potencia de dos y rondas correctamente etiquetadas. Las clasificaciones, selector de divisiones y acceso FIFP respetan los nuevos escalones y el split; las plazas FIFP femeninas no se amplían.
- El laboratorio añade edad y duración del desempleo, agentes libres de larga duración, nuevas secciones/clubes y divisiones. Los nuevos clubes sin partidos no se cuentan en el resumen financiero del curso cerrado.
- Sin migración destructiva ni alteración de calendarios existentes. El crecimiento comienza al siguiente cierre elegible; no se reconstruye el pasado. Para avanzar solo Johto femenino, seleccionar el año siguiente en Inicializar liga femenina después de terminar la liga y copa. El simulador global lo hace automáticamente.
- Calibración aún pendiente con varias semillas y ensayos de 25/50 temporadas. Prueba dirigida: `python run_tests.py test_lifecycle_johto_women test_contract_market test_sustainability test_institution_loans`.
