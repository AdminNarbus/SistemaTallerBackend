"""Integración funcional y concurrencia sobre PostgreSQL temporal con Alembic."""

import asyncio
from datetime import timedelta
from decimal import Decimal
from io import BytesIO

import pytest
from sqlalchemy import func, select
from openpyxl import load_workbook

from app.core.exceptions import BusinessRuleException, ConflictException
from app.modules.control_mantenciones.dtos.contracts import (
    Borrador,
    Comentario,
    Decision,
    FilaBorrador,
    Filtros,
    IntervaloEditar,
    LecturaCrear,
    LecturaEditar,
    MantencionCrear,
    MantencionEditar,
)
from app.modules.control_mantenciones.models.entities import (
    ControlEvento as Evento,
    ControlKilometraje as Km,
    ControlMantencion as Mant,
)
from app.modules.control_mantenciones.services.domain import hoy
from app.modules.control_mantenciones.services.exports import exportar
from app.modules.control_mantenciones.services.imports import ImportService
from app.modules.control_mantenciones.services.operations import OperationsService
from app.modules.control_mantenciones.services.queries import QueryService

ACTOR = 900001


def borrador(km="150000", fecha=None, bus="354"):
    return Borrador(
        nombre_archivo="semana.xlsx",
        filas=[
            FilaBorrador(
                fila=2, numero_bus=bus, fecha=fecha or hoy().isoformat(), kilometraje=km
            )
        ],
    )


async def test_flujo_confirmacion_borrado_y_panel(sesiones):
    async with sesiones() as db:
        ops = OperationsService(db, ACTOR)
        query = QueryService(db)
        servicio = ImportService(db, ACTOR)
        mant = await ops.crear_mantencion(
            MantencionCrear(
                bus_id=ACTOR, fecha=hoy() - timedelta(days=20), kilometraje=100000
            )
        )
        antes = await db.scalar(select(func.count()).select_from(Evento))
        carga = borrador("120000")
        revision = await servicio.revisar(carga)
        assert revision.resultados[0].estado == "aceptado"
        assert await db.scalar(select(func.count()).select_from(Evento)) == antes
        assert await db.scalar(select(func.count()).select_from(Km)) == 0
        confirmado = await servicio.confirmar(carga)
        assert (await servicio.confirmar(carga))["carga_id"] == confirmado["carga_id"]
        ficha = await query.ficha(ACTOR)
        assert ficha["kilometraje_actual"] == 120000 and ficha["restantes"] == 20000
        panel = await query.panel(Filtros())
        assert panel["total"] == 2
        historial = await query.historial(Filtros(bus_id=ACTOR))
        assert historial["total"] == 2
        contenido = await exportar(db, Filtros(bus_id=ACTOR), "historial")
        libro = load_workbook(BytesIO(contenido))
        assert libro.active.max_row == 3
        grafico = await query.grafico(ACTOR)
        assert grafico["paso_kilometraje"] == 25000
        await servicio.eliminar_carga(confirmado["carga_id"])
        assert (await query.ficha(ACTOR))["kilometraje_actual"] == 100000
        assert await db.scalar(select(func.count()).select_from(Km)) == 0
        assert not (await query.eventos(Filtros(), "carga_confirmada"))["items"]


async def test_mantenciones_intervalos_comentarios_y_concurrencia(sesiones):
    async with sesiones() as db:
        ops = OperationsService(db, ACTOR)
        query = QueryService(db)
        vacia = await ops.crear_mantencion(MantencionCrear(bus_id=ACTOR))
        assert vacia["estado"] == "incompleta"
        assert (await query.ficha(ACTOR))["proxima_mantencion"] is None
        editada = await ops.editar_mantencion(
            vacia["id"],
            MantencionEditar(
                version=0,
                fecha=hoy() - timedelta(days=10),
                kilometraje=100000,
                estado="completa",
            ),
        )
        with pytest.raises(ConflictException):
            await ops.editar_mantencion(
                vacia["id"], MantencionEditar(version=0, ot="desactualizado")
            )
        await ops.comentar(editada["id"], Comentario(comentario="Comentario de prueba"))
        resultado = await ops.intervalo(
            ACTOR, IntervaloEditar(version=0, intervalo_mantencion_km=50000)
        )
        assert resultado["version"] > 0
        assert (await query.ficha(ACTOR))["proxima_mantencion"] == 150000
        historia = await query.historial(Filtros(bus_id=ACTOR))
        assert historia["items"][0]["proxima_mantencion"] == 150000
        await ops.editar_mantencion(
            editada["id"], MantencionEditar(version=1, activa=False)
        )
        assert (await query.ficha(ACTOR))["proxima_mantencion"] is None
        await ops.eliminar_mantencion(editada["id"], 2)
        eventos = await query.eventos(Filtros(bus_id=ACTOR))
        assert any(e["tipo"] == "mantencion_eliminada" for e in eventos["items"])


