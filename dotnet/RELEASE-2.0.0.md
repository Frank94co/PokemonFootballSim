# Pokémon Football Sim — primera versión estable de C# (2.0.0)

La rama de producción `v2-dotnet-stable1.0` continúa la serie .NET 2.x y parte del commit `2ce44172669c2a39c36244de02ca79e136ed20cf` (beta 0.9). La validación de esa base en [GitHub Actions #29](https://github.com/Frank94co/PokemonFootballSim/actions/runs/53201805700) terminó correctamente en Ubuntu x86-64 y ARM64: compilación, núcleo, almacenamiento, producción, Docker limitado a 3 GiB/2 CPU, Coolify y partidas; copia cifrada/restauración en x86-64.

## Alcance

- Nueve federaciones, dos ramas, pirámides, copas, ascensos/descensos, filiales, playoffs y ciclo de vida de clubes según los reglamentos implementados.
- FIFP de clubes y selecciones, coeficientes y cupos, fichas técnicas, estadísticas, archivo y filtros por modalidad, rama, competición y año.
- Mercado, contratos, cesiones, cantera y economía; simulador global y laboratorio aislado.
- Simulación doméstica incremental por jornada y ronda, con clasificación histórica derivada de los marcadores conservados; no se modifican partidos ya publicados.
- Gestión de partidas separadas, modo público de lectura, administración autenticada, control de recursos, mantenimiento y copias verificadas.
- Sin nuevos cambios deportivos ni migración de esquema respecto de beta 0.9. Se conserva SQLite, la semilla y el historial.

## Actualizar una instalación Coolify beta 0.9

1. Verifica que la nueva rama ha superado **todas** las comprobaciones de GitHub Actions. No publiques una compilación roja. Conserva el commit de la beta validada para una eventual reversión.
2. Confirma desde Centro de control y Ejecuciones que no hay simulaciones/ventanas/operaciones en curso. Activa mantenimiento si necesitas impedir consultas públicas durante la intervención (no cancela trabajos existentes). Asegúrate de que ningún otro administrador vaya a iniciar operaciones.
3. Verifica con `docker inspect` el volumen montado en `/data`. Haz una copia consistente de **todas las partidas** y del catálogo de partidas con la herramienta offsite configurada; verifica el conjunto remoto. No copies una base abierta con `cp` ni borres WAL, archivos de claves o partidas. Conserva la configuración y credenciales cifradas fuera del repositorio.
4. En Coolify cambia únicamente la rama a `v2-dotnet-stable1.0`. Usa el mismo `compose.coolify.yaml`, las variables existentes (incluida `PFS_DATA_VOLUME`) y el mismo volumen externo. No crees otro volumen ni ejecutes un importador. No compartas el volumen con dos contenedores web activos.
5. Haz Deploy y verifica el contenedor web `healthy`, el túnel, la página de inicio, acceso administrativo, una temporada histórica, la partida activa y el selector FIFP. En Centro de control debe aparecer 2.0.0; el diagnóstico privado contiene `applicationVersion` (puede incluir el hash de compilación). Prueba una operación deportiva solo en una partida independiente antes de continuar la histórica. Reabre el acceso si activaste mantenimiento.

### Ejemplo de respaldo externo en la instalación existente

Los nombres y rutas siguientes son de la instalación de ejemplo; verifica que coincidan antes de ejecutar. No publiques contraseñas, tokens ni configuración de rclone.

```bash
time python3 /opt/pfs-offsite/offsite-backup.py snapshot \
  --volume pfs-beta04-production \
  --remote pfscrypt: \
  --work-dir /var/lib/pfs-offsite
rclone lsf pfscrypt:snapshots --dirs-only
```

Espera `COPIA COMPLETA VERIFICADA`. Para una restauración, usa el procedimiento de ensayo en un **volumen nuevo** y verifica SQLite y el catálogo antes de cambiar producción; nunca restaures sobre la base activa.

### Revertir

Si el contenedor no arranca o falla una comprobación, no inicialices una partida nueva. Tras detener cualquier operación, vuelve en Coolify a `v2-dotnet-beta0.9` y conserva las variables y el mismo volumen. La estable no cambia el esquema ni las reglas. Si el problema fuera corrupción o modificación indeseada de datos, no sobrescribas el histórico: utiliza el conjunto offsite verificado siguiendo el ensayo de restauración. La reversión del código no deshace partidos ya simulados.

## Límites conocidos y mantenimiento

- La fecha incremental es deportiva: liga primero, luego copas por ronda. Las competiciones internacionales se simulan por edición, no jornada a jornada; los playoffs de ascenso/permanencia al preparar el siguiente curso.
- No se inventan tablas o actas históricas faltantes. Las jornadas pasadas se reconstruyen a partir de resultados archivados, y pueden diferir de la tabla oficial si hay datos o ajustes históricos no conservados.
- La supercopa puede no constar en ciertas ediciones; el selector informa si no está archivada.
- Las pruebas automatizadas usan bases independientes y no demuestran el rendimiento de toda la historia real del VPS. Medir recursos y tiempos con el centro de control, laboratorio y diagnóstico de rendimiento.
- Una sola instancia web escritora por volumen SQLite. Mantén el acceso administrativo protegido y las copias externas verificadas; la rama estable no sustituye el mantenimiento de seguridad.
- Correcciones posteriores deberán partir de la estable en una rama separada, someterse a la misma validación y mantener el historial. Las nuevas reglas deportivas necesitan una decisión explícita y pruebas de compatibilidad.
