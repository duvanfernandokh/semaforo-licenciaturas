# -*- coding: utf-8 -*-
"""Libro de Excel de la base única de graduados (la base completa va en CSV/DTA)."""
from pathlib import Path
import pandas as pd
from openpyxl import load_workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter

from config import RAIZ as B; D = B / 'datos' / 'matriculados'
COLS = ['anio', 'semestre', 'nivel_formacion_arm', 'nivel_academico_arm', 'sexo_arm', 'modalidad_arm', 'sector_arm', 'grupo',
        'familia', 'cod_depto_prog', 'depto_prog_arm', 'pdet_oferta', 'cine_amplio_programa', 'programa_acreditado_arm',
        'matriculados', 'codigo_programa', 'programa_nombre', 'codigo_ies', 'ies_nombre', 'caracter_arm', 'id_nbc_programa',
        'nbc_programa', 'cine_detallado_programa', 'lic', 'exposicion']
d = pd.read_parquet(D / 'SNIES_matriculados_2000_2023.parquet', columns=COLS)
d = d.rename(columns={'matriculados': 'graduados'})
todo = d
# matrícula anual = la del segundo semestre (la matrícula es un dato de cada semestre; sumar ambos la duplicaría)
d = d[d['semestre'] == 2]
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
                         'matriculados_programa_acreditado': g.loc[g['programa_acreditado_arm'] == 1, 'graduados'].sum(),
                         'prop_acreditado': g.loc[g['programa_acreditado_arm'] == 1, 'graduados'].sum() / g['graduados'].sum()})).reset_index()
# programa × año (sexos y semestres sumados), solo pregrado
llave = ['codigo_programa', 'programa_nombre', 'codigo_ies', 'ies_nombre', 'sector_arm', 'caracter_arm', 'nivel_formacion_arm',
         'id_nbc_programa', 'nbc_programa', 'cine_amplio_programa', 'cine_detallado_programa', 'depto_prog_arm', 'pdet_oferta',
         'grupo', 'lic', 'familia', 'exposicion']
pg = todo[todo['nivel_academico_arm'] == 'Pregrado'].copy()
for c in llave:
    pg[c] = pg[c].astype(object).fillna('')
