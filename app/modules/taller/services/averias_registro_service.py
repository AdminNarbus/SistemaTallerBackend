import logging
from datetime import datetime, timezone
from typing import List, Optional
from fastapi import UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import BusinessRuleException, NotFoundException, PermissionException
from app.modules.taller.models.taller_solicitud import TallerSolicitud
from app.modules.auth.constants import RolUsuario
from app.modules.taller.constants import EstadoSolicitud, EstadoFalla, TipoEventoFalla
from app.modules.taller.models.taller_asignacion_falla import TallerAsignacionFalla
from app.modules.taller.models.taller_solicitud_comentario import TallerSolicitudComentario
from app.modules.taller.models.taller_solicitud_detalle import TallerSolicitudDetalle
from app.modules.taller.models.taller_solicitud_mecanico import TallerSolicitudMecanico
from app.modules.taller.dtos import (
    AgregarFallaDTO,
    CheckFallaDTO,
    DetalleUpdateDTO,
    EditarFallaDTO,
    MecanicoResumenDTO,
    ReportarRepuestoDTO,
    ResolverFallaSupervisoraDTO,
    SolicitudDTO,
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
from app.modules.taller.services.bitacora_textos import agregar_texto, formatear_reparacion
from app.modules.taller.services.estadias_helper import (
    asegurar_ingreso_taller_y_estadia,
    attach_comentario_safe,
    attach_mecanico_safe,
)
from app.modules.taller.services.bitacora_adjuntos import guardar_adjuntos_bitacora
from app.modules.taller.services.trazabilidad_fallas import registrar_evento_falla

from app.modules.taller.services.trazabilidad_estados import RegistroEstadoOT, registrar_evento_estado

from app.modules.taller.services.aprobacion_ot_service import AprobacionOT, aprobar_como_ot

from app.modules.taller.services.revision_falla_service import (
    aprobar_detalle, exigir_falla_aprobada, puede_aprobar_reporte,
)

logger = logging.getLogger(__name__)


def resolver_fecha_reporte_valor(
    fecha_reporte_raw: Optional[datetime], rol_reportante: str, ahora: datetime,
) -> datetime:
    """Valida el reporte histórico sin modificar las fechas de auditoría."""
    if fecha_reporte_raw is None:
        return ahora
    if (rol_reportante or "").upper().strip() not in (RolUsuario.SUPERVISOR.value, RolUsuario.ADMIN.value):
        raise PermissionException("Solo supervisores y administradores pueden indicar fecha_reporte")
    fecha_reporte = fecha_reporte_raw.astimezone(timezone.utc)
    if fecha_reporte > ahora:
        raise BusinessRuleException("La fecha de reporte no puede ser futura")
    return fecha_reporte


def resolver_fecha_reporte(
    dto: AgregarFallaDTO, rol_reportante: str, ahora: datetime,
) -> datetime:
    """Valida el reporte histórico desde AgregarFallaDTO sin modificar las fechas de auditoría."""
    return resolver_fecha_reporte_valor(dto.fecha_reporte, rol_reportante, ahora)



class AveriasRegistroMixin:
    """Sub-servicio cohesivo extraído de AveriasService."""

    async def agregar_falla(
        self,
        db: AsyncSession,
        solicitud_id: int,
        mecanico_id: int,
        dto: AgregarFallaDTO,
    ) -> SolicitudDTO:
        solicitud = await self.registrar_falla(db, solicitud_id, mecanico_id, dto)
        await db.commit()
        return orm_to_solicitud_dto(solicitud)

    async def registrar_falla(
        self,
        db: AsyncSession,
        solicitud_id: int,
        mecanico_id: int,
        dto: AgregarFallaDTO,
    ) -> TallerSolicitud:
        """Registra la falla sin commit para componerla con la creación de una OT."""
        logger.info(
            "[MANTENCION] Agregando nueva avería | solicitud_id=%s, mecanico_id=%s, autoasignar=%s",
            solicitud_id,
            mecanico_id,
            dto.autoasignar,
        )
        await self.repo.lock_solicitud_estado(db, solicitud_id)
        solicitud = await self.repo.get_solicitud_con_detalles(db, solicitud_id)
        if not solicitud:
            raise NotFoundException("Solicitud de taller no encontrada")
        estado_ot_anterior = solicitud.estado

        if solicitud.estado == "FINALIZADO":
            raise BusinessRuleException(
                "No se pueden agregar fallas a una solicitud que ya ha sido finalizada"
            )

        now = datetime.now(timezone.utc)
        texto = dto.texto_falla
        if not texto and not dto.falla_id:
            raise BusinessRuleException(
                "Debe indicar el nombre o descripción de la avería a agregar"
            )

        falla_id = dto.falla_id
        f_obj = None
        cat_obj = None
        if dto.categoria_id:
            cat_obj = await self.repo.get_categoria_by_id(db, dto.categoria_id)

        if falla_id:
            f_obj = await self.repo.get_falla_by_id(db, falla_id)
        elif dto.categoria_id:
            falla_id = await self.repo.find_falla_activa_by_categoria(
                db, dto.categoria_id
            )
            if falla_id:
                f_obj = await self.repo.get_falla_by_id(db, falla_id)

        if not texto and cat_obj:
            texto = f_obj.nombre if f_obj else f"Avería de {cat_obj.nombre}"

        # 2. Registrar mecánico ejecutor
        u = await self.repo.get_usuario_by_id(db, mecanico_id)
        mec_nombre = u.nombre_completo if u else "Mecánico"

        rol_reportante = (getattr(getattr(u, "rol_rel", None), "nombre", None) or "").upper().strip()
        fecha_reporte = resolver_fecha_reporte(dto, rol_reportante, now)
        revision_automatica = await puede_aprobar_reporte(
            db, (self.repo, solicitud.id, mecanico_id, rol_reportante)
        )

        if rol_reportante == "MECANICO" and dto.autoasignar:
            revision_automatica = True

        # 3. Crear nuevo detalle de falla
        nuevo_detalle = TallerSolicitudDetalle(
            solicitud_id=solicitud.id,
            falla_id=falla_id,
            descripcion_personalizada=texto,
            estado=EstadoFalla.PENDIENTE.value,
            estado_revision="PENDIENTE",
            motivo_incompleto=None,
            resuelto=False,
            falta_repuesto=False,
            fecha_creacion=now,
            fecha_reporte=fecha_reporte,
            reportado_por_id=mecanico_id,
            asignaciones=[],
        )
        if revision_automatica:
            aprobar_detalle(nuevo_detalle, AprobacionOT(mecanico_id, mec_nombre, "Revisión automática", now))
        if f_obj:
            nuevo_detalle.falla = f_obj
        self.repo.add_detalle(db, nuevo_detalle)
        await self.repo.flush(db)
        registrar_evento_falla(
            db,
            self.repo,
            detalle_id=nuevo_detalle.id,
            tipo_evento=TipoEventoFalla.REPORTADA.value,
            actor_id=mecanico_id,
            actor_nombre=mec_nombre,
            estado_anterior=None,
            estado_nuevo=EstadoFalla.PENDIENTE.value,
            fecha_evento=fecha_reporte,
            comentario=texto,
        )

        # 4. Asignación / Resolución según rol y DTO
        es_supervisor = False
        u_rol_nom = getattr(getattr(u, "rol_rel", None), "nombre", None) or ""
        if u and u_rol_nom.upper().strip() in [
            RolUsuario.SUPERVISOR.value,
            RolUsuario.ADMIN.value,
        ]:
            es_supervisor = True

        tipo_bitacora = "AVANCE"
        u_resolutor = None
        u_asig = None

        resolutor_id = dto.effective_resolutor_id
        asignado_id = dto.effective_asignado_id

        if es_supervisor and dto.resuelto and resolutor_id:
            if solicitud.es_ot is False:
                raise BusinessRuleException("Apruebe la solicitud como OT antes de registrar una resolución")
            u_resolutor = await self.repo.get_usuario_by_id(db, resolutor_id)
            if not u_resolutor or not u_resolutor.is_active:
                raise BusinessRuleException(
                    "El mecánico resolutor indicado no existe o se encuentra inactivo"
                )
            nuevo_detalle.estado = EstadoFalla.RESUELTA.value
            nuevo_detalle.resuelto = True
            nuevo_detalle.mecanico_resolvio_id = resolutor_id
            nuevo_detalle.mecanico_resolvio = u_resolutor
            nuevo_detalle.fecha_resolucion = now
            db.add(nuevo_detalle)
            tipo_bitacora = "RESOLUCION"
        elif es_supervisor and asignado_id:
            u_asig = await self.repo.get_usuario_by_id(db, asignado_id)
            if not u_asig or not u_asig.is_active:
                raise BusinessRuleException(
                    "El mecánico asignado indicado no existe o se encuentra inactivo"
                )
            nueva_asig = TallerAsignacionFalla(
                solicitud_id=solicitud.id,
                detalle_id=nuevo_detalle.id,
                mecanico_id=asignado_id,
                asignado_por_id=mecanico_id,
                origen="SUPERVISOR",
                is_activo=True,
                fecha_asignacion=now,
                resuelto_en_esta_asignacion=False,
            )
            nueva_asig.mecanico = u_asig
            nueva_asig.asignado_por = u
            tipo_bitacora = "ASIGNACION"
            self.repo.add_asignacion_falla(db, nueva_asig)
            nuevo_detalle.asignaciones.append(nueva_asig)
            if (
                hasattr(solicitud, "asignaciones_fallas")
                and solicitud.asignaciones_fallas is not None
            ):
                solicitud.asignaciones_fallas.append(nueva_asig)

            presencia = await self.repo.get_presencia_activa_individual(
                db, solicitud.id, dto.mecanico_asignado_id
            )
            if not presencia:
                nueva_presencia = TallerSolicitudMecanico(
                    solicitud_id=solicitud.id,
                    mecanico_id=dto.mecanico_asignado_id,
                    asignado_por_id=mecanico_id,
                    es_lider_responsable=False,
                    is_activo=True,
                    fecha_asignacion=now,
                )
                nueva_presencia.mecanico = u_asig
                self.repo.add_mecanico(db, nueva_presencia)
                attach_mecanico_safe(solicitud, nueva_presencia)

            await aprobar_como_ot(db, solicitud, AprobacionOT(mecanico_id, mec_nombre, "Supervisión asignó la nueva falla a un mecánico.", fecha_evento=now, detalles_ids=(nuevo_detalle.id,)))

            if solicitud.estado in [
                EstadoSolicitud.PENDIENTE.value,
                EstadoSolicitud.LIBERADO.value,
            ]:
                solicitud.estado = EstadoSolicitud.EN_REPARACION.value
                await asegurar_ingreso_taller_y_estadia(
                    self.repo, db, solicitud, now
                )
        else:
            debe_autoasignar = dto.autoasignar and not es_supervisor and revision_automatica
            if debe_autoasignar:
                nueva_asig = TallerAsignacionFalla(
                    solicitud_id=solicitud.id,
                    detalle_id=nuevo_detalle.id,
                    mecanico_id=mecanico_id,
                    asignado_por_id=mecanico_id,
                    origen="AUTOASIGNACION",
                    is_activo=True,
                    fecha_asignacion=now,
                    resuelto_en_esta_asignacion=False,
                )
                if u:
                    nueva_asig.mecanico = u
                    nueva_asig.asignado_por = u
                self.repo.add_asignacion_falla(db, nueva_asig)
                nuevo_detalle.asignaciones.append(nueva_asig)
                if (
                    hasattr(solicitud, "asignaciones_fallas")
                    and solicitud.asignaciones_fallas is not None
                ):
                    solicitud.asignaciones_fallas.append(nueva_asig)

                presencia = await self.repo.get_presencia_activa_individual(
                    db, solicitud.id, mecanico_id
                )
                if not presencia:
                    nueva_presencia = TallerSolicitudMecanico(
                        solicitud_id=solicitud.id,
                        mecanico_id=mecanico_id,
                        asignado_por_id=mecanico_id,
                        es_lider_responsable=False,
                        is_activo=True,
                        fecha_asignacion=now,
                    )
                    if u:
                        nueva_presencia.mecanico = u
                    self.repo.add_mecanico(db, nueva_presencia)
                    attach_mecanico_safe(solicitud, nueva_presencia)

                tipo_bitacora = "ASIGNACION"
                await aprobar_como_ot(db, solicitud, AprobacionOT(mecanico_id, mec_nombre, "El mecánico tomó la nueva falla para trabajar.", fecha_evento=now, detalles_ids=(nuevo_detalle.id,)))

                if solicitud.estado in [
                    EstadoSolicitud.PENDIENTE.value,
                    EstadoSolicitud.LIBERADO.value,
                ]:
                    solicitud.estado = EstadoSolicitud.EN_REPARACION.value
                    await asegurar_ingreso_taller_y_estadia(
                        self.repo, db, solicitud, now
                    )

        if hasattr(solicitud, "detalles") and solicitud.detalles is not None:
            solicitud.detalles.append(nuevo_detalle)

        # 5. Registrar en bitácora inmutable
        desc_pers = (dto.descripcion_personalizada or texto or "").strip()
        nom_falla_o_cat = None
        if f_obj:
            nom_falla_o_cat = f_obj.nombre
        elif cat_obj:
            nom_falla_o_cat = f"Avería de {cat_obj.nombre}"

        if nom_falla_o_cat and desc_pers:
            falla_txt = f"{nom_falla_o_cat} ({desc_pers})"
        elif nom_falla_o_cat:
            falla_txt = nom_falla_o_cat
        elif desc_pers:
            falla_txt = desc_pers
        else:
            falla_txt = "Avería general"

        if es_supervisor:
            if u_resolutor:
                texto_bitacora = formatear_reparacion(falla_txt, [u_resolutor.nombre_completo])
            elif u_asig:
                texto_bitacora = f"Nueva falla: {falla_txt}. Asignada a {u_asig.nombre_completo} para trabajar."
            else:
                texto_bitacora = f"Nueva falla: {falla_txt}. Queda pendiente de asignación."
        else:
            accion = "Tomó la falla para trabajar." if debe_autoasignar else "Queda pendiente de asignación."
            texto_bitacora = f"Nueva falla: {falla_txt}. {accion}"

        comentario_entry = TallerSolicitudComentario(
            solicitud_id=solicitud.id,
            usuario_id=mecanico_id,
            tipo=tipo_bitacora,
            comentario=texto_bitacora,
            fecha_registro=now,
        )
        if u:
            comentario_entry.usuario = u
        self.repo.add_comentario(db, comentario_entry)
        attach_comentario_safe(solicitud, comentario_entry, mec_nombre)
        solicitud.fecha_actualizacion = now
        if nuevo_detalle.resuelto:
            registrar_evento_falla(
                db,
                self.repo,
                detalle_id=nuevo_detalle.id,
                tipo_evento=TipoEventoFalla.RESUELTA.value,
                actor_id=mecanico_id,
                actor_nombre=mec_nombre,
                estado_anterior=EstadoFalla.PENDIENTE.value,
                estado_nuevo=EstadoFalla.RESUELTA.value,
                fecha_evento=now,
                comentario=dto.descripcion_personalizada,
                mecanicos_resolutores=[u_resolutor] if u_resolutor else [],
            )

        await registrar_evento_estado(
            db, RegistroEstadoOT(
                solicitud_id=solicitud.id, estado_anterior=estado_ot_anterior,
                estado_nuevo=solicitud.estado, actor_id=mecanico_id, actor_nombre=mec_nombre,
                fecha_evento=now, comentario=comentario_entry,
                motivo=comentario_entry.comentario,
            ),
        )
        return solicitud

    async def eliminar_falla(
        self,
        db: AsyncSession,
        solicitud_id: int,
        detalle_id: int,
        supervisor_id: int,
        supervisor_nombre: Optional[str] = None,
    ) -> SolicitudDTO:
        """
        Elimina completamente una falla de la OT por duplicidad o error de ingreso con un solo clic.
        Registra la acción automáticamente en la bitácora inmutable.
        """
        logger.info(
            "[SUPERVISION] Eliminando falla duplicada/errónea | solicitud_id=%s | detalle_id=%s | supervisor_id=%s",
            solicitud_id,
            detalle_id,
            supervisor_id,
        )
        await self.repo.lock_solicitud_estado(db, solicitud_id)
        solicitud = await self.repo.get_solicitud_con_detalles(db, solicitud_id)
        if not solicitud:
            raise NotFoundException("Solicitud de taller no encontrada")

        if solicitud.estado == EstadoSolicitud.FINALIZADO.value:
            raise BusinessRuleException(
                "No se pueden eliminar fallas de una orden que ya ha sido finalizada"
            )

        detalle = next((d for d in (solicitud.detalles or []) if d.id == detalle_id), None)
        if not detalle:
            raise NotFoundException("Avería no encontrada en esta solicitud de taller")

        if detalle.resuelto:
            raise BusinessRuleException(
                "No se puede eliminar una falla que ya ha sido marcada como resuelta. Debe reabrirla previamente si desea descartarla."
            )

        from app.modules.taller.repository.repuesto_repository import repuesto_repository
        if await repuesto_repository.existe_uso(db, detalle_id):
            raise BusinessRuleException("No se puede eliminar una falla con repuestos registrados")

        falla_nom = (
            detalle.descripcion_personalizada
            or (detalle.falla.nombre if getattr(detalle, "falla", None) else None)
            or f"Avería #{detalle.id}"
        )

        now = datetime.now(timezone.utc)

        # 1. Eliminar dependencias y detalle en cascada atómica en BD
        await self.repo.delete_detalle_con_dependencias(db, solicitud_id, detalle_id)

        # 2. Actualizar estado en memoria de la solicitud
        solicitud.detalles = [d for d in (solicitud.detalles or []) if d.id != detalle_id]

        if hasattr(solicitud, "asignaciones_fallas") and solicitud.asignaciones_fallas:
            solicitud.asignaciones_fallas = [
                a for a in solicitud.asignaciones_fallas if a.detalle_id != detalle_id
            ]

        # 3. Si algún mecánico asignado ya no tiene fallas activas, desactivar su presencia
        asigs_restantes = getattr(solicitud, "asignaciones_fallas", []) or []
        mecanicos_con_fallas = {
            a.mecanico_id for a in asigs_restantes if getattr(a, "is_activo", False)
        }
        for sm in (getattr(solicitud, "mecanicos", []) or []):
            if getattr(sm, "is_activo", False) and sm.mecanico_id not in mecanicos_con_fallas:
                sm.is_activo = False
                sm.fecha_desasignacion = now
                if sm.fecha_asignacion:
                    sm.duracion_minutos = calcular_duracion_minutos(sm.fecha_asignacion, now)
                db.add(sm)

        # 4. Registrar en la bitácora inmutable
        sup_nom = supervisor_nombre or "Supervisor"
        comentario_texto = f"Se elimina falla '{falla_nom}' por duplicidad"
        comentario_entry = TallerSolicitudComentario(
            solicitud_id=solicitud_id,
            usuario_id=supervisor_id,
            tipo="SUPERVISION",
            comentario=comentario_texto,
            fecha_registro=now,
            fecha_evento=now,
        )
        self.repo.add_comentario(db, comentario_entry)
        await self.repo.flush(db)
        attach_comentario_safe(solicitud, comentario_entry, usuario_nombre=sup_nom)

        # 5. Tocar fecha de actualización
        solicitud.fecha_actualizacion = now

        dto_resultado = orm_to_solicitud_dto(solicitud)
        await db.commit()
        return dto_resultado

    async def editar_falla(
        self,
        db: AsyncSession,
        solicitud_id: int,
        detalle_id: int,
        dto: EditarFallaDTO,
        supervisor_id: int,
        supervisor_nombre: Optional[str] = None,
        actor_rol: Optional[str] = None,
    ) -> SolicitudDTO:
        """Modifica la descripción de una avería y registra el cambio en la bitácora."""
        es_mecanico = (actor_rol or "").upper().strip() == RolUsuario.MECANICO.value
        logger.info(
            "[%s] Modificando texto de falla | solicitud_id=%s | detalle_id=%s | actor_id=%s",
            "MECANICO" if es_mecanico else "SUPERVISION",
            solicitud_id,
            detalle_id,
            supervisor_id,
        )
        await self.repo.lock_solicitud_estado(db, solicitud_id)
        solicitud = await self.repo.get_solicitud_con_detalles(db, solicitud_id)
        if not solicitud:
            raise NotFoundException("Solicitud de taller no encontrada")

        if solicitud.estado == EstadoSolicitud.FINALIZADO.value:
            raise BusinessRuleException(
                "No se puede modificar una avería de una orden finalizada"
            )

        detalle = next((d for d in (solicitud.detalles or []) if d.id == detalle_id), None)
        if not detalle:
            raise NotFoundException("Avería no encontrada en esta solicitud de taller")

        if detalle.resuelto or detalle.estado == EstadoFalla.RESUELTA.value:
            raise BusinessRuleException(
                "No se puede modificar una avería que ya ha sido resuelta"
            )

        if es_mecanico:
            if dto.fecha_reporte is not None:
                raise PermissionException(
                    "Solo supervisores y administradores pueden modificar fecha_reporte"
                )

        texto_anterior = (
            detalle.descripcion_personalizada
            or (detalle.falla.nombre if getattr(detalle, "falla", None) else None)
            or f"Avería #{detalle.id}"
        )
        texto_nuevo = dto.descripcion_personalizada.strip()
        if len(texto_nuevo) < 2:
            raise BusinessRuleException(
                "La descripción de la avería debe tener al menos 2 caracteres"
            )

        now = datetime.now(timezone.utc)

        # Actualizar fecha de notificación (solo en fallas abiertas; no altera fecha_creacion)
        fecha_notificacion_cambio = False
        fecha_utc: Optional[datetime] = None
        if dto.fecha_reporte is not None:
            fecha_utc = dto.fecha_reporte.astimezone(timezone.utc)
            if fecha_utc > now:
                raise BusinessRuleException("La fecha de reporte no puede ser futura")
            fecha_previa = detalle.fecha_reporte
            if fecha_previa is not None and fecha_previa.tzinfo is None:
                fecha_previa = fecha_previa.replace(tzinfo=timezone.utc)
            elif fecha_previa is not None:
                fecha_previa = fecha_previa.astimezone(timezone.utc)
            if fecha_previa != fecha_utc:
                fecha_notificacion_cambio = True
            detalle.fecha_reporte = fecha_utc
            for ev in getattr(detalle, "eventos", None) or []:
                if getattr(ev, "tipo_evento", None) == TipoEventoFalla.REPORTADA.value:
                    ev.fecha_evento = fecha_utc
                    db.add(ev)

        # Actualizar datos de la avería
        detalle.descripcion_personalizada = texto_nuevo
        if dto.falla_id:
            f_obj = await self.repo.get_falla_by_id(db, dto.falla_id)
            if f_obj:
                detalle.falla_id = f_obj.id
                detalle.falla = f_obj
                detalle.falla_nombre_snapshot = f_obj.nombre
                if getattr(f_obj, "categoria", None):
                    detalle.categoria_nombre_snapshot = f_obj.categoria.nombre
        db.add(detalle)

        # Registrar en la bitácora inmutable
        actor_nom = supervisor_nombre or ("Mecánico" if es_mecanico else "Supervisor")
        tipo_comentario = "AVANCE" if es_mecanico else "SUPERVISION"
        if fecha_notificacion_cambio and fecha_utc is not None:
            fecha_fmt = fecha_utc.strftime("%d-%m-%Y %H:%M UTC")
            if texto_anterior.strip() == texto_nuevo:
                comentario_texto = (
                    f"Fecha de notificación de avería #{detalle.id} actualizada a {fecha_fmt}."
                )
            else:
                comentario_texto = (
                    f"Cambio de avería '{texto_anterior}' a '{texto_nuevo}'. "
                    f"Fecha de notificación: {fecha_fmt}."
                )
        else:
            comentario_texto = (
                f"Cambio de avería '{texto_anterior}' a '{texto_nuevo}'."
            )
        if dto.justificacion:
            comentario_texto += f" Justificación: {dto.justificacion}"
        comentario_entry = TallerSolicitudComentario(
            solicitud_id=solicitud_id,
            usuario_id=supervisor_id,
            tipo=tipo_comentario,
            comentario=comentario_texto,
            fecha_registro=now,
            fecha_evento=now,
        )
        self.repo.add_comentario(db, comentario_entry)
        await self.repo.flush(db)
        attach_comentario_safe(solicitud, comentario_entry, usuario_nombre=actor_nom)

        solicitud.fecha_actualizacion = now
        dto_resultado = orm_to_solicitud_dto(solicitud)
        await db.commit()
        return dto_resultado
