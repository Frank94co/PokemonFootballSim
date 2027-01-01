# Pokémon Football Sim — 2.0.0 (.NET, primera versión estable)

## Versión estable 1.0 de C# (versión técnica 2.0.0)

Rama `v2-dotnet-stable1.0`, derivada de la beta 0.9 validada, sin cambios en motor, reglas deportivas, formato de partida o esquema SQLite. La rama `main` conserva Python 1.17.0. La numeración de ensamblados continúa la serie .NET 2.0.0 iniciada en las alfas.

- [Notas de la versión estable, despliegue y recuperación](RELEASE-2.0.0.md).
- La aplicación muestra su versión real en el centro de control y en el diagnóstico JSON privado.
- Simulación regional por jornada y ronda; clasificación histórica y filtros FIFP; simulación global completa y archivo histórico.
- Las instrucciones operativas vigentes están en las notas de versión; el historial de alfas que sigue es documentación antigua, no una descripción del estado actual de las pruebas.

## Historial de desarrollo (alfas)

**alpha.12.1 candidata:** centro de control privado, métricas del proceso y volumen SQLite, descarga de copias automáticas, mantenimiento persistente y recuperación explícita tras interrupción. [Guía y ensayo con copia real](DEPLOYMENT-121.md). Sin cambios al motor ni al esquema.

**alpha.12:** despliegue Linux de una sola instancia, opción Cloudflare Tunnel sin puertos web públicos y alternativa Caddy, límites de recursos, backups automáticos con retención, laboratorio público optativo (5 temporadas, aislado en memoria, cookie privada y cuotas), pruebas de producción ampliadas. Mantiene motor y formato de datos de 11.2. Ver [guía de despliegue alpha 12](DEPLOYMENT-12.md). No se publica automáticamente.

**alpha.11.2 candidata:** índices de mercado con retirada inmediata de candidatos, precios precalculados, medición separada de búsqueda/validación, guardado SQLite de sucesores en lotes y compresión transparente de gestión y FIFP. El laboratorio mantiene eventos para disciplina y fatiga, pero no serializa las actas ligueras que descarta. Prueba de equivalencia opcional contra el mercado alpha.11.1, con comparaciones exactas de movimientos, cuentas y auditoría. **Usar copia independiente: alpha.11.1 no lee snapshots de gestión/FIFP comprimidos.** Ver [segunda fase de rendimiento](PERFORMANCE-112.md). Compilación y equivalencia C# pendientes.

**alpha.11.1 candidata:** telemetría por fase de simulación global y laboratorio, descarga de rendimiento, benchmark del codec y diagnóstico de columnas JSON; menor trabajo repetido del mercado interregional y menos índices de plantillas en memoria. Nueva columna nullable de telemetría, sin reconstruir temporadas ni cambiar el formato de actas alpha.11. Ver [guía de rendimiento](PERFORMANCE.md). Compilación .NET y medición real pendientes.

**alpha.11 candidata:** primera fase de optimización: actas SQLite con compresión reversible y lectura transparente del formato antiguo, utilidades de diagnóstico y copia compactada, cierre de temporada sin materializar actas históricas, historial FIFP acotado por competición, menor retención de datos en laboratorio y página de trabajos. Sin cambios de esquema ni reglas. **Conservar una copia de alpha.10: las actas comprimidas solo son compatibles con esta versión y posteriores que soporten el formato.** Ver [guía de optimización](OPTIMIZATION.md). Compilación y validación sobre la base real pendientes.

**alpha.10:** preparación para alojamiento de una sola instancia: modo Local (solo loopback) y Público (HTTPS, administrador mediante cookie y hash), visitantes de solo lectura, laboratorio protegido, antifalsificación, límites de peticiones, exclusión mutua de simulaciones, bloqueo de archivo SQLite entre procesos cooperantes, copias verificadas en línea, health check, Docker Compose con Caddy y volúmenes persistentes. Los pronósticos costosos se reservan al administrador; resultados confirmados siguen visibles. Sin migración de esquema ni cambios al motor de fútbol de alpha.9.1. Ver [guía de despliegue](DEPLOYMENT.md). Compilación, smoke test y Docker pendientes de ejecutar en un entorno con .NET 10 y Docker.

