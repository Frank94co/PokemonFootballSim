# Alpha 12 — despliegue controlado

Esta rama no publica por sí sola ni cambia las reglas del simulador. El formato
SQLite sigue siendo el de alpha 11.2; antes de actualizar guarda una copia
consistente. No se necesita contratar una base de datos. Hace falta un host
Linux duradero con disco local persistente; Cloudflare no sustituye el host.

## 1. Pruebas de aceptación

En Windows o Linux con .NET 10 y Python 3, desde dotnet:
```powershell
dotnet build
dotnet run --project tests/Engine.Tests
python tests/storage-smoke.py
python tests/performance-codec-smoke.py
python tests/production-smoke.py
python tests/import-python-smoke.py
python tests/import-python-johto-smoke.py
python tests/import-python-sinnoh-smoke.py
```
El smoke ampliado incluye laboratorio público aislado, CSRF, cuotas, privacidad,
scheduler, retención de backups y cabeceras simuladas de túnel. Usa archivos
temporales. La rama incluye una validación Linux x64 y ARM64 en GitHub Actions
si las credenciales permiten publicar el workflow y Actions está habilitado.
No se sube la DB del usuario ni secretos al runner.

Con Docker en Linux/WSL2 (sin tocar la partida):
```bash
cd dotnet
bash tests/linux-rehearsal.sh
```
Crea un proyecto de Compose aleatorio, puertos loopback 18080/18443, subred
172.30.92.0/24, base vacía, contraseña aleatoria y límites de 3 GiB y 2 CPU
para Web, 256 MiB/0.5 CPU para el proxy. Comprueba HTTPS local, backup
automático/consistente, reinicio y persistencia; destruye exclusivamente
sus propios volúmenes temporales al finalizar. Si la subred o puertos están
ocupados, detener la prueba, nunca eliminar recursos de producción. Usa
curl -k solo con el certificado local de ensayo; no en producción.

El ensayo sintético no comprueba todavía el rendimiento con el histórico
real, una VM de 4 GiB o visitantes concurrentes: para ello cargar una copia
de football-rendimiento-112.db en un volumen de ensayo, y repetir global
sobre el primer curso no simulado. Revisar docker stats, docker compose
logs, inspección de OOM y los JSON de rendimiento.

## 2. Servidor

Objetivo inicial: 4 GiB RAM, 1–2 vCPU/ARM64 o x64, disco local persistente
de al menos 30–50 GiB. Los límites Compose son `PFS_WEB_MEMORY=3g` y
`PFS_WEB_CPUS=2.0`, ajustables al host; no equivalen a una garantía de
servicio público. Dejar margen para OS, Docker, crecimiento de DB,
backups e imágenes. Si solo hay 1 CPU, usar `PFS_WEB_CPUS=1.0`.
No habilitar el laboratorio público hasta validar capacidad y seguridad.

Desde la carpeta dotnet del servidor, copiar .env.example a .env
(`chmod 600 .env`). No publicar este archivo ni los archivos DB en GitHub.
Generar el hash administrativo en el PC en una consola interactiva:
```powershell
dotnet run --project src/Web -- --hash-admin-password
```
Poner el hash generado en PFS_ADMIN_HASH, no la contraseña.
PFS_DOMAIN=football.lukezar.dev (propuesta; ajustar si se prefiere otro).
PFS_PUBLIC_LAB=false hasta la apertura. No se ha reservado el dominio
ni se ha creado ninguna infraestructura.

Elegir uno de los dos modos siguientes; **no ejecutar ambos** sobre el
mismo volumen. Los ejemplos usan un proyecto Compose explícito y estable
`pfs`, para no perder el volumen al cambiar de carpeta.

### Opción recomendada: Cloudflare Tunnel (sin puertos web públicos)

En Cloudflare, crear un túnel administrado remotamente y añadir el hostname
`football.lukezar.dev` como aplicación publicada, servicio
`http://web:8080` (HTTP es el salto privado dentro de Docker).
Guardar el token del túnel en PFS_TUNNEL_TOKEN en .env. Nunca enviarlo
por chat, pegarlo en GitHub ni mostrar la salida de docker compose config
con los secretos expandidos. El contenedor usa TUNNEL_TOKEN para conectarse
a Cloudflare. Permitir las conexiones salientes de cloudflared según su
documentación actual. Configurar HTTPS en el borde (redirección HTTP a HTTPS).
No usar workers ni reglas que sobrescriban las cabeceras del cliente.

```bash
docker compose -p pfs -f compose.tunnel.yaml build web
# Restaurar el backup antes de iniciar si ya tienes una partida.
docker compose -p pfs -f compose.tunnel.yaml up -d
docker compose -p pfs -f compose.tunnel.yaml ps
docker compose -p pfs -f compose.tunnel.yaml logs -f web tunnel
```

No se publica 8080, 80 ni 443. El túnel ocupa la IP interna confiable;
ASP.NET solo acepta CF-Connecting-IP y X-Forwarded-Proto HTTPS provenientes
de ese contenedor, y restringe el hostname. No abrir 8080 en el firewall.
La prueba de cabeceras locales no sustituye la validación extremo a extremo.
La imagen cloudflared se puede fijar mediante PFS_TUNNEL_IMAGE; fijar
una versión/digest validado antes de publicar. Referencias:
https://developers.cloudflare.com/tunnel/reference/run-parameters/
https://developers.cloudflare.com/fundamentals/reference/http-headers/

