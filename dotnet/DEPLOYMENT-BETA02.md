# Beta 0.2 — gestor de partidas

Rama `v2-dotnet-beta0.2`. No cambiar aún el despliegue privado hasta que las
Actions x64 y ARM64, incluida games-smoke, terminen correctamente.

## Actualización conservadora

1. Desde el centro de control de beta 0.1, comprobar las copias automáticas y
   conservar una copia verificada fuera del VPS. Esperar todas las simulaciones.
2. En Coolify modificar únicamente la rama a `v2-dotnet-beta0.2`. Mantener
   `PFS_DATA_VOLUME=pfs-beta01-live`, token, hash, red y protocolo HTTP internos.
   Recargar el Compose, modo Raw, sin dominios ni puertos adicionales.
3. Desplegar manualmente. La primera apertura registra la SQLite que ya existe
   como **Partida original**, en la misma ruta. No se copia ni mueve.
4. Entrar como administrador y abrir **Partidas**. Crear una partida vacía no
   cambia la activa. Para abrirla, escribir CAMBIAR: se bloquean nuevas
   operaciones, se guarda la selección y Web se detiene de forma controlada.
   Docker restart: unless-stopped vuelve a iniciarlo. El túnel sigue activo;
   puede haber unos segundos de indisponibilidad. Actualizar la página.
5. Inicializar las competiciones que se deseen en la nueva partida. Volver a
   la original con el mismo procedimiento y verificar los resultados antiguos.

## Almacenamiento y protección

El archivo original no se mueve. Las partidas nuevas tienen UUID internos y
se guardan bajo `/data/football-v2.db.games/<id>/football.db`. Los nombres de
usuario no son rutas. El registro JSON se reemplaza atómicamente; el bloqueo del
archivo original sigue siendo exclusivo para todas las partidas. La base activa
también conserva su propio bloqueo. Cada partida tiene su directorio separado
de backups y mantiene la retención configurada. Las claves del sitio son comunes.
No se expone el socket Docker ni se montan rutas nuevas del host.

Archivar es reversible y no elimina datos ni libera disco; desarchivar permite
volver a abrir la partida. La partida activa no se puede archivar. Las operaciones
exigen administrador, CSRF y ausencia de simulaciones pendientes o en curso.
Las copias automáticas y su descarga están disponibles desde el centro de control
de la partida activa. La partida original permanece incluso ante un rollback.

Esta entrega no incluye borrado irreversible ni carga de backups externos desde
el navegador. La restauración de un archivo externo sigue el procedimiento
verificado de beta 0.1 a un volumen nuevo; no debe sobrescribirse una base activa.
Monitorizar disco: tres copias por partida pueden ocupar bastante espacio.
Mantener una copia fuera del VPS. El acceso público no se habilita por defecto.

## Recuperación

Si el reinicio se demora, comprobar el estado web en Coolify; no lanzar un segundo
contenedor. Si se necesita arrancar la partida original sin el gestor, configurar
`PFS_GAMES_ENABLED=false` y redesplegar. La selección guardada no se elimina:
al reactivar la opción se retoma esa selección. Si hay una partida dañada,
mantener el gestor deshabilitado hasta revisar el registro y restaurar desde
una copia. No editar games.json con el servicio ejecutándose. También se puede
volver a la rama beta 0.1 sin mover ni borrar archivos. No usar prune ni down -v.

En desarrollo el gestor está deshabilitado por defecto. Para probarlo con una
base dedicada, `Games__Enabled=true`, `Games__RestartOnSwitch=false` y reinicio
manual del proceso tras seleccionar. El Compose de Coolify habilita ambos
automáticamente. No funciona con SQL Server.

## Corrección Beta 0.2.1

Rama `v2-dotnet-beta0.2.1`: cambiar solo la rama de Coolify conservando el volumen de ensayo, los secretos y el modo Raw. La activación devuelve una página de espera completa antes de apagar Web; el navegador consulta un endpoint administrativo sin caché que confirma el ID cargado por el proceso, no únicamente la selección en games.json. Los 502 breves durante un reinicio se tratan como errores transitorios del sondeo, sin navegar a la página de error del proxy. Si pasan dos minutos, se ofrece repetir la comprobación sin enviar otra activación. No garantiza disponibilidad de otras pestañas durante el reinicio. El registro y las bases de datos no cambian de formato; se puede volver a beta 0.2.