async def test_edicion_reevalua_fecha_y_kilometraje(sesiones):
    async with sesiones() as db:
        ops = OperationsService(db, ACTOR)
        servicio = ImportService(db, ACTOR)
        query = QueryService(db)
        await ops.crear_mantencion(
            MantencionCrear(
                bus_id=ACTOR, fecha=hoy() - timedelta(days=30), kilometraje=100000
            )
        )
        resultado = await servicio.confirmar(borrador("90000"))
        lectura_id = (await servicio.repo.registros_carga(db, resultado["carga_id"]))[
            0
        ].id
        lectura = await db.get(Km, lectura_id)
        assert lectura.estado == "pendiente"
        assert (await query.ficha(ACTOR))["ultimo_confirmado"] == 100000
        editada = await ops.editar_lectura(
            lectura_id, LecturaEditar(version=0, kilometraje=110000)
        )
        assert editada["estado"] == "aceptado"
        with pytest.raises(BusinessRuleException):
            await ops.editar_lectura(
                lectura_id, LecturaEditar(version=1, kilometraje=120000)
            )
        resultado = await servicio.confirmar(borrador("120000", "31-13-26"))
        lectura_id = (await servicio.repo.registros_carga(db, resultado["carga_id"]))[
            0
        ].id
        lectura = await db.get(Km, lectura_id)
        assert lectura.fecha is None
        editada = await ops.editar_lectura(
            lectura_id, LecturaEditar(version=0, fecha=hoy() + timedelta(days=1))
        )
        assert editada["estado"] == "pendiente"
        editada = await ops.editar_lectura(
            lectura_id, LecturaEditar(version=1, fecha=hoy() - timedelta(days=1))
        )
        assert (
            editada["estado"] == "pendiente"
        )  # posterior confirmado tiene un kilometraje inferior


async def test_corregir_mantencion_reevalua_solo_pendientes_compatibles(sesiones):
    inicio = hoy() - timedelta(days=40)
    async with sesiones() as db:
        operaciones = OperationsService(db, ACTOR)
        importacion = ImportService(db, ACTOR)
        mantencion = await operaciones.crear_mantencion(
            MantencionCrear(bus_id=ACTOR, fecha=inicio, kilometraje=878891)
        )
        for dias, km in [(3, "831213"), (9, "836073"), (12, "820000"), (15, "870000")]:
            await importacion.confirmar(borrador(km, (inicio + timedelta(days=dias)).isoformat()))
        antes = list((await db.scalars(select(Km).order_by(Km.fecha))).all())
        assert all(r.estado == "pendiente" for r in antes)
        ids = [r.id for r in antes]

        await operaciones.editar_mantencion(
            mantencion["id"], MantencionEditar(version=mantencion["version"], kilometraje=828891)
        )

        despues = list((await db.scalars(select(Km).order_by(Km.fecha))).all())
        assert [r.id for r in despues] == ids
        assert [r.estado for r in despues] == ["aceptado", "aceptado", "pendiente", "pendiente"]
        assert "inferior" in despues[2].observaciones[0]
        assert any("límite posible" in motivo for motivo in despues[3].observaciones)
        eventos = list((await db.scalars(select(Evento).where(Evento.tipo == "decision"))).all())
        assert {e.kilometraje_id for e in eventos} == set(ids[:2])
        assert all(e.metadatos["origen"] == "reevaluacion_historial" for e in eventos)


async def test_confirmacion_concurrente_y_rollback(sesiones):
    carga = borrador()

    async def confirmar():
        async with sesiones() as db:
            return await ImportService(db, ACTOR).confirmar(carga)

    a, b = await asyncio.wait_for(asyncio.gather(confirmar(), confirmar()), 20)
    assert a["carga_id"] == b["carga_id"]
    async with sesiones() as db:
        assert await db.scalar(select(func.count()).select_from(Km)) == 1
        servicio = ImportService(db, ACTOR)
        modificada = carga.model_copy(deep=True)
        modificada.filas[0].kilometraje = "151000"
        with pytest.raises(ConflictException):
            await servicio.confirmar(modificada)
        invalida = borrador("160000", "fecha inválida")
        invalida.filas[0].decision = "aceptar"
        with pytest.raises(BusinessRuleException):
            await servicio.confirmar(invalida)
        assert await db.scalar(select(func.count()).select_from(Km)) == 1