**alpha.9.1:** disciplina y rotación en partidos nuevos: una fecha por cada cinco amarillas de liga o tres de copa/playoffs/FIFP; una fecha por roja directa, sumadas si coinciden. Los registros se separan por competición (división/grupo, cada copa o torneo FIFP), se reinician cada temporada y no se retrotraen a partidos anteriores. Reglas parametrizadas en `DisciplinePolicy` (código, sin editor web). Los sancionados quedan fuera del once y banquillo; si faltan posiciones se recurre a jugadores habilitados fuera de su demarcación con penalización, dotación mínima de siete. El cansancio se mide por encuentros sucesivos dentro de cada competición, no por días reales: el calendario doméstico aún se ejecuta por bloques. La valoración efectiva de las alineaciones incluye la fatiga, sin alterar el nivel de plantilla ni contratos. Las actas nuevas incluyen duración reglamentaria de 90 minutos, autor de asistencia si lo hay y bajas por sanción. Goles/90 solo incluye los goles de partidos con minutos verificables; portería a cero requiere guardameta titular durante los 90 minutos y cero goles encajados. Los premios estadísticos solo se calculan en competición finalizada con cobertura íntegra de nuevas actas; la fórmula de jugador destacado se explica en la vista. Historia de clubes con movimientos confirmados mediante cursos sucesores, clasificaciones y participaciones internacionales. Sin cambios de esquema y sin reescribir resultados; con la misma semilla, las simulaciones nuevas pueden diferir de alpha.9. Pruebas añadidas; compilación pendiente de ejecutar con .NET 10.

**alpha.9:** archivo deportivo de solo lectura: estadísticas de actas por curso, competición, grupo y club (PJ registrados, titularidades, goleadores y tarjetas); estadísticas por torneo FIFP; palmarés regional e internacional y trayectoria doméstica por identidad archivada, incluida la movilidad interregional. No se contabilizan tandas ni autogoles como goles personales. Los archivos incompletos se identifican y no se completan artificialmente. No se modifica el esquema ni el motor de simulación; las sanciones entre encuentros, asistencias y minutos precisos quedan pendientes. Se preservan las temporadas.

**alpha.8.1:** selectores separados de rama y temporada en competiciones regionales y gestión, con conservación del año si existe y selección del último curso de la rama en caso contrario. Sin cambios en la base de datos.

**alpha.8:** crónicas en las fichas domésticas y FIFP, generadas bajo demanda solo con marcador, acta, rivalidades conocidas y contexto disponible (sin API ni almacenaje adicional de texto). Mercado doméstico conserva su algoritmo y recibe auditoría de búsquedas pagadas; el interregional amplía el número de operaciones, posiciones, proyectos y negociación de titulares, con sueldos, reserva, límite de fichajes, embargo, cupo extranjero y contrapartida contable. No obliga a gastar: si los requisitos no se cumplen, no se cierra el trato. En Simulación y laboratorio → Auditoría del mercado se descarga `mercados-*.json` con temporadas de la partida ya archivadas, por rama/región/división, y eventos por comprador/vendedor sin doble conteo; la edad se estima solo si el jugador sigue registrado en ese curso. El informe JSON del laboratorio añade `Market`, del curso sucesor que recibe las incorporaciones. Los rechazos son comprobaciones de candidatos, no ofertas únicas; los diagnósticos nuevos solo existen en cierres/ventanas ejecutados con alpha.8. No hay cambios de esquema SQL ni reapertura automática de ventanas antiguas. Pruebas C# nuevas pendientes de ejecución con SDK.

**alpha.7:** navegación e inicialización regional; Copa de Paldea por categoría y fuerza, emparejando extremos y manteniendo exenciones; acceso Champions prioritario sobre Conference/Copa y corrimiento liguero; cronología de goles, amarillas, rojas, tres sustituciones y tandas reglamentarias (incluidas vueltas con empate global). Las actas nuevas añaden campos JSON opcionales, sin modificar el esquema ni reescribir actas, marcadores, ediciones o cursos terminados. Los resultados anteriores pueden conservar tandas del algoritmo antiguo sin detalle; no se inventa historia. Tarjetas y cambios afectan a la elegibilidad de los protagonistas y lanzadores, no recalculan el marcador ni generan sanciones persistentes. Las competiciones ya archivadas no se reclasifican. Antes de actualizar, cerrar el servidor y guardar copia de SQLite. Pruebas nuevas de regresión pendientes de ejecutar en un SDK disponible.

