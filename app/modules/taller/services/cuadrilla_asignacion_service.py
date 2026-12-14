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



class CuadrillaAsignacionMixin:
    """Sub-servicio cohesivo extraído de CuadrillaService."""

    async def autoasignar_fallas(
        self,
        db: AsyncSession,
        solicitud_id: int,
        dto: AutoasignarFallasDTO,
        mecanico_id: int,
        mecanico_nombre: Optional[str] = None,
    ) -> SolicitudDTO:
        """Autoasignación atómica de fallas específicas con soporte de colaboradores."""
        logger.info(
            "[MANTENCION] Autoasignando fallas atómicas | solicitud_id=%s, mecanico_id=%s, fallas=%s",
            solicitud_id,
            mecanico_id,
            dto.detalles_ids,
        )
        await self.repo.lock_solicitud_estado(db, solicitud_id)
        solicitud = await self.repo.get_solicitud_con_detalles(db, solicitud_id)
        if not solicitud:
            raise NotFoundException("Solicitud de taller no encontrada")
        estado_ot_anterior = solicitud.estado

        if solicitud.estado in (EstadoSolicitud.FINALIZADO.value, "CANCELADO"):
            raise BusinessRuleException(
                "No puedes asignarte fallas en una solicitud finalizada o cancelada"
            )

        if not dto.detalles_ids:
            raise BusinessRuleException(
                "Debe seleccionar al menos una falla para autoasignarse"
            )

        detalles_unicos_ids = list(dict.fromkeys(dto.detalles_ids))
        sol_detalles_map = {d.id: d for d in solicitud.detalles}
        for d_id in detalles_unicos_ids:
            det = sol_detalles_map.get(d_id)
            if not det:
                raise NotFoundException(
                    f"La falla con ID {d_id} no pertenece a esta solicitud"
                )
            if dto.unirse_a_activas and (det.resuelto or det.estado == EstadoFalla.RESUELTA.value):
                raise BusinessRuleException("No puedes unirte a una falla que ya fue resuelta.")

        now = datetime.now(timezone.utc)
        asignadas_count = 0

        mecanicos_objetivo = [mecanico_id]
        if dto.colaboradores_ids:
            for c_id in dto.colaboradores_ids:
                if c_id not in mecanicos_objetivo:
                    mecanicos_objetivo.append(c_id)

        if not dto.colaboradores_ids and mecanico_nombre:
            users_map = {}
            u_mec = None
            mec_nom = mecanico_nombre
        else:
            from app.modules.auth.repository.user_repository import user_repository

            users_map = await user_repository.get_by_ids_map(db, mecanicos_objetivo)
            for c_id in (dto.colaboradores_ids or []):
                u_c = users_map.get(c_id)
                if not u_c or not u_c.is_active:
                    raise BusinessRuleException(
                        "El mecánico colaborador indicado no existe o se encuentra inactivo"
                    )
            u_mec = users_map.get(mecanico_id)
            mec_nom = u_mec.nombre_completo if u_mec else (mecanico_nombre or "Mecánico")

        asigs_activas_todas = await self.repo.get_asignaciones_activas(
            db, solicitud_id=solicitud_id, detalles_ids=detalles_unicos_ids
        )
        presencias_activas_existentes = (
            await self.repo.get_presencias_activas_mecanicos(
                db, solicitud_id=solicitud_id, mecanicos_ids=mecanicos_objetivo
            )
        )

        detalles_con_otros_activos: set[int] = set()
        for asig in asigs_activas_todas:
            if asig.mecanico_id not in mecanicos_objetivo:
                detalles_con_otros_activos.add(asig.detalle_id)
                if not dto.unirse_a_activas:
                    det_ocupado = sol_detalles_map.get(asig.detalle_id)
                    falla_nom = (
                        describir_detalle_averia(det_ocupado)
                        if det_ocupado
                        else f"ID {asig.detalle_id}"
                    )
                    mec_ocupante = (
                        asig.mecanico.nombre_completo
                        if getattr(asig, "mecanico", None)
                        and getattr(asig.mecanico, "nombre_completo", None)
                        else None
                    )
                    if not mec_ocupante:
                        u_ocup = await self.repo.get_usuario_by_id(db, asig.mecanico_id)
                        mec_ocupante = (
                            u_ocup.nombre_completo
                            if u_ocup
                            else f"Mecánico #{asig.mecanico_id}"
                        )
                    raise BusinessRuleException(
                        f"La falla '{falla_nom}' ya se encuentra tomada activamente por el mecánico {mec_ocupante}. "
                        f"Debe ser liberada antes de que otro mecánico pueda tomarla."
                    )

        activas_existentes = {
            (a.mecanico_id, a.detalle_id)
            for a in asigs_activas_todas
            if a.mecanico_id in mecanicos_objetivo
        }

        for m_id in mecanicos_objetivo:
            u_target = users_map.get(m_id)
            for d_id in detalles_unicos_ids:
                if (m_id, d_id) in activas_existentes:
                    continue

                nueva_asig = TallerAsignacionFalla(
                    solicitud_id=solicitud_id,
                    detalle_id=d_id,
                    mecanico_id=m_id,
                    asignado_por_id=mecanico_id,
                    origen="AUTOASIGNACION",
                    is_activo=True,
                    fecha_asignacion=now,
                    resuelto_en_esta_asignacion=False,
                )
                if u_target:
                    nueva_asig.mecanico = u_target
                if u_mec:
                    nueva_asig.asignado_por = u_mec
                self.repo.add_asignacion_falla(db, nueva_asig)
                if d_id in sol_detalles_map:
                    if (
                        not hasattr(sol_detalles_map[d_id], "asignaciones")
                        or sol_detalles_map[d_id].asignaciones is None
                    ):
                        sol_detalles_map[d_id].asignaciones = []
                    sol_detalles_map[d_id].asignaciones.append(nueva_asig)
                if (
                    not hasattr(solicitud, "asignaciones_fallas")
                    or solicitud.asignaciones_fallas is None
                ):
                    solicitud.asignaciones_fallas = []
                solicitud.asignaciones_fallas.append(nueva_asig)
                asignadas_count += 1

            if m_id not in presencias_activas_existentes:
                nueva_presencia = TallerSolicitudMecanico(
                    solicitud_id=solicitud_id,
                    mecanico_id=m_id,
                    asignado_por_id=mecanico_id,
                    es_lider_responsable=False,
                    is_activo=True,
                    fecha_asignacion=now,
                )
                if u_target:
                    nueva_presencia.mecanico = u_target
                self.repo.add_mecanico(db, nueva_presencia)
                attach_mecanico_safe(solicitud, nueva_presencia)
                presencias_activas_existentes.add(m_id)

        if asignadas_count == 0 and dto.unirse_a_activas:
            raise BusinessRuleException(
                "Ya te encuentras asignado activamente a las fallas seleccionadas."
            )

        for d_id in detalles_unicos_ids:
            aprobar_detalle(sol_detalles_map[d_id], AprobacionOT(mecanico_id, mec_nom, "Autoasignación de fallas", now))
        await aprobar_como_ot(db, solicitud, AprobacionOT(mecanico_id, mec_nom, "Autoasignación de fallas", fecha_evento=now, detalles_ids=tuple(detalles_unicos_ids)))

        if solicitud.estado in [
            EstadoSolicitud.PENDIENTE.value,
            EstadoSolicitud.LIBERADO.value,
        ]:
            solicitud.estado = EstadoSolicitud.EN_REPARACION.value
            await asegurar_ingreso_taller_y_estadia(self.repo, db, solicitud, now)

        colab_nombres = []
        if dto.colaboradores_ids:
            for c_id in dict.fromkeys(dto.colaboradores_ids):
                if c_id != mecanico_id:
                    u_c = users_map.get(c_id)
                    if u_c:
                        colab_nombres.append(u_c.nombre_completo)

        fallas_nombres = [
            describir_detalle_averia(sol_detalles_map[d_id])
            for d_id in detalles_unicos_ids
            if d_id in sol_detalles_map
        ]
        fallas_str = ", ".join(fallas_nombres) if fallas_nombres else "fallas seleccionadas"
        colab_str = f" ({unir_nombres([mec_nom, *colab_nombres])})" if colab_nombres else ""

        if detalles_con_otros_activos:
            if set(detalles_unicos_ids).issubset(detalles_con_otros_activos):
                prefijo = "Se unió al equipo en"
            else:
                prefijo = "Inicio e incorporación al equipo"
        else:
            prefijo = "Inicio"

        texto_bitacora = agregar_texto(f"{prefijo}: {fallas_str}{colab_str}", dto.comentario)

        comentario_entry = TallerSolicitudComentario(
            solicitud_id=solicitud.id,
            usuario_id=mecanico_id,
            tipo="ASIGNACION",
            comentario=texto_bitacora,
            fecha_registro=now,
        )
        if u_mec:
            comentario_entry.usuario = u_mec
        self.repo.add_comentario(db, comentario_entry)
        attach_comentario_safe(solicitud, comentario_entry, mec_nom)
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

    async def asignar_fallas_supervisora(
        self,
        db: AsyncSession,
        solicitud_id: int,
        dto: AsignarFallasSupervisoraDTO,
        supervisor_id: int,
    ) -> SolicitudDTO:
        """Asigna todas las fallas al grupo y agrega un único comentario al final."""
        mecanicos_ids = dto.effective_mecanicos_ids
        if not mecanicos_ids or any(m_id <= 0 for m_id in mecanicos_ids):
            raise BusinessRuleException("Debe indicar al menos un mecánico válido para asignar")
        logger.info(
            "[MANTENCION] Supervisora asignando fallas | solicitud_id=%s, supervisor_id=%s, mecanicos_ids=%s, fallas=%s",
            solicitud_id,
            supervisor_id,
            mecanicos_ids,
            dto.detalles_ids,
        )
        await self.repo.lock_solicitud_estado(db, solicitud_id)
        solicitud = await self.repo.get_solicitud_operacional(db, solicitud_id)
        if not solicitud:
            raise NotFoundException("Solicitud de taller no encontrada")
        estado_ot_anterior = solicitud.estado

        if not dto.detalles_ids:
            raise BusinessRuleException("Debe indicar al menos una falla para asignar")

        sol_detalles_map = {d.id: d for d in solicitud.detalles}
        for d_id in dict.fromkeys(dto.detalles_ids):
            if d_id not in sol_detalles_map:
                raise NotFoundException(
                    f"La falla con ID {d_id} no pertenece a esta solicitud"
                )

        now = datetime.now(timezone.utc)
        from app.modules.auth.repository.user_repository import user_repository

        asigs_exist = await self.repo.get_asignaciones_activas(
            db,
            solicitud_id=solicitud_id,
            detalles_ids=dto.detalles_ids,
            mecanicos_ids=mecanicos_ids,
        )
        users_map = await user_repository.get_by_ids_map(
            db, list(dict.fromkeys([supervisor_id, *mecanicos_ids]))
        )
        for m_id in mecanicos_ids:
            mecanico = users_map.get(m_id)
            if not mecanico or not mecanico.is_active:
                raise BusinessRuleException("El mecánico indicado no existe o se encuentra inactivo")
        presencias_existentes = await self.repo.get_presencias_activas_mecanicos(
            db, solicitud_id=solicitud_id, mecanicos_ids=mecanicos_ids
        )
        activas_existentes = {(a.mecanico_id, a.detalle_id) for a in asigs_exist}

        u_sup = users_map.get(supervisor_id)
        sup_nom = u_sup.nombre_completo if u_sup else "Supervisión"

        for m_id in mecanicos_ids:
            u_mec = users_map[m_id]
            for d_id in dict.fromkeys(dto.detalles_ids):
                if (m_id, d_id) in activas_existentes:
                    continue
                nueva_asig = TallerAsignacionFalla(
                    solicitud_id=solicitud_id,
                    detalle_id=d_id,
                    mecanico_id=m_id,
                    asignado_por_id=supervisor_id,
                    origen="SUPERVISOR",
                    is_activo=True,
                    fecha_asignacion=now,
                    resuelto_en_esta_asignacion=False,
                )
                nueva_asig.mecanico = u_mec
                if u_sup:
                    nueva_asig.asignado_por = u_sup
                self.repo.add_asignacion_falla(db, nueva_asig)
                detalle = sol_detalles_map[d_id]
                if not getattr(detalle, "asignaciones", None):
                    detalle.asignaciones = []
                detalle.asignaciones.append(nueva_asig)
                if not getattr(solicitud, "asignaciones_fallas", None):
                    solicitud.asignaciones_fallas = []
                solicitud.asignaciones_fallas.append(nueva_asig)
            if m_id not in presencias_existentes:
                nueva_presencia = TallerSolicitudMecanico(
                    solicitud_id=solicitud_id,
                    mecanico_id=m_id,
                    asignado_por_id=supervisor_id,
                    es_lider_responsable=False,
                    is_activo=True,
                    fecha_asignacion=now,
                )
                nueva_presencia.mecanico = u_mec
                self.repo.add_mecanico(db, nueva_presencia)
                attach_mecanico_safe(solicitud, nueva_presencia)

        for d_id in dict.fromkeys(dto.detalles_ids):
            aprobar_detalle(sol_detalles_map[d_id], AprobacionOT(supervisor_id, sup_nom, "Asignación por supervisión", now))
        await aprobar_como_ot(db, solicitud, AprobacionOT(supervisor_id, sup_nom, "Asignación por supervisión", fecha_evento=now, detalles_ids=tuple(dto.detalles_ids)))

        if solicitud.estado in [
            EstadoSolicitud.PENDIENTE.value,
            EstadoSolicitud.LIBERADO.value,
        ]:
            solicitud.estado = EstadoSolicitud.EN_REPARACION.value
            await asegurar_ingreso_taller_y_estadia(self.repo, db, solicitud, now)

        fallas_nombres = [
            describir_detalle_averia(sol_detalles_map[d_id])
            for d_id in dict.fromkeys(dto.detalles_ids)
            if d_id in sol_detalles_map
        ]
        fallas_str = ", ".join(fallas_nombres) if fallas_nombres else "fallas indicadas"

        nombres = unir_nombres(users_map[m_id].nombre_completo for m_id in mecanicos_ids)
        texto_bitacora = agregar_texto(f"Asignación: {nombres} — {fallas_str}", dto.comentario)

        comentario_entry = TallerSolicitudComentario(
            solicitud_id=solicitud.id,
            usuario_id=supervisor_id,
            tipo="ASIGNACION",
            comentario=texto_bitacora,
            fecha_registro=now,
        )
        if u_sup:
            comentario_entry.usuario = u_sup
        self.repo.add_comentario(db, comentario_entry)
        attach_comentario_safe(solicitud, comentario_entry, sup_nom)
        solicitud.fecha_actualizacion = now

        await registrar_evento_estado(
            db, RegistroEstadoOT(
                solicitud_id=solicitud.id, estado_anterior=estado_ot_anterior,
                estado_nuevo=solicitud.estado, actor_id=supervisor_id, actor_nombre=sup_nom,
                fecha_evento=now, comentario=comentario_entry,
                motivo=comentario_entry.comentario,
            ),
        )
        await db.commit()
        return self._to_solicitud_dto(solicitud)

    async def actualizar_mecanicos_falla(
        self,
        db: AsyncSession,
        solicitud_id: int,
        detalle_id: int,
        dto: ActualizarMecanicosFallaDTO,
        supervisor_id: int,
    ) -> SolicitudDTO:
        """Sincroniza la lista exacta de mecánicos activos asignados a una falla."""
        target_ids = dto.effective_mecanicos_ids
        if any(m_id <= 0 for m_id in target_ids):
            raise BusinessRuleException("Todos los IDs de mecánicos deben ser válidos")

        await self.repo.lock_solicitud_estado(db, solicitud_id)
        solicitud = await self.repo.get_solicitud_operacional(db, solicitud_id)
        if not solicitud:
            raise NotFoundException("Solicitud de taller no encontrada")
        if solicitud.estado == EstadoSolicitud.FINALIZADO.value:
            raise BusinessRuleException(
                "No se pueden modificar mecánicos de una orden finalizada"
            )

        detalle = next(
            (d for d in (solicitud.detalles or []) if d.id == detalle_id), None
        )
        if not detalle:
            raise NotFoundException("Detalle de falla no encontrado en esta solicitud")

        from app.modules.auth.repository.user_repository import user_repository

        users_map = await user_repository.get_by_ids_map(
            db, list(dict.fromkeys([supervisor_id, *target_ids]))
        )
        for m_id in target_ids:
            mecanico = users_map.get(m_id)
            if not mecanico or not mecanico.is_active:
                raise BusinessRuleException(
                    "El mecánico indicado no existe o se encuentra inactivo"
                )

        now = datetime.now(timezone.utc)
        estado_ot_anterior = solicitud.estado
        asigs_detalle = await self.repo.get_asignaciones_activas(
            db, solicitud_id=solicitud_id, detalles_ids=[detalle_id]
        )
        target_set = set(target_ids)
        removed_ids: list[int] = []
        activos_actuales: set[int] = set()

        for asig in asigs_detalle:
            if asig.mecanico_id not in target_set:
                asig.is_activo = False
                asig.fecha_desasignacion = now
                if getattr(asig, "fecha_asignacion", None):
                    asig.duracion_minutos = calcular_duracion_minutos(
                        asig.fecha_asignacion, now
                    )
                removed_ids.append(asig.mecanico_id)
            else:
                activos_actuales.add(asig.mecanico_id)

        if removed_ids:
            removed_set = set(removed_ids)
            for col in (
                getattr(detalle, "asignaciones", None) or [],
                getattr(solicitud, "asignaciones_fallas", None) or [],
            ):
                for item in col:
                    if (
                        getattr(item, "detalle_id", detalle_id) == detalle_id
                        and item.mecanico_id in removed_set
                        and getattr(item, "is_activo", False)
                    ):
                        item.is_activo = False
                        item.fecha_desasignacion = now
                        if getattr(item, "fecha_asignacion", None):
                            item.duracion_minutos = calcular_duracion_minutos(
                                item.fecha_asignacion, now
                            )

        u_sup = users_map.get(supervisor_id)
        sup_nom = u_sup.nombre_completo if u_sup else "Supervisión"

        nuevos_ids = [m_id for m_id in target_ids if m_id not in activos_actuales]
        presencias_existentes = (
            await self.repo.get_presencias_activas_mecanicos(
                db, solicitud_id=solicitud_id, mecanicos_ids=nuevos_ids
            )
            if nuevos_ids
            else set()
        )

        for m_id in nuevos_ids:
            u_mec = users_map[m_id]
            nueva_asig = TallerAsignacionFalla(
                solicitud_id=solicitud_id,
                detalle_id=detalle_id,
                mecanico_id=m_id,
                asignado_por_id=supervisor_id,
                origen="SUPERVISOR",
                is_activo=True,
                fecha_asignacion=now,
                resuelto_en_esta_asignacion=False,
            )
            nueva_asig.mecanico = u_mec
            if u_sup:
                nueva_asig.asignado_por = u_sup
            self.repo.add_asignacion_falla(db, nueva_asig)
            if not getattr(detalle, "asignaciones", None):
                detalle.asignaciones = []
            detalle.asignaciones.append(nueva_asig)
            if not getattr(solicitud, "asignaciones_fallas", None):
                solicitud.asignaciones_fallas = []
            solicitud.asignaciones_fallas.append(nueva_asig)

            if m_id not in presencias_existentes:
                nueva_presencia = TallerSolicitudMecanico(
                    solicitud_id=solicitud_id,
                    mecanico_id=m_id,
                    asignado_por_id=supervisor_id,
                    es_lider_responsable=False,
                    is_activo=True,
                    fecha_asignacion=now,
                )
                nueva_presencia.mecanico = u_mec
                self.repo.add_mecanico(db, nueva_presencia)
                attach_mecanico_safe(solicitud, nueva_presencia)
                presencias_existentes.add(m_id)

        if target_ids:
            aprobar_detalle(
                detalle,
                AprobacionOT(supervisor_id, sup_nom, "Asignación por supervisión", now),
            )
            await aprobar_como_ot(
                db,
                solicitud,
                AprobacionOT(
                    supervisor_id,
                    sup_nom,
                    "Asignación por supervisión",
                    fecha_evento=now,
                    detalles_ids=(detalle_id,),
                ),
            )
            if solicitud.estado in [
                EstadoSolicitud.PENDIENTE.value,
                EstadoSolicitud.LIBERADO.value,
            ]:
                solicitud.estado = EstadoSolicitud.EN_REPARACION.value
                await asegurar_ingreso_taller_y_estadia(self.repo, db, solicitud, now)

        await db.flush()

        if removed_ids:
            removed_unicos = list(dict.fromkeys(removed_ids))
            asigs_restantes = await self.repo.get_asignaciones_activas(
                db, solicitud_id=solicitud_id, mecanicos_ids=removed_unicos
            )
            con_otras_activas = {
                a.mecanico_id
                for a in asigs_restantes
                if getattr(a, "detalle_id", None) != detalle_id
                and getattr(a, "is_activo", True)
            }
            sin_otras_activas = {
                m_id for m_id in removed_unicos if m_id not in con_otras_activas
            }
            if sin_otras_activas:
                for m in getattr(solicitud, "mecanicos", None) or []:
                    if m.mecanico_id in sin_otras_activas and getattr(m, "is_activo", False):
                        m.is_activo = False
                        m.fecha_desasignacion = now
                        if getattr(m, "fecha_asignacion", None):
                            m.duracion_minutos = calcular_duracion_minutos(
                                m.fecha_asignacion, now
                            )
                await self.repo.desactivar_mecanicos_por_ids(
                    db,
                    solicitud_id=solicitud_id,
                    mecanicos_ids=sin_otras_activas,
                    fecha_desasignacion=now,
                )

        falla_nom = describir_detalle_averia(detalle)
        if target_ids:
            nombres = unir_nombres(
                users_map[m_id].nombre_completo for m_id in target_ids
            )
            base_texto = f"Asignación: {nombres} — {falla_nom}"
        else:
            base_texto = f"Desasignación de mecánicos — {falla_nom}"
        texto_bitacora = agregar_texto(base_texto, dto.comentario)

        comentario_entry = TallerSolicitudComentario(
            solicitud_id=solicitud.id,
            usuario_id=supervisor_id,
            tipo="ASIGNACION",
            comentario=texto_bitacora,
            fecha_registro=now,
        )
        if u_sup:
            comentario_entry.usuario = u_sup
        self.repo.add_comentario(db, comentario_entry)
        attach_comentario_safe(solicitud, comentario_entry, sup_nom)
        solicitud.fecha_actualizacion = now

        if estado_ot_anterior != solicitud.estado:
            await registrar_evento_estado(
                db,
                RegistroEstadoOT(
                    solicitud_id=solicitud.id,
                    estado_anterior=estado_ot_anterior,
                    estado_nuevo=solicitud.estado,
                    actor_id=supervisor_id,
                    actor_nombre=sup_nom,
                    fecha_evento=now,
                    comentario=comentario_entry,
                    motivo=comentario_entry.comentario,
                ),
            )
        await db.commit()
        return self._to_solicitud_dto(solicitud)
