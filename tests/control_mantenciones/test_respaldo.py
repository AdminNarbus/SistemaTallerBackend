from datetime import date, datetime
from io import BytesIO

from openpyxl import load_workbook

from app.modules.control_mantenciones.services.respaldo import respaldo


def generar():
    bus = dict(bus_id=1, numero_bus="354", intervalo=40000, ultimo_confirmado=100000,
               fecha_ultimo_confirmado=date(2026,12,9), patente="=1+1")
    base = dict(bus_id=1,numero_bus="354",patente="=1+1",fecha=date(2026,12,9),
                kilometraje=100000,estado="incompleta",tipo="mantencion",activa=True,
                tipo_mantencion="M",certificado=None,ot=None,proxima_mantencion=140000)
    registros = [base,dict(base,fecha=date(2026,12,1),estado="completa"),
                 dict(base,fecha=None,kilometraje=None),
                 dict(base,tipo="kilometraje",estado="pendiente",kilometraje=200000,observaciones=[],origen="excel")]
    return load_workbook(BytesIO(respaldo([bus,dict(bus_id=2,numero_bus="355")],registros,datetime(2026,12,17))))


def test_respaldo_conserva_historial_y_duplicidad_mensual():
    libro=generar()
    hoja=libro.active
    assert libro["Historial de mantenciones"].max_row==4
    assert libro["Historial de kilometrajes"].max_row==2
    assert hoja["H3"].value==100000 and hoja["H4"].value is None
    assert hoja["E3"].data_type=="s"
    assert hoja.max_column==10+(12*7+1)*6
    assert hoja.cell(3,77).fill.fgColor.rgb.endswith("FFFF00")
    assert hoja.cell(3,83).value==100000
    assert hoja.cell(3,82).data_type=="f"
    assert hoja.cell(3,hoja.max_column).data_type=="f"


def test_respaldo_edicion_y_limites():
    libro=generar()
    hoja=libro.active
    panel = hoja.sheet_view.pane
    assert panel.state == "frozen"
    assert (panel.xSplit, panel.ySplit) == (10, 2)
    # La vista abre el mes de la exportación después de las columnas fijas.
    assert panel.topLeftCell == "BY3"
    assert hoja["BY2"].value == "Diciembre 2026"
    assert hoja.protection.sheet and not hoja["H3"].protection.locked
    assert hoja["I3"].protection.locked and "I3-H3" in hoja["J3"].value
    assert libro["Intervalos"]["D2"].value==40000
    assert "VLOOKUP" in libro["Calculos"]["A6"].value
    reglas=hoja.conditional_formatting["J3:J14"]
    assert [r.formula[0] for r in reglas]==[
        f"AND(ISNUMBER(J3),{prueba})" for prueba in
        ["J3<0","J3>=0,J3<=8000","J3>8000,J3<=20000","J3>20000"]]


def test_bus_nuevo_sin_numero_usa_patente_y_no_inventa_historial():
    bus = dict(bus_id=9, numero_bus=None, patente="ZZQA94", marca="Scania", intervalo=50000)
    libro = load_workbook(BytesIO(respaldo([bus], [], datetime(2026, 12, 17))))
    hoja = libro.active
    assert hoja["C3"].value is None
    assert hoja["E3"].value == libro["Intervalos"]["B2"].value == "ZZQA94"
    assert libro["Intervalos"]["D2"].value == 50000
    assert "E3,Intervalos!$B$2:$D$12,3,FALSE" in libro["Calculos"]["A6"].value
    assert libro["Historial de kilometrajes"].max_row == 1
    assert libro["Historial de mantenciones"].max_row == 1
