# Estado Actual del Proyecto: Backend Taller Narbus

AV-0183: auditoría y refactorización modular del backend completada en Fases 0 a 5 (Fases 0-4 en commits `a21f541`..`e23cf09`; Fase 5 en working tree sobre `feature/refactor-di-advisory-locks-pg`). Incluyó higiene y traslado de 5 `GUIA_FRONTEND_*.md` a `docs/frontend/`, endurecimiento de `SECRET_KEY`/CORS/`/uploads`/`compare_digest`/lifespan, desacoplamiento de `neumaticos_router.py` y `app/api/publica/router.py` a 4 capas con RBAC `SUPERVISOR`/`ADMIN` en cambio de estado de reportes y lectura async en `video_processor.py`, partición de `TallerRepository` (6 sub-repositorios), `CuadrillaService`, `AveriasService`, `supervision/api/router.py` y `supervision_repository.py` preservando contrato OpenAPI intacto (122 paths / 144 operaciones), más `app/core/pg_locks.py` en timers de WhatsApp/Telegram y `dependencies.py` en `auth`, `buses`, `formularios`, `supervision` y `taller`. Sin migraciones Alembic nuevas; verificaciones aprobadas (`compileall` exit 0, 50 pruebas unitarias/integración de seguridad, capas y DI/locks + 11 pruebas de timers y locks). Pendiente commit de Fase 5 e integración a `develop` bajo GitFlow.

AV-0175: comentarios nuevos de fallas y entrega de turno explican la acción, separan fallas reparadas/pendientes y distinguen la nota del mecánico. Eliminada la aprobación anticipada redundante de Gestión de Buses; tomar o asignar una nueva falla genera tipo ASIGNACION. 122 casos aprobados entre regresión y verificación final de los dos casos nuevos; cinco fallos ajenos reproducidos con servicios de HEAD (repuestos y tiempos de taller). Historial almacenado conservado; etiquetas visibles pendientes de traducción en frontend. Ver [guía de comentarios](GUIA_COMENTARIOS_BREVES_Y_ASIGNACION_GRUPAL.md).

AV-0174: plantilla visual de reportes registrada en Meta y backend adaptado a cuatro campos. La plantilla está pendiente de aprobación; 42 pruebas aprobadas.

AV-0173: plantilla visual de alertas configurada y texto de reportes de conductor aclarado. Meta aceptó dos mensajes de prueba; entrega pendiente de confirmación. 25 pruebas aprobadas.

AV-0172: avisos de WhatsApp por cada reporte de conductor, con cola transaccional, múltiples destinatarios y migración 043. Implementado y probado con Meta simulado; falta aplicar migración y activar configuración en el entorno. Ver [guía](../docs/WHATSAPP_SOLICITUDES.md).

AV-0167: Meta confirmó `alerta_taller` aprobada; token temporal renovado y
prueba local de una alerta mediante el endpoint aceptada por Meta. La prueba
usó ASGI en proceso y sustituyó la autenticación; falta confirmar recepción.
El envío automático sigue desactivado.

AV-0167: creación de fallas desde supervisión admite `fecha_reporte` opcional
con zona horaria, solo para SUPERVISOR/ADMIN y sin fechas futuras. Se conserva
`fecha_creacion` automática; el evento REPORTADA usa la fecha reportada y su
registro conserva la fecha de auditoría. Sin migración ni despliegue.
67 pruebas aprobadas. Contrato y ejemplos para frontend en
[fecha de reporte](../docs/FECHA_REPORTE_FALLAS_FRONTEND.md).

AV-0166: a petición del usuario se retiró la adaptación temporal a
`narbus_alertas` y se restauró el contrato original de cinco variables de
`alerta_taller`. El envío local quedó desactivado. 32 pruebas aprobadas.

AV-0165: prueba local del endpoint de alertas por WhatsApp con la plantilla
aprobada `narbus_alertas`: una alerta real procesada y aceptada por Meta.
El endpoint se ejecutó en proceso ASGI con la autorización sustituida para la
prueba y limitado a una alerta; la entrega al teléfono no está confirmada.

AV-0164: migración 042 aplicada y verificada en PostgreSQL local; destinatario de
prueba confirmado en Meta y plantilla `alerta_taller` registrada para revisión.
Meta la reporta PENDING; el envío permanece desactivado hasta su aprobación.

AV-0163: alertas por WhatsApp con Meta Cloud API implementadas en `feature/alertas-whatsapp`.
Timer configurable, envío manual protegido, historial paginado y deduplicación persistente
por alerta/severidad/destinatario. Reintentos 429 limitados; resultados inciertos no se
reenvían. Migración 042 autogenerada y verificada en SQLite y PostgreSQL desechables;
76 pruebas aprobadas. Configuración y plantilla en [guía operativa](../docs/ALERTAS_WHATSAPP.md).
Pendientes migración en destino, credenciales, plantilla aprobada y activación explícita.
La prueba antigua de integración de fase 5 falla también en HEAD sin estos cambios.

AV-0153: búsqueda por prefijo en tabla_ot y tabla_n_bus de GET /dashboard/solicitudes y en q (número/patente) de GET /taller/buses. El autocompletado del dashboard ya usaba prefijo. Filtros globales exactos conservados. Bandejas pendientes/mis-trabajos sin búsqueda textual; no se agregan parámetros nuevos. Verificación: 82 pruebas de regresión y buses aprobadas, más 8 casos nuevos del dashboard aprobados tras corregir un dato de prueba incompatible con una única OT activa por bus.

AV-0152: búsqueda por palabras en nombre/apellido/username compartida por usuarios y mecánicos. Rol VISUAL con consultas habilitadas y escrituras bloqueadas (403), incluidas rutas de autenticación opcional; login y refresh permitidos. Migración 040 y guía docs/ROL_VISUAL_Y_BUSQUEDA_USUARIOS.md. Implementación local; pendiente aplicación al entorno de despliegue e integración del frontend.

AV-0151: sincronización completa corregida en automático y script por instrucción del usuario: último registro de API por RUT prevalece; se actualizan existentes y se crean faltantes. Aplicado en Neon: 21 nuevos, 49 actualizados, 15 deshabilitados. Verificación: 353 coincidentes (128 activos, 225 inactivos), cero faltantes o diferencias. Solo 9 RUT inválidos omitidos; los duplicados ya no bloquean ni se omiten. 43 pruebas aprobadas. Activación del job mensual pendiente.

AV-0150: carga urgente aplicada a Neon el 05-11-2026: 207 conductores nuevos, 100 cuentas existentes conservadas. Verificación posterior: cero altas pendientes entre 307 RUT procesables. Se omitieron 103 registros de origen por RUT inválido o duplicados contradictorios. Script `scripts/incorporar_conductores_neon.py`; 37 pruebas aprobadas.

CON-SYNC-1: sincronización mensual de conductores implementada para el día 6 a las 23:59 en America/Santiago, con RUT normalizado y clave de cuatro dígitos. Registro mensual atómico y protección ante reintentos. Pendiente despliegue, migración 039, secreto y activación de Cloud Scheduler. Ver [guía operativa](../docs/SINCRONIZACION_CONDUCTORES.md).

REP-1: catálogo de repuestos vacío y registro de cantidades informativas por falla, con bitácora y anulación trazable. Sin importación Excel ni stock. Ver [contratos de repuestos](GUIA_FRONTEND_REPUESTOS_POR_FALLA.md). Migraciones 037 y 038 pendientes de aplicación al entorno correspondiente.

## Validación para publicación Git Flow (AV-0146)

- Cambios agrupados en `feature/bitacora-buses-pauta-supervision`: bitácora y cierre de cuadrilla, vínculo de buses y solicitudes, y pauta preventiva con múltiples revisores.
- Suite completa sobre los directorios del proyecto: **399 pruebas aprobadas**, incluidas integración, E2E y migraciones en PostgreSQL temporal local. Diez advertencias de deprecación de Starlette.
- `git diff --check` aprobado y una sola revisión final de Alembic: `034_pauta_mecanicos`.
- Flujo de publicación preparado: feature hacia `develop`, rama `release/2026.10.30-bitacora-pauta` hacia `main` y sincronización de `main` hacia `develop`.
- Las diferencias locales de esquema documentadas en AV-0145 siguen registradas para una tarea posterior.

## Confirmación de migración 034 en base local (AV-0145)

- Por instrucción del usuario, operación limitada a `narbus_taller_db` en localhost:5432, validando dirección real loopback `::1/128`; sin acceso a Neon ni cambios de configuración.
- La base ya estaba en `034_pauta_mecanicos` antes de ejecutar el upgrade, que resultó idempotente. Verificados 7 vínculos de revisores y cero revisiones anteriores con revisor sin asociación.
- `alembic check` local detecta diferencias ajenas a la tabla nueva: `taller_correcciones_visitas` ausente, expresión de índice de ciudades y nombre de restricción única de ubicación. Informe en `trazabilidad/auditoria/20261030_local_alembic_check.txt`; no se aplicaron correcciones adicionales.

## Varios revisores por punto de pauta (AV-0144)

- El supervisor/administrador puede enviar `mecanicos_ids: [2, 3]` por punto en el PATCH de pauta. La lista reemplaza la selección vigente; `mecanico_id` sigue aceptado como entrada individual compatible, sin combinar ambos campos.
- Respuestas de pauta incluyen `mecanicos_ids` y `mecanicos: [{id, nombre}]`; los campos singulares conservan al revisor de menor ID. Una revisión con varios ejecutores sigue contando como un solo punto.
- El POST del mecánico registra solo al autor autenticado, aunque pertenezca a una cuadrilla; no atribuye automáticamente el trabajo al equipo.
- Nueva migración **034_pauta_mecanicos**: tabla de relación, backfill del revisor previo y downgrade protegido ante múltiples ejecutores. Probada en PostgreSQL temporal, no aplicada en Neon.
- 61 pruebas de pauta/supervisión y 1 prueba PostgreSQL de migración/SQL aprobadas. Guía actualizada; sin despliegue.

## Mecánico ejecutor en pauta registrada por supervisión (AV-0143)

- El PATCH de pauta exige `mecanico_id` por punto revisado, validando rol MECANICO y usuario activo en una consulta por lote.
- La respuesta de pauta identifica al mecánico seleccionado; el supervisor/administrador del token figura como autor en la bitácora, junto con los revisores indicados en cada cambio.
- Desmarcar (`estado=null`) no admite mecánico ni observación. Un revisor inválido rechaza íntegramente el lote; los POST de taller/formularios mantienen su contrato.
- Selector frontend: `GET /api/v1/auth/mecanicos?q=&skip=0&limit=20`, etiqueta `nombre_completo`, valor `id`, total en `X-Total-Count`.
- Guía actualizada: [Pauta preventiva](../docs/frontend/GUIA_FRONTEND_PAUTA_PREVENTIVA.md). 32 pruebas locales aprobadas, sin migración ni despliegue.

