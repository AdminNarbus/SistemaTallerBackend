"""Respaldo operativo sin conexiones externas. Solo las fórmulas internas son ejecutables."""
from collections import Counter, defaultdict
from datetime import datetime
from io import BytesIO
from zoneinfo import ZoneInfo

from openpyxl import Workbook
from openpyxl.formatting.rule import FormulaRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Protection, Side
from openpyxl.utils import get_column_letter as col
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.worksheet.views import Selection

MESES = "Enero Febrero Marzo Abril Mayo Junio Julio Agosto Septiembre Octubre Noviembre Diciembre".split()
KM = "#,##0"
FECHA = "dd-mmm-yy"
VERDE, AMARILLO, AZUL = "99FF66", "FFFF00", "1F4E78"
BORDE = Side(style="thin", color="000000")
MARCO = Border(left=BORDE, right=BORDE, top=BORDE, bottom=BORDE)
CENTRO = Alignment(horizontal="center", vertical="center")
LIBRE = Protection(locked=False)
FUENTE = Font(name="Calibri", size=10)
TITULO = Font(name="Calibri", size=10, bold=True)
BLANCA = Font(name="Calibri", size=10, bold=True, color="FFFFFF")
FONDOS = {k: PatternFill("solid", fgColor=k) for k in
          (VERDE, AMARILLO, AZUL, "FFF2CC", "A3FFA3", "FFFFFF")}


def poner(hoja, fila, columna, valor, color=None, formato=None, editable=False, formula=False):
    c = hoja.cell(fila, columna)
    c.value = valor
    if isinstance(valor, str) and not formula:
        c.data_type = "s"
    c.font = FUENTE
    c.alignment = CENTRO
    c.border = MARCO
    if color:
        c.fill = FONDOS[color]
    if formato:
        c.number_format = formato
    if editable:
        c.protection = LIBRE
    return c


def cabecera(hoja, fila, nombres, anchos, inicio=1):
    for j, (nombre, ancho) in enumerate(zip(nombres, anchos), inicio):
        color = AMARILLO
        if fila == 2 and j in (7, 8):
            color = "FFF2CC"
        elif fila == 1 or j in (9, 10):
            color = AZUL
        poner(hoja, fila, j, nombre, color).font = BLANCA if color == AZUL else TITULO
        hoja.column_dimensions[col(j)].width = ancho
    hoja.row_dimensions[fila].height = 19


def validar(hoja, rango, minimo=0):
    regla = DataValidation(type="whole", operator="greaterThanOrEqual",
                           formula1=str(minimo), allow_blank=True, showErrorMessage=True)
    regla.error = f"Ingrese kilómetros enteros desde {minimo}."
    hoja.add_data_validation(regla)
    regla.add(rango)


def colores(hoja, fin):
    for prueba, fondo, texto in (
        ("J3<0", "FBECEF", "C62F3D"),
        ("J3>=0,J3<=8000", "FFF1E3", "C46B0E"),
        ("J3>8000,J3<=20000", "E7F3FC", "1767A0"),
        ("J3>20000", "E9F7F0", "008158"),
    ):
        hoja.conditional_formatting.add(f"J3:J{fin}", FormulaRule(
            formula=[f"AND(ISNUMBER(J3),{prueba})"],
            fill=PatternFill("solid", fgColor=fondo, bgColor=fondo),
            font=Font(color=texto, bold=True), stopIfTrue=True))


def historial(hoja, registros, tipo):
    campos = ["numero_bus", "patente", "fecha", "kilometraje", "estado"]
    nombres = ["Bus", "Patente", "Fecha", "Kilometraje", "Estado"]
    if tipo == "mantencion":
        campos += ["tipo_mantencion", "certificado", "ot", "proxima_mantencion", "activa"]
        nombres += ["Tipo", "Certificado", "OT", "Próx. al exportar", "Activa"]
    else:
        campos += ["origen", "observaciones"]
        nombres += ["Origen", "Observaciones"]
    cabecera(hoja, 1, nombres, [16 if n != "Observaciones" else 60 for n in nombres])
    for dato in registros:
        if dato["tipo"] != tipo:
            continue
        fila = hoja.max_row + 1
        for j, campo in enumerate(campos, 1):
            valor = dato[campo]
            if isinstance(valor, (list, dict)):
                valor = " · ".join(map(str, valor.values() if isinstance(valor, dict) else valor))
            formato = FECHA if campo == "fecha" else KM if campo in ("kilometraje", "proxima_mantencion") else None
            poner(hoja, fila, j, valor, AMARILLO if dato["estado"] == "incompleta" else None, formato)
    hoja.freeze_panes = "C2"
    hoja.auto_filter.ref = hoja.dimensions


def periodo(fecha):
    return fecha.year * 12 + fecha.month - 1