**alpha.6.3:** la Supercopa Mundial utiliza las plantillas domésticas del curso de referencia, no las plantillas históricas de los campeones. Se puede repetir el global tras un fallo FIFP sin recrear cursos completados.
 
Sexta entrega independiente del simulador en C#. La rama `main` mantiene la aplicación Python 1.17.0; no se modifica ningún archivo Python ni su base de datos. Alpha.6 permite migrar a una nueva base .NET mediante el importador de solo lectura. El catálogo es el mismo del repositorio, no una nueva lista de clubes.

## Alcance de esta entrega

- 9 federaciones y 18 circuitos: 6.880 equipos iniciales, plantillas de 25 jugadores y nombres regionales.
- Temporadas consecutivas: se conservan identificadores, clubes, futbolistas y partidos históricos. El siguiente curso hereda la semilla y las plantillas, y comienza con clasificación a cero y calendario nuevo.
- Reforma de Johto masculina: seis fases (la última estable), 292 equipos, ampliación de Primera/Segunda hasta 20 clubes, promociones, permanencias, grupos de Tercera de 12 equipos con split de 33 + 5 jornadas y equilibrio de localías. Quinta termina con 6 grupos de 9 equipos, cuatro vueltas.
- Movimientos y playoffs de liga basados en los reglamentos Python de Johto, Kanto, Hoenn, Sinnoh, Teselia, Kalos, Galar y Paldea. Alola conserva sus asociaciones y no tiene ascensos; Johto femenino crece desde sus ocho clubes iniciales en oleadas graduales. Sinnoh conserva la adscripción territorial existente de Puntaneva; el selector de cambio de lado queda pendiente.
- Filiales: restricciones de ascenso, descenso administrativo cuando corresponde, disolución en última categoría y nueva admisión independiente; historial de equipos desaparecidos intacto. En Johto, Lugia FC puede nacer únicamente al cubrir una vacante real.
- Copas regionales con entrada escalonada y eliminación; FA Cup, League Cup, League Trophy, FA Trophy y FA Vase de Galar; copas territoriales de Kalos y Copa Federación de Paldea; copas insulares y campeonatos de Alola; supercopas regionales cuando existe un campeón anterior registrado. No se inventan campeones faltantes de alpha.1.
- Web responsive: navegación entre cursos, torneos, rondas, playoffs con ida, vuelta y global; clasificación con ascenso, descenso, playoff y disolución confirmados tras el cierre.
- Motor reproducible por semilla, fichas de partido, onces y suplentes, goles, clasificaciones, sede neutral como regla del motor, SQLite con EF Core y CLI.

- FIFP: Champions, International y Conference masculinas; Champions e International femeninas; coeficientes móviles, fases de grupos y eliminatorias, Supercopa internacional, Mundial y Liga de Naciones independientes. Fichas, formaciones, plantillas y procedencia regional. Clasificación doméstica con etiquetas de acceso confirmado una vez archivada la edición FIFP.
- Corrección Razor en las categorías visibles en Copa y playoffs (D1, D2, etc.) y en los indicadores de movilidad.

- Gestión automática en cada cierre: cuentas por sección, ingresos de taquilla, TV, patrocinio, comercialización, premios domésticos e internacionales, salarios, operaciones, instalaciones, viajes, cantera, indemnizaciones, deuda e intereses. Planes de gasto ligados a ingresos recurrentes y tesorería; préstamos bancarios limitados, aportes de propietarios conocidos y dividendos condicionados.
- Contratos plurianuales, renovaciones, agentes libres, envejecimiento, retiros, cantera, fichajes domésticos y cesiones de un curso. El registro deportivo y el propietario contractual se mantienen separados; la cesión retorna al cierre.
- Clubes solventes, vulnerables e intervenidos; embargo de nuevos fichajes externos a las secciones con problemas. Refundaciones en última categoría ante insolvencia persistente de una institución sin otras secciones conocidas; no se borran deuda histórica ni partidos.
- Johto femenino: se agregan dos clubes cada dos años hasta llegar a 12; cuatro años después se abre una división de ocho (máximo seis niveles). Se alternan secciones masculinas solventes e independientes cuando existen candidatas; sin filiales. Dos ascensos y dos descensos por frontera. Las divisiones de 12 juegan 33+5 jornadas y las demás cuatro vueltas.
- Premios FIFP al primer cierre elegible tras la final internacional, una sola vez por edición y circuito. La creación de una temporada no cambia los balances ni plantillas anteriores.

