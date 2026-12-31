# Alpha 11.1 — rendimiento medible

La primera fase recuperó 2,47 GiB en la partida del usuario. Esta entrega
mide tiempos, CPU, RAM y asignaciones de .NET por fases; no promete un ahorro
de memoria o tiempo sin una medición real.

## Cambios

- Los trabajos globales y el laboratorio regional registran duración de pared,
  CPU acumulada del proceso, picos muestreados RSS/privada/heap administrado,
  bytes asignados y colecciones GC por generación.
- Muestreo cada 500 ms y en los límites de fase; las fases incluyen sus
  subfases. No sumar tiempos inclusivos ni confundir bytes asignados con
  memoria retenida. El proceso web entero, otras peticiones y el propio
  muestreo también están incluidos. No se fuerza GC.
- Los trabajos conservan el último punto de medición al iniciar, periódicamente
  (en límites de fase, como máximo un guardado por 10 s salvo inicio) y al
  terminar, incluidas excepciones y cancelación manejada. Un cierre abrupto
  del proceso puede perder las mediciones posteriores al último punto guardado.
- La lista de trabajos muestra las fases y permite descargar **rendimiento
  (JSON)**. El informe deportivo/financiero anterior se conserva.
- El mercado interregional calcula la nómina por dueño una vez, la actualiza
  al contratar/rescindir/vender y verifica la equivalencia contra el registro
  de contratos al cierre. Reutiliza el once titular recalculado después de
  cada cambio y reduce deserializaciones y el índice duplicado de jugadores.
- La ventana institucional no construye índices de plantillas que no usa.
  En la escritura explícita del mercado se desactiva la detección automática
  durante el bloque y se restaura al salir; se conserva la transacción.
- Diagnóstico SQLite adicional por columna JSON, incluso sin dbstat.
- Benchmark de compresión/descompresión de actas empleando el codec C# real;
  mide solo el codec, no SQLite ni materialización EF.

Solo se añade la columna nullable SimulationJobs.PerformanceJson (SQLite y
SQL Server); no cambia el formato de actas alpha.11, resultados, mercado,
reglas, ni el acceso a archivos históricos. No se reescriben trabajos anteriores.
Las escrituras masivas de partidos y plantillas siguen siendo EF transaccional:
se instrumentan antes de plantear un cambio de persistencia más invasivo.

## Probar desde Windows

Cierra el servidor de la partida y cualquier Worker. Desde `dotnet`:

```powershell
dotnet build
dotnet run --project tests/Engine.Tests
python tests/storage-smoke.py
python tests/performance-codec-smoke.py
python tests/production-smoke.py
python tests/import-python-smoke.py
```

Primero, diagnóstico de la partida comprimida y benchmark sin modificarla:

```powershell
$dir = Join-Path $env:LOCALAPPDATA "PokemonFootballSim\v2"
$opt = Join-Path $dir "football-optimizada.db"
python tools/sqlite_storage.py "$opt" > diagnostico-rendimiento.json
dotnet run --no-build --project src/Worker -- benchmark-reports "$opt" 3000 > benchmark-actas.json
```

El benchmark selecciona las primeras actas de distintos cursos hasta un
máximo solicitado (puede devolver menos). Comprime y descomprime cada
una, comprueba igualdad del JSON y reporta tiempo de pared del codec.
No es una muestra aleatoria y no mide tiempos de consultas o escritura.

Para medir también SQLite y los mercados, crea una **copia de prueba** con el
backup integrado (no sobrescribe un destino existente):

```powershell
$bench = Join-Path $dir "football-rendimiento.db"
dotnet run --no-build --project src/Web -- --backup-sqlite "$opt" "$bench"
$env:ConnectionStrings__Football = "Data Source=$bench"
dotnet run --no-build --project src/Web
```

Abre FIFP → Simulación y laboratorio. Ejecuta primero un laboratorio JHT
masculino, 5 temporadas, 1 repetición, semilla 2026. Luego, en la copia,
simula globalmente el primer año doméstico preparado (2027 si aún no ha
empezado). Un global sobre cursos ya completados omite el trabajo y no sirve
para comparar rendimiento de simulación.

Descarga el informe de rendimiento de cada trabajo, además de los JSON de
diagnóstico y benchmark. No es necesario volver a comprimir la DB. Conserva
el archivo original; la copia de prueba puede tener nuevas temporadas.

## Validación y decisiones pendientes

Las pruebas Python de diagnóstico y preparación se ejecutaron en el entorno
de desarrollo. La compilación, pruebas C# y smoke HTTP deben ejecutarse en
un equipo con SDK .NET 10. Medición de RAM real en una VM ARM64 de 4 GiB
pendiente: RSS del proceso no incluye el consumo total del sistema y Docker.