pg['mujeres'] = pg['graduados'].where(pg['sexo_arm'] == 'Mujer', 0)
pg['mat_s1'] = pg['graduados'].where(pg['semestre'] == 1, 0)
pg['mat_s2'] = pg['graduados'].where(pg['semestre'] == 2, 0)
pg['mujeres_s2'] = pg['mujeres'].where(pg['semestre'] == 2, 0)
pa = pg.groupby(llave + ['anio'])[['mat_s1', 'mat_s2', 'mujeres_s2']].sum().reset_index()
pa['matricula_anual'] = pa['mat_s2'].where(pa['mat_s2'] > 0, pa['mat_s1'])
mod = pg.groupby(['codigo_programa', 'anio'])['modalidad_arm'].agg(lambda s: s.mode().iat[0]).rename('modalidad_anio')
acrp = pg.groupby(['codigo_programa', 'anio'])['programa_acreditado_arm'].max().rename('acreditado_anio')
pa = pa.merge(mod.reset_index(), on=['codigo_programa', 'anio']).merge(acrp.reset_index(), on=['codigo_programa', 'anio'])
pa = pa.sort_values(['codigo_programa', 'anio'])
val = pd.read_csv(D / 'matriculados_validacion.csv'); dic = pd.read_csv(D / 'matriculados_diccionario.csv')
leeme = pd.DataFrame({'contenido': [
    'BASE ÚNICA DE MATRICULADOS — SNIES 2000-2023',
    'Une los once archivos de matriculados del SNIES (391580 con 2000-2013; 391579, 391578, 391577, 391576, 391575, 401908, 406671, 411252, 416244 y 421539 con 2014 a 2023) en una sola: SNIES_matriculados_2000_2023 (.csv y .dta), 1.234.641 filas.',
    'Una fila = año × semestre × IES × programa × municipio de oferta × sexo, con los matriculados del semestre. La base completa supera el límite de filas de Excel: va en CSV y Stata.',
    'IMPORTANTE: la matrícula es un dato de cada semestre (las mismas personas aparecen en el 1 y en el 2). En este libro las hojas de resumen usan la matrícula del SEGUNDO semestre como dato anual; en Programa_anio_pregrado van s1, s2 y matricula_anual (s2, o s1 si el programa no reporta segundo semestre). Es una convención de este trabajo. En las hojas de resumen la columna de conteo se llama «graduados» solo por el código que la genera: corresponde a matriculados.',
    'El archivo 2000-2013 viene en formato ancho (Hombre/Mujer/Total por semestre): se pasó a formato largo y se verificó que Hombre + Mujer = Total en todas las filas. Sus códigos de NBC y área se recuperaron desde el nombre (98,9 % de las filas para NBC; 100 % para área).',
    'Limpieza: encabezados en filas distintas según el año; sexo, sector, carácter, nivel de formación, modalidad y departamentos (código DANE) unificados; 26 pares de filas idénticas salvo el conteo se sumaron; 2 filas con «SIN METODOLOGIA DEFINIDA» quedan como «Sin definir (así en la fuente)».',
    'Decimales: 57 filas de 2012-1 (4.579,6 estudiantes, unas pocas IES) traen matrícula con decimales en la fuente; se conservan y quedan marcadas con valor_fraccionario = 1.',
    'Nombres: 71 IES y 3.728 programas cambian de escritura entre años; programa_nombre e ies_nombre usan la más reciente. NBC y CINE del programa (los más recientes) permiten comparar todo el periodo; 2.184 programas no tienen NBC válido en ningún año.',
    'Cifras del SENA: el SNIES ajustó las de 2011-2013 y no las de años anteriores, lo que explica el salto del total nacional entre 2010 y 2011; no afecta a los programas universitarios.',
    'Acreditación del programa: solo desde 2021. Hasta 2015 el SNIES agrupa las especializaciones en «Especialización».',
    'Hojas: resúmenes (segundo semestre) por nivel, sexo, modalidad, sector, grupo del policy paper, licenciaturas por modalidad, familia y departamento, CINE, acreditación; Programa_anio_pregrado; Validacion; Diccionario.',
]})
hojas = [('LEEME', leeme), ('Nivel_formacion', r_nivel), ('Sexo', r_sexo), ('Modalidad_pregrado', r_modal),
         ('Sector_pregrado', r_sector), ('Grupos_policy_paper', r_grupo), ('Lic_modalidad', r_lic_modal),
         ('Lic_familia', r_lic_fam), ('Lic_departamento', r_lic_depto), ('CINE_universitario', r_cine),
         ('Acreditacion_2021_2023', acr), ('Programa_anio_pregrado', pa), ('Validacion', val), ('Diccionario', dic)]
out = B / 'datos' / 'SNIES_matriculados_2000_2023.xlsx'
import gc
del todo, pg; gc.collect()
with pd.ExcelWriter(out, engine='xlsxwriter', engine_kwargs={'options': {'constant_memory': True}}) as x:
    wbx = x.book
    enc = wbx.add_format({'font_name': 'Arial', 'bold': True, 'font_color': '#FFFFFF', 'bg_color': '#1F4E78',
                          'text_wrap': True, 'valign': 'vcenter', 'border': 1})
    cuerpo = wbx.add_format({'font_name': 'Arial', 'font_size': 10})
    ajuste = wbx.add_format({'font_name': 'Arial', 'font_size': 10, 'text_wrap': True, 'valign': 'top'})
    for n, df in hojas:
        ws = wbx.add_worksheet(n)
        ws.freeze_panes(1, 0)
        ws.set_column(0, max(len(df.columns) - 1, 0), 170 if n == 'LEEME' else 15, ajuste if n == 'LEEME' else cuerpo)
        for jx, c in enumerate(df.columns):
            ws.write(0, jx, str(c), enc)
        vals = df.astype(object).where(df.notna(), None).values.tolist()
        for ix, fila in enumerate(vals, start=1):
            for jx, v in enumerate(fila):
                if v is None:
                    continue
                if isinstance(v, float) and v != v:
                    continue
                ws.write(ix, jx, v)
        ws.autofilter(0, 0, len(df), max(len(df.columns) - 1, 0))
print([(n, len(df)) for n, df in hojas])
print(r_grupo.to_string()); print(acr.round(3).to_string()); print(r_lic_modal.to_string())