- Simulación global desde la FIFP: prepara y termina las 18 ramas, ejecuta el calendario internacional debido, prepara los sucesores y abre tres ventanas coordinadas. Cada paso guarda su trabajo; una repetición reutiliza lo existente incluso si se elige otra semilla. Si falta un curso intermedio, no se inventa ni se reemplaza.
- Laboratorio web regional aislado, 1–50 temporadas por repetición, 1–4 semillas consecutivas. Motor en memoria, informes parciales persistentes, descarga JSON/CSV, seguimiento y cancelación entre pasos. La partida no recibe clubes, saldos, jugadores ni resultados del laboratorio.
- Mercado interregional de clubes principales (compradores de D1–D3), agentes libres y traspasos con indemnizaciones, presupuestos, tope de extranjeros y sustitución del vendedor mediante cantera. Una ventana por rama y año, sólo si los nueve cursos siguientes están preparados y sin partidos jugados. Una única transacción abarca registros, contratos, cuentas y ventana.
- Nacionalidad estable: el futbolista conserva su federación de origen al mudarse. Selecciones convocadas por nacionalidad de todas las ligas domésticas disponibles; los identificadores anteriores permiten inferir el origen si no existe columna poblada. No se reescriben fichas antiguas.
- Revisión institucional de secciones que comparten identificador real, apoyo interno limitado por reservas y deuda, y consulta consolidada de saldos/deudas. Los aportes internos no se cuentan como ingreso operativo ni crean dinero. Se realiza una vez y sólo si los 18 cursos siguientes están preparados.

### Limitaciones

No hay paridad total con Python todavía: no se simulan fechas/horarios concretos en las ligas domésticas, estadios ni prórrogas (desempate directo por penaltis); algunas reglas territoriales y orden de los sorteos son aproximados, no rigen aún asignaciones temporales de Puntaneva. La gestión es una primera adaptación de Python, no una réplica exacta: el presupuesto es por sección y no hay propietario/reserva bancaria común, cambio de dueño, contratos comerciales plurianuales, estadios detallados, compraventa de instituciones ni atrasos bancarios con calendario de amortización. La consolidación se limita a consulta y apoyo de liquidez, no incluye absorción automática de todas las deudas ni sanciones institucionales conjuntas. Los nombres de canteranos de Alola usan el repertorio regional hawaiano; la nacionalidad de registros anteriores se infiere por su ID de origen. El laboratorio es regional, no simula el mundo completo ni los mercados internacionales en cada prueba; si se prueba Johto femenino aislado, las nuevas instituciones son independientes. El importador Python sigue pendiente. La FIFP requiere los nueve cursos completos de la rama correspondiente del año anterior, con sus copas nacionales para clubes. No se importan palmarés internacionales históricos; las convocatorias nuevas usan nacionalidad, no la ubicación del equipo. SQL Server está configurado pero no validado con un servidor real. La cola persistente está pensada para una sola instancia local del servidor. No publicar sin autenticación/autorización, cuotas, aislamiento por usuario, protección contra abuso y backups; las ejecuciones globales acumulan grandes archivos SQLite. La cancelación se aplica entre pasos, no a mitad de la escritura de una temporada. 

## Arquitectura

| Proyecto | Función |
| --- | --- |
| Domain | Entidades de cursos, clubes, jugadores, partidos y tablas |
| Engine | Calendario, PRNG estable, motor del partido y clasificación |
| Application | Catálogos, creación de cursos y coordinación del motor |
| Infrastructure | EF Core, SQLite, SQL Server, repositorio |
| Web | ASP.NET Core Razor Pages |
| Worker | Simulación desde la consola (misma BD que Web) |
| Engine.Tests | Pruebas ejecutables, sin framework de pruebas externo |

## Conservar las dos versiones en Windows

