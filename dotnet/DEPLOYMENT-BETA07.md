# Beta 0.7 — Identidad, clubes y futbolistas
Base estable: beta 0.6. Se amplían las rutas públicas existentes /ClubHistory,
/Career y /Statistics; no hay migraciones, nuevas tablas, reglas Access ni cambios
en la simulación o economía.

- Club: identidad por catálogo (si existe), ciudad y estadio registrados,
  primera posición por grupo y finales coperas inequívocas, trayectoria,
  plantilla por curso, secciones/filiales por institución en el curso,
  rivalidades confirmadas de Johto mediante identificadores de catálogo.
  Otros clubes de la ciudad no se consideran automáticamente rivales.
- Economía/ciclo de vida: hasta 12 instantáneas pertinentes, incluidas sucesoras
  donde la entidad desaparece. Alta económica no equivale a fecha histórica de
  fundación. Los clubes refundados conservan identificadores independientes.
  El palmarés internacional está en su propia pestaña, con proyección sin actas.
- Futbolista: trayectoria doméstica, títulos por pertenencia a plantilla
  (no prueba de participación), mercado por identidad (hasta 40 instantáneas
  relacionadas incluyendo sucesoras), retirada únicamente por evento registrado,
  deduplicación de movimientos interregionales. Participaciones FIFP en pestaña
  separada, ligadas al curso anterior y verificadas por ID, nombre y nacimiento
  en la convocatoria; una edición se lee a la vez.
- Distinciones: Bota de Oro, portero, asistente y once ideal estadístico 4-3-3
  cuando existe cobertura completa. La elección no es un premio persistido ni
  una evaluación táctica; el motor no registra todas las acciones defensivas.
- Sin nuevas operaciones de escritura en las fichas. No se inventan historias
  ausentes, años de fundación, movimientos ni estadísticas históricas.

CI: pruebas domésticas con Alola real, proyecciones FIFP sintéticas, perfiles
y Chromium x64 a siete anchos, motor, almacenamiento, seguridad, Docker/Coolify,
persistencia y copia cifrada. Tras CI verde, conservar una copia reciente y
cambiar solo rama a v2-dotnet-beta0.7. Mantener pfs-beta04-production y las
variables del túnel y admin. Rollback: regresar a v2-dotnet-beta0.6.
