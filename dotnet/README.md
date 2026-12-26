# Pokémon Football Sim — v2.0.0-alpha.1 (.NET)
 
Primera implementación independiente del simulador en C#. La rama `main` mantiene la aplicación Python 1.17.0; no se modificó ningún archivo Python, ni se importa o altera su base de datos. El catálogo es el mismo del repositorio, no una nueva lista de clubes.

## Alcance de esta entrega

- 9 federaciones, ambas ramas: 6.880 equipos iniciales, 25 jugadores por equipo; nombres regionales reutilizados del repositorio.
- Calendario de liga por división y grupo o asociación insular. Johto reproduce el formato inicial de cuatro vueltas (D1–D4, y liga femenina) y dos en D5–D6. Los demás calendarios son formatos básicos de ida/vuelta, aún no una réplica de todas las reglas locales.
- Motor reproducible por semilla, formación táctica, once, suplentes, resultado, goles y clasificación. Cada alineación se guarda como una instantánea histórica.
- Copa de Johto masculina (64 participantes por cuotas; sin filiales) y femenina (8), hasta la final.
- Web responsive de lectura y simulación, con fichas de encuentros y filtrado por división, grupo y jornada.
- SQLite mediante EF Core 10; proveedor SQL Server configurable (sin ensayo en servidor real).
- Worker CLI para simular una región/sexo/curso y banco de comprobaciones del núcleo sin dependencias externas.
- Cada curso es un **experimento independiente**: repite el catálogo inicial. Aún no se permite encadenar temporadas de manera realista. El botón finaliza las competiciones soportadas, no toda la temporada FIFA/FIFP.

No implementado aún: transición reglamentaria de Johto, split y playoffs reales, ascensos y descensos, copas especiales del resto de regiones, campeonatos interinsulares de Alola, FIFP y selecciones, mercado, cesiones, economía, contratos, cantera, desaparición y expansión femenina, laboratorio multitemporada, importación de partidas Python. Los ratings de clubes sin dato explícito se inicializan con una aproximación provisional. No hay registro de tarjetas o sustituciones todavía, sólo cronología de goles. No está listo para alojamiento público: faltan autenticación, cola persistente de trabajos, migraciones EF, límites de uso y copias de seguridad.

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

### Base de datos
Por defecto se crea una nueva BD de SQLite en:

`%LOCALAPPDATA%\PokemonFootballSim\v2\football-v2.db`

No se guarda en el repositorio. SQLite es gratuito, sin servidor separado. Para otra partida o laboratorio, especifica otra ruta absoluta:

```powershell
$env:ConnectionStrings__Football = 'Data Source=C:\Temp\football-test.db'
dotnet run --project src/Web -- --urls http://localhost:5080
```

Crea primero el directorio de destino. Para que Web y Worker compartan una BD personalizada, usa la misma variable en ambos terminales.

SQL Server es opcional y requerirá una base **nueva** y sus credenciales de conexión; no usar la de Python. Configura `Database__Provider=SqlServer` y `ConnectionStrings__Football` mediante variables de entorno (no publiques credenciales). Esta primera versión usa EnsureCreated para una BD vacía, no migraciones de esquemas existentes.

### Actualizaciones Git
Desde el directorio correspondiente:
```powershell
git status
git pull --ff-only
```
Main y v2-dotnet se actualizan independientemente. No intercambies ramas dentro de la misma carpeta ni hagas merge de v2-dotnet hacia main. Un push propio debe especificar la rama: `git push origin v2-dotnet` desde el worktree C#.

## Verificación de partida inicial

El banco ejecutable revisa los 18 catálogos por rama, calendarios (91.398 encuentros de liga), plantillas, resultados reproducibles, rangos, alineaciones, cupos de copa, balance de goles, clasificación e idempotencia en memoria. La compilación completa y las pruebas se han realizado en .NET SDK 10.0.405/Linux; prueba Windows/Android pendiente. También se ha comprobado la persistencia SQLite con Worker y que la página web devuelve las tablas y las fichas técnicas de un encuentro guardado.

## Próximos pasos de migración
1. Reglas exactas por federación y transición de Johto, con pruebas de paridad respecto a Python.
2. Motor de temporada consecutiva con ascensos/descensos, filiales, playoffs, copas y FIFP.
3. Economía, traspasos, cantera y ciclo de vida de clubes y jugadores.
4. Laboratorio multitemporada: ejecuciones reproducibles, aislamiento, informes e invariantes.
5. Importador explícito, no destructivo, de BD Python y comprobaciones de integridad.
6. Despliegue seguro, SQLite en disco persistente o proveedor remoto conforme a sus límites, con backup y trabajo en segundo plano.