Instala el SDK de .NET 10 desde https://dotnet.microsoft.com/download/dotnet/10.0. Visual Studio 2026: carga de trabajo ASP.NET y desarrollo web. Comprueba `dotnet --list-sdks`.

Desde PowerShell, en el proyecto Python **actual**:

```powershell
cd C:\Users\USUARIO\PokemonFootballSim
git status
git branch --show-current
git fetch origin
git worktree list
```

Deja el directorio original en `main`. Si hay cambios locales, **no los descartes**: guarda tu trabajo antes de cambiar de rama. Si ya estás en main, no hace falta cambiar nada; el siguiente comando no modifica los archivos locales de esa rama.

Si no tienes una rama local llamada v2-dotnet:

```powershell
git worktree add -b v2-dotnet ..\PokemonFootballSim-dotnet origin/v2-dotnet
```

Si la rama local existe, pero no está abierta en otro worktree:

```powershell
git worktree add ..\PokemonFootballSim-dotnet v2-dotnet
cd ..\PokemonFootballSim-dotnet
git branch --set-upstream-to=origin/v2-dotnet v2-dotnet
git pull --ff-only
```

Si la carpeta de destino ya existe o hay otro worktree asignado a la rama, revisa `git worktree list` antes de continuar. No ejecutes ambos comandos de creación.

Tendrás:
- `PokemonFootballSim`: Python, main, tu venv y partidas existentes.
- `PokemonFootballSim-dotnet`: v2-dotnet, conserva los catálogos Python como datos de entrada, código C# bajo dotnet.

## Arrancar C#

```powershell
cd C:\Users\USUARIO\PokemonFootballSim-dotnet\dotnet
dotnet restore
dotnet build
dotnet run --project tests/Engine.Tests
dotnet run --project src/Web -- --urls http://localhost:5080
```

Abre http://localhost:5080. En Visual Studio abre `PokemonFootballSim.sln` y selecciona Web como proyecto de inicio; dale la URL indicada con los argumentos o usa el puerto que muestre Visual Studio. Usa primero Johto femenino para una simulación rápida. Después Johto masculino.

La consola worker se puede ejecutar desde otra terminal con:

```powershell
dotnet run --project src/Worker -- JHT M 2026 2026
```

Argumentos: federación, M/F, año, semilla. Un curso ya terminado no vuelve a simularse; una semilla distinta para el mismo curso se rechaza. La aplicación no sobrescribe una partida Python.

### Continuar una temporada
Desde la web, una vez simulado el curso pulsa **Preparar temporada siguiente**. Los playoffs de movilidad se archivan en el curso anterior y los movimientos quedan reflejados en su clasificación. Se abre el nuevo calendario, aún sin resultados. También se puede preparar el siguiente curso por consola:

```powershell
dotnet run --project src/Worker -- advance JHT M 2026
dotnet run --project src/Worker -- JHT M 2027 2026
```

El primer curso se crea una sola vez por región y rama. Si alpha.1 ya tenía un curso independiente para el año siguiente, se bloquea el avance: no se sobrescribe ni se intenta fusionarlo. Repetir un cierre ya efectuado devuelve el mismo sucesor.

### Actualizar desde alpha.1 a alpha.4

Cierra Web y Worker. Haz una copia de seguridad de la carpeta `%LOCALAPPDATA%\PokemonFootballSim\v2` (si existe). Desde el worktree C#:

```powershell
git status
git pull --ff-only
cd dotnet
dotnet restore
dotnet build
dotnet run --project src/Web -- --urls http://localhost:5080
```

Alpha.5 añade Nationality (anulable) en Players, Revision (con valor 0) en Courses, y tablas SimulationJobs y WorldWindows. Alpha.4 añade una columna anulable ManagementJson en Courses, donde se archiva el estado de gestión propio de la temporada. La información no se reconstruye para temporadas históricas: al preparar el sucesor de un curso sin gestión, se inicializan capital y contratos de referencia y se contabiliza solamente el curso que se está cerrando. Al arrancar se crea también la tabla FifpEditions de forma aditiva. Para alpha.1 se añaden tres columnas anulables al esquema anterior: PreviousCourseId, Territory y Side. No se borran cursos ni se vuelven a calcular partidos. Si la versión anterior dejó un circuito terminado sin copa, su historial permanece tal cual; en su sucesor se disputan las copas nuevas y se omite la supercopa si falta el campeón previo. El catálogo original permite recuperar la adscripción de los equipos de alpha.1 en los nuevos cursos.