async def test_resultados_errores_y_paginacion(sesiones):
    async with sesiones() as db:
        servicio = ImportService(db, ACTOR)
        query = QueryService(db)
        filas = [
            FilaBorrador(
                fila=2, numero_bus="354", fecha=hoy().isoformat(), kilometraje="100000"
            ),
            FilaBorrador(
                fila=3,
                numero_bus="354",
                fecha=(hoy() - timedelta(days=10)).isoformat(),
                kilometraje="90000",
            ),
            FilaBorrador(fila=4, numero_bus="356", fecha="31-13-26", kilometraje="-5"),
            FilaBorrador(
                fila=5, numero_bus="99999", fecha=hoy().isoformat(), kilometraje="50"
            ),
            FilaBorrador(
                fila=6, numero_bus=None, fecha=hoy().isoformat(), kilometraje=None
            ),
        ]
        carga = Borrador(nombre_archivo="errores.xlsx", filas=filas)
        revision = await servicio.revisar(carga)
        assert [r.estado for r in revision.resultados] == [
            "aceptado",
            "ignorado",
            "error",
            "pendiente",
            "ignorado",
        ]
        confirmado = await servicio.confirmar(carga)
        assert confirmado["resumen"] == {
            "aceptado": 1,
            "error": 1,
            "pendiente": 1,
            "ignorado": 1,
        }
        listado = await query.eventos(Filtros(), "carga_confirmada")
        assert "revision" not in listado["items"][0]["metadatos"]
        detalle = await query.filas_carga(confirmado["carga_id"], Filtros(limit=2))
        assert detalle["total"] == 5 and len(detalle["items"]) == 2
        filtrado = await query.filas_carga(
            confirmado["carga_id"], Filtros(estado="error")
        )
        assert filtrado["total"] == 1
        repetida = await servicio.revisar(carga)
        assert repetida.resultados[0].estado == "duplicado"


async def test_proyeccion_y_limite_del_grafico(sesiones):
    async with sesiones() as db:
        ops = OperationsService(db, ACTOR)
        query = QueryService(db)
        from app.modules.control_mantenciones.services.domain import desplazar_mes

        inicio = desplazar_mes(hoy(), -6)
        await ops.crear_mantencion(
            MantencionCrear(
                bus_id=ACTOR, fecha=inicio - timedelta(days=10), kilometraje=100000
            )
        )
        await ops.crear_mantencion(
            MantencionCrear(
                bus_id=ACTOR, fecha=inicio + timedelta(days=10), kilometraje=110000
            )
        )
        for dias, km in [(14, 120000), (7, 121000), (0, 122000)]:
            await ops.crear_lectura(
                LecturaCrear(
                    bus_id=ACTOR, fecha=hoy() - timedelta(days=dias), kilometraje=km
                )
            )
        assert (await query.proyeccion(ACTOR))["disponible"]
        grafico = await query.grafico(ACTOR)
        assert grafico["puntos"][0]["fecha"] == inicio
        assert grafico["puntos"][0]["kilometraje"] == 105000
        assert grafico["puntos"][0]["id"] is None
        assert all(p["fecha"] >= inicio for p in grafico["puntos"])

async def test_lectura_pendiente_panel_y_eliminacion_auditada(sesiones):
    async with sesiones() as db:
        ops = OperationsService(db, ACTOR)
        query = QueryService(db)
        dia_anterior = hoy() - timedelta(days=1)
        await ops.crear_lectura(
            LecturaCrear(bus_id=ACTOR, fecha=dia_anterior, kilometraje=100000)
        )
        await ImportService(db, ACTOR).confirmar(borrador("150000"))
        filtros = Filtros(bus_id=ACTOR)

        panel = (await query.panel(filtros))["items"][0]
        assert panel["tiene_lecturas_pendientes"]
        assert panel["kilometraje_actual"] is None
        assert panel["ultimo_confirmado"] == 100000
        assert panel["fecha_ultimo_confirmado"] == dia_anterior

        historial = (await query.historial(filtros))["items"]
        lectura = next(fila for fila in historial if fila["estado"] == "pendiente")
        with pytest.raises(ConflictException):
            await ops.eliminar_lectura(lectura["id"], lectura["version"] + 1)
        await ops.eliminar_lectura(lectura["id"], lectura["version"])

        panel = (await query.panel(filtros))["items"][0]
        assert not panel["tiene_lecturas_pendientes"]
        assert panel["kilometraje_actual"] == 100000
        eventos = (await query.eventos(filtros, "kilometraje_eliminado"))["items"]
        assert eventos[0]["numero_bus"] == "354"
        assert Decimal(eventos[0]["valores_anteriores"]["kilometraje"]) == 150000
