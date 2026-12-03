from datetime import datetime, timezone

import pytest
from sqlalchemy import select

from app.core.exceptions import BusinessRuleException
from app.core.security import create_access_token, get_password_hash
from app.modules.auth.models.rol import Rol
from app.modules.auth.models.usuario import Usuario
from app.modules.buses.models.bus import Bus
from app.modules.supervision.services import supervision_service
from app.modules.taller.constants import EstadoFalla, EstadoSolicitud
from app.modules.taller.dtos import ActualizarMecanicosFallaDTO
from app.modules.taller.models.taller_asignacion_falla import TallerAsignacionFalla
from app.modules.taller.models.taller_solicitud import TallerSolicitud
from app.modules.taller.models.taller_solicitud_detalle import TallerSolicitudDetalle
from app.modules.taller.models.taller_solicitud_mecanico import TallerSolicitudMecanico


async def _crear_ot_con_falla(db_session, seed_test_data, estado_ot="EN_REPARACION"):
    now = datetime.now(timezone.utc)
    bus = Bus(
        id=410,
        n_bus="410",
        patente="TEST410",
        marca="Scania",
        modelo="K400",
        is_active=True,
        en_taller=True,
    )
    db_session.add(bus)
    sol = TallerSolicitud(
        id=4100,
        es_ot=True,
        n_bus="410",
        bus_id=410,
        usuario_creador_id=seed_test_data["conductor"].id,
        estado=estado_ot,
        descripcion_general="Revisión tren delantero",
        fecha_creacion=now,
    )
    db_session.add(sol)
    await db_session.flush()

    det = TallerSolicitudDetalle(
        id=4101,
        solicitud_id=4100,
        falla_id=seed_test_data["falla1"].id,
        descripcion_personalizada="Golpe tren delantero",
        estado=EstadoFalla.PENDIENTE.value,
        resuelto=False,
        estado_revision="APROBADA",
        fecha_creacion=now,
    )
    db_session.add(det)
    await db_session.flush()
    return sol, det


@pytest.mark.asyncio
async def test_actualizar_mecanicos_reemplaza_y_cierra_presencia(db_session, seed_test_data):
    """Reemplaza al mecánico A por B y cierra la presencia de A si no tiene otras fallas activas."""
    mec1 = seed_test_data["mecanico1"]
    mec2 = seed_test_data["mecanico2"]
    sup = seed_test_data["supervisor"]
    _, det = await _crear_ot_con_falla(db_session, seed_test_data)
    now = datetime.now(timezone.utc)

    db_session.add(
        TallerAsignacionFalla(
            solicitud_id=4100,
            detalle_id=det.id,
            mecanico_id=mec1.id,
            asignado_por_id=sup.id,
            origen="SUPERVISOR",
            is_activo=True,
            fecha_asignacion=now,
            resuelto_en_esta_asignacion=False,
        )
    )
    db_session.add(
        TallerSolicitudMecanico(
            solicitud_id=4100,
            mecanico_id=mec1.id,
            asignado_por_id=sup.id,
            is_activo=True,
            fecha_asignacion=now,
        )
    )
    await db_session.commit()

    res = await supervision_service.actualizar_mecanicos_falla(
        db_session,
        solicitud_id=4100,
        detalle_id=det.id,
        dto=ActualizarMecanicosFallaDTO(mecanicos_ids=[mec2.id], comentario="Relevo de turno"),
        supervisor_id=sup.id,
    )

    detalle_dto = next(d for d in res.detalles if d.id == det.id)
    assert [m.id for m in detalle_dto.mecanicos_asignados] == [mec2.id]
    assert any("Relevo de turno" in c.comentario for c in res.comentarios)

    asigs = list(
        (
            await db_session.scalars(
                select(TallerAsignacionFalla).where(TallerAsignacionFalla.detalle_id == det.id)
            )
        ).all()
    )
    asig_m1 = next(a for a in asigs if a.mecanico_id == mec1.id)
    asig_m2 = next(a for a in asigs if a.mecanico_id == mec2.id)
    assert asig_m1.is_activo is False
    assert asig_m1.fecha_desasignacion is not None
    assert asig_m2.is_activo is True

    presencias = list(
        (
            await db_session.scalars(
                select(TallerSolicitudMecanico).where(TallerSolicitudMecanico.solicitud_id == 4100)
            )
        ).all()
    )
    pres_m1 = next(p for p in presencias if p.mecanico_id == mec1.id)
    pres_m2 = next(p for p in presencias if p.mecanico_id == mec2.id)
    assert pres_m1.is_activo is False
    assert pres_m2.is_activo is True