### Base de datos
Por defecto se crea una nueva BD de SQLite en:

`%LOCALAPPDATA%\PokemonFootballSim\v2\football-v2.db`

No se guarda en el repositorio. SQLite es gratuito, sin servidor separado. Para otra partida o laboratorio, especifica otra ruta absoluta:

```powershell
$env:ConnectionStrings__Football = 'Data Source=C:\Temp\football-test.db'
dotnet run --project src/Web -- --urls http://localhost:5080
```

Crea primero el directorio de destino. Para que Web y Worker compartan una BD personalizada, usa la misma variable en ambos terminales.

SQL Server es opcional y requerirá una base **nueva** y sus credenciales de conexión; no usar la de Python. Configura `Database__Provider=SqlServer` y `ConnectionStrings__Football` mediante variables de entorno (no publiques credenciales). Para nuevas bases usamos EnsureCreated; las actualizaciones de alpha.1 a alpha.5 aplican una migración aditiva idempotente. No se reutiliza directamente ninguna base Python (véase el importador SQLite independiente de alpha.6).

### Actualizaciones Git
Desde el directorio correspondiente:
```powershell
git status
git pull --ff-only
```
Main y v2-dotnet se actualizan independientemente. No intercambies ramas dentro de la misma carpeta ni hagas merge de v2-dotnet hacia main. Un push propio debe especificar la rama: `git push origin v2-dotnet` desde el worktree C#.

## FIFP

En la cabecera de la web, abre **Competiciones FIFP**. Para una edición de 2027, completa los nueve circuitos regionales de la rama seleccionada en 2026. Selecciona Clubes, Mundial o Liga de Naciones, año y semilla. Las ediciones posteriores siguen la cadencia anual, cuatrienal y bienal respectivamente; cada edición queda archivada sin modificar las temporadas domésticas. Una edición existente con la misma semilla se reutiliza.

## Gestión

En la temporada regional pulsa **Gestión de clubes y mercado**, o el nombre de un equipo en una tabla. El panel muestra situación financiera, balance contable, compromisos salariales, contratos, plantilla, cantera, cesiones y movimientos. La pestaña del curso Y muestra el mercado de Y y la cuenta liquidada de Y-1. La gestión se ejecuta automáticamente una única vez al preparar el siguiente curso; nunca al consultar la ficha. Los importes son créditos ficticios, no dinero real. En la consulta de un curso antiguo sin gestión se muestra una advertencia y no se fabrican cuentas históricas.

La liquidación no reduce cupos: la nueva institución recibe un nuevo identificador y capital externo; las obligaciones y resultados de la institución anterior permanecen en el archivo. El embargo permite completar plantillas mediante cantera y renovar contratos existentes. Los clubes nuevos reciben capital fundador externo y no se carga dinero retroactivamente a sus posibles secciones masculinas.

## Simulación global y laboratorio

Desde **FIFP → Simular todas las regiones**, elige el año doméstico. La edición internacional se numera con el año siguiente. La semilla se usa sólo para circuitos/ediciones nuevos; no se vuelve a simular ni sustituye una semilla anterior. El estado se consulta en **Simulación y laboratorio**. Si se interrumpe un paso, puedes repetir el mismo año y se retomarán los cursos/ventanas faltantes. Si ya has iniciado una temporada siguiente, la ventana afectada se omite, no altera el pasado.

En el mismo panel, **Laboratorio aislado** permite elegir región, rama, año, semilla, temporadas y repeticiones. Cada repetición empieza con el catálogo inicial, no con tu partida. Los informes registran participaciones, goles, masa de equipos, movimientos, insolvencia, campeones de Primera y saldos tras cierre. Descarga JSON para compartir/analizar, CSV general y CSV desglosado por división (partidos, goles, nivel, tesorería, deuda, ascensos y descensos). Una ejecución sólo ocupa el motor durante sus pasos; puedes consultar la web mientras corre. No ejecutes otro servidor usando la misma base; el Worker bloquea escrituras manuales mientras el global está activo.

## Verificación