## Gestión de pauta preventiva en supervisión (AV-0142)

- Nuevos `GET/PATCH /api/v1/supervision/solicitudes/{id}/pauta`, exclusivos de SUPERVISOR y ADMIN: catálogo activo completo con puntos revisados/pendientes y actualización parcial atómica.
- `estado=null` devuelve un punto a pendiente; `OK`, `DEFECTO` y `NO_APLICA` registran una respuesta. Actor del token, bitácora CHECKLIST, fecha de actualización y evento de tiempo real.
- El GET de detalle de supervisión omite `pauta_respuestas` y devuelve `pauta_resumen: {revisadas, total}`, contado en SQL sobre ítems activos. Los contratos anteriores de taller/formularios se conservan.
- Sin migración ni despliegue. Guía: [Pauta preventiva](../docs/frontend/GUIA_FRONTEND_PAUTA_PREVENTIVA.md).

## Bus de prueba 1 reparado con autorización (AV-0141)

- Autorización expresa del usuario: bus completamente ficticio y temporal en producción.
- Script idempotente aplicado: registro de catálogo **ID 51**, número **1**, patente **TEST-BUS-1**, tipo **PRUEBA FICTICIA**; OT 35 vinculada a ese ID.
- Verificación de solo lectura: el servicio de listado para mecánicos devuelve la tarjeta en la primera página con OT 35 pendiente y tres fallas pendientes/incompletas. El bus real ID 1/número 354 conserva sus datos.
- Se resuelve la escritura pendiente de AV-0140. El código de bitácora sigue local, sin despliegue; frontend debe usar `historial_avances` para avances de falla y `comentarios` para el chat general.

## Cierre de cuadrilla, avances únicos y vínculo de bus (AV-0140)

- La regla vigente de `terminar-avance` cierra todas las asignaciones y presencias activas de la OT, incluidas fallas distintas de los compañeros. `detalles_ids` conserva compatibilidad, pero no limita el cierre.
- `detalles[].historial_avances` entrega un solo mensaje por avance, con ID, autor y fecha originales. Las asignaciones normalizadas devuelven `comentario_avance_id` y no repiten el texto. No requiere migración ni filtrado frontend.
- Caso OT 7 verificado por lectura: una entrada 575 por cada falla 20/21/22/251 y cero copias del texto en sus asignaciones de respuesta.
- Alta normal de bus: ID generado y vínculo transaccional de solicitudes antiguas del mismo número sin FK; creación de solicitud reutiliza su OT activa.
- Origen del bus ficticio 1 confirmado en AV-0122: el script creó OT 35 sin catálogo. Reparación idempotente preparada con `TEST-BUS-1` e ID autogenerado; su ejecución fue rechazada por revisión automática y está pendiente de aprobación expresa para escribir en la base configurada.
- 114 pruebas locales aprobadas. Sin despliegue ni modificaciones de datos en la base configurada.
- Contrato vigente: [Bitácora y avances](../docs/frontend/GUIA_FRONTEND_BITACORA_COMPLETA.md).

## Corrección de respuesta y selección al terminar avance (AV-0138)

- `terminar-avance` devuelve la ficha completa con todos los comentarios anteriores y la nueva nota. La respuesta operacional anterior contenía solo el nuevo avance, aunque el historial permanecía en la BD.
- Selecciones con fallas sin asignación propia activa se rechazan íntegramente con 422; se preservan asignaciones, presencia, estado y bitácora.
- El cierre parcial conserva la actividad en las fallas restantes; cerrar solo presencia mantiene la OT en reparación si quedan asignaciones de otros mecánicos.
- 63 pruebas aprobadas, incluyendo 14 casos específicos de bitácora/avance. Sin cambios de esquema, datos históricos ni despliegue.
- Detalle del contrato y limitaciones: [Bitácora completa](../docs/frontend/GUIA_FRONTEND_BITACORA_COMPLETA.md).

## Verificación de avance pendiente y bitácora completa (AV-0137)

- Confirmado por API: `terminar-avance` permite cerrar asignaciones conservando las fallas pendientes, tanto individualmente como en equipo.
- La ficha completa expone todos los tipos de comentario; las observaciones de fallas y repuestos también aparecen en `comentarios`.
- Caso OT 7 verificado mediante SELECT: una sola entrada global 575 contiene la nota reportada; ocho asignaciones comparten esa nota por pertenecer a cuatro fallas y dos mecánicos. La duplicación visual requiere revisar la composición del chat en el frontend.
- Cuatro pruebas de integración aprobadas en SQLite en memoria. Sin cambios de lógica productiva, esquema ni datos históricos.
- Contrato y diagnóstico: [Bitácora completa](../docs/frontend/GUIA_FRONTEND_BITACORA_COMPLETA.md).

## Solicitudes y aprobación como OT (AV-0135 - COMPLETADO)

- Migración `033_es_ot`: columna booleana `es_ot` no nula. Registros previos conservados como OT; nuevas solicitudes con `false` por defecto. Aplicada en dev_local.
- Una solicitud sin aprobar devuelve `es_ot=false` y `estado=null` en detalle, resúmenes, auditoría y tarjetas de buses. La UI muestra **Solicitud**, sin badge de estado.
- `POST /api/v1/taller/{id}/aprobar` para SUPERVISOR/ADMIN: aprobación idempotente, sin asignación ni ingreso físico.
- Tomar/autoasignarse por mecánico o asignar fallas por supervisión aprueba en la misma transacción. Entregar turno, liberar y finalizar conservan `es_ot=true`.
- El enum canónico tiene únicamente `PENDIENTE`, `EN_REPARACION`, `LIBERADO`, `FINALIZADO`; se retira el miembro residual `REPORTADO` y se conserva compatibilidad de lectura histórica.
- Orden de la lista: OT en atención, OT liberadas, solicitudes sin aprobar y buses sin registro vigente. Contrato actualizado en [Buses y solicitudes para mecánicos](GUIA_FRONTEND_BUSES_MECANICOS.md).

## Buses y reporte de fallas para mecánicos (AV-0133 - COMPLETADO)

- `GET /api/v1/taller/buses`: listado unificado de buses y OT vigente, con búsqueda, total, orden global y paginación en una consulta SQL.
- `POST /api/v1/taller/buses/{bus_id}/fallas`: crea una OT si falta o reutiliza la vigente, incluida `LIBERADO`; `autoasignar` es opcional y predetermina `false`.
- Reporte, creación de OT, asignación, estadía e historial se guardan en una transacción; reportes concurrentes del mismo bus reutilizan una sola OT.
- Contrato de integración: [Buses para mecánicos](GUIA_FRONTEND_BUSES_MECANICOS.md).
- Ajuste AV-0134: listado mínimo para tarjetas con número de bus, OT, creador, fecha de creación original, fallas pendientes y estado; detalle completo bajo demanda al abrir la OT.

## Corrección de motivo de egreso (AV-0132 - COMPLETADO)

- `motivo_salida` de estadías pasa a `TEXT` mediante migración `032_motivo_salida_estadia`, aplicada en dev_local para conservar motivos mayores a 50 caracteres.
- `alembic check` detecta diferencias ajenas al cambio registradas en AV-0132; no se modificaron esas otras estructuras.

## Simulación local del Dashboard (AV-0135)

Base local `taller_narbus` cargada mediante Alembic `032_dashboard_simulados_local`:
409 OT, 1.253 fallas, 397 estadías y 390 ubicaciones de atención. Carga opcional
exclusiva `dev_local`; originales preservados. Ciclo downgrade/upgrade, idempotencia,
93 pruebas y consultas PostgreSQL del dashboard verificados. Adaptaciones y límites
en [Datos simulados locales](../docs/DATOS_SIMULADOS_LOCALES.md). `alembic check`
detecta diferencias preexistentes: tabla `taller_correcciones_visitas` ausente y
divergencias de definición/nombre en un índice y una restricción única.

## Dashboard bajo demanda (AV-0132)

Implementado en `feature/dashboard`: módulo de lectura en `/api/v1/dashboard` para Supervisor/Admin con indicadores, seis series, tabla, ficha por bus, cronología, datos de exportación y opciones de filtros. Agregaciones SQL sobre la conexión existente; sin resultados persistidos, tareas diarias, migraciones ni cambios de frontend. Contrato y diferencias del prototipo: [Guía frontend del dashboard](GUIA_FRONTEND_DASHBOARD.md). Verificación y límites de la regresión en AV-0132.

## Depuración de Fallas e Imágenes por Supervisión (AV-0130 - COMPLETADO)

- **Eliminación de fallas con 1 clic:** Supervisión puede eliminar fallas duplicadas o erróneas en OTs abiertas (`DELETE /api/v1/supervision/solicitudes/{id}/detalles/{detalle_id}`). Desasocia evidencias enlazadas a la falla, elimina en cascada segura asignaciones y eventos de resolución, desactiva la presencia del mecánico si ya no le restan averías activas, y registra automáticamente en la bitácora inmutable: `"Se elimina falla '{falla}' por duplicidad"` (`tipo="SUPERVISION"`).
- **Eliminación de imágenes iniciales con 1 clic:** Supervisión puede eliminar fotos erróneas del formulario del chofer (`DELETE /api/v1/supervision/solicitudes/{id}/evidencias/{evidencia_id}`). Borra el archivo físico en el storage provider (GCS / Local), borra el registro relacional, recalcula y ajusta la foto de portada de la OT si coincidía con la eliminada, y registra en bitácora inmutable: `"Se elimina una imagen de la orden de trabajo"`. Bloquea terminantemente la eliminación de evidencias asociadas a comentarios o resoluciones de averías.
- **Edición y corrección de averías:** Supervisión puede editar una avería mediante `PATCH /api/v1/supervision/solicitudes/{id}/detalles/{detalle_id}` con `EditarFallaDTO`. La bitácora inmutable registra la edición e incluye la justificación cuando se proporciona.
- **Validación y calidad:** Suite de 6 pruebas unitarias (`test_supervision_depuracion_fallas_y_fotos.py`) y suite de regresión completa aprobadas al 100% (63/63 tests).

## Talleres y ciudades por resultado de falla (AV-0125 - COMPLETADO)

