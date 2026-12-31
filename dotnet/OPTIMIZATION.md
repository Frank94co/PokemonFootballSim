# Optimización de almacenamiento y memoria (candidata alpha.11)

## Compatibilidad y precauciones

No hay cambios de esquema SQL ni de reglas deportivas. En SQLite las **actas
nuevas** se guardan con gzip y Base64 solamente si ocupan menos espacio. EF Core
devuelve el JSON sin pérdida al motor, cronologías, crónicas y estadísticas.
El prefijo de almacenamiento es `pfs:gzip:v1:`. Las actas antiguas en JSON
siguen leyéndose sin conversión. SQL Server conserva su formato anterior.

**No abras una partida con actas comprimidas en alpha.10 o versiones anteriores**:
no entienden el formato. Conserva tu base original y trabaja inicialmente con
una copia. El script no elimina temporadas, fichas, alineaciones, eventos,
jugadores ni cuentas. No sustituye el backup externo.
Las ediciones FIFP y gestión económica no se comprimen en esta primera fase.

## Diagnóstico y conversión de tu partida (Windows/PowerShell)

Cierra la web y cualquier Worker que esté utilizando la base. Desde `dotnet`:

```powershell
$dir = Join-Path $env:LOCALAPPDATA "PokemonFootballSim\v2"
$original = Join-Path $dir "football-nueva.db"
$opt = Join-Path $dir "football-optimizada.db"
python tools/sqlite_storage.py "$original" > diagnostico-almacenamiento.json
python tools/sqlite_storage.py "$original" --copy "$opt" > conversion-almacenamiento.json
```

El primero solo consulta: incluye tamaño lógico de páginas, espacio libre,
recuentos, bytes de todas las actas y, cuando dbstat está disponible, tamaño
por objeto/índice. El segundo toma una copia consistente mediante SQLite Backup
API, comprime por lotes, hace VACUUM en la copia, verifica cada transformación
y los recuentos, ejecuta quick_check y publica el nuevo archivo sin sobrescribir.
Usa un disco con soporte de enlaces duros (NTFS/ext4) y suficiente espacio
libre; para 4,67 GiB reserva idealmente 15 GiB antes de empezar. Los errores
no sustituyen el original. La operación puede tardar varios minutos.
No borres las bases existentes ni los archivos de archivo Python.

PowerShell 7 y Windows PowerShell pueden usar distintas codificaciones en
la redirección; ambos informes siguen siendo JSON.

Luego, solo usando esta versión de C#:

```powershell
$env:ConnectionStrings__Football = "Data Source=$opt"
dotnet run --project src/Web
```

Comprueba temporadas de varios años, estadísticas, cronologías y partidos
con penaltis; simula el siguiente curso en la copia. No uses la copia como
partida principal antes de validar. Para volver a alpha.10, selecciona el
archivo original que conservaste (no se perderá su historial, pero los
progresos posteriores de la copia no se sincronizan).

## Memoria y consultas

* Cierre de temporada: carga resultados sin actas (sin seguimiento del curso
  histórico); solo inserta nuevos playoffs y el sucesor en SaveChanges.
* FIFP: clubes, últimas cinco ediciones; selecciones, todas las ediciones
  nacionales necesarias para Elo, excluyendo clubes.
* Laboratorio: conserva del curso anterior solo plantillas de clubes, tabla
  y finales de copa requeridas; no todas las actas.
* Página de trabajos: lista metadatos en lugar de 30 informes completos;
  solo lee el informe seleccionado. El global ya corre en segundo plano.

## Validación

```powershell
dotnet build
dotnet run --project tests/Engine.Tests
python tests/storage-smoke.py
python tests/import-python-smoke.py
python tests/production-smoke.py
```

La prueba Python de almacenamiento utiliza una base sintética con Unicode,
actas antiguas/nuevas, partido pendiente, control de corrupción y protección de
origen/destino. La prueba .NET incluye la lectura EF de ambos formatos,
proyecciones sin actas, playoffs y selección del historial FIFP.
La reducción de tamaño y RAM de la partida real solo puede medirse en la
partida del usuario. El ahorro sintético no es una garantía.
