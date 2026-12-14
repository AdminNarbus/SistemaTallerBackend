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



class CuadrillaIngresoMixin:
    """Sub-servicio cohesivo extraído de CuadrillaService."""

    async def tomar_trabajo(
        self,
        db: AsyncSession,
        solicitud_id: int,
        mecanico_id: int,
        dto: TomarTrabajoDTO,
    ) -> SolicitudDTO:
        """Auto-asignación de bus + invitación a colaboradores + comentario inicial opcional."""
        logger.info(
            "[MANTENCION] Tomar trabajo | solicitud_id=%s | mecanico_id=%s | colaboradores=%s",
            solicitud_id,
            mecanico_id,
            dto.colaboradores_ids,
        )
        await self.repo.lock_solicitud_estado(db, solicitud_id)
        solicitud = await self.repo.get_solicitud_con_detalles(db, solicitud_id)
        if not solicitud:
            raise NotFoundException("Solicitud de taller no encontrada")
        estado_ot_anterior = solicitud.estado

        now = datetime.now(timezone.utc)

        # 1. Desactivar mecánicos previos
        await self.repo.desactivar_mecanicos_activos(
            db, solicitud_id=solicitud.id, fecha_desasignacion=now
        )
        if hasattr(solicitud, "mecanicos") and solicitud.mecanicos:
            for m in solicitud.mecanicos:
                if getattr(m, "is_activo", False):
                    m.is_activo = False
                    m.fecha_desasignacion = now

        # 2. Resolución batch de usuarios
        from app.modules.auth.repository.user_repository import user_repository

        target_colab_ids = set(dto.colaboradores_ids or [])
        if dto.colaboradores_nombres:
            colab_users = await user_repository.get_mecanicos_by_nombres_o_usernames(
                db, dto.colaboradores_nombres
            )
            for u in colab_users:
                target_colab_ids.add(u.id)

        all_user_ids = [mecanico_id] + [cid for cid in target_colab_ids if cid != mecanico_id]
        users_map = await user_repository.get_by_ids_map(db, all_user_ids)
        u_mec = users_map.get(mecanico_id)
        mec_nom = u_mec.nombre_completo if u_mec else "Mecánico"

        # 3. Asignar mecánico líder/solicitante
        mecanico_entry = TallerSolicitudMecanico(
            solicitud_id=solicitud.id,
            mecanico_id=mecanico_id,
            es_lider_responsable=False,
            is_activo=True,
            fecha_asignacion=now,
        )
        if u_mec:
            mecanico_entry.mecanico = u_mec
        self.repo.add_mecanico(db, mecanico_entry)
        attach_mecanico_safe(solicitud, mecanico_entry)

        # 4. Asignar colaboradores
        colab_nombres = []
        for colab_id in target_colab_ids:
            if colab_id != mecanico_id:
                u_c = users_map.get(colab_id)
                if u_c:
                    colab_nombres.append(u_c.nombre_completo)
                colab_entry = TallerSolicitudMecanico(
                    solicitud_id=solicitud.id,
                    mecanico_id=colab_id,
                    es_lider_responsable=False,
                    is_activo=True,
                    fecha_asignacion=now,
                )
                if u_c:
                    colab_entry.mecanico = u_c
                self.repo.add_mecanico(db, colab_entry)
                attach_mecanico_safe(solicitud, colab_entry)

        await aprobar_como_ot(db, solicitud, AprobacionOT(mecanico_id, mec_nom, "Inicio de atención por mecánico", fecha_evento=now))

        # 5. Actualizar estado y asegurar telemetría de taller
        solicitud.estado = "EN_REPARACION"
        await asegurar_ingreso_taller_y_estadia(self.repo, db, solicitud, now)

        # 6. Comentario predeterminado
        fallas_nombres = [describir_detalle_averia(d) for d in (solicitud.detalles or [])]
        if fallas_nombres:
            fallas_str = ", ".join(fallas_nombres)
            texto_inicio = f"Inicio: {fallas_str}"
        else:
            texto_inicio = "Inicio"

        if colab_nombres:
            texto_inicio += f" ({unir_nombres([mec_nom, *colab_nombres])})"

        texto_inicio = agregar_texto(texto_inicio, dto.comentario_inicial)

        comentario_entry = TallerSolicitudComentario(
            solicitud_id=solicitud.id,
            usuario_id=mecanico_id,
            tipo="ASIGNACION",
            comentario=texto_inicio,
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

    async def agregar_colaborador(
        self,
        db: AsyncSession,
        solicitud_id: int,
        mecanico_id: int,
        dto: AgregarColaboradorDTO,
        mecanico_nombre: Optional[str] = None,
    ) -> SolicitudDTO:
        """Agrega uno o más colaboradores al equipo y sus fallas activas en caliente."""
        logger.info(
            "[MANTENCION] Agregando colaborador(es) en caliente | solicitud_id=%s | solicitado_por=%s",
            solicitud_id,
            mecanico_id,
        )
        from app.modules.auth.repository.user_repository import user_repository

        await self.repo.lock_solicitud_estado(db, solicitud_id)
        solicitud = await self.repo.get_solicitud_operacional(db, solicitud_id)
        if not solicitud:
            raise NotFoundException("Solicitud de taller no encontrada")

        if solicitud.estado != EstadoSolicitud.EN_REPARACION.value:
            raise BusinessRuleException(
                "Solo se pueden agregar colaboradores cuando la solicitud está EN_REPARACION"
            )

        mecanico_activo = any(
            m.mecanico_id == mecanico_id and m.is_activo for m in solicitud.mecanicos
        )
        if not mecanico_activo:
            raise BusinessRuleException(
                "Solo un mecánico asignado activamente a la solicitud puede agregar colaboradores"
            )

        colab_ids = dto.effective_colaboradores_ids
        if not colab_ids and dto.colaborador_nombre:
            encontrados = await user_repository.get_mecanicos_by_nombres_o_usernames(
                db, [dto.colaborador_nombre]
            )
            if not encontrados:
                raise NotFoundException(
                    f"No se encontró un mecánico con nombre '{dto.colaborador_nombre}'"
                )
            colab_ids = [encontrados[0].id]

        if not colab_ids:
            raise BusinessRuleException(
                "Debes indicar el ID o nombre del colaborador a agregar"
            )

        if mecanico_id in colab_ids:
            raise BusinessRuleException(
                "Un mecánico no puede agregarse a sí mismo como colaborador"
            )

        users_map = await user_repository.get_by_ids_map(
            db, list(dict.fromkeys([mecanico_id, *colab_ids]))
        )
        for c_id in colab_ids:
            u_colab = users_map.get(c_id)
            if not u_colab or not u_colab.is_active:
                raise BusinessRuleException(
                    "El mecánico colaborador indicado no existe o se encuentra inactivo"
                )

        sol_detalles_map = {d.id: d for d in (solicitud.detalles or [])}
        if dto.detalles_ids is not None:
            detalles_objetivo = list(dict.fromkeys(dto.detalles_ids))
            for d_id in detalles_objetivo:
                det = sol_detalles_map.get(d_id)
                if not det:
                    raise NotFoundException(f"La falla con ID {d_id} no pertenece a esta solicitud")
                if det.resuelto or det.estado == EstadoFalla.RESUELTA.value:
                    raise BusinessRuleException(
                        f"No se puede incorporar colaboradores a la falla resuelta '{describir_detalle_averia(det)}'."
                    )
        else:
            asigs_actor = await self.repo.get_asignaciones_activas(
                db, solicitud_id=solicitud_id, mecanicos_ids=[mecanico_id]
            )
            detalles_objetivo = list(dict.fromkeys(
                a.detalle_id
                for a in asigs_actor
                if a.detalle_id in sol_detalles_map
                and not sol_detalles_map[a.detalle_id].resuelto
                and sol_detalles_map[a.detalle_id].estado != EstadoFalla.RESUELTA.value
            ))

        presencias_activas_ids = {
            m.mecanico_id for m in (solicitud.mecanicos or []) if m.is_activo
        }
        if not detalles_objetivo:
            for c_id in colab_ids:
                if c_id in presencias_activas_ids:
                    raise BusinessRuleException("El mecánico ya está activo en esta solicitud")

        asigs_colabs = (
            await self.repo.get_asignaciones_activas(
                db,
                solicitud_id=solicitud_id,
                detalles_ids=detalles_objetivo,
                mecanicos_ids=colab_ids,
            )
            if detalles_objetivo
            else []
        )
        activas_existentes = {(a.mecanico_id, a.detalle_id) for a in asigs_colabs}

        now = datetime.now(timezone.utc)
        u_actor = users_map.get(mecanico_id)
        actor_nom = u_actor.nombre_completo if u_actor else (mecanico_nombre or "Mecánico")
        nuevas_presencias = 0
        nuevas_asigs = 0

        for c_id in colab_ids:
            u_colab = users_map[c_id]
            if c_id not in presencias_activas_ids:
                colab_entry = TallerSolicitudMecanico(
                    solicitud_id=solicitud.id,
                    mecanico_id=c_id,
                    asignado_por_id=mecanico_id,
                    es_lider_responsable=False,
                    is_activo=True,
                    fecha_asignacion=now,
                )
                colab_entry.mecanico = u_colab
                self.repo.add_mecanico(db, colab_entry)
                attach_mecanico_safe(solicitud, colab_entry)
                presencias_activas_ids.add(c_id)
                nuevas_presencias += 1

            for d_id in detalles_objetivo:
                if (c_id, d_id) in activas_existentes:
                    continue
                nueva_asig = TallerAsignacionFalla(
                    solicitud_id=solicitud.id,
                    detalle_id=d_id,
                    mecanico_id=c_id,
                    asignado_por_id=mecanico_id,
                    origen="MECANICO",
                    is_activo=True,
                    fecha_asignacion=now,
                    resuelto_en_esta_asignacion=False,
                )
                nueva_asig.mecanico = u_colab
                if u_actor:
                    nueva_asig.asignado_por = u_actor
                self.repo.add_asignacion_falla(db, nueva_asig)
                detalle = sol_detalles_map[d_id]
                if not getattr(detalle, "asignaciones", None):
                    detalle.asignaciones = []
                detalle.asignaciones.append(nueva_asig)
                if not getattr(solicitud, "asignaciones_fallas", None):
                    solicitud.asignaciones_fallas = []
                solicitud.asignaciones_fallas.append(nueva_asig)
                activas_existentes.add((c_id, d_id))
                nuevas_asigs += 1

        if nuevas_asigs == 0 and nuevas_presencias == 0:
            raise BusinessRuleException(
                "Los mecánicos seleccionados ya se encuentran activos en las fallas indicadas."
            )

        colab_nombres = [users_map[c_id].nombre_completo for c_id in colab_ids if c_id in users_map]
        if detalles_objetivo:
            fallas_nombres = [
                describir_detalle_averia(sol_detalles_map[d_id])
                for d_id in detalles_objetivo
                if d_id in sol_detalles_map
            ]
            fallas_str = ", ".join(fallas_nombres)
            base_texto = f"Incorporación al equipo: {unir_nombres(colab_nombres)} en {fallas_str}"
        else:
            base_texto = f"Incorporación al equipo: {unir_nombres(colab_nombres)}"

        comentario_entry = TallerSolicitudComentario(
            solicitud_id=solicitud.id,
            usuario_id=mecanico_id,
            tipo="ASIGNACION",
            comentario=agregar_texto(base_texto, dto.comentario),
            fecha_registro=now,
        )
        if u_actor:
            comentario_entry.usuario = u_actor
        self.repo.add_comentario(db, comentario_entry)
        attach_comentario_safe(solicitud, comentario_entry, actor_nom)
        solicitud.fecha_actualizacion = now

        await db.flush()
        respuesta = await SolicitudService(repository=self.repo).get_solicitud(db, solicitud_id)
        await db.commit()
        return respuesta
