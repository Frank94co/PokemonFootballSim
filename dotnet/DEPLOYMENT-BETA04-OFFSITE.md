# Beta 0.4 — copia externa y restauración ensayada

Herramienta independiente de Coolify: no cambia el sitio, las variables, el volumen
ni la versión de la SQLite. Usa Python 3.10+ (Ubuntu 24.04), Docker y rclone.
OneDrive o Google Drive mediante un remoto `crypt` dedicado: nunca subir
directamente al remoto sin cifrado. No exponer rclone.conf ni credenciales al sitio.

## 1. Configuración del proveedor

En el VPS como root, instala rclone desde Ubuntu (o la distribución oficial
si el paquete no resulta compatible con tu proveedor):

```sh
apt update
apt install -y rclone
rclone version
umask 077
rclone config
```

Crea un remoto nuevo `pfsdrive` de tipo `onedrive` (alternativa: `drive`
para Google Drive). Sigue las preguntas de rclone; los números cambian según
la versión, selecciona por nombre. Si pide autorización desde otro equipo,
instala rclone de versión compatible en Windows, ejecuta exactamente la orden
`rclone authorize ...` que muestra el VPS y copia el resultado únicamente en
la consola del VPS, nunca al chat. Selecciona tu OneDrive y confirma.
Comprueba `rclone lsd pfsdrive:` (solo lista carpetas).

Con `rclone config` crea otro remoto `pfscrypt` de tipo `crypt` que envuelva
`pfsdrive:PokemonFootballSim-Encriptado`. Activa cifrado de los nombres de
archivos y directorios (standard / true), usa una contraseña larga aleatoria y
una segunda contraseña/salt independiente. Guárdalas fuera del VPS, en un
gestor de contraseñas, y conserva una copia segura de rclone.conf fuera del
servidor. La pérdida de ambas impediría descifrar las copias. El password
obscure de la configuración no equivale a cifrarla; protégela con permisos
root-only. Si cifras además la configuración de rclone necesitarás gestionar
su desbloqueo para el timer; no almacenes contraseñas en Git ni en Coolify.

```sh
chmod 700 /root/.config/rclone
chmod 600 /root/.config/rclone/rclone.conf
rclone listremotes --long
rclone lsd pfscrypt:
rclone about pfsdrive:
```

El último comando depende de la disponibilidad de cuotas del proveedor.
Documentación: https://rclone.org/onedrive/, https://rclone.org/drive/,
https://rclone.org/crypt/, https://rclone.org/remote_setup/.

## 2. Primer ensayo (sin producción)

Obtén los scripts del repositorio, por ejemplo mediante git clone en una
carpeta separada, o copia los archivos desde la rama beta 0.4 por SCP. Si el
repositorio es privado, usa tu mecanismo Git habitual; no pongas credenciales
en el comando. Instala `dotnet/ops/offsite-backup.py` en
`/opt/pfs-offsite/offsite-backup.py`, con propietario root y permisos 700.

```sh
install -d -m 700 /opt/pfs-offsite /var/lib/pfs-offsite
docker volume inspect pfs-beta01-rehearsal --format '{{.Name}} -> {{.Mountpoint}}'
df -h /
python3 /opt/pfs-offsite/offsite-backup.py snapshot \
  --volume pfs-beta01-rehearsal --remote pfscrypt:
```

No iniciar otra simulación, cambiar o borrar partidas durante el primer ensayo.
El script toma la copia vía SQLite Online Backup API, incluida la escritura
confirmada en WAL. Comprueba quick_check y tablas PFS, comprime a gzip, sube
a un directorio con fecha UTC y sufijo aleatorio y verifica SHA-256 leyendo
cada objeto de vuelta desde el remoto cifrado. En local usa espacio temporal
para una sola partida (se comprueba margen de dos veces su tamaño + 256 MiB).
La operación usa tiempo de CPU y descarga además de subida: mejor fuera de
las simulaciones. No se hace una transacción global de todas las bases; cada
partida es consistente en su propio instante. Si cambia el registro de
partidas durante la copia, no se escribe el marcador de conjunto completo.
Los registros vacíos nunca abiertos se guardan como placeholders vacíos.

