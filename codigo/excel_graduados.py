# -*- coding: utf-8 -*-
"""Libro de Excel de la base única de graduados (la base completa va en CSV/DTA)."""
from pathlib import Path
import pandas as pd
from openpyxl import load_workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter

from config import RAIZ as B; D = B / 'datos' / 'graduados'
d = pd.read_parquet(D / 'SNIES_graduados_2001_2023.parquet')
G = ['licenciatura', 'par', 'administracion']

def tabla(df, filas, col):
    t = df.pivot_table(index=filas, columns=col, values='graduados', aggfunc='sum', fill_value=0)
    t['Total'] = t.sum(axis=1)
    return t.reset_index()

r_nivel = tabla(d, 'anio', 'nivel_formacion_arm')
r_sexo = tabla(d, ['anio', 'nivel_academico_arm'], 'sexo_arm')
r_modal = tabla(d[d['nivel_academico_arm'] == 'Pregrado'], 'anio', 'modalidad_arm')
r_sector = tabla(d[d['nivel_academico_arm'] == 'Pregrado'], 'anio', 'sector_arm')
r_grupo = tabla(d[d['grupo'].isin(G)], 'anio', 'grupo')
lic = d[d['grupo'] == 'licenciatura']
r_lic_modal = tabla(lic, 'anio', 'modalidad_arm')
r_lic_fam = tabla(lic, 'anio', 'familia')
r_lic_depto = tabla(lic, ['cod_depto_prog', 'depto_prog_arm', 'pdet_oferta'], 'anio')
r_cine = tabla(d[(d['anio'] >= 2019) & (d['nivel_formacion_arm'] == 'Universitario')], 'anio', 'cine_amplio_programa')
acr = d[(d['anio'] >= 2021) & d['grupo'].isin(G)].groupby(['anio', 'grupo']).apply(
    lambda g: pd.Series({'graduados': g['graduados'].sum(),
                         'graduados_programa_acreditado': g.loc[g['programa_acreditado_arm'] == 1, 'graduados'].sum(),
                         'prop_acreditado': g.loc[g['programa_acreditado_arm'] == 1, 'graduados'].sum() / g['graduados'].sum()})).reset_index()
# programa × año (sexos y semestres sumados), solo pregrado
llave = ['codigo_programa', 'programa_nombre', 'codigo_ies', 'ies_nombre', 'sector_arm', 'caracter_arm', 'nivel_formacion_arm',
         'id_nbc_programa', 'nbc_programa', 'cine_amplio_programa', 'cine_detallado_programa', 'depto_prog_arm', 'pdet_oferta',
         'grupo', 'lic', 'familia', 'exposicion']
pg = d[d['nivel_academico_arm'] == 'Pregrado'].copy()
for c in llave:
    pg[c] = pg[c].fillna('')
pg['mujeres'] = pg['graduados'].where(pg['sexo_arm'] == 'Mujer', 0)
pa = pg.groupby(llave + ['anio'])[['graduados', 'mujeres']].sum().reset_index()
mod = pg.groupby(['codigo_programa', 'anio'])['modalidad_arm'].agg(lambda s: s.mode().iat[0]).rename('modalidad_anio')
acrp = pg.groupby(['codigo_programa', 'anio'])['programa_acreditado_arm'].max().rename('acreditado_anio')
pa = pa.merge(mod.reset_index(), on=['codigo_programa', 'anio']).merge(acrp.reset_index(), on=['codigo_programa', 'anio'])
pa = pa.sort_values(['codigo_programa', 'anio'])
val = pd.read_csv(D / 'graduados_validacion.csv'); dic = pd.read_csv(D / 'graduados_diccionario.csv')
leeme = pd.DataFrame({'contenido': [
    'BASE ÚNICA DE GRADUADOS — SNIES 2001-2023',
    'Une los siete archivos de graduados del SNIES (397883 con 2001-2017; 391581, 401906, 408968, 411250, 416247 y 421535 con 2018 a 2023) en una sola: SNIES_graduados_2001_2023 (.csv y .dta), 649.814 filas y 7.326.031 graduados.',
    'Una fila = año × semestre × IES × programa × municipio de oferta × sexo. Se conservan los nombres y clasificaciones originales de cada año y se agregan versiones armonizadas.',
    'Limpieza: se detectaron los encabezados en filas distintas según el año (fila 6 a 11) y 9 formas de nombrar las columnas; se unificaron sexo (Hombre/Masculino/HOMBRE…), sector, carácter, nivel de formación, modalidad y departamentos (código DANE). Cuatro pares de filas idénticas salvo el conteo se sumaron. Ninguna fila quedó sin clasificar.',
    'Nombres: 84 IES y 3.351 programas cambian de escritura entre años; programa_nombre e ies_nombre usan la más reciente (las originales siguen en *_original_anio).',
    'Clasificación comparable: nbc_programa y cine_*_programa asignan a cada programa su NBC válido y su CINE más recientes, también para los años anteriores a 2019, cuando el SNIES no publicaba CINE. 847 programas recientes solo tienen CINE (NBC «sin clasificar»).',
    'Acreditación del programa y de la IES: solo desde 2021. Hasta 2015 el SNIES agrupa todas las especializaciones en «Especialización».',
    'Cuadre: el total de la base única es igual a la suma de los siete archivos (hoja Validacion).',
    'Hojas: resúmenes por nivel, sexo, modalidad, sector, grupo del policy paper, licenciaturas por modalidad, familia y departamento, CINE, acreditación; Programa_anio_pregrado (graduados de pregrado por programa y año, sexos y semestres sumados); Validacion; Diccionario.',
]})
hojas = [('LEEME', leeme), ('Nivel_formacion', r_nivel), ('Sexo', r_sexo), ('Modalidad_pregrado', r_modal),
         ('Sector_pregrado', r_sector), ('Grupos_policy_paper', r_grupo), ('Lic_modalidad', r_lic_modal),
         ('Lic_familia', r_lic_fam), ('Lic_departamento', r_lic_depto), ('CINE_universitario', r_cine),
         ('Acreditacion_2021_2023', acr), ('Programa_anio_pregrado', pa), ('Validacion', val), ('Diccionario', dic)]
out = B / 'datos' / 'SNIES_graduados_2001_2023.xlsx'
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
        ws.column_dimensions[get_column_letter(j)].width = 15
    if ws.max_row < 3000:
        for row in ws.iter_rows(min_row=2):
            for c in row:
                c.font = Font(name='Arial', size=10)
                if isinstance(c.value, float):
                    c.number_format = '0.000' if abs(c.value) < 2 else '#,##0'
                elif isinstance(c.value, int) and c.column > 1 and c.value > 3000:
                    c.number_format = '#,##0'
ws = wb['LEEME']; ws.column_dimensions['A'].width = 170
for r in ws.iter_rows(min_row=2):
    r[0].alignment = Alignment(wrap_text=True, vertical='top')
wb.save(out)
print([(n, len(df)) for n, df in hojas])
print(r_grupo.to_string()); print(acr.round(3).to_string()); print(r_lic_modal.to_string())