- Implementación desde `develop` para registrar ciudad, taller responsable y talleres colaboradores en cada resultado de falla.
- Catálogos de ciudad y taller, ubicación versionada en cada evento de resultado y corrección histórica supervisada; contrato backend en [Talleres y ciudades](07_TALLERES_CIUDADES.md) y guía de integración en [Guía frontend](GUIA_FRONTEND_TALLERES_CIUDADES.md).
- Reglas conectadas a `/check` y `/resolver`: UUID de idempotencia, evento esperado para concurrencia, autores de resultados, reemplazo de equipo al declarar autores y reglas de repetición por rol.
- Revisiones Alembic `028_permitir_resolucion_historica_falla`, `029_talleres_resultados` y `030_ciudades_comunas_chile` (precarga 346 comunas CUT oficial SUBDERE).
- Validación local: 285 pruebas aprobadas en SQLite y tests de integración/E2E, `compileall`, OpenAPI (68 rutas).
- Estado: Completado y listo para sincronizar a develop y main bajo GitFlow.

## Historial de estados de OT (AV-0118)

- Nueva tabla inmutable `taller_solicitud_estado_eventos`, revisión `024_historial_estados_ot`, con FK `RESTRICT` y pertenencia del comentario a la misma OT.
- Registro transaccional de creación y transiciones administrativas, cierres completos/parciales y cambios automáticos de cuadrilla/fallas.
- Endpoint autenticado y paginado `GET /api/v1/taller/{id}/historial-estados`, con `X-Total-Count`.
- Importación histórica conservadora e idempotente. BD local migrada con respaldo: 6 cambios explícitos y 5 cierres ambiguos recuperados; producción sin cambios.
- Contrato, validación y despliegue: [Historial de estados de OT](08_HISTORIAL_ESTADOS_OT.md).

## Visión General
El backend de **Narbus Taller** es una API REST construida en FastAPI con base de datos PostgreSQL/MySQL (vía SQLAlchemy async + Alembic). Su objetivo es proveer soporte a los módulos de mantención de buses, control de neumáticos, autenticación de usuarios y auditoría de supervisión.

## Módulos y Estado

| Módulo | Estado | Descripción |
| --- | --- | --- |
| **Auth & Usuarios** | `REFACTORIZADO Y MODULARIZADO (SOLID & CLEAN CODE)` | Clean Architecture estricta por capas: Router desacoplado de dependencias internas operando con DTOs tipados y paginación canónica; modularización de la capa de servicios en archivos especializados por responsabilidad única (`AuthService` para login y JWT, `UserService` para administración y soft-delete de cuentas, `MechanicService` para catálogo y búsqueda de mecánicos); `UserRepository` saneado como persistencia pura SQL operando exclusivamente con entidades ORM (sin `get_or_create_rol`, sin `authenticate`, sin hashing bcrypt); validación Fail-Fast mediante Enum `RolUsuario`; índice `ix_usuarios_rol_id` en base de datos (migración 010); y suite de pruebas unitarias AAA al 100% de éxito. |
| **Buses (Catálogo y Flota Taller)** | `REFACTORIZADO Y MODULARIZADO (SOLID & SRP)` | Clean Architecture estricta y modularización por responsabilidad única: DTOs atómicos separados (`bus_query_dto`, `bus_lifecycle_dto`, `bus_taller_dto` y fachada `bus_dto`); capa de servicios dividida en servicios especializados (`BusCatalogService` para catálogo, búsqueda con prefijo y conteo; `BusFleetService` para altas de buses, bajas lógicas auditadas y reactivación; `BusWorkshopService` para movimientos físicos atómicos a taller) manteniendo fachada retrocompatible `BusService`; saneamiento de `BusRepository` eliminando consultas acopladas a otros módulos (delegando a `MantencionRepository`) y aplicando filtros `solo_flota_taller` en SQL para paginación consistente; 100% de tests pasando (184/184). |
| **Formularios (Entradas Unificadas)** | `CREADO Y MODULARIZADO (CLEAN ARCHITECTURE 4 CAPAS)` | Módulo autónomo especializado (`app/modules/formularios`) que agrupa conceptualmente por semejanza las 3 compuertas de entrada y checklist operativo: 1) Formulario y Reportes de Neumáticos, 2) Formulario/Checklist de Pauta Preventiva (11 ítems estándar), y 3) Formulario de Ingreso de Mantención/Solicitud. Arquitectura de 4 capas: DTOs (`neumaticos_dto`, `pauta_dto`, `mantencion_ingreso_dto`), Repositorios de persistencia pura (`neumatico_repository`, `pauta_repository`), Modelos ORM (`ReporteNeumatico`), Servicios especializados con DIP (`FormularioPautaService`, `FormularioNeumaticoService`, `FormularioMantencionService`) y Routers FastAPI (`neumaticos_router`, `pauta_router`, `mantencion_router`, agregador `router.py` montado en `/api/v1/formularios`). Absorbe 100% el antiguo módulo `neumaticos` (carpeta eliminada). 193/193 tests pasando. |
| **Taller (Maestranza y Operativa de OT)** | `REFACTORIZADO Y CANONIZADO (DDD & SOLID)` | Clean Architecture estricta por capas y Domain-Driven Design (DDD): Módulo autónomo canónico (`app/modules/taller` montado en `/api/v1/taller`) que alinea 100% el diseño del software con las tablas relacionales (`taller_*`). Descomposición en sub-routers especializados (`catalogo_router`, `solicitud_router`, `cuadrilla_router`, `averias_router`, `cierre_router`), DTOs atómicos (`catalogo_dto`, `averias_dto`, `cuadrilla_dto`, `bitacora_dto`, `solicitud_dto`, `CheckFallaDTO`), y servicios especializados (`TallerCatalogoService`, `SolicitudService`, `CuadrillaService`, `AveriasService`, `CierreService`, fachada `TallerService`) con persistencia pura en `TallerRepository`. 4 estados canónicos de OT (`PENDIENTE`, `EN_REPARACION`, `LIBERADO`, `FINALIZADO`); 3 estados canónicos en fallas individuales (`PENDIENTE`, `INCOMPLETA`, `RESUELTA`, AV-0110); co-responsabilidad y resolución grupal multi-mecánico en cuadrilla (`mecanicos_resolvieron` y `mecanico_resolvio_nombre` concatenado, AV-0111); visibilidad integral de órdenes activas (`PENDIENTE` y `EN_REPARACION`) en la bandeja de pendientes de mecánicos eliminando estado obsoleto `REPORTADO` (AV-0112); auditoría inmutable de estadías físicas (`taller_solicitud_estadias`); optimización Zero-Queries RTT; soporte de conteo contextual de fallas en `SolicitudResumenDTO` (`numero_fallas` en pendientes y mis trabajos, AV-0102); y 100% de tests pasando (203/203). |
| **Supervisión y Telemetría** | `REFACTORIZADO Y COMPLETADO (GESTIÓN AVANZADA)` | Clean Architecture estricta por capas y SOLID: Endpoints de cambio de estado de OTs (`PATCH /solicitudes/{id}/estado`) y gestión delegada de flota de buses (`POST /buses`, `PATCH /buses/{id}/dar-de-baja`, `PATCH /buses/{id}/reactivar`); Router desacoplado operando con DTOs tipados y paginación canónica; SupervisionService con Inversión de Dependencias (DIP) delegando a TallerService; unificación de respuesta en `GET /auditoria/buses-taller` a `List[SolicitudResumenDTO]` idéntica al mecánico (con `numero_fallas` pendientes y telemetría de taller, AV-0103); KPIs y auditoría en 1 sola consulta SQL CTE nativa; y suite completa de pruebas unitarias y de integración AAA al 100% (194/194). |
| **Core, Database & Security** | `REFACTORIZADO Y AUDITADO (SOLID & CLEAN CODE)` | Descomposición de siembra inicial en funciones especializadas con SRP y rollback transaccional; refactorización de logging con patrón Coordinador vs. Especialistas; introducción de `StorageUploadResultDTO` con soporte dual (objeto y diccionario retrocompatible); aislamiento de constantes `Final` y erradicación de números mágicos; tipado estricto con `StorageProviderType`; erradicación de `except Exception: pass` por capturas específicas; exportación canónica `__all__` transversal; y suite de 143 tests automatizados verdes (100% éxito). |
| **Contratos Frontend** | `COMPLETADO` | Especificación completa de contratos REST, schemas TypeScript y ejemplos en `trazabilidad/05_CONTRATOS_API_FRONTEND.md`. |
| **Catálogo de Endpoints y Payloads** | `COMPLETADO` | Diccionario exhaustivo de los 43 endpoints con sus payloads, campos, respuestas y casos de uso en `trazabilidad/06_CATALOGO_ENDPOINTS_PAYLOADS_RESPUESTAS.md`. |
| **Despliegue y CI/CD (Google Cloud Build & Cloud Run)** | `COMPLETADO` | Pipeline Serverless con Google Cloud Build sincronizado nativamente con Git, compilación Docker optimizada con caché en Artifact Registry, auto-migración de esquema Alembic (`docker-entrypoint.sh`) y despliegue a Cloud Run con gestión de secretos en Secret Manager. |

## Arquitectura y Buenas Prácticas
- **Integridad Referencial con Flexibilidad Operativa:** Clave foránea `bus_id` enlazada a `buses.id` con resolución automática a partir de `n_bus` para mantener compatibilidad con flujos de conductores y mecánicos.
- **Unificación de Identidad y Erradicación de Entidades Huérfanas:** Eliminación total de la tabla residual `conductores` y su modelo asociado; la totalidad de los conductores del sistema operan a través del modelo unificado `usuarios` con rol `CONDUCTOR` (`rol_id=1`).
- **Co-responsabilidad Atómica:** Eliminación de líder único piramidal en favor de asignaciones puntuales a averías y control individual de turnos/avances.
- **Optimizaciones de Rendimiento SQL:** Agregaciones nativas `GROUP BY`, filtros `LIKE` indexados por prefijo y eliminación de consultas N+1 en bucles de mecánicos.
- **I/O Asíncrono no Bloqueante:** Escritura de evidencias fotográficas en thread pool con `asyncio.to_thread` para proteger el bucle de eventos principal.
- **Separación Estricta de las 3 Capas (Transversal en Todos los Módulos):**
  - **Routers:** Reciben peticiones HTTP, validan entradas mediante DTOs de Pydantic, extraen `user_id` desde el token JWT y delegan de manera inmediata y exclusiva al Servicio sin saltarse capas ni exponer modelos ORM crudos.
  - **Services:** Concentran el 100% de la lógica de negocio, validan las reglas de taller, orquestan casos de uso, lanzan excepciones de dominio (`BusinessRuleException`, `NotFoundException`, `ConflictException`) y gobiernan de forma explícita el ciclo de vida de las transacciones (`await db.commit()`).
  - **Repositories:** Capa de persistencia pura SQL (SQLAlchemy queries, métodos atómicos `add_*`, `desactivar_mecanicos_activos`, `flush`). **Ningún repositorio ejecuta `await db.commit()`** ni maneja reglas de negocio (eliminación total del anti-patrón *Smart Repository*).
