import logging
from datetime import datetime, timezone
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import BusinessRuleException, NotFoundException
from app.modules.taller.constants import EstadoFalla, EstadoSolicitud
from app.modules.taller.models.taller_asignacion_falla import TallerAsignacionFalla
from app.modules.taller.models.taller_solicitud_comentario import TallerSolicitudComentario
from app.modules.taller.models.taller_solicitud_mecanico import TallerSolicitudMecanico
from app.modules.taller.dtos import (
    ActualizarMecanicosFallaDTO,
    AgregarColaboradorDTO,
    AsignarFallasSupervisoraDTO,
    AutoasignarFallasDTO,
    LiberarTurnoDTO,
    SolicitudDTO,
    TerminarAvanceDTO,
    TomarTrabajoDTO,
)
from app.modules.taller.repository.taller_repository import (
    TallerRepository,
    taller_repository,
)
from app.modules.taller.utils import (
    calcular_duracion_minutos,
    describir_detalle_averia,
)
from app.modules.taller.services.mappers import orm_to_solicitud_dto
from app.modules.taller.services.bitacora_textos import agregar_texto, unir_nombres
from app.modules.taller.services.estadias_helper import (
    asegurar_ingreso_taller_y_estadia,
    attach_comentario_safe,
    attach_mecanico_safe,
)

from app.modules.taller.services.trazabilidad_estados import RegistroEstadoOT, registrar_evento_estado

from app.modules.taller.services.aprobacion_ot_service import AprobacionOT, aprobar_como_ot
from app.modules.taller.services.solicitud_service import SolicitudService

from app.modules.taller.services.revision_falla_service import aprobar_detalle

logger = logging.getLogger(__name__)



