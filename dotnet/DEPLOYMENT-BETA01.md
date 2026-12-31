# Beta 0.1 — Hostinger KVM 2 con Coolify

Esta rama conserva el motor y el esquema de alpha 12.1. El objetivo es una
instancia en Ubuntu 24.04 / Coolify 4.7.13, con acceso privado por Cloudflare
Access + Tunnel. No se modifica Traefik, los otros proyectos, ni DNS de correo.
No se publican puertos nuevos. La base SQLite, las claves y los backups viven
en un volumen externo dedicado. No habilites despliegues automáticos ni previews
hasta verificar la restauración y la red.

## 1. Preparación del servidor

Desde SSH/terminal de Hostinger, comprueba RAM, disco, Docker y redes.
Verifica que el prefijo 172.30.93.0/24 no coincida con una red Docker u otra
red de la máquina. Si coincide, elige otro prefijo privado /24 libre y cambia
juntos PFS_SUBNET y PFS_PROXY_IP (IP fija de cloudflared dentro de ese prefijo).

```bash
free -h
df -h /
swapon --show
docker compose version
ip -4 route
docker network ls -q | xargs -r docker network inspect --format '{{.Name}} {{range .IPAM.Config}}{{.Subnet}} {{end}}'
```

Crea un volumen exclusivo para el primer ensayo vacío, **solo si no existe**.
No uses ningún volumen de Coolify, Mailcow u otra aplicación.
```bash
docker volume inspect pfs-beta01-rehearsal >/dev/null 2>&1 || docker volume create pfs-beta01-rehearsal
docker volume inspect pfs-beta01-rehearsal --format '{{.Name}}'
```
Si ese nombre ya existía, verifica su contenido y procedencia antes de usarlo;
no lo borres ni lo reutilices a ciegas.

## 2. Cloudflare: acceso privado antes de publicar

En Cloudflare One / Zero Trust, crea una aplicación Access de tipo Self-hosted
para el hostname exacto football.lukezar.dev y una política Allow que incluya
solo tus direcciones de correo (no Everyone ni Bypass). Usa un método de inicio
de sesión que ya tengas disponible, por ejemplo One-time PIN si está habilitado.
No pongas un wildcard ni modifiques políticas de otros hostnames.

Crea un túnel administrado remotamente llamado pfs-beta01 y elige Docker
como conector. Copia exclusivamente el token del túnel a una nota local
segura para pegarlo después en Coolify. No lo subas al repo ni lo envíes por chat.
Aún no crees la ruta publicada hasta verificar Access y el contenedor.

Referencia oficial:
https://developers.cloudflare.com/cloudflare-one/access-controls/applications/http-apps/self-hosted-public-app/

## 3. Crear el recurso de Coolify

Projects -> nuevo proyecto PokemonFootballSim -> production -> New Resource.
Selecciona Application / Public Repository, el repositorio
https://github.com/Frank94co/PokemonFootballSim, rama v2-dotnet-beta0.1.
Build Pack: Docker Compose. Base Directory: /.
Docker Compose Location: /compose.coolify.yaml.
Servidor: localhost. No configures dominios en Coolify para web ni tunnel.
Si Coolify genera alguno, elimínalo del recurso antes de desplegar.

En Advanced -> Docker compose -> Compose deployment selecciona **Raw (deploy
file as-is)**. No Connect to predefined network. No replicas ni previews.
Se usa una red exclusiva con la IP fija del túnel; no sustituir por las
etiquetas de Traefik ni abrir puertos. Si tu versión no ofrece Raw, detenerse
y revisar la interfaz antes de desplegar; no elijas una alternativa a ciegas.
Verifica el YAML generado, sin compartir valores de secretos.

En el PC, desde dotnet de alpha 12.1/beta:
```powershell
dotnet run --project src/Web -- --hash-admin-password
```
Introduce una contraseña nueva de al menos 16 caracteres fuera del chat.

Configura variables de entorno **de ejecución**, no build args:
| Variable | Valor |
|---|---|
| PFS_DOMAIN | football.lukezar.dev |
| PFS_ADMIN_USER | admin (o usuario tuyo) |
| PFS_ADMIN_HASH | hash generado, secreto |
| PFS_TUNNEL_TOKEN | token del túnel, secreto |
| PFS_DATA_VOLUME | pfs-beta01-rehearsal |
| PFS_SUBNET | 172.30.93.0/24 (si está libre) |
| PFS_PROXY_IP | 172.30.93.10 |
| PFS_WEB_MEMORY | 3g |
| PFS_WEB_CPUS | 1.5 |
| PFS_BACKUP_KEEP | 3 |
| PFS_AUTO_BACKUPS | true |
| PFS_PUBLIC_LAB | false |

Mantén el token y el hash ocultos (runtime only). No compartas docker inspect
sin filtro, docker compose config ni logs con secretos expandidos.

## 4. Primer despliegue sin partida real

Deploy manual. Espera a que web figure healthy. El túnel debe conectarse.
Revisa logs, no abras el puerto 8080 ni configures una ruta Traefik.
En el túnel publica exactamente football.lukezar.dev -> http://web:8080
y activa **Protect with Access** seleccionando la aplicación Access anterior
para que cloudflared valide su token. Asegúrate de que no exista una ruta
pública alternativa, que HTTPS esté activo y que no haya una regla DNS
en conflicto. No sustituyas registros del dominio raíz ni de correo.
No pongas una ruta publicada antes de tener Access restringido.

Comprueba primero que una ventana privada sin autenticar no acceda a la app.
Tras autenticarte en Access, entra en /Fifp y /Admin/Login, comprueba el centro
de control y ejecuta únicamente una prueba pequeña (p. ej. Alola femenina).
Verifica acceso desde Android y que una sesión sin privilegios no pueda mutar
datos. No habilites el laboratorio público.

## 5. Restauración (después de validar el ensayo)

En PC, generar copia consistente mediante --backup-sqlite, ajustar origen real,
usar destino nuevo y transferir por SCP a un directorio privado del VPS.
Ver [alpha 12](DEPLOYMENT-12.md). Nunca subas la base al repositorio.
No sobrescribir la del ensayo. En Coolify Stop **solo** este recurso; confirmar
que web no está ejecutándose. Crear un volumen externo nuevo y vacío
(pfs-beta01-live). Se restaurará antes de volver a desplegar. Mantener intacto
pfs-beta01-rehearsal, que servirá como vuelta atrás. El usuario del contenedor
de la imagen .NET es no-root; comprobar su UID real en la imagen antes de
copiar, y otorgarle propiedad del archivo, /data, /data/keys y /data/backups.
Verificar quick_check de la copia con SQLite; no copiar una SQLite activa
sin su backup online. No mover ni borrar WAL de la partida de origen.

Actualizar solo PFS_DATA_VOLUME a pfs-beta01-live y desplegar manualmente.
Verificar el curso histórico, las claves y una copia automática antes de
simular. El procedimiento exacto de carga se ejecutará con los nombres y UID
reales obtenidos después del primer despliegue; no adivinarlos.

## Límites y rollback

El servicio web está limitado a 3 GiB y 1.5 CPU; cloudflared a 256 MiB y
0.25 CPU. No son cuotas de compilación de imágenes. Mantén otros proyectos
intactos, monitoriza RAM y disco en hPanel y Centro de control.
Si falla el despliegue, detener solo este recurso; no ejecutar prune ni
down -v. Volver al volumen de ensayo o commit anterior sin sobrescribir
la partida. Mantener la beta privada hasta validar carga real y copias
externas. No hay DNS, Access, túnel o servidor configurado desde GitHub.
