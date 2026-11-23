# -*- coding: utf-8 -*-
"""
BASE ÚNICA DE INGRESO BASE DE COTIZACIÓN (IBC) — Observatorio Laboral para la Educación
=====================================================================================
Une las cuatro bases por programa (cortes 2020, 2021, 2022 y 2023) en una sola, limpia y armonizada,
y deja en una tabla larga aparte los dos anexos agregados (cortes 2022 y 2023), que no tienen detalle
por programa.

Una fila de la base única = año de corte × IES × programa × sexo × año de grado.
Columnas de conteo: total de cotizantes, cotizantes por rango armonizado (7 tramos comunes a los
cuatro cortes) y cotizantes por rango fino (17 tramos, solo cortes 2020 y 2021).

Entradas: descargas/ole/articles-{421351,421353,421354,425926}_recurso_1.xlsx (bases por programa)
          descargas/ole/articles-{421349,425928}_recurso_1.xlsx (anexos agregados)
          datos/bases_depuradas/03_programas.csv (atributos SNIES del programa, opcional)
Salidas:  datos/ibc/IBC_OLE_consolidado.csv / .dta / .parquet
          datos/ibc/IBC_OLE_anexos_agregados.csv
          datos/ibc/IBC_validacion.csv, datos/ibc/IBC_diccionario.csv
          datos/IBC_OLE_consolidado.xlsx
"""
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from python_calamine import CalamineWorkbook

from config import RAIZ as BASE  # raíz del proyecto (config.py)
sys.path.insert(0, str(BASE))
from depurar_ole import leer_base, limites, rango_armonizado, marca_clase, norm, BASES, ANEXOS, RUTA  # noqa: E402

OUT = BASE / 'datos' / 'ibc'
OUT.mkdir(parents=True, exist_ok=True)
VALID = []

ARM = ['01. 1 SMMLV', '02. Más de 1 y hasta 1,5', '03. Más de 1,5 y hasta 2,5', '04. Más de 2,5 y hasta 4',
       '05. Más de 4 y hasta 6', '06. Más de 6 y hasta 9', '07. Más de 9']
COL_ARM = ['r01_1smmlv', 'r02_1a1_5', 'r03_1_5a2_5', 'r04_2_5a4', 'r05_4a6', 'r06_6a9', 'r07_mas9']
MARCA_ARM = dict(zip(COL_ARM, [1.0, 1.25, 2.0, 3.25, 5.0, 7.5, 9.5]))
FINOS = [(None, 1), (1, 1.5), (1.5, 2), (2, 2.5), (2.5, 3), (3, 3.5), (3.5, 4), (4, 4.5), (4.5, 5), (5, 6), (6, 7),
         (7, 8), (8, 9), (9, 11), (11, 13), (13, 15), (15, None)]


def col_fino(li, ls):
    f = lambda x: str(x).replace('.0', '').replace('.', '_')
    li = None if li is None or li != li else li
    ls = None if ls is None or ls != ls else ls
    if li is None:
        return 'f01_1smmlv'
    if ls is None:
        return f'f17_mas{f(li)}'
    return f'f{FINOS.index((li, ls)) + 1:02d}_{f(li)}a{f(ls)}'


def nivel_formacion(s):
    s = norm(s)
    if 'especializacion' in s:
        return 'Especialización médico-quirúrgica' if 'medico' in s else 'Especialización'
    for k, v in [('universitari', 'Universitario'), ('tecnologic', 'Tecnológico'), ('tecnica profesional', 'Técnico profesional'), ('tecnico profesional', 'Técnico profesional'),
                 ('maestria', 'Maestría'), ('doctorado', 'Doctorado')]:
        if k in s:
            return v
    return None


def validar(tema, detalle, valor, ok=None):
    VALID.append({'tema': tema, 'detalle': detalle, 'valor': valor, 'resultado': '' if ok is None else ('OK' if ok else 'REVISAR')})
    print(f'[{tema}] {detalle}: {valor} {"" if ok is None else ("OK" if ok else "REVISAR")}', flush=True)