class CuadrillaSalidaMixin:
    """Sub-servicio cohesivo extraído de CuadrillaService."""

    async def desasignar_mecanico(
        self,
        db: AsyncSession,
        solicitud_id: int,
        mecanico_id: int,
        comentario: Optional[str] = None,
        mecanico_nombre: Optional[str] = None,
    ) -> SolicitudDTO:
        """Desasignación individual de un mecánico ('[🚪 Salir del Equipo]')."""
        logger.info(
            "[MANTENCION] Desasignando mecánico | solicitud_id=%s | mecanico_id=%s",
            solicitud_id,
            mecanico_id,
        )
        await self.repo.lock_solicitud_estado(db, solicitud_id)
        solicitud = await self.repo.get_solicitud_operacional(db, solicitud_id)
        if not solicitud:
            raise NotFoundException("Solicitud de taller no encontrada")
        estado_ot_anterior = solicitud.estado

        now = datetime.now(timezone.utc)
        mecs_desactivados = await self.repo.desactivar_mecanicos_por_ids(
            db,
            solicitud_id=solicitud.id,
            mecanicos_ids={mecanico_id},
            fecha_desasignacion=now,
        )
        if not mecs_desactivados:
            raise BusinessRuleException(
                "El mecánico no está asignado activamente a esta solicitud"
            )

        await self.repo.desactivar_asignaciones_por_mecanicos(
            db,
            solicitud_id=solicitud.id,
            mecanicos_ids={mecanico_id},
            fecha_desasignacion=now,
        )

        if hasattr(solicitud, "mecanicos") and solicitud.mecanicos:
            for m in solicitud.mecanicos:
                if m.mecanico_id == mecanico_id and getattr(m, "is_activo", False):
                    m.is_activo = False
                    m.fecha_desasignacion = now
                    if m.fecha_asignacion:
                        m.duracion_minutos = calcular_duracion_minutos(
                            m.fecha_asignacion, now
                        )

        if hasattr(solicitud, "asignaciones_fallas") and solicitud.asignaciones_fallas:
            for asig in solicitud.asignaciones_fallas:
                if asig.mecanico_id == mecanico_id and getattr(asig, "is_activo", False):
                    asig.is_activo = False
                    asig.fecha_desasignacion = now
                    if asig.fecha_asignacion:
                        asig.duracion_minutos = calcular_duracion_minutos(
                            asig.fecha_asignacion, now
                        )

        if mecanico_nombre:
            mec_nom = mecanico_nombre
            u_mec = None
        else:
            u_mec = await self.repo.get_usuario_by_id(db, mecanico_id)
            mec_nom = u_mec.nombre_completo if u_mec else "Mecánico"

        texto_desasig = agregar_texto("Salida", comentario)

        comentario_entry = TallerSolicitudComentario(
            solicitud_id=solicitud.id,
            usuario_id=mecanico_id,
            tipo="SALIDA_MECANICO",
            comentario=texto_desasig,
            fecha_registro=now,
        )
        if u_mec:
            comentario_entry.usuario = u_mec
        self.repo.add_comentario(db, comentario_entry)
        attach_comentario_safe(solicitud, comentario_entry, mec_nom)

        presencias_activas = await self.repo.get_presencias_activas(
            db, solicitud_id=solicitud.id
        )
        if not presencias_activas:
            solicitud.estado = EstadoSolicitud.PENDIENTE.value
            logger.info(
                "[MANTENCION] Sin mecánicos activos → PENDIENTE | solicitud_id=%s",
                solicitud_id,
            )
        solicitud.fecha_actualizacion = now

        await registrar_evento_estado(
            db, RegistroEstadoOT(
                solicitud_id=solicitud.id, estado_anterior=estado_ot_anterior,
                estado_nuevo=solicitud.estado, actor_id=mecanico_id, actor_nombre=mec_nom,
                fecha_evento=now, comentario=comentario_entry,
                motivo=comentario_entry.comentario,
            ),
        )
        await db.commit()
        return self._to_solicitud_dto(solicitud)

    async def liberar_turno(
        self,
        db: AsyncSession,
        solicitud_id: int,
        usuario_id: int,
        dto: LiberarTurnoDTO,
        usuario_nombre: Optional[str] = None,
    ) -> SolicitudDTO:
        """Liberación / Entrega de turno para el equipo completo."""
        logger.info(
            "[MANTENCION] Liberar turno | solicitud_id=%s | usuario_id=%s",
            solicitud_id,
            usuario_id,
        )
        await self.repo.lock_solicitud_estado(db, solicitud_id)
        solicitud = await self.repo.get_solicitud_con_detalles(db, solicitud_id)
        if not solicitud:
            raise NotFoundException("Solicitud de taller no encontrada")
        estado_ot_anterior = solicitud.estado

        now = datetime.now(timezone.utc)
        await self.repo.desactivar_cuadrilla_y_asignaciones_completas(
            db, solicitud_id=solicitud.id, fecha_desasignacion=now
        )
        if hasattr(solicitud, "mecanicos") and solicitud.mecanicos:
            for m in solicitud.mecanicos:
                if getattr(m, "is_activo", False):
                    m.is_activo = False
                    m.fecha_desasignacion = now
                    if m.fecha_asignacion:
                        m.duracion_minutos = calcular_duracion_minutos(
                            m.fecha_asignacion, now
                        )

        if hasattr(solicitud, "asignaciones_fallas") and solicitud.asignaciones_fallas:
            for asig in solicitud.asignaciones_fallas:
                if getattr(asig, "is_activo", False):
                    asig.is_activo = False
                    asig.fecha_desasignacion = now
                    if asig.fecha_asignacion:
                        asig.duracion_minutos = calcular_duracion_minutos(
                            asig.fecha_asignacion, now
                        )

        solicitud.estado = EstadoSolicitud.PENDIENTE.value

        if usuario_nombre:
            usr_nom = usuario_nombre
            u_usr = None
        else:
            u_usr = await self.repo.get_usuario_by_id(db, usuario_id)
            usr_nom = u_usr.nombre_completo if u_usr else "Usuario"

        texto_liberar = agregar_texto("Entrega de turno", dto.comentario)

        comentario_entry = TallerSolicitudComentario(
            solicitud_id=solicitud.id,
            usuario_id=usuario_id,
            tipo="ENTREGA_TURNO",
            comentario=texto_liberar,
            fecha_registro=now,
        )
        if u_usr:
            comentario_entry.usuario = u_usr
        self.repo.add_comentario(db, comentario_entry)
        attach_comentario_safe(solicitud, comentario_entry, usr_nom)
        solicitud.fecha_actualizacion = now

        await registrar_evento_estado(
            db, RegistroEstadoOT(
                solicitud_id=solicitud.id, estado_anterior=estado_ot_anterior,
                estado_nuevo=solicitud.estado, actor_id=usuario_id, actor_nombre=usr_nom,
                fecha_evento=now, comentario=comentario_entry,
                motivo=comentario_entry.comentario,
            ),
        )
        await db.commit()
        return self._to_solicitud_dto(solicitud)

    async def terminar_avance(
        self,
        db: AsyncSession,
        solicitud_id: int,
        dto: TerminarAvanceDTO,
        mecanico_id: int,
        mecanico_nombre: Optional[str] = None,
    ) -> SolicitudDTO:
        """Cierra el turno o avance del mecánico en sus fallas asignadas, registrando la duración en minutos."""
        logger.info(
            "[MANTENCION] Registrando término de avance | solicitud_id=%s, mecanico_id=%s, fallas=%s",
            solicitud_id,
            mecanico_id,
            dto.detalles_ids,
        )
        await self.repo.lock_solicitud_estado(db, solicitud_id)
        solicitud = await self.repo.get_solicitud_con_detalles(db, solicitud_id)
        if not solicitud:
            raise NotFoundException("Solicitud de taller no encontrada")
        estado_ot_anterior = solicitud.estado

        now = datetime.now(timezone.utc)

        todas_asigs_activas = await self.repo.get_asignaciones_activas(
            db, solicitud_id=solicitud_id
        )
        presencias_activas = await self.repo.get_presencias_activas(
            db, solicitud_id=solicitud_id
        )

        mi_presencia = next(
            (p for p in presencias_activas if p.mecanico_id == mecanico_id and p.is_activo),
            None,
        )
        mis_asigs_activas = [a for a in todas_asigs_activas if a.mecanico_id == mecanico_id]

        if not mis_asigs_activas and not mi_presencia:
            raise BusinessRuleException(
                "El mecánico no tiene asignaciones ni presencia activa para finalizar avance en esta solicitud"
            )

        sol_detalles_map = {d.id: d for d in solicitud.detalles}

        if dto.detalles_ids and not set(dto.detalles_ids).issubset(sol_detalles_map):
            raise BusinessRuleException(
                "Todas las fallas indicadas deben pertenecer a esta solicitud"
            )
        # El grupo es la cuadrilla activa de la OT, incluso si trabaja en fallas distintas.
        # detalles_ids se conserva para clientes antiguos y no limita el cierre grupal.
        asignaciones_activas = todas_asigs_activas

        mecanicos_involucrados_ids = {a.mecanico_id for a in asignaciones_activas}
        mecanicos_involucrados_ids.update(p.mecanico_id for p in presencias_activas)

        cerradas_asig_ids = set()

        for asig in asignaciones_activas:
            asig.is_activo = False
            asig.fecha_desasignacion = now
            if asig.fecha_asignacion:
                asig.duracion_minutos = calcular_duracion_minutos(
                    asig.fecha_asignacion, now
                )
            det = sol_detalles_map.get(asig.detalle_id)
            asig.resuelto_en_esta_asignacion = bool(det and det.resuelto)
            if dto.comentario and dto.comentario.strip():
                asig.comentario = dto.comentario.strip()
            cerradas_asig_ids.add(asig.id)

        restantes = [a for a in todas_asigs_activas if a.id not in cerradas_asig_ids]
        con_restantes_ids = {
            a.mecanico_id for a in restantes if a.mecanico_id in mecanicos_involucrados_ids
        }
        quedan_asignaciones = bool(restantes)

        presencias_cerradas_ids = set()
        for p in presencias_activas:
            if (
                p.mecanico_id in mecanicos_involucrados_ids
                and p.mecanico_id not in con_restantes_ids
            ):
                p.is_activo = False
                p.fecha_desasignacion = now
                if p.fecha_asignacion:
                    p.duracion_minutos = calcular_duracion_minutos(
                        p.fecha_asignacion, now
                    )
                presencias_cerradas_ids.add(p.id)

        quedan_presencias = any(
            p.is_activo for p in presencias_activas if p.id not in presencias_cerradas_ids
        )

        if not quedan_presencias and not quedan_asignaciones:
            solicitud.estado = EstadoSolicitud.PENDIENTE.value
            logger.info(
                "[MANTENCION] Solicitud sin cuadrilla activa → PENDIENTE | solicitud_id=%s",
                solicitud_id,
            )

        for det in (solicitud.detalles or []):
            if hasattr(det, "asignaciones") and det.asignaciones:
                for asig in det.asignaciones:
                    if asig.id in cerradas_asig_ids:
                        asig.is_activo = False
                        asig.fecha_desasignacion = now
                        if asig.fecha_asignacion:
                            asig.duracion_minutos = calcular_duracion_minutos(
                                asig.fecha_asignacion, now
                            )
                        asig.resuelto_en_esta_asignacion = bool(det.resuelto)
                        if dto.comentario and dto.comentario.strip():
                            asig.comentario = dto.comentario.strip()

        if hasattr(solicitud, "asignaciones_fallas") and solicitud.asignaciones_fallas:
            for asig in solicitud.asignaciones_fallas:
                if asig.id in cerradas_asig_ids:
                    asig.is_activo = False
                    asig.fecha_desasignacion = now
                    if asig.fecha_asignacion:
                        asig.duracion_minutos = calcular_duracion_minutos(
                            asig.fecha_asignacion, now
                        )

        if hasattr(solicitud, "mecanicos") and solicitud.mecanicos:
            for mec in solicitud.mecanicos:
                if mec.id in presencias_cerradas_ids:
                    mec.is_activo = False
                    mec.fecha_desasignacion = now
                    if mec.fecha_asignacion:
                        mec.duracion_minutos = calcular_duracion_minutos(
                            mec.fecha_asignacion, now
                        )

        mecanicos_nombres = []
        u_ejecutor = None
        if mecanico_nombre and (
            not mecanicos_involucrados_ids or mecanicos_involucrados_ids == {mecanico_id}
        ):
            ejecutor_nombre = mecanico_nombre
            mecanicos_nombres = [mecanico_nombre]
        else:
            nombres_en_memoria = {}
            for asig in asignaciones_activas:
                if asig.mecanico and asig.mecanico_id:
                    nombres_en_memoria[asig.mecanico_id] = asig.mecanico.nombre_completo
            for p in presencias_activas:
                if getattr(p, "mecanico", None) and p.mecanico_id:
                    nombres_en_memoria[p.mecanico_id] = p.mecanico.nombre_completo

            ids_faltantes = [
                m_id for m_id in mecanicos_involucrados_ids if m_id not in nombres_en_memoria
            ]
            if ids_faltantes:
                from app.modules.auth.repository.user_repository import user_repository

                users_map = await user_repository.get_by_ids_map(db, ids_faltantes)
                for m_id, u in users_map.items():
                    nombres_en_memoria[m_id] = u.nombre_completo

            for m_id in sorted(mecanicos_involucrados_ids):
                mecanicos_nombres.append(nombres_en_memoria.get(m_id, "Mecánico"))

            ejecutor_nombre = nombres_en_memoria.get(mecanico_id) or (
                mecanico_nombre or "Mecánico"
            )

        detalles_involucrados = [
            sol_detalles_map[detalle_id]
            for detalle_id in dict.fromkeys(a.detalle_id for a in asignaciones_activas)
            if detalle_id in sol_detalles_map
        ]
        texto_bitacora = "Entrega de turno"
        if len(mecanicos_involucrados_ids) > 1:
            texto_bitacora = agregar_texto(texto_bitacora, f"Equipo: {unir_nombres(mecanicos_nombres)}")
        reparadas = [describir_detalle_averia(d) for d in detalles_involucrados if d.resuelto]
        pendientes = [describir_detalle_averia(d) for d in detalles_involucrados if not d.resuelto]
        if reparadas:
            texto_bitacora = agregar_texto(texto_bitacora, f"Fallas reparadas: {', '.join(reparadas)}")
        if pendientes:
            texto_bitacora = agregar_texto(texto_bitacora, f"Fallas pendientes: {', '.join(pendientes)}")
        if dto.comentario and dto.comentario.strip():
            texto_bitacora = agregar_texto(texto_bitacora, f"Nota: {dto.comentario.strip()}")

        comentario_entry = TallerSolicitudComentario(
            solicitud_id=solicitud.id,
            usuario_id=mecanico_id,
            tipo="ENTREGA_TURNO",
            comentario=texto_bitacora,
            fecha_registro=now,
        )
        if u_ejecutor:
            comentario_entry.usuario = u_ejecutor
        self.repo.add_comentario(db, comentario_entry)
        attach_comentario_safe(solicitud, comentario_entry, ejecutor_nombre)
        solicitud.fecha_actualizacion = now

        await registrar_evento_estado(
            db, RegistroEstadoOT(
                solicitud_id=solicitud.id, estado_anterior=estado_ot_anterior,
                estado_nuevo=solicitud.estado, actor_id=mecanico_id, actor_nombre=ejecutor_nombre,
                fecha_evento=now, comentario=comentario_entry,
                motivo=comentario_entry.comentario,
            ),
        )
        # La carga operacional omite la bitácora; devolver la ficha completa evita
        # reemplazar el historial del chat por una respuesta con solo la nota nueva.
        await db.flush()
        respuesta = await SolicitudService(repository=self.repo).get_solicitud(db, solicitud_id)
        await db.commit()
        return respuesta