Compilación completa en .NET SDK 10.0.405/Linux con cero errores y advertencias. El banco ejecutable comprueba calendarios de los 18 circuitos, 23 cierres de temporada (seis de Johto masculino), cupos, filiales, playoff, cronología, continuidad de jugadores, copas y supercopas, incluyendo la FA Cup (1.207 partidos), campeón defensor de Alola y disolución sintética de un filial con admisión de Lugia FC. Los demás circuitos simulan también el curso sucesor para comprobar las supercopas. Se comprobó mediante SQLite la actualización de un esquema equivalente a alpha.1, la continuidad de dos cursos, la repetición del cierre sin duplicación y la conservación por hash de los 5.217 resultados y fichas de Johto 2026. La web respondió correctamente a los filtros de playoffs y Jornada 38. Alpha.3: se verificaron también las ediciones de clubes masculina y femenina de dos campañas con campeones defensores, exclusividad de equipos, tamaños de grupos, sorteo territorial, tablas, fichas y reproducibilidad; Mundial y Liga de Naciones de ambas ramas. En SQLite de prueba, la web renderizó etiquetas D1–D6 en Copa y mostró una edición FIFP de prueba, su tabla de grupo, ficha y final. Alpha.4 añade validaciones de contratos, propiedad de cesiones, contrapartidas de traspasos, saldo y deuda, maduración y retiro, apertura de divisiones femeninas y refundación sintética. En la BD SQLite de alpha.3 se preservaron 10.352 fichas de partidos anteriores, se creó el curso sucesor y se repitió el cierre sin duplicaciones. Se comprobó la página Gestión y la ficha de un club. El comando opcional `dotnet run --project tests/Engine.Tests -- --long` ejecuta también 25 ciclos masculinos de Johto sin tocar bases de datos. Semilla 2026: 292 clubes conservados, 8 refundaciones financieras, 9.152 retiros, 5 clubes vulnerables y 2 intervenidos al cierre de 2050 (curso 2051). La prueba femenina de 16 ciclos terminó con 32 equipos (12 fundaciones independientes y 12 secciones nuevas). Son resultados de una única semilla, no una validación estadística completa. Alpha.5: el banco valida traspasos interregionales, apoyo institucional, nacionalidad y ninguna duplicación de futbolistas. En SQLite de prueba la ejecución global de 2026 se interrumpió por una consulta excesiva al preparar Galar; con consulta dividida se reanudó y completó 18 cursos cerrados, 18 preparados, seis ediciones FIFP y tres ventanas. Se repitió con otra semilla sin duplicar. Resultado: 15 traspasos pagados, 123 altas libres, 155 instituciones revisadas. Laboratorio web JSON/CSV comprobado en una base nueva y en una copia de alpha.4: 25 temporadas aisladas, con hashes idénticos de los jugadores y fichas históricas. La prueba mundial archivó 100.493 partidos domésticos y conservó las semillas originales después de repetir la operación. Windows/Android y SQL Server pendientes de prueba real.

## Próximos pasos
1. Completar calendario doméstico y sedes, palmarés históricos, nacionalidad, simulación global coordinada.
2. Ampliación de la gobernanza financiera institucional, adquisiciones, contratos comerciales y sanciones.
3. Laboratorio mundial e informes de integridad estadística, optimización y almacenamiento histórico.
4. Prioridad alpha.6: importador explícito y no destructivo de BD Python, con auditoría de campos y validación de historiales.
5. Despliegue seguro con almacenamiento persistente y backup.

### Alpha 5.1 — convenciones y playoffs

Las clasificaciones regionales distinguen campeón, ascensos, descensos, playoffs de ascenso/permanencia y plazas CL/IL/CO. El borde discontinuo indica previsiones calculadas a partir de los resultados y los reglamentos, sin simular partidos ni escribir en la base. Los movimientos definitivos se obtienen del curso sucesor; las plazas FIFP confirmadas, de la edición archivada correspondiente. El acceso a playoffs muestra todos los partidos o una eliminatoria concreta; antes del cierre se muestran los aspirantes, no resultados ficticios. No requiere migración de base de datos.


## Alpha 6 — importador de base de datos Python (SQLite)

Detén ambos simuladores antes de migrar. El importador se ejecuta localmente, no requiere Python ni envía los datos a terceros. Usa una copia consistente de la base SQLite con acceso de solo lectura; exige un destino inexistente. No importa en una base C# ya usada ni mezcla historiales.