- **Optimización de Contratos y Catálogos Stateless:** El frontend recibe objetos estructurados con `id` (`BusSimpleDTO`, `CategoriaFallaDTO` con `falla_id`) permitiendo enviar directamente `bus_id` y `falla_id` al crear solicitudes de mantención para eliminar consultas intermedias a la BD a 0 RTTs previas. Los catálogos de negocio operan de forma stateless consultando directamente a la base de datos indexada en PostgreSQL/Neon, preservando únicamente la caché en memoria de usuario (`_USER_CACHE`) para optimizar la validación de tokens JWT sin sobrecargar la red.
- **Rendimiento y Listados Ultrarrápidos de 1 Sola Consulta (Single-Roundtrip SQL):**
  - Las vistas de bandeja de entrada (`/pendientes` y `/mis-trabajos`) fueron consolidadas en **exactamente 1 sola consulta SQL nativa** con CTEs (`WITH filtered_solicitudes...`) y agregación JSON (`json_agg`), eliminando la cascada previa de 6 consultas secuenciales de `selectinload`.
  - Se introdujo `SolicitudResumenDTO` (heredero directo de `SolicitudDTO`), que garantiza 100% de compatibilidad con el Frontend mientras reduce los tiempos de respuesta de **4.85s - 5.86s a 0.16s - 0.9s** hacia la nube de Neon en Ohio.
  - Se incorporan cabeceras `Cache-Control: private, max-age=15, stale-while-revalidate=30` en listados para habilitar navegación instantánea en el frontend sin pantallas de carga.
  - Todas las mutaciones operativas del mecánico (`tomar`, `autoasignar`, `check`, `repuesto`, `agregar-falla`, `liberar-turno`, `finalizar`) retornan directamente el `SolicitudDTO` actualizado en memoria tras el commit (0 SELECTs post-commit).
  - La serialización en `_to_solicitud_dto` inspecciona directamente el estado en `__dict__` garantizando total inmunidad frente a lazy loading síncrono no controlado (`MissingGreenlet`).
- **Optimización Radical de Consultas y Mitigación de Latencia Transcontinental (8.800 km / ~140ms RTT):**
  - **Física de Red y Diagnóstico:** Se auditó integralmente el tráfico de red considerando la distancia entre el backend en Chile y la base de datos Neon PostgreSQL en Ohio (8.800 km, ~140ms RTT por viaje físico en fibra óptica). Cada consulta SQL secuencial sumaba ~140ms ineludibles independientemente del tiempo de cómputo en el motor (2-8ms).
  - **Supresión de `db.refresh()` y Updates Directos con `RETURNING`:** Respaldado en `expire_on_commit=False` y el soporte nativo de PostgreSQL `RETURNING id`, se eliminaron los `db.refresh()` síncronos en Auth, Buses y Neumáticos, ahorrando 140ms por escritura y llevando la creación/actualización a 1-2 consultas (~150-290ms). En Buses, `actualizar_en_taller` pasó a 1 solo viaje a la base de datos usando `UPDATE ... RETURNING`.
  - **Carga Quirúrgica en Mutaciones Atómicas de Mantención (`get_detalle_operacional`):** Las acciones frecuentes de mecánicos (`check_detalle` y `reportar_repuesto`) dejaron de cargar toda la orden de taller y sus 5 tablas asociadas, pasando de 6 consultas a exactamente 2 viajes de red (1 SELECT + 1 COMMIT), reduciendo su latencia de ~950ms a ~310ms.
  - **Batch Presencias y Asignaciones Colaborativas:** En `autoasignar_fallas`, se implementó `get_presencias_activas_mecanicos` para consultar presencias activas en bloque en 1 sola consulta, erradicando el patrón N+1 de bucles individuales.
  - **Pauta Preventiva y Checklist en 3 Consultas:** Se redujo el endpoint `POST /mantencion/{id}/pauta` de 15 consultas a estrictamente 3 consultas (~420ms): 1 validación, 1 upsert batch atómico (`ON CONFLICT (solicitud_id, item_id) DO UPDATE`), y 1 lectura consolidada de estado mediante `get_pauta_resumen` (1 sola consulta con `LEFT JOIN`).
  - **Cierre y Finalización de Órdenes en 3 Consultas:** `finalizar_solicitud` se optimizó de 13 a 3 consultas (~450ms) usando `get_solicitud_con_detalles`, `get_conteo_pauta_y_mecanico` y los métodos atómicos de persistencia `desactivar_mecanicos_activos` y `desactivar_todas_asignaciones_activas` con cálculo seguro de duraciones de turno (`duracion_minutos`).
  - **Panel y Auditoría de Supervisión en 1 Consulta CTE:** El dashboard analítico `GET /supervision/resumen-taller` y la auditoría detallada `GET /supervision/auditoria/buses-taller` se redujeron a exactamente 1 sola consulta SQL nativa en PostgreSQL con CTEs y agregación JSON (`json_agg`), reduciendo la respuesta de hasta 1.16s a ~160ms. Alertas activas consolidadas mediante 1 sola consulta con `UNION ALL`.
  - **Culminación de Nivel 1 (AV-0046 - Eliminación de RTTs en Bitácoras y Flushes):**
    - **Sustitución de `selectinload` por `joinedload`:** En `get_solicitud_con_detalles`, la carga de detalles de falla pasó a `joinedload(TallerSolicitud.detalles)` con `.unique()`, eliminando el segundo SELECT secundario y ahorrando 145 ms en todas las operaciones de mutación.
    - **Inyección de Identidad desde JWT Bearer:** Se suprimió la consulta innecesaria a la tabla `usuarios` al registrar comentarios de bitácora en `autoasignar_fallas`, `desasignar_mecanico`, `liberar_turno`, `agregar_comentario`, `terminar_avance`, `finalizar_solicitud` y `liberar_solicitud`, inyectando directamente `current_user.nombre_completo` desde la capa router.
    - **Supresión de `flush()` Redundante:** Eliminado `await mantencion_repository.flush(db)` en `terminar_avance` antes del commit (ahorro de 145 ms adicionales).
    - **Mutaciones Atómicas Máximamente Optimizadas:** Operaciones clave como `desasignar_mecanico` migradas de `get_solicitud_operacional` a `get_solicitud_con_detalles`.
- **GitFlow:** Desarrollo bajo ramas `feature/*` integradas a `develop`.
  - **Culminación de Nivel 2 (AV-0047 - asyncio.gather) y Nivel 3 (AV-0047 - Contratos Atómicos):**
    - **Nivel 2 — Paralelismo asyncio.gather:** En `terminar_avance`, las dos consultas independientes `get_asignaciones_activas` + `get_presencias_activas` se ejecutan en paralelo con `asyncio.gather`, reduciéndolas de 2 RTTs secuenciales (~290 ms) a 1 solo RTT (~145 ms).
    - **Nivel 3 — DTOs Atómicos de API:** Los endpoints `PATCH /check`, `PATCH /repuesto` y `POST /comentarios` ya no devuelven `SolicitudDTO` completo (~100 campos, 1 SELECT CTE de 5 tablas post-commit). Ahora retornan `DetalleUpdateDTO` y `ComentarioAddedDTO` construidos en memoria tras el commit (0 RTTs adicionales), reduciendo la latencia de estos endpoints de ~435 ms a ~290 ms.
    - **Impacto en tests:** Se actualizaron 6 tests (unit, integration, e2e) para trabajar con los nuevos DTOs ligeros. Los tests que necesitan verificar el estado completo de la solicitud llaman explícitamente a `get_solicitud()` como segunda operación.
  - **Culminación Integral y Cierre de Auditoría 8.800 km (AV-0048):**
    - **asyncio.gather transversal en capa de servicio:** Implementado en `guardar_respuestas_pauta` (verificación concurrente de ítems y conteo/mecánico), `autoasignar_fallas` y `asignar_fallas_supervisora` (resolución paralela de detalles y usuarios), y `terminar_avance` (asignaciones y presencias activas).
    - **Eliminación de consultas redundantes:** Unificación de verificaciones de existencia en `get_conteo_pauta_y_mecanico` y persistencia en lote atómica en `desactivar_cuadrilla_y_asignaciones_completas` (0 flushes intermedios).
    - **Erradicación del `get_solicitud` CTE post-commit:** En todas las mutaciones operacionales (`tomar_trabajo`, `liberar_turno`, `agregar_colaborador`, `desasignar_mecanico`, `finalizar_solicitud`, `autoasignar_fallas`, `asignar_fallas_supervisora`, `terminar_avance`, `agregar_falla`), se erradicó la consulta pesada post-commit devolviendo `SolicitudDTO` construido en memoria mediante `_to_solicitud_dto` y helpers de asignación segura (`_attach_comentario_safe`, `_attach_mecanico_safe`), protegiendo el historial frente al cascade `delete-orphan`.
    - **Garantía de sincronización en consultas de auditoría:** Se incorporó `execution_options(populate_existing=True)` en la consulta ORM de `supervision_repository.get_auditoria`, asegurando la visibilidad del historial inmutable de comentarios en cualquier sesión persistente.
    - **100% de la suite de pruebas automatizadas pasando:** 76 de 76 tests pasando en 24.41s.
  - **Optimización de RTTs en Check de Falla y Término de Avance (AV-0084):**
    - **Check Falla a 1 RTT Atómico:** Desacople de validación de repuestos (`falta_repuesto`), obtención de identidad directa desde JWT sin lecturas accesorias a `Usuario` y persistencia atómica rápida sin bloqueos.
    - **Término de Avance Consolidado a 2 Paquetes:** `get_estado_cuadrilla_restante` unificó la comprobación de asignaciones restantes en 1 sola consulta SQL, y la bitácora reutiliza los nombres de mecánicos ya precargados en memoria eliminando viajes de red a la tabla de usuarios. 180 tests automatizados aprobados al 100%.
  - **Optimización de Latencia Transcontinental y Mutaciones Críticas de Mecánico (AV-0089):**
    - **Diagnóstico y Eliminación de Cascada `lazy="selectin"`:** Se identificó que la relación Many-to-One `TallerSolicitudEstadia.solicitud` poseía `lazy="selectin"`. En cada check de estadía abierta (`get_ultima_estadia_abierta`), SQLAlchemy disparaba una carga en cascada de la solicitud completa con sus 6 colecciones hijas, elevando la latencia de esa consulta a 4.358 ms. Se eliminó `lazy="selectin"` y se agregó `noload` explícito, reduciendo el tiempo a **323 ms** (-93%).
    - **Resolución Atómica de Averías (`PATCH /check`):** Optimización quirúrgica de `get_detalle_operacional` con `noload` en solicitud y asignaciones accesorias, reduciendo el tiempo de respuesta HTTP de **5.310 ms a 795 ms** (-85% de latencia en vivo).
    - **Unificación de Consultas de Estadía (`get_info_estadia_para_ingreso`):** Se consolidó la comprobación de estadía activa y el cómputo del siguiente número de visita en 1 sola consulta SQL nativa en lugar de 2 consultas secuenciales.
    - **Construcción DTO en Memoria RAM (Post-Commit Zero-Query):** En `terminar_avance`, `autoasignar_fallas` y `finalizar_solicitud`, se suprimió la re-consulta pesada post-commit a la base de datos remota (`get_solicitud`), reutilizando los objetos ORM ya manipulados en memoria mediante `_to_solicitud_dto` con asignación segura de presencias y asignaciones, ahorrando ~800 ms de ida y vuelta a Neon.
    - **Reemplazo de Concurrencia Insegura en `AsyncSession`:** Sustitución de `asyncio.gather` por ejecuciones secuenciales deterministas sobre la misma sesión de `asyncpg` para evitar bloqueos del driver TCP (`another operation is in progress`).
    - **Cierre de OT (`POST /finalizar`):** Reducción de latencia de **7.500 ms a 3.653 ms** (-51%).
  - **Optimización de Alto Rendimiento 1-1-0 en Cierre y Finalización de OT (AV-0090):**
    - **Principio Data-Locality (Cálculo Nativo en Motor):** Eliminación completa de cálculos de duraciones iterados en bucles de Python; PostgreSQL realiza el cálculo atómico de `duracion_minutos` en cuadrilla (`taller_solicitud_mecanicos`), fallas (`taller_asignacion_fallas`) y estadías (`taller_solicitud_estadias`) mediante aritmética de timestamps nativa en la base de datos (`GREATEST(1, ROUND(EXTRACT(EPOCH FROM (:now - fecha_asignacion)) / 60))`).
    - **Modelo 1-1-0 (2 Viajes Físicos Transcontinentales):**
      - **1 Viaje de Lectura Consolidada:** `get_contexto_finalizacion` obtiene en 1 solo SELECT con subconsultas y LEFT JOIN lateral la cabecera de OT, totales y respondidos de pauta, conteo de averías no resueltas y nombre completo del mecánico.
      - **1 Transacción Batch Atómica:** `ejecutar_cierre_ot_batch` ejecuta en 1 solo viaje a Neon los 4 UPDATEs masivos (OT, mecánicos, asignaciones, estadía/bus) más el INSERT del comentario de bitácora y el commit.
      - **Cero Regresiones Contractuales:** 100% de compatibilidad garantizada con el schema `SolicitudDTO` esperado por el frontend.
    - **183 de 183 tests automatizados aprobados (100% éxito en pytest).**
    - **100% de la Suite de Pruebas Aprobada:** 182 de 182 tests pasando exitosamente.
