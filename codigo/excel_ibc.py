# -*- coding: utf-8 -*-
"""Libro de Excel de la base única de IBC (la base completa tiene 929 mil filas: va en CSV/DTA)."""
from pathlib import Path
import pandas as pd
from openpyxl import load_workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter

from config import RAIZ as B; D = B / 'datos' / 'ibc'
w = pd.read_parquet(D / 'IBC_OLE_consolidado.parquet')
an = pd.read_csv(D / 'IBC_OLE_anexos_agregados.csv')
R = ['r01_1smmlv', 'r02_1a1_5', 'r03_1_5a2_5', 'r04_2_5a4', 'r05_4a6', 'r06_6a9', 'r07_mas9']
M = dict(zip(R, [1.0, 1.25, 2.0, 3.25, 5.0, 7.5, 9.5]))

def resumir(g):
    t = g[R + ['cotizantes']].sum()
    out = {'programas': g['codigo_programa'].nunique(), 'cotizantes': t['cotizantes'],
           'ibc_medio_arm': sum(t[c] * m for c, m in M.items()) / t['cotizantes'],
           'prop_1smmlv': t[R[0]] / t['cotizantes'], 'prop_mas_1_5smmlv': t[R[2:]].sum() / t['cotizantes'],
           'prop_mas_2_5smmlv': t[R[3:]].sum() / t['cotizantes'], 'prop_mujeres': g.loc[g['sexo'] == 'Mujer', 'cotizantes'].sum() / t['cotizantes']}
    out.update({c: t[c] for c in R})
    return pd.Series(out)

rec = w[w['lag'] == 1]
res_nivel = rec.groupby(['corte', 'anio_grado', 'nivel_formacion_arm']).apply(resumir).reset_index()
res_grupo = rec[rec['grupo'].isin(['licenciatura', 'par', 'administracion'])].groupby(['anio_grado', 'grupo']).apply(resumir).reset_index()
res_cine = rec[rec['nivel_formacion_arm'] == 'Universitario'].groupby(['anio_grado', 'cine_amplio']).apply(resumir).reset_index()
res_lag = w[w['nivel_formacion_arm'] == 'Universitario'].groupby(['corte', 'lag']).apply(resumir).reset_index()
# base de recién graduados de pregrado por programa (sumando sexos)
pg = rec[rec['nivel_academico_arm'] == 'Pregrado']
llave = ['corte', 'anio_grado', 'codigo_ies', 'ies', 'sector_arm', 'codigo_programa', 'programa', 'nivel_formacion_arm',
         'area', 'id_nbc', 'nbc', 'cine_amplio', 'modalidad_snies', 'depto_oferta', 'pdet', 'grupo', 'lic', 'familia']
pg = pg.assign(cot_mujeres=pg['cotizantes'].where(pg['sexo'] == 'Mujer', 0))
for c in llave:
    pg[c] = pg[c].fillna('' if pg[c].dtype == object or not pd.api.types.is_numeric_dtype(pg[c]) else -1)
