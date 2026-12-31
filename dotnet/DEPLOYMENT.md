# Alpha 10: preparación para publicar

> Para alpha 12 usa la [guía actualizada](DEPLOYMENT-12.md). Este documento conserva las instrucciones históricas.

La rama C# se mantiene en `v2-dotnet`. No hay migración de esquema ni cambios en las reglas o el historial de alpha.9.1. Esta versión **no publica automáticamente** ningún sitio. Está pensada para una sola instancia ASP.NET Core, con una base SQLite en disco persistente y un proxy HTTPS.

## Modalidades

- **Local (predeterminada):** solo conexiones desde loopback, sin contraseña. El uso anterior con `http://localhost:5080` continúa igual. Las conexiones de otro dispositivo de la red se rechazan de forma intencionada; para Android usa el modo público HTTPS.
- **Public:** cualquier visitante consulta las páginas deportivas y la economía ficticia; solo el administrador puede inicializar, simular, avanzar, ejecutar/cancelar trabajos o descargar informes del laboratorio. Se esconden los botones y además se rechazan las mutaciones mediante el servidor (403 para POST anónimo). No se exigen cuentas de visitante.
- Una única cuenta administrativa con contraseña fuerte (mínimo 16 caracteres al generar el hash), cookie HttpOnly, Secure en producción, SameSite Strict, duración de ocho horas y protección antifalsificación. Cambiar el usuario o hash invalida las sesiones anteriores.
- Solo se aceptan cabeceras reenviadas de una IP de proxy explícitamente confiable. Las visitas públicas no HTTPS se rechazan. Los límites de peticiones (100/min/IP y cuatro consultas simultáneas en conjunto; acceso 8 intentos/min/IP) reducen abuso, pero no sustituyen una protección de infraestructura contra DDoS. Las proyecciones deportivas no archivadas se reservan al administrador; los resultados confirmados siguen disponibles.

## Actualizar y probar en Windows

Detén la aplicación; realiza una copia antes de actualizar. Desde el directorio del repositorio:

```powershell
git switch v2-dotnet
git pull --ff-only origin v2-dotnet
cd dotnet
dotnet build
dotnet run --project tests/Engine.Tests
python tests/production-smoke.py
dotnet run --project src/Web -- --urls http://localhost:5080
```

El smoke test usa una base temporal independiente: prueba login/logout, CSRF, acceso público, bloqueo de mutaciones, backup y segunda instancia. No toca la partida de usuario. El comando de laboratorio mantiene su función.

## Probar modo público sin servidor (solo PC, no exponer al LAN)

En otra consola PowerShell, estando en `dotnet`:

```powershell
$hash = dotnet run --project src/Web --no-build -- --hash-admin-password
$env:Site__Mode = "Public"
$env:Site__AdminUser = "admin"
$env:Site__AdminPasswordHash = $hash.Trim()
$env:Site__KeysDirectory = "$env:LOCALAPPDATA\PokemonFootballSim\v2\keys"
$env:ASPNETCORE_ENVIRONMENT = "Development"
$env:Site__AllowInsecureLoopback = "true"
dotnet run --project src/Web --no-build -- --urls http://127.0.0.1:5080
```

Genera una contraseña larga, aleatoria y única; el programa pide el texto sin mostrarlo en la consola interactiva y devuelve un hash. No incluyas el texto en los comandos, código o GitHub. Esta excepción HTTP solo funciona en Development desde loopback. En producción **no se permite**. Para volver a Local detén la app y cierra esa consola (las variables solo afectan ese proceso/sesión). El directorio de claves no se debe compartir ni publicar.

## Docker Compose con un dominio propio

Requisitos: servidor Linux con Docker Engine y Compose v2, acceso entrante a 80/443, un dominio con DNS apuntando al servidor, y disco suficiente para DB, backups e imágenes. No se requiere contratar PostgreSQL; SQLite queda en un volumen de Docker. El alojamiento del servidor o dominio puede tener coste. No es un despliegue directo a Vercel: la arquitectura requiere un volumen persistente y trabajador continuo.

Desde el repositorio, `cd dotnet`. Genera el hash en el PC mediante el comando anterior, crea `.env` a partir de `.env.example` en el servidor y rellena PFS_DOMAIN (nombre DNS real), PFS_ADMIN_USER y PFS_ADMIN_HASH (hash, no contraseña). Restringe permisos del archivo (`chmod 600 .env`). No uses el dominio de ejemplo en producción. La IP privada del proxy es 172.30.91.10; si la subred colisiona, modifica conjuntamente la sección networks y Site__TrustedProxy en compose.yaml.