- **Almacenamiento Cloud Nativo en Google Cloud Storage (AV-0049):**
  - **Patrón Strategy/Provider:** Desacoplamiento total del almacenamiento de binarios mediante la interfaz `BaseStorageProvider`. Permite alternar con la variable `STORAGE_PROVIDER` entre `gcs` (Google Cloud Storage) y `local` (disco local `./uploads/`) sin tocar código.
  - **Autenticación Nativa sin Secretos en Producción:** En Google Cloud (Cloud Run / GKE), utiliza Application Default Credentials (ADC) asociadas a la Service Account de IAM sin requerir archivos JSON. En desarrollo local soporta `GOOGLE_APPLICATION_CREDENTIALS`.
  - **Arquitectura de 1 Solo Request (Cero Cuellos de Botella):** Supresión de endpoints intermedios de subida. Los formularios (`POST /mantencion/solicitudes` y `POST /neumaticos/formularioNeumatico`) reciben los datos del negocio y el archivo fotográfico en una única llamada `multipart/form-data`, subiendo automáticamente a GCS y guardando la URL en PostgreSQL.
  - **Desacoplamiento de Evidencias en Neumáticos y Mantención:** `formulario_neumatico_service.py` y `mantencion_service.py` delegan directamente a `storage_service`. Las solicitudes de mantención reciben directamente la `foto_url` pública para almacenarla en PostgreSQL sin cargar binarios pesados en la base de datos.
  - **100% de la suite de pruebas pasando:** 83 de 83 tests pasando exitosamente.
- **Siembra Oficial de 124 Conductores de Flota Narbus (AV-0051):**
  - **Dataset Maestro Pre-hasheado:** Creación de `app/core/seeds/conductores_dataset.py` con 124 conductores extraídos desde `conductores.xlsx`, normalizados con RUT (username), nombres, apellidos, estado activo y contraseñas (primeros 4 dígitos del RUT) pre-hasheadas con bcrypt para eliminar overhead de cómputo en arranques.
  - **Migración Autónoma en Alembic 007 (`007_seed_conductores_dataset.py`):** Inserción masiva e idempotente con `ON CONFLICT (username) DO UPDATE` y sincronización de secuencia `usuarios_id_seq`.
  - **Optimización de Recarga en Desarrollo:** Verificación rápida por conteo (`SELECT count(*) WHERE rol_id = 3`) en `seed.py`, evitando roundtrips hacia Neon en cada `uvicorn --reload`.
  - **Validación y Pruebas Unitarias:** Suite `tests/unit/test_conductores_dataset.py` aprobada al 100% (conteo, formato de RUT, correspondencia de hashes). Verificación de 128 usuarios activos totales en base de datos de Neon y login funcional por RUT.
- **Pipeline CI/CD y Despliegue Continuo en Google Cloud (AV-0053):**
  - **Integración Nativa con Git:** Sincronización del repositorio con Google Cloud Build mediante Triggers directos, eliminando intermediarios como GitHub Actions.
  - **Compilación Optimizada con Caché:** Extracción de capas previas de Artifact Registry con `--cache-from` para acelerar el ciclo de construcción Docker.
  - **Auto-Migración Idempotente en Contenedor:** `docker-entrypoint.sh` ejecuta `alembic upgrade head` previo al arranque de Uvicorn, garantizando actualización de esquema 3NF sin intervención manual.
  - **Serverless y Secretos Seguros:** Despliegue en Cloud Run con inyección de credenciales sensibles desde Secret Manager (`DATABASE_URL`, `SECRET_KEY`), autoescalado de 0 a 10 instancias y soporte de almacenamiento en GCS.
- **Verificación Integral en Docker, Endpoints y Flujos de Negocio (AV-0055):**
  - **Compilación de Imagen Oficial:** Generación limpia de `backend-taller-narbus:test` sobre runtime Python 3.12-slim con dependencias completadas en `requirements.txt` (`httpx`, `bcrypt`, `PyJWT`) y sanitización de saltos de línea Windows (`\r\n` a `\n`) mediante `.gitattributes` y regla `sed` en `Dockerfile`.
  - **Nivel 2 de Verificación Interna (Linux Container):** Ejecución de la suite completa de 88 pruebas unitarias, de integración y E2E dentro del contenedor Docker con PostgreSQL simulado, aprobando el 100% de los tests (`88 passed in 101.47s`).
  - **Entorno Orquestado en Vivo (`docker-compose.test.yml`):** Levantamiento simultáneo de base de datos PostgreSQL 16 (`narbus-db-test`) y la API FastAPI (`narbus-api-test` en puerto 8000), con aplicación automática de las 8 migraciones de Alembic y siembra de 124 conductores en el arranque.
  - **Verificación HTTP Exhaustiva de 42 Endpoints:** Ejecución de `scripts/run_docker_verification.py` realizando peticiones HTTP reales contra el contenedor en vivo:
    - **Módulo 0:** Health checks (`/`, `/health`, `/health/db` conectado a PostgreSQL).
    - **Módulo 1:** Autenticación JWT completa (login chofer, mecánico, supervisor, admin, registro, `/me`, listado de usuarios).
    - **Módulo 2:** Catálogo de flota y búsqueda de buses por patente y número interno, más cambio de estado de taller.
    - **Módulo 3:** Inspección de neumáticos con payload multipart/form-data y evidencia binaria fotográfica.
    - **Módulo 4:** Ciclo de mantención completo (20 endpoints: creación, toma de orden, adición de averías, asignación de colaboradores, autoasignación, checklist preventivo, término de avance, entrega de turno a `PENDIENTE_REASIGNACION`, retoma, finalización y liberación de bus con historial inmutable).
    - **Módulo 5:** Dashboard analítico de supervisión, KPIs y auditoría con consulta CTE consolidada y filtros dinámicos.
    - **Módulo 6:** Manejo centralizado de excepciones (401 sin token, 401 token corrupto, 403 roles no autorizados, 404 bajo esquema `NarbusException`, 422 `ValidationError` con esquemas DTO).
- **Almacenamiento por Volumen Montado en Cloud Run y LocalProvider Unificado (AV-0057):**
  - **Arquitectura de Volumen Montado (Sin SDK en Runtime):** Cloud Run monta el bucket de almacenamiento de imágenes directamente en `/app/uploads` en modo Lectura/Escritura (Read/Write). Se fijó `STORAGE_PROVIDER=local` como estándar único y `UPLOAD_DIR=/app/uploads` (en local `./uploads/`).
  - **LocalStorageProvider Homogéneo:** Escribe los binarios de manera directa y no bloqueante en el disco/volumen, sirviendo archivos estáticos mediante FastAPI `StaticFiles` montado en `/uploads`.
  - **Rutas Relativas Estandarizadas:** Las imágenes se persisten y responden con rutas relativas estandarizadas (`/uploads/solicitudes/<uuid>.jpg`), eliminando dependencias de URLs externas de Google Cloud y garantizando compatibilidad retroactiva transparente.
  - **100% de la Suite de Pruebas Aprobada:** 90 de 90 tests aprobados en 97.98s.