# --------------------------------------------------------------------------
# 1. Bases por programa
# --------------------------------------------------------------------------
def bases_programa():
    inter = BASE / 'datos' / 'intermedio' / 'ole_programas.parquet'
    if inter.exists():
        o = pd.read_parquet(inter)
    else:
        o = pd.concat([leer_base(n, c)[0] for n, c in BASES.items()], ignore_index=True)
    totales_fuente = o.groupby('corte')['cotizantes'].sum()
    for c, v in totales_fuente.items():
        validar('lectura', f'cotizantes leídos corte {c}', f'{v:,.0f}')
    # limpieza de etiquetas
    o['nivel_formacion_arm'] = o['nivel_formacion'].map({k: nivel_formacion(k) for k in o['nivel_formacion'].unique()})
    o['nivel_academico_arm'] = o['nivel_academico'].map(lambda s: 'Pregrado' if norm(s) == 'pregrado' else 'Posgrado')
    o['sector_arm'] = o['sector_ies'].map(lambda s: 'Oficial' if norm(s).startswith('oficial') else 'Privada')
    validar('limpieza', 'filas sin nivel de formación armonizado', int(o['nivel_formacion_arm'].isna().sum()), o['nivel_formacion_arm'].notna().all())
    validar('limpieza', 'filas sin rango armonizado', int((o['rango_armonizado'] == 'Sin armonizar').sum()), (o['rango_armonizado'] != 'Sin armonizar').all())
    validar('limpieza', 'filas con cotizantes ≤ 0 o vacíos', int((o['cotizantes'] <= 0).sum() + o['cotizantes'].isna().sum()), True)
    llave = ['corte', 'codigo_ies', 'codigo_programa', 'sexo', 'anio_grado', 'rango_ibc']
    dup = int(o.duplicated(llave).sum())
    validar('limpieza', 'filas duplicadas en la llave corte-IES-programa-sexo-año-rango', dup, dup == 0)
    # nombres: el más reciente para cada código (el OLE escribe la misma IES de varias formas)
    o = o.sort_values('corte')
    for cod, nom in [('codigo_ies', 'ies'), ('codigo_programa', 'programa'), ('id_area', 'area')]:
        n = o.groupby(cod)[nom].nunique()
        validar('limpieza', f'códigos de {nom} con más de una escritura (se usa la del corte más reciente)', int((n > 1).sum()))
        o[nom] = o[cod].map(o.groupby(cod)[nom].last())
    # columnas de rango
    o['col_arm'] = o['rango_armonizado'].map(dict(zip(ARM, COL_ARM)))
    o['col_fino'] = [col_fino(a, b) if c in (2020, 2021) else None for a, b, c in zip(o['ibc_li'], o['ibc_ls'], o['corte'])]
    return o, totales_fuente


def a_ancho(o):
    llave = ['corte', 'codigo_ies', 'codigo_programa', 'sexo', 'anio_grado']
    atr = o.groupby(llave, sort=False)[['ies', 'sector_arm', 'programa', 'id_nivel_academico', 'nivel_academico_arm',
                                        'id_nivel_formacion', 'nivel_formacion_arm', 'id_area', 'area']].first()
    arm = o.pivot_table(index=llave, columns='col_arm', values='cotizantes', aggfunc='sum', fill_value=0)
    arm = arm.reindex(columns=COL_ARM, fill_value=0)
    fin = o[o['col_fino'].notna()].pivot_table(index=llave, columns='col_fino', values='cotizantes', aggfunc='sum', fill_value=0)
    fin = fin[sorted(fin.columns)]
    w = atr.join(arm).join(fin).reset_index()
    finas = list(fin.columns)
    w.loc[w['corte'].isin([2020, 2021]), finas] = w.loc[w['corte'].isin([2020, 2021]), finas].fillna(0)
    w['cotizantes'] = w[COL_ARM].sum(axis=1)
    w['anio_vinculacion'] = w['corte']
    w['lag'] = (w['corte'] - w['anio_grado']).astype(int)
    w['recien_graduado'] = (w['lag'] == 1).astype(int)
    w['ibc_medio_arm'] = sum(w[c] * m for c, m in MARCA_ARM.items()) / w['cotizantes']
    marcas_f = {c: marca_clase(*FINOS[int(c[1:3]) - 1]) for c in finas}
    w['ibc_medio_fino'] = np.where(w['corte'].isin([2020, 2021]),
                                   sum(w[c].fillna(0) * m for c, m in marcas_f.items()) / w['cotizantes'], np.nan)
    w['prop_mas_1smmlv'] = w[COL_ARM[1:]].sum(axis=1) / w['cotizantes']
    w['prop_mas_1_5smmlv'] = w[COL_ARM[2:]].sum(axis=1) / w['cotizantes']
    w['prop_mas_2_5smmlv'] = w[COL_ARM[3:]].sum(axis=1) / w['cotizantes']
    w['prop_mas_4smmlv'] = w[COL_ARM[4:]].sum(axis=1) / w['cotizantes']
    return w, finas


