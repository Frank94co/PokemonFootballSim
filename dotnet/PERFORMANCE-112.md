# Alpha 11.2 — segunda fase de rendimiento

## Evidencia de alpha 11.1 (Windows x64, .NET 10.0.16)

La partida real de 2027 tardó 307,499 s (RSS máxima muestreada 979,5 MiB).
El cálculo de las ventanas consumió 214,920 s, el guardado de sucesores
36,809 s. El laboratorio JHT M 2026–2030 (semilla 2026) tardó 6,754 s
(RSS máxima muestreada 557,6 MiB). Son referencias, no promesas de mejora.

## Cambios

- El mercado mantiene candidatos activos, ordenados exactamente como antes
  (valoración descendente e ID ordinal). Retira contratados/rescindidos y
  vendedores que hayan vendido dos jugadores. Conserva cupos, salarios,
  estrategias, orden de compradores y números aleatorios. Precio titular/
  reserva precalculado, titularidad y fuerza del vendedor siguen dinámicas.
  Elimina la búsqueda lineal repetida de disponibilidad de agentes libres.
  Nuevas subfases de índice, negociación y validación; los tiempos del padre
  incluyen los hijos.
- Guardado de cursos sucesores SQLite mediante inserciones parametrizadas de
  hasta 240 variables por lote en una sola transacción, incluidos playoffs
  del curso anterior. No reemplaza filas y no usa OR IGNORE. SQL Server
  conserva EF. La simulación y el guardado de resultados siguen por EF.
- SQLite comprime nuevas instantáneas de gestión y payloads FIFP con el
  mismo formato reversible de las actas. EF devuelve JSON normal; lee
  la base alpha.11.1 sin migración. La utilidad offline convierte una copia
  completa con --extended, verifica todos los payloads y no pisa el destino.
- Laboratorio aislado: no serializa actas ligueras (los eventos en memoria
  siguen alimentando disciplina y fatiga); conserva las actas de copa hasta
  resolver las posibles tandas de ida/vuelta, luego las libera. El simulador
  real sigue archivando todas las actas.

## Pruebas Windows (SDK .NET 10)

Desde dotnet:
```powershell
dotnet build
dotnet run --project tests/Engine.Tests -- --market-equivalence
python tests/storage-smoke.py
python tests/performance-codec-smoke.py
python tests/production-smoke.py
python tests/import-python-smoke.py
```

La prueba optativa de mercado ejecuta una copia del algoritmo alpha.11.1
sobre las mismas plantillas y compara JSON de cada curso y ventana (incluidos
movimientos, cuentas, contratos, registros, valoraciones, auditoría).
Puede tardar varios minutos. Imprime tiempos de ambas implementaciones;
no impone un umbral de velocidad dependiente del equipo.
Los tests de núcleo incluyen rollback de un sucesor con playoff duplicado,
lectura de datos antiguos y nuevos, conversión ExecuteUpdate, y equivalencia
del simulador normal y laboratorio sin actas. Python comprueba compresión
extendida, integridad, origen intacto y rechazo de archivos corruptos.

## Repetición comparable (cerrar Web y Worker primero)

Conservar la base alpha.11.1 previa a simular 2027. La nueva versión puede
leerla; **alfa 11.1 no puede leer la gestión/FIFP escritos comprimidos por
11.2**, por tanto no intercambiar un archivo modificado entre ramas.
No usar la copia ya simulada hasta 2028 para comparar 2027.

```powershell
$dir = Join-Path $env:LOCALAPPDATA "PokemonFootballSim\v2"
$source = Join-Path $dir "football-optimizada.db"
$test = Join-Path $dir "football-rendimiento-112.db"
python tools/sqlite_storage.py "$source" --copy "$test" --extended > conversion-112.json
$env:ConnectionStrings__Football = "Data Source=$test"
dotnet run --no-build --project src/Web
```

El destino debe ser nuevo. Repetir laboratorio JHT M 2026, 5 temporadas,
1 repetición, semilla 2026 y global 2027 con el mismo punto de partida.
Descargar ambos rendimiento-*.json. Opcional: laboratorio 25 o 50 temporadas
para comprobar memoria a largo plazo. La compresión extendida es opcional
para los datos históricos; las nuevas escrituras la usan automáticamente.
Es posible probar sin convertir el histórico empleando el backup integrado
de alpha.11.1, siempre a otro archivo.

Las pruebas Python locales pasaron; no se ha podido compilar o ejecutar .NET
en el entorno de edición. No desplegar sin ejecutar las pruebas C# y
comparar los resultados. No se han medido mejoras de rendimiento reales de
11.2, ni probado Linux ARM64 o concurrencia.