- **Almacenamiento 100% Privado en Google Cloud Storage con Signed URLs v4 y Caching en Memoria (AV-0058):**
  - **Bucket 100% Privado sin Acceso Público:** Las fotografías y evidencias de siniestros se almacenan en Google Cloud Storage sin permisos públicos (`allUsers` revocado), eliminando riesgos de seguridad y exposición de daños mecánicos o patentes.
  - **URLs Firmadas v4 con Expiración Temporal:** El backend genera URLs firmadas v4 con validez de 60 minutos (configurable vía `GCS_SIGNED_URL_EXPIRATION_MINUTES`). Soporta tanto credenciales de Service Account en formato JSON como Application Default Credentials (ADC) en Cloud Run mediante la API `signBlob` de IAM.
  - **Persistencia de Rutas Canónicas en PostgreSQL:** En la base de datos se guardan únicamente rutas canónicas relativas (`solicitudes/<uuid>.jpg`), evitando persistir URLs con firmas que expiran. La capa de servicio (`mantencion_service`, `formulario_neumatico_service`) resuelve dinámicamente la URL firmada en cada respuesta JSON.
  - **Caché en Memoria con TTL de 55 Minutos:** Implementación de `_SIGNED_URL_CACHE` en `GCSStorageProvider` para reutilizar firmas generadas y evitar sobrecostes de red en la llamada `signBlob` de IAM al listar bandejas de 50 solicitudes.
  - **Paridad y Retrocompatibilidad Local:** En entornos locales offline (`STORAGE_PROVIDER=local`), las imágenes se resuelven a `/uploads/...` y las URLs legadas de GCS se normalizan automáticamente a rutas locales.
  - **Guía de Frontend y Cero Complejidad de Cliente:** Publicada `trazabilidad/GUIA_FRONTEND_IMAGENES_SIGNED_URLS.md`, garantizando que el frontend consuma las URLs firmadas directamente en `<img src={foto_url} />` sin necesidad de SDKs de Google ni cabeceras especiales.
  - **100% de la Suite de Pruebas Aprobada:** 92 de 92 tests aprobados en 74.72s.
- **Corrección de Scopes de Autenticación IAM signBlob en Cloud Run (AV-0059):**
  - **Diagnóstico de Causa Raíz:** Se identificó que `google-cloud-storage` inicializaba Application Default Credentials (ADC) acotadas a `devstorage.*`, provocando el error `ACCESS_TOKEN_SCOPE_INSUFFICIENT` (HTTP 403) al invocar `iamcredentials.googleapis.com` en Cloud Run para firmar el blob de forma delegada.
  - **Configuración de Scope Global:** Incorporación de `ClientOptions(scopes=['https://www.googleapis.com/auth/cloud-platform', ...])` y función auxiliar `_get_iam_access_token` consultando el metadata server de GCP para asegurar permisos de firma delegada.
- **Agregación SQL CTE de Múltiples Evidencias con Signed URLs (AV-0060):**
  - **Inclusión de `evidencias_agg` en CTEs de Alto Rendimiento:** Se integró la agregación de `taller_solicitud_evidencias` a las consultas optimizadas de 1 solo roundtrip en `MantencionRepository` (`get_solicitud_dto_by_id`, `list_pendientes`, `list_mis_trabajos`).
  - **Firma Dinámica en Capa de Servicio:** `MantencionService._parse_evidencias_dtos` transforma los registros agregados a `SolicitudEvidenciaDTO` resolviendo Signed URLs v4 mediante `storage_service.get_url(...)` aprovechando la caché en memoria con TTL de 55 minutos.
  - **Soporte Completo de Galería en Frontend:** Los listados y vistas de detalle entregan el arreglo `evidencias: [...]` completo con URLs firmadas válidas listas para su consumo en el frontend.
- **Refactorización Integral del Módulo Auth y Principios SOLID (AV-0062):**
  - **Desacoplamiento Limpio de Capas:** Se eliminó la inversión de dependencias hacia `app.api.deps` desde `auth_service.py` aislando `user_cache.py`, y `deps.py` delega la resolución de perfiles al servicio sin consultar directamente a `user_repository`.
  - **Persistencia Pura en UserRepository:** Erradicación del anti-patrón *Smart Repository*; se eliminó el hashing y verificación de contraseñas de la capa SQL, modularizando constructores de filtros en funciones compactas de 5 a 20 líneas.
  - **Eliminación de Duplicación (DRY):** Extracción de `_crear_usuario_entidad` en `AuthService`, unificando registro y creación administrativa.
  - **Enum RolUsuario y Fail-Fast:** Normalización de roles con `RolUsuario` y `ROLES_PERMITIDOS`, impidiendo la inyección arbitraria de roles espurios en la base de datos con rechazo inmediato mediante `BusinessRuleException` (422).
  - **Paginación Canónica:** Incorporación de parámetros `skip` y `limit` en `/mecanicos`, `/mecanicos/buscar` y límite estandarizado `le=100` en `/usuarios`.
- **Capacidad de Cambio de Estados de OTs y Gestión de Buses para Supervisión (AV-0067):**
  - **Cambio de Estado de OTs con Justificación y Bitácora Inmutable:** Endpoint `PATCH /api/v1/supervision/solicitudes/{id}/estado` (y su contraparte en mantención) protegido por rol `SUPERVISOR`/`ADMIN`. Permite cambiar libremente el estado de una OT a cualquier estado canónico (`REPORTADO`, `PENDIENTE`, `EN_REPARACION`, `LIBERADO`, `FINALIZADO`).
  - **Bitácora Inmutable Tipo CAMBIO_ESTADO:** Toda transición genera automáticamente un registro inmutable en `taller_solicitud_comentarios` con `tipo="CAMBIO_ESTADO"`. Si la supervisora no ingresa justificación en el payload, el sistema genera automáticamente una glosa canónica con timestamp y autor del cambio.
  - **Reaperturas y Cierre con Liberación Condicional:** Al marcar `FINALIZADO`, se cierran cuadrillas activas con cómputo de duración y se libera el bus (`en_taller = False`) de forma condicional (`liberar_bus_taller`). Si se reabre una OT finalizada hacia un estado activo, se remueve la `fecha_cierre` y el bus vuelve a marcarse como presente en maestranza.
  - **Gestión Integral de Flota de Buses:** Creación de buses (`POST /api/v1/buses`), baja o retiro de circulación (`PATCH /api/v1/buses/{id}/dar-de-baja` / `DELETE /{id}`) con auditoría (`fecha_baja`, `motivo_baja`, `usuario_baja_id`) y salvaguarda contra OTs activas a menos que se use `forzar=True`. Reactivación mediante `PATCH /api/v1/buses/{id}/reactivar`.
  - **Eliminación del Filtro Numérico de Flota:** Eliminada la restricción estática `200 <= n_bus < 900` en `bus_service.py` para permitir la catalogación y búsqueda de la totalidad de buses de la flota Narbus (unidades 10, 905, etc.).
  - **Migración Alembic 011:** Aplicada `011_add_buses_audit_fields.py` incorporando `fecha_creacion`, `fecha_baja`, `motivo_baja` y `usuario_baja_id` con FK a `usuarios`.
  - **100% de la Suite de Pruebas Aprobada:** 154 de 154 tests pasando exitosamente en 55.95s.
- **Refactorización Integral de Estados de Solicitud, Egreso con Averías Pendientes (`LIBERADO`) y Conexión Local (AV-0068):**
  - **Entorno Local Estricto y Base de Datos Local:** Configurado `.env` para apuntar a PostgreSQL local en `127.0.0.1:5432/narbus_taller_db` (`DATABASE_URL=postgresql+asyncpg://postgres:Faber5241.@127.0.0.1:5432/narbus_taller_db`), aplicando las migraciones pendientes de Alembic (006 a 012) hasta la versión `head`.
  - **Erradicación del Estado Redundante `PENDIENTE_REASIGNACION`:** Eliminado el estado `PENDIENTE_REASIGNACION` del enum canónico `EstadoSolicitud`, simplificando el flujo: al liberar o entregar un turno (`liberar_turno`) o desasignar mecánicos sin cuadrilla activa, la orden transiciona directamente a `PENDIENTE`. La bitácora inmutable (`ENTREGA_TURNO` / `SALIDA_MECANICO`) mantiene el detalle histórico del mecánico y las notas de entrega.
  - **Nuevo Estado Canónico `LIBERADO` para Cierre Parcial con Averías Pendientes:** En `liberar_solicitud` y `finalizar_solicitud`, si existen fallas abiertas o repuestos faltantes (`len(fallas_no_resueltas) > 0`), el sistema exige obligatoriamente `motivo_cierre_parcial` y asigna el estado `LIBERADO` (con `fecha_cierre = None` y `bus.en_taller = False`). Esto evita falsear la finalización de órdenes que aún tienen reparaciones pendientes.
  - **Reingreso Automático a Taller:** Cuando un mecánico toma trabajo (`tomar_trabajo`) o autoasigna fallas en una orden en estado `LIBERADO`, el bus reingresa automáticamente a maestranza (`bus.en_taller = True`) y la orden transiciona a `EN_REPARACION`.
  - **Reserva Exclusiva de `FINALIZADO`:** El estado `FINALIZADO` queda reservado únicamente para órdenes que tienen el 100% de sus fallas resueltas (`fecha_cierre = now()` y `bus.en_taller = False`).
  - **Actualización de Tableros de Supervisión y DTOs:** Actualizado `MetricasEstadoDTO` reemplazando `pendiente_reasignacion` por `liberadas: int`, optimizando las consultas CTE consolidadas y el fallback en `SupervisionRepository`.
  - **Mejoras Operativas Supervisora: Carga de Mecánicos, Alertas de Permanencia y Trazabilidad Liberado (AV-0071):**
  - **Balanceo de Carga de Mecánicos (Punto A):** Nuevo endpoint `GET /api/v1/supervision/mecanicos/carga` que retorna en una sola consulta agregada (`GROUP BY`) el listado de mecánicos con sus fallas activas asignadas (`fallas_activas_count`) y disponibilidad (`disponible`), permitiendo al modal de asignación de la supervisora balancear el trabajo sin sobrecargar mecánicos.
  - **Métricas de Permanencia en Taller y Reincidencias (Punto B):** Se incorporaron los campos computados `horas_en_taller` (duración exacta en maestranza) y `reincidencias_30d` (número de ingresos del bus al taller en los últimos 30 días) en la consulta CTE de auditoría (`GET /supervision/auditoria/buses-taller`) y en `SolicitudDTO`.
  - **Tracking de Estado LIBERADO:** Creación de la columna indexada `fecha_liberacion` en `taller_solicitudes` mediante la migración Alembic `013_add_fecha_liberacion_solicitudes.py`. Gestionada automáticamente en el ciclo de vida de la orden (se fija al transicionar a `LIBERADO` y se limpia al retomar a `EN_REPARACION` o concluir en `FINALIZADO`).
  - **Reestructuración del Centro de Alertas (Punto C):** Alertas focalizadas estrictamente en permanencia: `TIEMPO_EN_TALLER_EXCEDIDO` (buses con permanencia superior a 48h/96h) y `LIBERADO_TIEMPO_EXCEDIDO` (buses circulando con fallas pendientes tras más de 72h/168h de liberación). Todos los umbrales son configurables dinámicamente en `app/core/config.py` y variables de entorno `.env`.
  - **Alto Rendimiento en 1 Sola Consulta SQL:** Todas las métricas y alertas se resuelven en el motor PostgreSQL mediante CTEs y agregaciones directas, asegurando tiempos de respuesta sub-20ms y 0 consultas N+1.
  - **100% de la Suite de Pruebas Aprobada:** 166 de 166 tests automatizados pasando exitosamente en 61.10s.
