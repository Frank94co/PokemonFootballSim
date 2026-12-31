# Alpha 12.1 — centro de control y recuperación

Se conserva el motor, las reglas y el esquema de alpha 12/11.2. El despliegue
sigue siendo una instancia con SQLite local (ver [alpha 12](DEPLOYMENT-12.md)).
No hay servidor ni DNS aprovisionados por este cambio.

## Centro de control

Desde FIFP, pulsa **Centro de control** o visita `/Admin/Control`.
Solo un administrador autenticado (o el operador local desde loopback) tiene acceso.
El JSON de diagnóstico contiene métricas, nombres de copias y fases de trabajos;
no expone rutas, hash, tokens ni configuración secreta. No se recolectan
datos de visitantes. Para comparar CPU, actualiza después de al menos un segundo:
se mide el promedio de núcleos CPU usados por el proceso desde la muestra anterior.
Las métricas de cgroup v2 se muestran si existen; no equivalen a toda la VM.
El espacio del volumen de SQLite incluye otros archivos en ese volumen.
Una operación exclusiva puede ser simulación, laboratorio o backup; el sondeo
breve de la cola también usa el bloqueo.

## Mantenimiento y recuperación

Activar mantenimiento bloquea consultas dinámicas y altas de laboratorio público
con HTTP 503, pero permite iniciar sesión y acceder como administrador.
No detiene simulaciones ya activas ni backups, ni corta peticiones ya iniciadas.
Las comprobaciones `/healthz` continúan funcionando. El estado persiste en
`<base>.maintenance`, junto al SQLite, fuera de la base y del repositorio.
Si perdieras acceso administrativo, detén el host y elimina únicamente ese
archivo marcador (no el SQLite ni su WAL), luego reinicia.

Antes de aceptar peticiones, el servidor marca todos los trabajos antiguos
queued/running como interrupted; no los vuelve a ejecutar automáticamente.
En Ejecuciones selecciona el trabajo y pulsa Reanudar desde lo guardado
(global) o Repetir laboratorio. Se crea otro registro, reutiliza exactamente
la configuración y pasa los controles de compatibilidad y exclusión existentes.
El global conserva cursos/ediciones/ventanas archivados; no es un checkpoint
dentro de un partido ni garantiza reanudar una fase individual a mitad de cálculo.
El laboratorio repite desde el catálogo, y el informe anterior se conserva.
No hay recuperación destructiva ni restauración automática.

## Backups

La pantalla muestra copias de rotación disponibles, fecha, tamaño, último
intento y resultado desde el arranque. Descarga únicamente por nombre del
inventario y mediante sesión administrativa. El archivo se transmite en
streaming, no se materializa en RAM. Una copia puede desaparecer si se rota
justo antes de solicitarla: refresca el inventario. La verificación se realiza
al crearla; para una restauración comprueba quick_check y usa un volumen de ensayo.
Si el bloqueo está ocupado al vencer el intervalo, el scheduler reintenta cada cinco segundos; si falla una copia, conserva las anteriores y reintenta al minuto. Las copias locales no sustituyen una copia externa.

## Pruebas

En Windows o Linux:
```powershell
dotnet build
python tests/production-smoke.py
dotnet run --project tests/Engine.Tests
```
GitHub Actions valida Linux x64 y ARM64, almacenamiento, recuperación y Docker
con el límite previo de 3 GiB/2 CPU. Esta prueba usa una base sintética.

### Ensayo opcional de la partida real (no modifica el original)

Elige un directorio de salida que NO exista y suficiente disco para una copia
completa, crecimiento de la nueva temporada y WAL; el original solo se lee
mediante SQLite Online Backup. El script ejecuta global sobre la copia local,
guarda muestras cada 10 segundos, el informe JSON y comprueba quick_check.
No publica el host ni elimina la copia de prueba. Usa el primer curso no
simulado; si un global previo quedó incompleto, elige ese año.

```powershell
dotnet build -c Release
python tests/real-db-rehearsal.py --source "$env:LOCALAPPDATA/PokemonFootballSim/v2/football-nueva.db" --output "$env:LOCALAPPDATA/PokemonFootballSim/ensayo-121" --year 2027
```

Ajusta año y archivo a tu partida. Para probar bajo Linux con el límite real
del servidor, ejecutar en ese host o usar el procedimiento Docker de alpha 12
sobre una copia persistente de ensayo; el script local no impone cuotas de
RAM ni CPU. `samples.jsonl` y `job.json` son los informes útiles para revisión;
no publiques la DB, logs privados ni secretos. No se ha ejecutado sobre tu
partida real.