def enriquecer(w):
    ruta = BASE / 'datos' / 'bases_depuradas' / '03_programas.csv'
    if not ruta.exists():
        w['en_snies'] = np.nan
        return w
    p = pd.read_csv(ruta, dtype=str)
    cols = ['codigo_programa', 'id_nbc', 'nbc', 'id_cine_amplio', 'cine_amplio', 'id_cine_detallado', 'cine_detallado',
            'modalidad_arm', 'cod_depto_prog', 'depto_prog_arm', 'cod_mpio_prog', 'mpio_prog', 'pdet', 'grupo', 'lic',
            'familia', 'par_condicional', 'exposicion']
    p = p[cols].rename(columns={'modalidad_arm': 'modalidad_snies', 'cod_depto_prog': 'cod_depto_oferta',
                                'depto_prog_arm': 'depto_oferta', 'cod_mpio_prog': 'cod_mpio_oferta', 'mpio_prog': 'mpio_oferta'})
    w = w.merge(p, on='codigo_programa', how='left')
    w['en_snies'] = w['id_nbc'].notna() | w['grupo'].notna()
    w['en_snies'] = w['en_snies'].astype(int)
    for c in ['pdet', 'lic', 'par_condicional']:
        w[c] = pd.to_numeric(w[c], errors='coerce')
    return w


# --------------------------------------------------------------------------
# 2. Anexos agregados: todas las hojas «IBC ...» en una tabla larga
# --------------------------------------------------------------------------
def anexos():
    filas = []
    for num, corte in ANEXOS.items():
        ruta = next(RUTA.glob(f'articles-{num}_recurso*.xlsx'))
        wb = CalamineWorkbook.from_path(str(ruta))
        for hoja in [h for h in wb.sheet_names if norm(h).startswith('ibc')]:
            r = wb.get_sheet_by_name(hoja).to_python()
            tabla = next((str(x[0]).strip() for x in r if norm(x[0]).startswith('segun')), hoja)
            i = 0
            while i < len(r):
                f = r[i]
                if norm(f[0]) == 'rango salarial':
                    bloque = str(r[i - 1][0]).replace('Nivel de formación', '').strip() or None
                    fin = next((j for j in range(1, len(f)) if norm(f[j]) == 'rango salarial'), len(f))
                    sub = r[i + 1]
                    tiene_sub = sub[0] in ('', None) and any(isinstance(x, str) and x.strip() for x in sub[1:fin])
                    mapa, enc = {}, None
                    for j in range(1, fin):
                        if f[j] not in ('', None):
                            enc = str(f[j]).strip()
                        cat = str(sub[j]).strip() if tiene_sub and sub[j] not in ('', None) else None
                        if enc is not None:
                            mapa[j] = (enc, cat)
                    k = i + (2 if tiene_sub else 1)
                    while k < len(r) and norm(r[k][0]) and norm(r[k][0]) != 'total':
                        et = str(r[k][0]).strip()
                        if 'smmlv' not in norm(et):     # filas «MEDIANA»/totales: no son rangos
                            k += 1
                            continue
                        li, ls = limites(et)
                        for j, (enc, cat) in mapa.items():
                            v = r[k][j]
                            if not isinstance(v, (int, float)) or isinstance(v, bool):
                                continue
                            m = re.search(r'graduados en (\d{4})', norm(enc))
                            anio = int(m.group(1)) if m else None
                            periodo = cat if (m is None and cat and re.match(r'\d{4}-\d{4}', cat)) else None
                            filas.append({'archivo': num, 'corte_anexo': corte, 'hoja': hoja.strip(), 'desagregacion': tabla,
                                          'bloque': bloque, 'categoria': None if periodo else cat,
                                          'anio_grado': anio, 'periodo_grado': periodo,
                                          'anio_vinculacion': anio + 1 if anio else None, 'rango_ibc': et,
                                          'rango_armonizado': rango_armonizado(li, ls), 'cotizantes': v})
                        k += 1
                    i = k
                i += 1
    a = pd.DataFrame(filas)
    a['nivel'] = a['bloque'].str.replace(r'^de ', '', regex=True).str.strip()
    a['nivel'] = a['nivel'].replace({'Especializaciones': 'Especialización',
                                     'Especializaciones Médico Quirúrgicas': 'Especialización médico-quirúrgica'})
    a['categoria'] = a['categoria'].replace({'OFICIAL': 'Oficial', 'PRIVADO': 'Privada', 'FEMENINO': 'Mujer',
                                             'MASCULINO': 'Hombre'})
    dim = {'ibc nivel academico - sector': 'Sector', 'ibc nivel academico - sexo': 'Sexo',
           'ibc nivel formacion': 'Ninguna', 'ibc nivel formacion - cine': 'CINE campo amplio',
           'ibc nivel formacion - sexo': 'Sexo', 'ibc periodo - nivel formacion': 'Periodo de graduación'}
    a['dimension'] = a['hoja'].map(lambda h: dim.get(norm(h), h))
    a = a[['archivo', 'corte_anexo', 'hoja', 'desagregacion', 'nivel', 'dimension', 'categoria', 'anio_grado',
           'periodo_grado', 'anio_vinculacion', 'rango_ibc', 'rango_armonizado', 'cotizantes']]
    return a