- **Paginación Canónica Estándar (20 ítems por página), Cabecera X-Total-Count y Vista Paginada de Usuarios para Supervisión (AV-0072):**
  - **Estandarización Universal a 20 Ítems:** Fijación de `DEFAULT_PAGE_LIMIT = 20` y `MAX_PAGE_LIMIT = 100` en los módulos `auth`, `supervision`, `mantencion`, `buses` y `neumaticos`, garantizando una carga rápida y uniforme en todas las vistas paginadas (20 usuarios, 20 OTs, 20 mecánicos, 20 buses por página).
  - **Cabecera HTTP `X-Total-Count` Expuesta en CORS:** Inyección de `X-Total-Count` con el total de registros encontrados en endpoints paginados (`/usuarios`, `/mecanicos`, `/auditoria/buses-taller`, `/pendientes`, `/mis-trabajos`, `/buses`), configurada explícitamente en `CORSMiddleware` (`expose_headers=["X-Total-Count"]`) para permitir al frontend calcular páginas totales sin alterar la respuesta de listas JSON.
  - **Vista Especializada de Supervisión:** Nuevo endpoint `GET /api/v1/supervision/usuarios` protegido por rol (`SUPERVISOR`/`ADMIN`) con filtros por rol, búsqueda de texto `q`, estado activo `is_active` y paginación (`skip`, `limit=20`).
  - **100% de la Suite de Pruebas Aprobada:** 168 de 168 tests automatizados pasando exitosamente en 62.38s.
- **Gestión de Fallas y Asignación de Resolutor por Supervisora en Detalle de OT (AV-0073):**
  - **Adición Directa de Averías a OTs Existentes:** Endpoint `POST /api/v1/supervision/solicitudes/{id}/detalles` (y contraparte en mantención) para que la supervisora añada averías detectadas durante la atención, permitiendo dejarlas pendientes, asignarlas de inmediato a un mecánico (`mecanico_asignado_id`) o registrarlas ya resueltas (`resuelto=true`, `mecanico_resolvio_id`).
  - **Resolución Explícita e Imputación de Mecánico Resolutor:** Endpoint `PATCH /api/v1/supervision/solicitudes/{id}/detalles/{detalle_id}/resolver` permitiendo a la supervisora marcar una falla como resuelta indicando qué mecánico la arregló (`mecanico_id`), o reabrirla (`resuelto=false`), con validaciones contra fallas con repuestos faltantes y registro en bitácora inmutable.
  - **Consulta Unificada de Detalle de OT:** Endpoint `GET /api/v1/supervision/solicitudes/{id}` para inspección completa de órdenes en el módulo de supervisión.
  - **Soporte Transversal en `check_detalle`:** Ampliado `PATCH /api/v1/mantencion/{id}/detalles/{detalle_id}/check` para admitir rol `SUPERVISOR` y query param opcional `mecanico_id`.
  - **100% de la Suite de Pruebas Aprobada:** 171 de 171 tests automatizados pasando exitosamente en 63.47s.
- **Resiembra Oficial de Flota desde Excel, Limpieza y Reinicio de Correlativo a OT 1 (AV-0079):**
  - **Script de Resiembra Autónoma:** Implementación de `scripts/populate_buses_and_reset_ots.py` con parser nativo XML sin librerías externas pesadas. Lee las 50 unidades de `Registro Buses.xlsx`, normaliza patentes al formato oficial chileno (`XXXX-NN`) y realiza vaciado ordenado respetando dependencias (`taller_asignacion_fallas`, `taller_solicitud_comentarios`, `taller_solicitud_detalles`, `taller_solicitud_mecanicos`, `taller_solicitud_pauta`, `taller_solicitudes_evidencias`, `taller_solicitudes`, `buses`).
  - **Reinicio del Correlativo de Órdenes:** Reinicio de la secuencia PostgreSQL `taller_solicitudes_id_seq` a 1 (`RESTART WITH 1`), garantizando que la próxima solicitud creada nazca como OT 1.
  - **Desactivación de Siembra de OTs Dummy:** Comentada la creación automática de solicitudes de prueba en `seed.py` para preservar el estado limpio y nuevo de las órdenes de maestranza.
- **Optimización de Rendimiento y Payload en Lista de OTs de Supervisión (AV-0080):**
  - **Segregación de Payload Lista vs Detalle:** Eliminadas las CTEs pesadas `comentarios_agg` y `pauta_agg` en la consulta SQL de `get_auditoria` (`GET /api/v1/supervision/auditoria/buses-taller`). La vista en lista entrega exactamente los datos del card (ID, bus, patente, estado, creador, fecha, horas en taller, cuadrilla activa, resumen y conteo de averías), omitiendo los miles de registros de bitácoras y los 40 ítems del checklist preventivo por OT.
  - **Aceleración de Respuesta:** Reducción drástica del tiempo de respuesta y ancho de banda en Neon PostgreSQL / local. El detalle exhaustivo con bitácoras completas y pautas se mantiene íntegro en `GET /api/v1/mantencion/{id}` y `GET /api/v1/supervision/solicitudes/{id}`.
  - **100% de la Suite de Pruebas Aprobada:** 178 de 178 tests automatizados pasando exitosamente en 61.55s.
- **Corrección de Validación Pydantic en Auditoría de Supervisión y Proyección SQL (AV-0081):**
  - **Resolución de Error 500:** Solucionado el error `ValidationError` en `mecanicos.0.fecha_asignacion` corrigiendo la proyección SQL en `supervision_repository.py` y adoptando tolerancia defensiva en `SolicitudMecanicoDTO` (`fecha_asignacion: Optional[datetime] = None`).
  - **Unificación de Asignaciones:** Integración en la proyección de mecánicos tanto de `taller_solicitud_mecanicos` como de `taller_asignacion_fallas` con deduplicación por `mecanico_id`.
- **Payload Ultraligero Especializado para Tarjetas de Supervisión (AV-0082):**
  - **DTOs Canónicos Ultraligeros:** Introducción de `SolicitudAuditoriaDTO`, `MecanicoAuditoriaDTO` y `DetalleFallaAuditoriaDTO` en `supervision_dto.py`.
  - **Erradicación de Datos Redundantes e IDs Secundarios:** Eliminados del endpoint `GET /api/v1/supervision/auditoria/buses-taller`: `bus_id`, `bus_patente` (se conserva únicamente `n_bus`), `usuario_creador_id`, `mecanico_cierre_id`, `descripcion_general`, `foto_url`, `motivo_incompleto_checklist`, `motivo_cierre_parcial`, `pauta_completada`, `comentarios`, `pauta_respuestas`, `evidencias` e `historial_mecanicos`.
  - **Estructura Mínima Estricta:** En `mecanicos` se envía únicamente `mecanico_nombre` e `is_activo` (preservando mecánicos históricos en órdenes `FINALIZADO`). En `detalles` se envían los datos mínimos para los badges de averías (`id`, `falla_nombre`, `categoria_nombre`, `descripcion_personalizada`, `resuelto`, `falta_repuesto`).
  - **100% de la Suite de Pruebas Aprobada:** 179 de 179 tests automatizados pasando exitosamente en 62.16s.
- **Blindaje de Integridad Referencial de Fallas en Creación de Solicitudes (AV-0083):**
  - **Resolución de Error 500 (`ForeignKeyViolationError`):** Diagnóstico y solución definitiva para la incompatibilidad de secuencias en producción (categorías 1..6 vs fallas 11..20).
  - **Detección Selectiva y Fallback Seguro:** En `MantencionService.create_solicitud`, se identifican candidatos a desajuste de IDs (`falla_id` con `categoria_id` y sin `falla_nombre`), validando en lote su existencia en BD y reasignando automáticamente a la falla activa de la categoría si el ID no existe, evitando el fallo de clave foránea en PostgreSQL.
  - **Preservación del Contrato Zero-Queries:** Peticiones con catálogo completo (`falla_id` con `falla_nombre`) mantienen 0 consultas intermedias en memoria según AV-0034.
  - **Gobierno Transaccional y Logging:** Bloque `try/except` en `commit()` con `rollback()` explícito y logging estructurado de advertencias y errores.
  - **100% de la Suite de Pruebas Aprobada:** 180 de 180 tests automatizados pasando exitosamente en 61.80s.
- **Unificación de 4 Estados Canónicos y Telemetría de Estadías Físicas de Taller (AV-0086):**
  - **Eliminación Total de `REPORTADO`:** Se unificó el ciclo de vida de la orden de taller en 4 estados canónicos estrictos: `PENDIENTE`, `EN_REPARACION`, `LIBERADO` y `FINALIZADO`. Toda solicitud nace directamente como `PENDIENTE` (migración 014 unifica registros previos).
  - **Telemetría Física y Tabla de Estadías:** Creación de la tabla `taller_solicitud_estadias` para auditar cada ciclo de permanencia física en maestranza (`numero_visita`, `fecha_ingreso`, `fecha_salida`, `horas_estadia`, `motivo_salida`).
  - **Demora de Primer Ingreso:** Cómputo automático de `horas_demora_primer_ingreso = fecha_primer_ingreso_taller - fecha_creacion` cuando el bus ingresa por primera vez a taller.
  - **Cómputo Preciso del Cronómetro:** Desacoplamiento del tiempo transcurrido; las horas de taller acumulan exclusivamente el tiempo que el bus estuvo físicamente en el taller (`horas_taller_acumuladas` + estadía activa si `bus.en_taller = True`).
  - **Pausa en Ruta (`LIBERADO`):** Al liberarse un bus con averías pendientes o en espera de repuestos, el bus sale físicamente del taller (`bus.en_taller = False`), la estadía activa se cierra con motivo `LIBERADO`, el cronómetro de taller se pausa, y se audita el tiempo en ruta mediante `fecha_liberacion`.
  - **Reingreso Automático:** Al retomar labores sobre una OT en `LIBERADO`, el bus vuelve a ingresar (`bus.en_taller = True`), la OT pasa a `EN_REPARACION`, se abre la estadía visita #N+1 y se reanuda el cronómetro.
  - **Guía de Integración Frontend:** Documentada en detalle en `trazabilidad/GUIA_FRONTEND_ESTADOS_Y_CRONOMETRO_TALLER.md`.