### Alternativa: Caddy con DNS directo

En Cloudflare, crear un registro A/AAAA para el subdominio apuntando al
servidor y dejar DNS-only (sin proxy). En .env, PFS_BIND_ADDRESS=0.0.0.0,
PFS_HTTP_PORT=80 y PFS_HTTPS_PORT=443. Abrir 80/443 en el firewall y no 8080.
Caddy termina HTTPS. En este modo Cloudflare solo presta DNS: la IP
del origen es visible y no hay WAF/CDN de Cloudflare; no activar el proxy
naranja sin configurar/verificar adecuadamente la cadena de proxies.
La opción Tunnel evita esa necesidad.

```bash
docker compose -p pfs -f compose.yaml build web
docker compose -p pfs -f compose.yaml up -d
```

## 3. Restaurar una partida existente

Usar el backup consistente CLI en el PC. Ejemplo:
```powershell
$source = "$env:LOCALAPPDATA\PokemonFootballSim\v2\football-rendimiento-112.db"
$dest = "$env:USERPROFILE\Documents\football-produccion.db"
dotnet run --project src/Web -- --backup-sqlite "$source" "$dest"
```
Ajustar al archivo autoritativo y no sobrescribir. Transferir por SCP/SFTP
a almacenamiento privado, nunca GitHub. En servidor **antes de iniciar
Web**, ejecutar en el proyecto elegido (ejemplo Tunnel):
```bash
docker compose -p pfs -f compose.tunnel.yaml stop web
docker compose -p pfs -f compose.tunnel.yaml run --rm --no-deps -T --entrypoint sh web -c 'umask 077; test ! -e /data/football-v2.db && test ! -e /data/football-v2.db-wal && cat > /data/football-restore.tmp && mv /data/football-restore.tmp /data/football-v2.db' < /ruta/privada/football-produccion.db
docker compose -p pfs -f compose.tunnel.yaml up -d
```
Falla si ya existe DB. Si hay que reemplazar un volumen existente, crear un
nuevo proyecto/volumen y conservar el antiguo; no ejecutar down -v sobre
producción. Conservar una copia local externa.

## 4. Backups automáticos

Por defecto Compose habilita las copias locales verificadas en
/data/backups/automatic; primer backup al arrancar si no existe uno reciente,
luego cada 24 horas, conservación de 3. Si el simulador está activo, espera
y reintenta cada minuto. Los archivos automáticos previos solo se podan
después de verificar la nueva copia. Los manuales quedan fuera de rotación.
PFS_AUTO_BACKUPS, PFS_BACKUP_INTERVAL_HOURS (1–168) y PFS_BACKUP_KEEP (1–30)
controlan estos parámetros. Reservar espacio para la DB más **cuatro**
copias si se conservan tres (incluye la nueva antes de podar), y margen
para WAL, imágenes, OS y crecimiento.

```bash
docker compose -p pfs -f compose.tunnel.yaml exec -T web ls -lh /data/backups/automatic
docker compose -p pfs -f compose.tunnel.yaml logs web
```
Descargar regularmente una copia verificada a tu PC o almacenamiento externo
privado (cambiar <nombre> por el archivo listado):
```bash
docker compose -p pfs -f compose.tunnel.yaml cp web:/data/backups/automatic/<nombre>.db ./<nombre>.db
```
No es backup fuera del servidor automático: pérdida del disco elimina tanto
partida como copias locales. Guardar .env y claves de sesión separadas,
privadas. Validar restauración en volumen aparte.

## 5. Laboratorio y acceso público

- Visitante: consultas deportivas; no puede simular el universo oficial,
  iniciar mercado, avanzar cursos, consultar Jobs ni descargar telemetría
  administrativa.
- Administrador: mismos controles que alpha 11.2.
- Laboratorio público opcional `PFS_PUBLIC_LAB=true`: 1–5 cursos desde 2026,
  una repetición, región y rama seleccionables. Un trabajo en todo el sitio,
  comparte el gate para no solaparse con simulaciones y backups; solicitud
  por IP cada 2 min, intervalo global mínimo 15 s. Timeout cooperativo 90 s.
  El informe solo está disponible con la cookie aleatoria del visitante,
  hasta 15 min tras completar y sujeto a máximo 12 informes en memoria.
  No persistencia, no historial de visitas, no creación de cursos ni Jobs
  de producción. Reiniciar borra los informes temporales.
- Activar el laboratorio solo tras pruebas reales. No garantiza resistencia
  a DDoS. Revisar límites de Cloudflare, no cachear páginas dinámicas; probar
  desde Android con/sin sesión. Cambiar PFS_PUBLIC_LAB y recrear web
  (`docker compose -p pfs -f compose.tunnel.yaml up -d web`).

## Estado

Cambios de despliegue y pruebas preparadas. En el entorno de edición no
hay .NET ni Docker. Pruebas Python de almacenamiento y fixtures ejecutadas.
El sitio aún no está publicado. Hosting, dominio, túnel, pruebas ARM64
reales y restauración externa pendientes de aceptación.