def diccionario(finas):
    d = [('corte / anio_vinculacion', 'Año en que se observa la cotización (año de corte de la base del OLE).'),
         ('codigo_ies / ies', 'Código y nombre de la IES (nombre del corte más reciente).'),
         ('sector_arm', 'Oficial / Privada.'),
         ('codigo_programa / programa', 'Código SNIES y nombre del programa. Llave para unir con el SNIES.'),
         ('nivel_academico_arm / nivel_formacion_arm', 'Pregrado o Posgrado; Universitario, Tecnológico, Técnico profesional, Especialización, Especialización médico-quirúrgica, Maestría, Doctorado.'),
         ('id_area / area', 'Área de conocimiento del SNIES.'),
         ('sexo', 'Hombre / Mujer.'),
         ('anio_grado / lag / recien_graduado', 'Año de grado; años transcurridos entre el grado y el corte; 1 si lag = 1.'),
         ('cotizantes', 'Graduados que cotizan como dependientes en el año de corte (columna GRADUADOS del OLE), en su máximo nivel de formación.'),
         ('r01 … r07', 'Cotizantes por rango armonizado: 1 SMMLV; >1-1,5; >1,5-2,5; >2,5-4; >4-6; >6-9; >9 SMMLV. Comparables en los cuatro cortes.'),
         ('f01 … f17', 'Cotizantes por rango fino del OLE (17 tramos). Solo cortes 2020 y 2021; vacío en 2022 y 2023.'),
         ('ibc_medio_arm', 'IBC medio en SMMLV con los puntos medios de los tramos armonizados (1; 1,25; 2; 3,25; 5; 7,5; 9,5). El 9,5 del tramo abierto es un supuesto.'),
         ('ibc_medio_fino', 'IBC medio con los tramos finos (cortes 2020-2021); tramo abierto «más de 15» = 15,5.'),
         ('prop_mas_1smmlv … prop_mas_4smmlv', 'Proporción de cotizantes con IBC por encima de 1; 1,5; 2,5 y 4 SMMLV.'),
         ('id_nbc … exposicion', 'Atributos del programa tomados del SNIES depurado (NBC, CINE, modalidad, departamento y municipio de oferta, PDET, grupo del policy paper, familia, exposición).'),
         ('en_snies', '1 si el código del programa se encontró en las bases del SNIES.')]
    return pd.DataFrame(d, columns=['variable', 'definicion'])