Desde la carpeta `dotnet` (PowerShell, ajusta las rutas):

```powershell
dotnet run --project src/Worker -- import-python "..\football_league.db" "C:\PFS\football-importado.db" --dry-run
dotnet run --project src/Worker -- import-python "..\football_league.db" "C:\PFS\football-importado.db"
$env:ConnectionStrings__Football = "Data Source=C:\PFS\football-importado.db"
dotnet run --project src/Web
```

El diagnóstico convierte y valida temporalmente sin dejar una base de destino. La importación produce tres archivos: la base .NET, su `.python-archive.db` con **todos** los datos originales y `.import-report.json` con cada circuito/año, cantidades y estado de continuación. Conserva los tres. El archivo bruto se consulta con SQLite, no se configura como base .NET. Si quieres volver a tu base .NET anterior, elimina la variable de entorno o restablece tu cadena habitual. No borres ninguna base.

- Se importan competiciones domésticas agrupadas por región, género y año, afiliaciones, tablas, resultados, rondas, penaltis, fechas e IDs de origen, actas disponibles y ediciones FIFP con grupos, campeones, coeficientes y fichas realmente archivadas.
- Solo el último curso **sin comenzar** de cada circuito, con calendario, pirámide, plantillas y gestión compatibles, es continuable. Johto conserva su primera ronda de copa si estaba sorteada pero no jugada. El resto queda en solo lectura, consultable. Para reanudar un curso iniciado, termínalo en Python y prepara el siguiente; importa a otro archivo. Si hay disparidades se informa en el reporte y no se inventan partidos ni registros históricos.
- Python conserva el registro actual de jugadores, no instantáneas anuales completas. Solo el curso continuable tiene plantilla y gestión nativas. Saldos, deuda agregada, convenios existentes, cesiones, cantera y agentes libres se trasladan cuando compatibles; los valores no guardados (edad, saldo inicial, contrato inicial) se inicializan para la nueva simulación y se cuentan en el informe. Los detalles contables históricos, contratos terminados, amortizaciones, cambios de propiedad y demás datos sin equivalencia exacta permanecen íntegros en el archivo bruto. Las ediciones FIFP con pagos registrados no se vuelven a liquidar.
- Los resultados futuros usan el motor .NET y su semilla 2026; no reproducen la secuencia aleatoria de Python. SQL Server no es destino de este importador.

Prueba reproducible (usa el esquema del fichero Python del repositorio, genera datos sintéticos en un directorio temporal; no accede a tus datos): `python tests/import-python-smoke.py`.


### Alpha 6.1 — corrección de la validación de Johto masculino

La validación de la pirámide femenina se ejecutaba por error dentro de la comprobación de grupos masculinos. Se ha separado explícitamente cada rama. Para repetir una importación efectuada con alpha.6, usa el SQLite de Python o la copia `.python-archive.db` como origen y **otro destino que no exista**. No habilites manualmente el curso bloqueado: la importación anterior no trasladó su plantilla ni su gestión económica.

Prueba de regresión: `python tests/import-python-johto-smoke.py` (requiere compilar Worker previamente). Reproduce el formato de 292 clubes, 5154 encuentros de liga y 32 cruces iniciales de copa; comprueba tanto la importación continuable como el rechazo de un calendario incompleto.

### Alpha 6.2 — capacidad flexible de la última categoría de Sinnoh

El catálogo contiene los cupos iniciales, pero el cierre territorial de Sinnoh puede dejar grupos de diferente tamaño en la última categoría. El importador admite la redistribución reglamentaria equilibrada dentro de cada lado, conservando el total de clubes, los grupos, la adscripción y todos los encuentros; los cupos de categorías superiores siguen siendo fijos. No se aceptan grupos cruzados Este/Oeste ni calendarios incompletos.

Regresión: `python tests/import-python-sinnoh-smoke.py` (Worker compilado). Construye una rama femenina con 78 clubes, tercera de 10/9 y 11/10, 808 partidos y 1950 jugadores; comprueba que se acepte y que se siga rechazando una adscripción errónea. Para repetir la migración, usa el archivo bruto Python anterior y un destino nuevo; no modifiques manualmente ArchiveOnly.
