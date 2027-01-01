# Beta 0.6 — Archivo histórico
Base: beta 0.5 (3ca0c96). Nueva navegación dentro de la ruta pública existente
`/?handler=Archive`. No cambia el esquema SQLite, no crea índices ni modifica resultados.
No se necesitan reglas Cloudflare adicionales.

## Consultas
- Una región, rama, categoría y periodo de hasta 12 años por consulta (últimos 12 por defecto).
- Solo cursos domésticos finalizados; clasificación agregada por ID, puntos, puntos/PJ,
  goles y victorias. Se conservan los puntos reales de cada formato y el grupo de los
  primeros puestos. No se convierte al líder insular de Alola en campeón regional.
- Récords de puntos por temporada y mayores diferencias de gol con enlace al partido.
- Comparación y rachas por club y categoría, dentro de cada curso, sin copas/playoffs.
  La trayectoria y movimientos de categoría se consultan en la ficha histórica del club.
- Ranking individual por club y periodo, hasta 700 partidos. Se muestran los partidos
  con ficha y con minutos detallados; no se rellenan los datos históricos incompletos.
  No hay todavía ranking de futbolistas de todas las regiones/clubes a la vez.
- Palmarés de finales inequívocas; no se atribuyen tandas al marcador.
- Internacional: una rama y tipo de edición, hasta 12 años; lectura de una edición a la vez
  y proyección sin construir plantillas o fichas de partido. Títulos, estadísticas de
  selecciones por marcador y coeficientes registrados. No se inventan coeficientes.
- Solicitudes GET de solo lectura, paginación de clasificación a 50, top 10 récords,
  top 50 futbolistas y enfrentamientos visibles, sin caché persistente que cruce partidas.

## Validación y despliegue
GitHub Actions ejecuta los tests de motor, almacenamiento, producción (incluido archivo
doméstico contra SQLite, proyección internacional y Chromium x64), Docker/Coolify,
cambio de partidas y copia externa cifrada (backend local en x64). No se prueba la partida
de producción en CI. Verificar copia externa reciente del volumen pfs-beta04-production.
Después de CI en verde, cambiar solo la rama a v2-dotnet-beta0.6 conservando variables,
volumen, túnel y políticas Access. Rollback: regresar a v2-dotnet-beta0.5.