El último mensaje debe ser `COPIA COMPLETA VERIFICADA: <ID>`. Sin marcador
`complete.json` no se permite restaurar. Un fallo puede dejar archivos
remotos huérfanos; no se borra nada automáticamente. Nunca usar rclone sync,
purge o delete sobre la raíz del remoto.

Se incluyen todas las partidas registradas, activas, archivadas y vacías,
más el catálogo (games.json). No se incluyen claves Data Protection,
credenciales, los archivos de importación pendientes ni el histórico de
backups manuales/automáticos. Conserva éstos por separado si los necesitas.
El respaldo no mueve ni modifica la SQLite de producción.

## 3. Ensayo de recuperación

```sh
rclone lsf pfscrypt:snapshots --dirs-only
# Sustituye ID por el mostrado en COPIA COMPLETA VERIFICADA.
python3 /opt/pfs-offsite/offsite-backup.py restore \
  --remote pfscrypt: --snapshot ID --output /root/pfs-restauracion-ensayo
du -sh /root/pfs-restauracion-ensayo
```

La carpeta de salida debe no existir. Se comprueba SHA-256, se descomprime,
se verifica SQLite y se reconstruyen las rutas de todas las partidas, con
el registro original. La restauración necesita espacio para todas las DB
descomprimidas más la copia comprimida de una partida. No se activa ninguna
partida ni se modifica el volumen. Para usarla en Coolify, primero verificar
en un volumen nuevo, copiar los archivos restaurados con propietario UID/GID
1654 (confirmar en el contenedor), conservar el volumen anterior, y cambiar
solamente PFS_DATA_VOLUME con los servicios detenidos; no sobrescribir el
volumen en funcionamiento. Las claves del sitio se vuelven a generar en un
volumen restaurado: volver a autenticarse. No hace falta reinstalar Coolify.
Valida el historial y las partidas en la aplicación antes de promoverla.

## 4. Programación semanal (después de la restauración de ensayo)

Instala `dotnet/ops/pfs-offsite.service` y `dotnet/ops/pfs-offsite.timer` en
`/etc/systemd/system/`. Crea configuración root-only:

```sh
umask 077
cat > /etc/pfs-offsite.conf <<'CONF'
PFS_VOLUME=pfs-beta01-rehearsal
PFS_REMOTE=pfscrypt:
CONF
chmod 600 /etc/pfs-offsite.conf
systemctl daemon-reload
systemctl enable --now pfs-offsite.timer
systemctl list-timers pfs-offsite.timer
journalctl -u pfs-offsite.service -n 100 --no-pager
```

Propuesta inicial: domingo a las 04:00 America/Bogota. Persistent=true permite
recuperar una ejecución perdida al arrancar el servidor. La copia automática
local de PFS continúa diariamente según su propia configuración. Ajustar
PFS_VOLUME expresamente cuando se pase a producción (no seleccionar el volumen
por nombre supuesto). Para ejecutar manualmente: `systemctl start pfs-offsite.service`.
Para pausar futuras ejecuciones: `systemctl disable --now pfs-offsite.timer`
(no borra copias ya hechas). No redirigir la copia al volumen live hasta haber
confirmado qué partida se quiere publicar.

No hay poda remota automática: así no se pierde un respaldo bueno por error
de configuración. Revisar la cuota y el tamaño de los primeros conjuntos;
decidir una retención (p. ej. 3 semanales + copias manuales antes de
actualizaciones) después de medir y verificar una restauración. No confundir
retención local de PFS con la externa. Las copias en una cuenta accesible desde
el VPS no son inmutables frente a un compromiso de root; conservar también
una copia independiente en PC/u otro proveedor.

## 5. Prueba automatizada

`python3 dotnet/tests/offsite-backup-smoke.py` usa un remoto crypt REAL de rclone
sobre un directorio temporal, no credenciales reales. Prueba una base abierta
en WAL, una archivada, un placeholder vacío, rechazo de un remoto no cifrado,
restauración, rechazo de sobrescritura, checksums y ausencia de marcador.
La prueba no sustituye la autorización, cuota ni transferencia reales de
OneDrive/Google Drive. 