def main():
    o, tot = bases_programa()
    w, finas = a_ancho(o)
    del o
    w = enriquecer(w)
    # validaciones de cuadre
    for c, v in w.groupby('corte')['cotizantes'].sum().items():
        validar('cuadre', f'cotizantes en la base única = fuente, corte {c}', f'{v:,.0f}', abs(v - tot[c]) < 0.5)
    for c in (2020, 2021):
        x = w[w['corte'] == c]
        validar('cuadre', f'suma de rangos finos = suma de rangos armonizados, corte {c}',
                f'{x[finas].sum().sum():,.0f}', abs(x[finas].sum().sum() - x['cotizantes'].sum()) < 0.5)
    validar('cobertura', 'programas (códigos) en la base única', w['codigo_programa'].nunique())
    sin = w.loc[w['en_snies'] == 0, 'codigo_programa'].nunique()
    validar('cobertura', 'programas sin correspondencia en el SNIES depurado', sin)
    an = anexos()
    # contraste con el anexo: recién graduados universitarios por año de vinculación
    ref = an[an['dimension'] == 'Ninguna']
    for corte in sorted(an['corte_anexo'].unique()):
        r = ref[(ref['corte_anexo'] == corte)]
        for (niv, anio), g in r.groupby(['nivel', 'anio_grado']):
            base = w[(w['corte'] == anio + 1) & (w['lag'] == 1) &
                     (w['nivel_formacion_arm'] == nivel_formacion(niv))]['cotizantes'].sum()
            if base > 0:
                validar('contraste anexo', f'{niv}, graduados {anio} vinculados {anio + 1}: anexo corte {corte} vs base',
                        f'{g["cotizantes"].sum():,.0f} vs {base:,.0f} ({base / g["cotizantes"].sum() - 1:+.1%})')
    orden = ['corte', 'anio_vinculacion', 'anio_grado', 'lag', 'recien_graduado', 'codigo_ies', 'ies', 'sector_arm',
             'codigo_programa', 'programa', 'id_nivel_academico', 'nivel_academico_arm', 'id_nivel_formacion',
             'nivel_formacion_arm', 'id_area', 'area', 'sexo', 'cotizantes'] + COL_ARM + finas + \
            ['ibc_medio_arm', 'ibc_medio_fino', 'prop_mas_1smmlv', 'prop_mas_1_5smmlv', 'prop_mas_2_5smmlv', 'prop_mas_4smmlv',
             'en_snies', 'id_nbc', 'nbc', 'id_cine_amplio', 'cine_amplio', 'id_cine_detallado', 'cine_detallado',
             'modalidad_snies', 'cod_depto_oferta', 'depto_oferta', 'cod_mpio_oferta', 'mpio_oferta', 'pdet', 'grupo',
             'lic', 'familia', 'par_condicional', 'exposicion']
    w = w[orden].sort_values(['corte', 'codigo_ies', 'codigo_programa', 'anio_grado', 'sexo']).reset_index(drop=True)
    w.to_parquet(OUT / 'IBC_OLE_consolidado.parquet', index=False)
    w.to_csv(OUT / 'IBC_OLE_consolidado.csv', index=False, encoding='utf-8')
    an.to_csv(OUT / 'IBC_OLE_anexos_agregados.csv', index=False, encoding='utf-8')
    pd.DataFrame(VALID).to_csv(OUT / 'IBC_validacion.csv', index=False, encoding='utf-8')
    diccionario(finas).to_csv(OUT / 'IBC_diccionario.csv', index=False, encoding='utf-8')
    print('filas base única', len(w), 'anexos', len(an))


def escribir_dta():
    w = pd.read_parquet(OUT / 'IBC_OLE_consolidado.parquet')
    for c in w.columns:
        if not pd.api.types.is_numeric_dtype(w[c]):
            w[c] = w[c].fillna('').astype(str)
    w.to_stata(OUT / 'IBC_OLE_consolidado.dta', write_index=False, version=118, convert_strl=['programa', 'ies', 'cine_detallado', 'nbc'])


if __name__ == '__main__':
    if '--dta' in sys.argv:
        escribir_dta()
    else:
        main()
