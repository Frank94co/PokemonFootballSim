# Beta 0.5 — portal público de la FIFP

La rama `v2-dotnet-beta0.4` se conserva como versión estable. El cambio no modifica
ni el esquema SQLite ni las reglas de simulación. La portada se sirve desde el
Index existente (sin región ni curso). Los enlaces a las federaciones conservan
las rutas y la selección de temporada existentes. El buscador usa GET en el mismo
Index con `handler=Search`; no requiere un nuevo public path en Access.

## Portada
- Resumen calculado del registro de cursos y ediciones FIFP, sin decodificar fichas.
- Nueve federaciones con los colores del catálogo; enlaces al último curso
  completado de cada rama (o al más reciente disponible si aún no hay uno).
- Hasta tres campeones recientes por rama, solo en primeras divisiones con
  un primer puesto inequívoco en el último curso cerrado. No se infiere un
  campeón regional de las ligas insulares de Alola ni de grupos múltiples.
- Enlaces a palmarés, competiciones internacionales, buscador y declaración
  de proyecto ficticio no oficial, iniciado en 2020.

## Buscador
- Nombre de club o ciudad, nombre/apellido de futbolista; región, rama y año.
- Por defecto, último curso registrado por región y rama, incluyendo curso
  preparado; las búsquedas históricas requieren seleccionar el año.
- Límite 40 clubes y 40 futbolistas, con indicación de resultados adicionales.
  Los comodines SQL se tratan literalmente. Se consultan columnas pequeñas,
  no reportes ni gestión. SQLite LIKE no garantiza búsqueda insensible a todos
  los acentos/casos Unicode. Se puede adaptar un índice de búsqueda más adelante.
- Enlaces a historial, ficha de club y carrera del jugador. El acceso a las
  simulaciones sigue siendo exclusivamente administrativo.

## Pruebas
`dotnet build` y `python tests/production-smoke.py` desde dotnet. En Linux x64,
`PFS_BROWSER_TEST=true` verifica las páginas reales renderizadas a anchos 320,
360, 393, 430, 540, 650 y 1024 px. CI conserva las pruebas existentes de motor,
seguridad, persistencia, despliegue y copias. No se realizan peticiones contra
la partida oficial en estas pruebas.

## Despliegue
Conservar producción en beta 0.4 hasta que CI finalice. Verificar la copia
externa de `pfs-beta04-production` y mantener disponibles las otras partidas.
Probar primero localmente o en un entorno privado, no reemplazar el volumen
de producción por el de ensayo en el sitio público. Para promover, cambiar
solo la rama de Coolify a beta 0.5, mantener el mismo volumen, PFS_ADMIN_HASH,
túnel y políticas de Access. Revalidar la portada y el buscador en incógnito,
los endpoints administrativos y la UI móvil. Rollback: volver a la rama beta
0.4 sin modificar la base. No es necesario añadir rutas de Access.