- **Creación del Módulo Autónomo Formularios y Desacoplamiento de Entradas de Taller (AV-0098):**
  - **Módulo Autónomo Especializado:** Creación del paquete `app/modules/formularios` bajo arquitectura limpia en 4 capas (Routers -> Services -> Repositories -> DTOs).
  - **Agrupación Conceptual de Formularios y Checklist:** Agrupa de manera cohesiva: 1) Formulario y reportes paginados de Neumáticos (`FormularioNeumaticoService`, `NeumaticoRepository`), 2) Formulario/Checklist de Pauta Preventiva de 11 ítems (`FormularioPautaService`, `PautaRepository`), y 3) Formulario de Ingreso de Solicitudes/OTs (`FormularioMantencionService`).
  - **Desacoplamiento de Pauta Preventiva de Mantención:** El checklist preventivo, sus consultas SQL con `LEFT JOIN`, y su guardado por lote atómico (`ON CONFLICT DO UPDATE`) fueron migrados como responsabilidad pura hacia `PautaRepository` y `FormularioPautaService`, aliviando a `MantencionRepository` y reduciendo el alcance excesivo del módulo de mantención.
  - **Fachadas Transparentes y Retrocompatibilidad Absoluta:** Todos los endpoints y contratos preexistentes (`/api/v1/formularioNeumatico`, `/api/v1/mantencion/solicitudes`, etc.) conservan intacta su URL, comportamiento y serialización, mientras que se expone el nuevo router agrupador bajo `/api/v1/formularios`.
  - **100% de la Suite de Pruebas Aprobada:** 193 de 193 tests automatizados pasando exitosamente en 66.56s (100% de éxito).
- **Purga de Carpetas Obsoletas: Eliminación de Módulo Neumáticos y Scratch (AV-0099):**
  - **Erradicación Definitiva de Código Zombi:** Eliminación completa de la carpeta `app/modules/neumaticos` tras migrar su modelo ORM `ReporteNeumatico` a `app/modules/formularios/models/reporte_neumatico.py`.
  - **Saneamiento de Imports y Rutas:** Actualización de `app/models/__init__.py`, `app/core/seed.py`, `app/api/v1/router.py` y suites de prueba unitarias, de integración y E2E para consumir directamente `app.modules.formularios`.
  - **Eliminación de Scratch:** Eliminada la carpeta temporal `scratch/`.
  - **100% de la Suite de Pruebas Aprobada:** 193 de 193 tests automatizados pasando exitosamente en 66.67s (100% de éxito).
- **Refactorización y Saneamiento SRP de Endpoint Check de Averías (AV-0100):**
  - **Clean Code y SRP Estricto:** Refactorización de `PATCH /taller/{id}/detalles/{detalle_id}/check` en `app/modules/taller/api/averias_router.py`. Reducción de 32 a 16 líneas mediante la extracción de la resolución de parámetros híbridos (Body JSON vs Query params) a la función helper pura `_resolver_check_params`.
  - **Formalización de DTO:** Introducción del DTO `CheckFallaDTO` (con alias `ResolverFallaSupervisoraDTO`) en `app/modules/taller/dtos/averias_dto.py` con la propiedad calculada `effective_mecanico_id` para resolución determinista de la identidad del mecánico resolutor.
  - **Cero Regresiones Contractuales:** Soporte transparente e idéntico para resoluciones vía payload JSON (modal frontend/supervisora) o query parameters tradicionales de mecánicos.
  - **100% de la Suite de Pruebas Aprobada:** 193 de 193 tests automatizados pasando exitosamente en 67.04s (100% de éxito).
- **Migración y Renombramiento Canónico de Módulo Mantención a Taller (DDD) (AV-0101):**
  - **Alineación 100% DDD:** Migración completa de `app/modules/mantencion` a `app/modules/taller`, unificando la nomenclatura de la arquitectura de software con el modelo relacional subyacente (`taller_solicitudes`, `taller_solicitud_mecanicos`, `taller_solicitud_estadias`, etc.).
  - **Prefijo de API REST Estandarizado:** Actualización del prefijo de rutas FastAPI a `/api/v1/taller` y `/api/v1/formularios/taller/solicitudes`, erradicando el prefijo legacy `/mantencion`.
  - **Saneamiento Integral de Repositorios y Servicios:** Renombramiento a `TallerRepository`, `TallerService` y `TallerCatalogoService`, actualizando la totalidad de imports en auth, buses, formularios, supervision y suite de tests.
  - **100% de la Suite de Pruebas Aprobada:** 193 de 193 tests automatizados pasando exitosamente en 68.57s (100% de éxito).
- **Gestión de Tres Estados de Fallas y Averías (AV-0110):**
  - **3 Estados Canónicos:** Incorporación formal del estado `INCOMPLETA` junto con `PENDIENTE` y `RESUELTA` en `taller_solicitud_detalles` (migración Alembic `018_estado_falla_detalles`).
  - **Backfill Estricto:** Backfill seguro en base de datos local manteniendo 0 registros históricos incompletos (solo `PENDIENTE` o `RESUELTA`).
  - **Reglas de Cierre Estricto:** Bloqueo de finalización de OT si existen fallas `INCOMPLETA` o `PENDIENTE`.
- **Co-responsabilidad y Resolución Grupal de Fallas en Cuadrilla (AV-0111):**
  - **Opción A Implementada:** Mecanismo relacional sobre `taller_asignacion_fallas` (`resuelto_en_esta_asignacion`). Al resolverse una falla en cuadrilla, todos los mecánicos asignados activamente figuran como resolutores.
  - **Doble Formato de Salida:** `mecanicos_resolvieron` como lista de `{ id, nombre }` y `mecanico_resolvio_nombre` como string concatenado (`"Juan Pérez, Carlos Gómez"`) para 100% retrocompatibilidad con frontend.
  - **Sincronización de Incompleta/Reapertura:** Limpieza de flags al desmarcar o reabrir fallas.
  - **Bitácora Inmutable:** Registro explícito de acciones de equipo (`El equipo [...] completó/dejó incompleta...`).
  - **Guía Técnica de Frontend:** Publicada en `trazabilidad/GUIA_FRONTEND_RESOLUCION_GRUPAL_FALLAS.md`.
  - **100% de la Suite de Pruebas Aprobada:** 199 de 199 tests automatizados pasando exitosamente en 69.59s (100% de éxito).



## Control de mantenciones y odómetro — 10 de noviembre de 2026

Módulo backend independiente `control_mantenciones`, desarrollado en `feature/control-mantenciones-odometro`. Reutiliza buses y usuarios, agrega tres tablas y el intervalo opcional en buses mediante Alembic 037/038. Revisión de Excel sin persistencia, confirmación idempotente, mantenciones, kilometrajes, comentarios, panel, gráfico, proyección y exportaciones. Acceso Supervisor/Admin. Inicio sin datos del módulo; no se migró SQLite ni se conectó el frontend. Contratos y matriz de pruebas: [Guía del módulo](GUIA_FRONTEND_CONTROL_MANTENCIONES.md).

Validación: 26 pruebas del módulo y 172 en regresión conjunta; ciclo Alembic reversible en PostgreSQL temporal y migración aplicada en dev_local con respaldo previo. `alembic check` del módulo sin diferencias; el check global conserva diferencias ajenas preexistentes documentadas en la guía.

## Revisión individual de fallas (2026-11-09)

Implementados `estado_revision`, `revisado_por_id` y `fecha_revision`, aprobación individual por supervisión y aprobación de fallas seleccionadas al asignarse. Reportar sin asignación previa ni autoasignación deja revisión pendiente. Migración 041 preparada, pendiente de aplicar al entorno de despliegue. Contrato y reglas: [Revisión individual de fallas](../docs/REVISION_INDIVIDUAL_FALLAS.md).


## Revisión completa de repuestos (2026-11-09)

Verificados 42 casos de repuestos y 120 de regresión relacionada, sin fallos finales. Migración 038 y concurrencia verificadas en PostgreSQL temporal, sin diferencias entre sus tablas y los modelos. Corregidos edición con ID cero, consistencia UTC, validación de rol actual y aprobación de fallas en la conversión inicial a OT, manteniendo el alcance selectivo al asignarse. No se aplicaron migraciones a bases externas. Evidencias y límites: [Informe de revisión](../docs/REVISION_REPUESTOS_20261109.md).


Guía de integración pendiente en frontend: [Revisión individual de fallas](GUIA_FRONTEND_REVISION_FALLAS.md), con contrato, aprobación selectiva, permisos, manejo de caché y checklist de aceptación. Documentada el 2026-11-09.


### Permanencia física en taller — 2026-11-10

Auditoría expone tiempo_taller, horas_en_taller y horas_taller_acumuladas con suma de visitas físicas y congelación de OTs cerradas. La ficha de bus incluye horas_taller_totales agregado en SQL sobre todas sus OTs. Sin migraciones. Contrato: docs/HORAS_REALES_TALLER.md. Verificación: 61 pruebas aprobadas.


### Temporizador interno de conductores — 2026-11-11

Sincronización mensual dentro del lifespan FastAPI en production, habilitada por defecto con CONDUCTORES_SYNC_TIMER_ENABLED. Comprueba cada 60 s, recupera el último período vencido al iniciar y reintenta errores a los 300 s. Reutiliza lock y deduplicación mensual PostgreSQL. Sin Cloud Scheduler ni GitHub Actions; el secreto HTTP no es necesario para el timer. Cloud Run requiere una instancia activa y CPU disponible para trabajar sin tráfico. 32 pruebas aprobadas. Detalle: docs/SINCRONIZACION_CONDUCTORES.md.