```bash
docker compose build
docker compose up -d
docker compose ps
docker compose logs -f web
```

Caddy obtiene certificados HTTPS según la configuración DNS y conectividad. Solo el proxy publica puertos; web corre como usuario no root y el contenedor tiene raíz de solo lectura. Los datos y claves quedan en el volumen `football_data`, y Caddy conserva certificados en sus propios volúmenes. El servicio no debe escalarse a varias réplicas; no montes SQLite en un sistema de archivos de red ni uses dos rutas/symlinks distintos a la misma DB. El bloqueo de archivo coordina procesos de PFS, no otros programas externos. El modo público de esta alfa solo admite SQLite; SQL Server queda disponible para pruebas locales, no validado en producción.

Puedes abrir el sitio desde Android por HTTPS y entrar como administrador desde el enlace de acceso. Los trabajos globales/laboratorio continúan mientras el host esté operativo. Reinicios pueden interrumpir trabajos; los pasos ya guardados se conservan y se puede relanzar la ejecución. Las simulaciones regionales directas aún duran lo que dure la solicitud HTTP; para ejecución prolongada usa el trabajo global.

## Copia consistente de SQLite

No copies el archivo .db activo con el explorador: SQLite podría tener datos en WAL. Usa la API de backup, que toma una instantánea y ejecuta `PRAGMA quick_check` antes de renombrar la copia. No sobrescribe archivos existentes. Ejecútala preferiblemente sin una simulación pesada.

En Windows con la base por defecto, desde `dotnet`:

```powershell
$db = "$env:LOCALAPPDATA\PokemonFootballSim\v2\football-v2.db"
$dest = "$env:USERPROFILE\Documents\PFS-$(Get-Date -Format yyyyMMdd-HHmmss).db"
dotnet run --project src/Web --no-build -- --backup-sqlite "$db" "$dest"
```

Si usas una conexión personalizada, sustituye el origen por la ruta real. En Docker:

```bash
name="pfs-$(date +%Y%m%d-%H%M%S).db"
docker compose exec -T web dotnet Web.dll --backup-sqlite /data/football-v2.db "/data/backups/$name"
docker compose cp "web:/data/backups/$name" "./$name"
```

Guarda copias fuera del servidor, en almacenamiento privado. El backup de la DB no contiene el hash ni las claves de sesión. Conserva `.env` y las claves separadas y protegidas. Verifica que puedes restaurar una copia en un entorno temporal antes de usarla en producción.

## Llevar la partida existente al servidor

1. Crea una copia consistente con el comando anterior en tu PC; no subas la partida a GitHub.
2. Transfiere esa copia a una ubicación privada del servidor.
3. Antes de arrancar web, desde `dotnet`, con la configuración `.env` ya creada, copia la DB al volumen con el contenedor detenido. Este ejemplo falla si ya hay una DB en el volumen; nunca sobrescribe.

```bash
docker compose stop web
docker compose run --rm --no-deps -T --entrypoint sh web -c 'umask 077; test ! -e /data/football-v2.db && cat > /data/football-restore.tmp && mv /data/football-restore.tmp /data/football-v2.db' < /ruta/privada/pfs-backup.db
docker compose up -d
```

No ejecutes `docker compose down -v`: elimina volúmenes y datos. Para restaurar una partida ya instalada, detén primero web, conserva el volumen anterior y restaura en un volumen nuevo o prepara una copia con la aplicación parada. Nunca reemplaces SQLite con el servidor abierto. Detén web antes de ejecutar el Worker CLI sobre esa misma DB.

## Validación antes de publicarlo

- Compilar y ejecutar las pruebas deportivas y el smoke test.
- Comprobar las vistas como visitante y administrador en Android.
- Medir tiempos de consulta con la partida real, tamaño del volumen y duración de simulación global.
- Verificar backup/restauración, reinicio y persistencia de la base.
- Revisar HTTPS y que el puerto interno 8080 no esté publicado.
- Confirmar que el proveedor permite un contenedor y volumen persistentes y que las cuotas/costes encajan.

El entorno de edición no tenía SDK ni Docker, por lo que estas comprobaciones de ejecución deben realizarse en un entorno equipado. No es todavía un despliegue validado ni una auditoría de seguridad exhaustiva.