@pytest.mark.asyncio
async def test_actualizar_mecanicos_vacio_desasigna_todos(db_session, seed_test_data):
    """Enviar mecanicos_ids=[] desasigna a todos los mecánicos de la falla."""
    mec1 = seed_test_data["mecanico1"]
    sup = seed_test_data["supervisor"]
    _, det = await _crear_ot_con_falla(db_session, seed_test_data)
    now = datetime.now(timezone.utc)

    db_session.add(
        TallerAsignacionFalla(
            solicitud_id=4100,
            detalle_id=det.id,
            mecanico_id=mec1.id,
            asignado_por_id=sup.id,
            origen="SUPERVISOR",
            is_activo=True,
            fecha_asignacion=now,
            resuelto_en_esta_asignacion=False,
        )
    )
    db_session.add(
        TallerSolicitudMecanico(
            solicitud_id=4100,
            mecanico_id=mec1.id,
            asignado_por_id=sup.id,
            is_activo=True,
            fecha_asignacion=now,
        )
    )
    await db_session.commit()

    res = await supervision_service.actualizar_mecanicos_falla(
        db_session,
        solicitud_id=4100,
        detalle_id=det.id,
        dto=ActualizarMecanicosFallaDTO(mecanicos_ids=[]),
        supervisor_id=sup.id,
    )

    detalle_dto = next(d for d in res.detalles if d.id == det.id)
    assert detalle_dto.mecanicos_asignados == []
    assert any("Desasignación de mecánicos" in c.comentario for c in res.comentarios)


@pytest.mark.asyncio
async def test_actualizar_mecanicos_bloqueado_en_ot_finalizada(db_session, seed_test_data):
    """No permite modificar mecánicos si la OT ya está FINALIZADA."""
    mec1 = seed_test_data["mecanico1"]
    sup = seed_test_data["supervisor"]
    _, det = await _crear_ot_con_falla(
        db_session, seed_test_data, estado_ot=EstadoSolicitud.FINALIZADO.value
    )
    await db_session.commit()

    with pytest.raises(BusinessRuleException, match="finalizada"):
        await supervision_service.actualizar_mecanicos_falla(
            db_session,
            solicitud_id=4100,
            detalle_id=det.id,
            dto=ActualizarMecanicosFallaDTO(mecanicos_ids=[mec1.id]),
            supervisor_id=sup.id,
        )


@pytest.mark.asyncio
async def test_actualizar_mecanicos_rechaza_rol_visual(client, db_session, seed_test_data):
    """El rol VISUAL recibe 403 Forbidden al intentar sincronizar mecánicos por HTTP."""
    rol_visual = Rol(id=5, nombre="VISUAL", descripcion="Solo lectura")
    db_session.add(rol_visual)
    await db_session.flush()

    user_visual = Usuario(
        id=50,
        nombre="Vista",
        apellido="Solo",
        username="visual@narbus.cl",
        password_hash=get_password_hash("password123"),
        rol_id=5,
        is_active=True,
    )
    db_session.add(user_visual)
    _, det = await _crear_ot_con_falla(db_session, seed_test_data)
    await db_session.commit()

    token = create_access_token(subject=50)
    response = await client.put(
        f"/api/v1/supervision/solicitudes/4100/detalles/{det.id}/mecanicos",
        json={"mecanicos_ids": [seed_test_data["mecanico1"].id]},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 403
