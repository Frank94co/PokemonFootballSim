# Pokémon Football Sim 2.1.0

Primera mejora de la versión C# estable. La rama de despliegue es `v2-dotnet-2.1.0`.

- FIFP: consulta de las fases de grupos por jornada; clasificación acumulada y partidos de la fecha.
- Última jornada por defecto, con clasificados confirmados mediante los cruces archivados, no por una regla inferida a posteriori.
- Comparativa de terceros en competiciones con seis grupos (cuatro plazas) y de segundos en Mundial (una plaza).
- Liga de Naciones: campeón, ascensos y descensos a partir de las ligas del siguiente ciclo archivadas.
- Conserva el grupo y la jornada al consultar fichas o equipos.
- En las jornadas anteriores no se anticipan clasificados ni campeón. Si faltan datos del archivo, se advierte de la reconstrucción parcial.

Sin cambio de esquema, reglas deportivas, semillas ni simulación internacional atómica. Las jornadas se reconstruyen de las fechas de los partidos de grupo; la última conserva la clasificación oficial archivada.

Despliegue: verificar CI en ambas arquitecturas, realizar copia offsite verificada, cambiar la rama en Coolify y conservar el volumen existente. Reversión a `v2-dotnet-stable1.0` si fuera necesario. Véase [2.0.0](RELEASE-2.0.0.md).
