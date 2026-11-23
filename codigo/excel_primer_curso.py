# -*- coding: utf-8 -*-
"""Libro de Excel de la base única de graduados (la base completa va en CSV/DTA)."""
from pathlib import Path
import pandas as pd
from openpyxl import load_workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter

from config import RAIZ as B; D = B / 'datos' / 'primer_curso'
d = pd.read_parquet(D / 'SNIES_primer_curso_2000_2023.parquet').rename(columns={'primer_curso': 'graduados'})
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
                         'primer_curso_programa_acreditado': g.loc[g['programa_acreditado_arm'] == 1, 'graduados'].sum(),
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
val = pd.read_csv(D / 'primer_curso_validacion.csv'); dic = pd.read_csv(D / 'primer_curso_diccionario.csv')
leeme = pd.DataFrame({'contenido': [
    'BASE ÚNICA DE MATRICULADOS EN PRIMER CURSO — SNIES 2000-2023',
    'Une los once archivos de primer curso del SNIES (391574 con 2000-2013; 391573, 391572, 391571, 391570, 391569, 401909, 406672, 411254, 416245 y 421541 con 2014 a 2023) en una sola: SNIES_primer_curso_2000_2023 (.csv y .dta), 699.014 filas y 14.630.662 estudiantes.',
    'Una fila = año × semestre × IES × programa × municipio de oferta × sexo. Se conservan los nombres y clasificaciones originales de cada año y se agregan versiones armonizadas. En las hojas de resumen de este libro la columna de conteo se llama «graduados» solo por el código que la genera: corresponde a estudiantes en primer curso.',
    'El archivo 391574 que subiste ahora está completo (3.699.255 bytes) y reemplazó a la copia reparada. Los conteos por programa, año, semestre y sexo de 2010-2013 coinciden 100 % con los que se habían recuperado del archivo truncado; ahora además hay nombres completos y años 2000-2009.',
    'El archivo 2000-2013 viene en formato ancho (Hombre/Mujer/Total por semestre): se pasó a formato largo y se verificó que Hombre + Mujer = Total en todas las filas. Ese archivo no trae códigos de NBC ni de área: se recuperaron desde el nombre con la correspondencia de los demás años (267.994 de 268.575 filas para NBC; 100 % para área).',
    'Limpieza: encabezados en filas distintas según el año; sexo, sector, carácter, nivel de formación, modalidad y departamentos (código DANE) unificados; 13 pares de filas idénticas salvo el conteo se sumaron; 4 filas de 2021 sin año ni semestre quedaron en 2021 con semestre 0; 39 filas de 2000-2013 (440 estudiantes) tienen el departamento «NO IDENTIFICADO» en la fuente.',
    'Nombres: 63 IES y 3.259 programas cambian de escritura entre años; programa_nombre e ies_nombre usan la más reciente.',
    'Clasificación comparable: nbc_programa y cine_*_programa asignan a cada programa su NBC válido y su CINE más recientes, también para años anteriores a 2019. 2.048 programas no tienen NBC válido en ningún año («Sin información» o «Sin clasificar» en la fuente). La clasificación del policy paper (grupo, familia, exposición) existe para los programas con datos desde 2010.',
    'Cifras del SENA: el SNIES ajustó las de 2011-2013 y no las de años anteriores, lo que explica el salto del total nacional entre 2010 y 2011; no afecta a los programas universitarios.',
    'Acreditación del programa: solo desde 2021. Hasta 2015 el SNIES agrupa las especializaciones en «Especialización».',
    'Hojas: resúmenes por nivel, sexo, modalidad, sector, grupo del policy paper, licenciaturas por modalidad, familia y departamento, CINE, acreditación; Programa_anio_pregrado (primer curso de pregrado por programa y año, sexos y semestres sumados); Validacion; Diccionario.',
]})
hojas = [('LEEME', leeme), ('Nivel_formacion', r_nivel), ('Sexo', r_sexo), ('Modalidad_pregrado', r_modal),
         ('Sector_pregrado', r_sector), ('Grupos_policy_paper', r_grupo), ('Lic_modalidad', r_lic_modal),
         ('Lic_familia', r_lic_fam), ('Lic_departamento', r_lic_depto), ('CINE_universitario', r_cine),
         ('Acreditacion_2021_2023', acr), ('Programa_anio_pregrado', pa), ('Validacion', val), ('Diccionario', dic)]
out = B / 'datos' / 'SNIES_primer_curso_2000_2023.xlsx'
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