def bloques(registros, ahora):
    # Reservar espacio extra si hay más de una mantención en un mismo mes.
    grupos = defaultdict(list)
    for dato in registros:
        if dato["tipo"] == "mantencion" and dato["activa"] and dato["fecha"]:
            grupos[dato["bus_id"], periodo(dato["fecha"])].append(dato)
    cantidad = Counter()
    for (_, mes), filas in grupos.items():
        cantidad[mes] = max(cantidad[mes], len(filas))
    inicio = min([ahora.year * 12, *cantidad])
    fin = max([(ahora.year + 7) * 12 - 1, *cantidad])
    meses = [(mes, n) for mes in range(inicio, fin + 1) for n in range(max(1, cantidad[mes]))]
    return meses, grupos


def preparar(hoja, meses, fin, ahora):
    hoja.column_dimensions["A"].width = 2
    cabecera(hoja, 2, ["Nº", "BUS", "Marca", "Patente", "Servicio", "Últ. lectura",
                       "KM actual", "Próx. mant.", "KM restantes"], [6, 9, 17, 14, 16, 15, 15, 16, 17], 2)
    hoja.merge_cells("B1:J1")
    poner(hoja, 1, 2, f"Control de mantenciones  ·  {ahora:%d-%m-%Y %H:%M}  ·  Chile", AZUL).font = BLANCA
    validar(hoja, f"H3:H{fin}")
    colores(hoja, fin)
    for k, (mes, n) in enumerate(meses):
        j = 11 + k * 6
        nombre = f"{MESES[mes % 12]} {mes // 12}" + (f" ({n+1})" if n else "")
        cabecera(hoja, 2, [nombre, "Tipo", "Certif.", "OT", "Últ. cambio", "Próx. cambio"],
                 [22, 9, 11, 10, 15, 17], j)
        validar(hoja, f"{col(j)}3:{col(j)}{fin}")
        if not k or (mes % 12 == 0 and not n):
            ultimo = j + sum(6 for m, _ in meses if m // 12 == mes // 12) - 1
            hoja.merge_cells(start_row=1, start_column=j, end_row=1, end_column=ultimo)
            poner(hoja, 1, j, mes // 12, AZUL).font = BLANCA
            for c in range(j, ultimo+1):
                hoja.column_dimensions[col(c)].outlineLevel = 1
        if mes == periodo(ahora) and not n:
            primera = f"{col(j)}3"
    hoja.freeze_panes = "K3"
    hoja.sheet_view.pane.topLeftCell = primera
    hoja.sheet_view.selection[-1] = Selection(pane="bottomRight", activeCell=primera, sqref=primera)
    hoja.sheet_view.zoomScale = 85
    hoja.auto_filter.ref = f"B2:J{fin}"
    hoja.protection.sheet = True
    hoja.protection.formatCells = False
    hoja.protection.autoFilter = hoja.protection.formatColumns = False


def fila_bus(hoja, aux, i, bus, meses, grupos, fin):
    numero = bus.get("numero_bus")
    if numero and str(numero).isdecimal() and str(int(numero)) == numero:
        numero = int(numero)
    valores = [i-2, numero, bus.get("marca"), bus.get("patente"), bus.get("servicio"),
               bus.get("fecha_ultimo_confirmado"), bus.get("ultimo_confirmado")]
    for j, valor in enumerate(valores, 2):
        color = "A3FFA3" if numero in (383,384,385) else "FFF2CC" if j >= 7 else None
        poner(hoja, i, j, valor, color, {7:FECHA,8:KM}.get(j), editable=True)
    # Dos filas auxiliares paralelas por bus: fechas válidas y objetivos.
    f = i * 2
    origen = "'Cambios actualizados'!"
    por_numero = f"VLOOKUP({origen}C{i},Intervalos!$A$2:$D${fin},4,FALSE)"
    por_patente = f"VLOOKUP({origen}E{i},Intervalos!$B$2:$D${fin},3,FALSE)"
    aux[f"A{f}"] = (
        f'=IFERROR(IF({origen}C{i}<>"",{por_numero},'
        f'IF({origen}E{i}<>"",{por_patente},0)),0)'
    )
    for k, (mes, n) in enumerate(meses):
        j = 11 + k * 6
        filas = grupos.get((bus.get("bus_id"), mes), [])
        dato = filas[n] if n < len(filas) else {}
        color = AMARILLO if dato.get("estado") == "incompleta" else None
        for offset, campo in enumerate(("kilometraje", "tipo_mantencion", "certificado", "ot", "fecha")):
            poner(hoja, i, j+offset, dato.get(campo), color, {0:KM,4:FECHA}.get(offset), True)
        km, fecha, prox = (f"{col(j+d)}{i}" for d in (0,4,5))
        tasa = f"Calculos!$A{f}"
        poner(hoja, i, j+5, f'=IF(AND(ISNUMBER({km}),{tasa}>0),{km}+{tasa},"")',
              VERDE, KM, formula=True)
        ref = "'Cambios actualizados'!"
        aux.cell(f, k+2, f'=IF(AND(ISNUMBER({ref}{fecha}),ISNUMBER({ref}{prox})),{ref}{fecha},0)')
        aux.cell(f+1, k+2, f"={ref}{prox}")
    fechas = f"B{f}:{col(len(meses)+1)}{f}"
    metas = f"B{f+1}:{col(len(meses)+1)}{f+1}"
    # Una misma fecha con objetivos contradictorios no tiene una meta fiable.
    aux[f"A{f+1}"] = (
        f'=IF(MAX({fechas})=0,"",IF(COUNTIFS({fechas},MAX({fechas}),'
        f'{metas},"<>"&INDEX({metas},1,MATCH(MAX({fechas}),{fechas},0)))>0,'
        f'"Revisar",INDEX({metas},1,MATCH(MAX({fechas}),{fechas},0))))'
    )
    poner(hoja, i, 9, f"=Calculos!A{f+1}", VERDE, KM, formula=True)
    poner(hoja, i, 10, f'=IF(COUNT(H{i}:I{i})=2,I{i}-H{i},"")', formato=KM, formula=True)

def respaldo(buses, registros, ahora=None):
    ahora = ahora or datetime.now(ZoneInfo("America/Santiago"))
    libro = Workbook()
    hoja = libro.active
    hoja.title = "Cambios actualizados"
    intervalos = libro.create_sheet("Intervalos")
    historial(libro.create_sheet("Historial de kilometrajes"), registros, "kilometraje")
    historial(libro.create_sheet("Historial de mantenciones"), registros, "mantencion")
    aux = libro.create_sheet("Calculos")
    aux.sheet_state = "hidden"
    guia = libro.create_sheet("Instrucciones")
    meses, grupos = bloques(registros, ahora)
    fin = len(buses) + 12
    preparar(hoja, meses, fin, ahora)
    cabecera(intervalos, 1, ["Bus", "Patente", "Marca", "Intervalo (km)"], [12,18,25,22])
    intervalos.freeze_panes = "A2"
    intervalos.auto_filter.ref = f"A1:D{fin-1}"
    validar(intervalos, f"D2:D{fin-1}", 1)
    for i in range(3, fin+1):
        bus = buses[i-3] if i-3 < len(buses) else {}
        fila_bus(hoja, aux, i, bus, meses, grupos, fin-1)
        for j, valor in enumerate((hoja[f"C{i}"].value, bus.get("patente"), bus.get("marca"), bus.get("intervalo")), 1):
            poner(intervalos, i-1, j, valor, "FFF2CC" if j == 4 else None, KM if j == 4 else None, True)
    cabecera(guia, 1, ["Respaldo local", f"Generado el {ahora:%d-%m-%Y a las %H:%M} (Chile)"], [25,93])
    for i, (tema, detalle) in enumerate([
        ("Lectura", "Actualice G (fecha) y H (kilometraje) manualmente. Al exportar se usa la última referencia confirmada del panel."),
        ("Mantención", "En el mes correspondiente escriba km, tipo, certificado, OT y fecha. La sexta columna calcula la próxima meta. Use fechas completas."),
        ("Próxima mantención", "I toma la meta con fecha más reciente y km válido. Si hay metas distintas ese día, revise los datos. J resta H a I."),
        ("Intervalos", "Edite D en Intervalos. Cada bus debe figurar una sola vez. El cambio recalcula los bloques. Los historiales conservan la copia original."),
        ("Sin número", "Si el bus aún no tiene número, se busca el intervalo por patente. Mantenga la misma patente en ambas hojas."),
        ("Nuevo bus", "Use una de las diez filas libres de la planilla y agregue el mismo número de bus en Intervalos con su intervalo en km."),
        ("Incompleta", "El amarillo identifica mantenciones incompletas. Para marcar una nueva, aplique amarillo a las primeras cinco celdas del bloque."),
        ("Kilómetros restantes", "Rojo si son negativos. Naranjo de 0 a 8.000. Azul de 8.001 a 20.000. Verde sobre 20.000."),
        ("Historial", "Los historiales son copias de la exportación. Allí quedan también los registros sin fecha. Los cambios en Excel no se sincronizan con la página."),
        ("Fórmulas", "Las celdas de cálculo están protegidas. Puede desproteger la hoja desde Revisar sin contraseña. Guarde una copia antes de editar."),
    ], 2):
        poner(guia,i,1,tema,"FFF2CC").font = TITULO
        poner(guia,i,2,detalle).alignment = Alignment(wrap_text=True,vertical="center")
        guia.row_dimensions[i].height = 38
    salida = BytesIO()
    libro.save(salida)
    return salida.getvalue()