prog = pg.groupby(llave, dropna=False)[['cotizantes', 'cot_mujeres'] + R].sum().reset_index()
prog['ibc_medio_arm'] = sum(prog[c] * m for c, m in M.items()) / prog['cotizantes']
prog['prop_mas_1_5smmlv'] = prog[R[2:]].sum(axis=1) / prog['cotizantes']
prog['prop_mas_2_5smmlv'] = prog[R[3:]].sum(axis=1) / prog['cotizantes']
val = pd.read_csv(D / 'IBC_validacion.csv'); dic = pd.read_csv(D / 'IBC_diccionario.csv')
leeme = pd.DataFrame({'contenido': [
    'BASE ÚNICA DE INGRESO BASE DE COTIZACIÓN (IBC) — Observatorio Laboral para la Educación (OLE)',
    'Une las cuatro bases por programa (cortes 2020, 2021, 2022 y 2023: archivos 421351, 421353, 421354 y 425926) en una sola: IBC_OLE_consolidado (.csv y .dta), 929.292 filas.',
    'Una fila = año de corte × IES × programa × sexo × año de grado. Columnas de conteo: cotizantes totales, r01-r07 (rangos armonizados, comparables en los cuatro cortes) y f01-f17 (rangos finos, solo 2020 y 2021).',
    'Los dos anexos (421349 corte 2022 y 425928 corte 2023) no tienen detalle por programa; sus seis cuadros quedaron en una sola tabla larga (hoja y archivo IBC_OLE_anexos_agregados). Sirven para la cohorte 2018, que no está en las bases por programa.',
    'Limpieza: 0 duplicados en la llave, 0 conteos vacíos o negativos, 0 rangos sin armonizar. Se unificó la escritura de 321 IES y de los programas (se usa el nombre del corte más reciente), el nivel de formación, el sector y el sexo.',
    'Rangos: los cortes 2020-2021 traen 17 tramos y los cortes 2022-2023 traen 7. Los 7 tramos comunes son 1; >1-1,5; >1,5-2,5; >2,5-4; >4-6; >6-9 y >9 SMMLV. IBC medio con puntos medios (1; 1,25; 2; 3,25; 5; 7,5; 9,5); el 9,5 del tramo abierto es un supuesto.',
    'Validación: los cotizantes de la base única cuadran exactamente con los archivos originales en los cuatro cortes, y los recién graduados por nivel de formación cuadran 100 % con los cuadros de los anexos (ver hoja Validacion).',
    'En los anexos se excluyó la fila rotulada «MEDIANA», que repite el total del bloque y no es un rango.',
    'Se agregaron atributos del SNIES depurado (NBC, CINE, modalidad, departamento y municipio de oferta, PDET, grupo del policy paper, familia y exposición). 118 de 19.109 programas no aparecen en el SNIES (en_snies = 0).',
    'Hojas: Resumen_nivel (recién graduados por corte y nivel), Resumen_grupos (licenciaturas, pares y Administración), Resumen_CINE (universitarios), Resumen_lag (universitarios por años desde el grado), Pregrado_t1_programas (recién graduados de pregrado por programa, sexos sumados), Anexos_agregados, Validacion, Diccionario.',
]})
hojas = [('LEEME', leeme), ('Resumen_nivel', res_nivel), ('Resumen_grupos', res_grupo), ('Resumen_CINE', res_cine),
         ('Resumen_lag', res_lag), ('Pregrado_t1_programas', prog), ('Anexos_agregados', an), ('Validacion', val), ('Diccionario', dic)]
out = B / 'datos' / 'IBC_OLE_consolidado.xlsx'
with pd.ExcelWriter(out, engine='openpyxl') as x:
    for n, df in hojas:
        df.to_excel(x, sheet_name=n, index=False)
wb = load_workbook(out)
for ws in wb.worksheets:
    for c in ws[1]:
        c.font = Font(name='Arial', bold=True, color='FFFFFF'); c.fill = PatternFill('solid', fgColor='1F4E78')
        c.alignment = Alignment(wrap_text=True, vertical='center')
    ws.freeze_panes = 'A2'; ws.auto_filter.ref = ws.dimensions
    for j in range(1, ws.max_column + 1):
        ws.column_dimensions[get_column_letter(j)].width = 16
    if ws.max_row < 3000:
        for row in ws.iter_rows(min_row=2):
            for c in row:
                c.font = Font(name='Arial', size=10)
                if isinstance(c.value, float):
                    c.number_format = '0.000' if abs(c.value) < 20 else '#,##0'
ws = wb['LEEME']; ws.column_dimensions['A'].width = 170
for r in ws.iter_rows(min_row=2):
    r[0].alignment = Alignment(wrap_text=True, vertical='top')
wb.save(out)
print([(n, len(df)) for n, df in hojas])
print(res_grupo.round(3).to_string())
