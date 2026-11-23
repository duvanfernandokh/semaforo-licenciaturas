# -*- coding: utf-8 -*-
"""
PASO 3. Consolidación y armonización: produce las bases depuradas del policy paper.

Entradas: datos/intermedio/*.parquet (depurar_snies.py y depurar_ole.py)
Salidas (datos/bases_depuradas/):
  01_snies_largo.csv            programa × año × semestre × sexo × población (conteos)
  02_programa_anio_atributos.csv atributos armonizados de cada programa en cada año
  03_programas.csv              una fila por programa: atributos, grupo, familia, exposición, acreditación
  04_panel_oferta.csv           programa × año 2010-2023: primer curso, matrícula, graduados, activo, cierre
  05_ole_ibc_largo.csv          cotizantes por programa × corte × año de grado × rango IBC (armonizado)
  06_ole_anexo_cine.csv         anexos agregados del OLE: nivel de formación × CINE campo amplio × rango IBC
  07_panel_insercion.csv        programa × cohorte de graduación 2018-2022 (vinculación y salario de enganche)
  control_calidad.csv, diccionario_datos.csv
"""
import re
import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd

from config import RAIZ as BASE  # raíz del proyecto (config.py)
INTER = BASE / 'datos' / 'intermedio'
OUT = BASE / 'datos' / 'bases_depuradas'
OUT.mkdir(parents=True, exist_ok=True)
CONTROL = []

DEPTOS = {'05': 'Antioquia', '08': 'Atlántico', '11': 'Bogotá D.C.', '13': 'Bolívar', '15': 'Boyacá',
          '17': 'Caldas', '18': 'Caquetá', '19': 'Cauca', '20': 'Cesar', '23': 'Córdoba', '25': 'Cundinamarca',
          '27': 'Chocó', '41': 'Huila', '44': 'La Guajira', '47': 'Magdalena', '50': 'Meta', '52': 'Nariño',
          '54': 'Norte de Santander', '63': 'Quindío', '66': 'Risaralda', '68': 'Santander', '70': 'Sucre',
          '73': 'Tolima', '76': 'Valle del Cauca', '81': 'Arauca', '85': 'Casanare', '86': 'Putumayo',
          '88': 'San Andrés y Providencia', '91': 'Amazonas', '94': 'Guainía', '95': 'Guaviare', '97': 'Vaupés',
          '99': 'Vichada'}
# 19 departamentos de los considerandos del Decreto Ley 892 de 2017 (códigos DANE)
PDET = {'05', '81', '13', '19', '20', '27', '18', '23', '95', '41', '44', '47', '50', '52', '54', '86', '70', '73', '76'}

# Pares disciplinares por NBC (Anexo 2, Tabla A6); 558 es condicional (se marca aparte)
NBC_PARES = {'937': 'Matematicas', '934': 'Ciencias naturales', '939': 'Ciencias naturales', '935': 'Ciencias naturales',
             '564': 'Lenguas', '562': 'Ciencias sociales', '568': 'Filosofia', '24': 'Artes', '25': 'Artes',
             '28': 'Artes', '558': 'Educacion fisica'}
NBC_CONDICIONAL = {'558'}
NBC_ADMIN = '69'
NBC_EDUCACION = '313'
# Familia de la licenciatura por palabras clave del nombre (el orden importa: «educación física» antes que «física»)
FAMILIAS_LIC = [
    ('Educacion fisica', ['educacion fisica', 'deporte', 'recreacion']),
    ('Matematicas', ['matematic']),
    ('Ciencias naturales', ['ciencias naturales', 'biolog', 'quimic', 'fisica']),
    ('Lenguas', ['lengua', 'idioma', 'ingles', 'espanol', 'literatura', 'humanidades', 'bilingu', 'frances']),
    ('Ciencias sociales', ['ciencias sociales', 'histori', 'geograf']),
    ('Filosofia', ['filosof']),
    ('Artes', ['artistic', 'musica', 'artes', 'danza', 'teatro', 'escenic']),
]
MARCA_ARM = {'01. 1 SMMLV': 1.0, '02. Más de 1 y hasta 1,5': 1.25, '03. Más de 1,5 y hasta 2,5': 2.0,
             '04. Más de 2,5 y hasta 4': 3.25, '05. Más de 4 y hasta 6': 5.0, '06. Más de 6 y hasta 9': 7.5,
             '07. Más de 9': 9.5}
MIN_GRADUADOS = 10


def norm(s):
    if s is None or (isinstance(s, float) and np.isnan(s)):
        return ''
    s = unicodedata.normalize('NFKD', str(s))
    s = ''.join(c for c in s if not unicodedata.combining(c))
    return re.sub(r'\s+', ' ', s).strip().lower()


def mapa(serie, f):
    """aplica f a los valores únicos (rápido en millones de filas)"""
    u = pd.Series(serie.dropna().unique())
    return serie.map(dict(zip(u, u.map(f))))


def sexo(s):
    s = norm(s)
    return 'Hombre' if s in ('hombre', 'masculino') else 'Mujer' if s in ('mujer', 'femenino') else \
        ('Otro / no informa' if s else None)


def sector(s):
    s = norm(s)
    return 'Oficial' if s.startswith('oficial') else 'Privada' if s.startswith('privad') else None


def nivel_formacion(s):
    s = norm(s)
    if 'especializacion' in s:
        return 'Especialización médico-quirúrgica' if 'medico' in s else 'Especialización'
    if 'universitari' in s:
        return 'Universitario'
    if s.startswith('tecnologic'):
        return 'Tecnológico'
    if 'tecnica profesional' in s:
        return 'Técnico profesional'
    if 'maestria' in s:
        return 'Maestría'
    if 'doctorado' in s:
        return 'Doctorado'
    return None


def modalidad(s):
    s = norm(s)
    if not s or 'sin metodologia' in s:
        return None
    if '-' in s or 'dual' in s:
        return 'Combinada o dual'
    if s == 'presencial':
        return 'Presencial'
    if 'virtual' in s:
        return 'Virtual'
    if 'distancia' in s:
        return 'Distancia'
    return 'Otra'


def si_no(s):
    s = norm(s)
    return 1 if s in ('s', 'si') else 0 if s in ('n', 'no') else np.nan


def familia_lic(nombre):
    n = norm(nombre)
    for fam, claves in FAMILIAS_LIC:
        if any(k in n for k in claves):
            return fam
    return 'Sin par'


def moda(s):
    s = s.dropna()
    return s.value_counts().index[0] if len(s) else None


def control(paso, detalle, valor):
    CONTROL.append({'paso': paso, 'detalle': detalle, 'valor': valor})
    print(f'[{paso}] {detalle}: {valor}')


# --------------------------------------------------------------------------
# 1. SNIES largo armonizado
# --------------------------------------------------------------------------
def snies_largo():
    partes = [pd.read_parquet(f) for f in sorted(INTER.glob('snies_*.parquet'))]
    d = pd.concat(partes, ignore_index=True)
    falta = int(d['anio'].isna().sum())
    d['anio'] = d['anio'].fillna(d.groupby('archivo')['anio'].transform(lambda x: x.mode()[0])).astype(int)
    control('snies', 'filas sin año (se asigna la vigencia del archivo)', falta)
    d['semestre'] = d['semestre'].astype('Int64')
    d['sexo_arm'] = mapa(d['sexo'], sexo)
    falta = d['sexo_arm'].isna()
    d.loc[falta, 'sexo_arm'] = d.loc[falta, 'id_sexo'].map({'1': 'Hombre', '2': 'Mujer'})
    d['sector_arm'] = mapa(d['sector_ies'], sector)
    d['nivel_formacion_arm'] = mapa(d['nivel_formacion'], nivel_formacion)
    d['nivel_academico_arm'] = np.where(d['nivel_formacion_arm'].isin(['Universitario', 'Tecnológico', 'Técnico profesional']),
                                        'Pregrado', np.where(d['nivel_formacion_arm'].notna(), 'Posgrado', None))
    d['modalidad_arm'] = mapa(d['modalidad_snies'], modalidad)
    d['programa_acreditado_arm'] = mapa(d['programa_acreditado'], si_no)
    d['ies_acreditada_arm'] = mapa(d['ies_acreditada'], si_no)
    for c, n in [('cod_depto_prog', 2), ('cod_depto_ies', 2), ('cod_mpio_prog', 5), ('cod_mpio_ies', 5)]:
        d[c] = mapa(d[c], lambda v: str(int(float(v))).zfill(n) if re.fullmatch(r'\d+(\.0)?', str(v)) else None)
    d['depto_prog_arm'] = d['cod_depto_prog'].map(DEPTOS)
    control('snies', 'filas del formato largo', len(d))
    control('snies', 'filas sin sexo armonizado', int(d['sexo_arm'].isna().sum()))
    control('snies', 'filas sin departamento de oferta reconocido', int(d['depto_prog_arm'].isna().sum()))
    control('snies', 'filas sin modalidad armonizada', int(d['modalidad_arm'].isna().sum()))
    return d


# --------------------------------------------------------------------------
# 2. Atributos por programa y año, y tabla de programas
# --------------------------------------------------------------------------
ATR = ['programa', 'codigo_ies', 'ies', 'sector_arm', 'caracter_ies', 'nivel_formacion_arm', 'nivel_academico_arm',
       'modalidad_arm', 'modalidad_snies', 'id_area', 'area', 'id_nbc', 'nbc', 'id_cine_amplio', 'cine_amplio',
       'id_cine_especifico', 'cine_especifico', 'id_cine_detallado', 'cine_detallado', 'cod_depto_prog',
       'depto_prog_arm', 'cod_mpio_prog', 'mpio_prog']


def atributos_anio(d):
    prioridad = {'matriculados': 0, 'primer_curso': 1, 'graduados': 2}
    x = d[['codigo_programa', 'anio', 'poblacion', 'valor', 'programa_acreditado_arm', 'ies_acreditada_arm'] + ATR].copy()
    x['_p'] = x['poblacion'].map(prioridad)
    x = x.sort_values(['codigo_programa', 'anio', '_p', 'valor'], ascending=[True, True, True, False])
    a = x.groupby(['codigo_programa', 'anio'], sort=False)[ATR].first().reset_index()
    acr = x.groupby(['codigo_programa', 'anio'])[['programa_acreditado_arm', 'ies_acreditada_arm']].max().reset_index()
    a = a.merge(acr, on=['codigo_programa', 'anio'], how='left')
    n_mpio = x.groupby(['codigo_programa', 'anio'])['cod_mpio_prog'].nunique()
    control('atributos', 'programa-año con más de un municipio de oferta', int((n_mpio > 1).sum()))
    return a


def tabla_programas(a, d):
    a = a.sort_values(['codigo_programa', 'anio'])
    ult = a.groupby('codigo_programa').last().reset_index()   # último valor no vacío de cada atributo
    # NBC: el último distinto de «sin clasificar / sin información»
    v = a[~a['id_nbc'].fillna('0').isin(['0', 'Sin clasificar']) & ~a['id_nbc'].fillna('0').str.startswith('-')]
    nbc = v.groupby('codigo_programa')[['id_nbc', 'nbc']].last()
    ult = ult.drop(columns=['id_nbc', 'nbc']).merge(nbc, on='codigo_programa', how='left')
    # rango de años por población
    r = d.groupby(['codigo_programa', 'poblacion'])['anio'].agg(['min', 'max']).unstack()
    r.columns = [f'{p}_{m}' for m, p in r.columns]
    r = r.rename(columns=lambda c: c.replace('_min', '_primer_anio').replace('_max', '_ultimo_anio'))
    ult = ult.merge(r.reset_index(), on='codigo_programa', how='left')
    # acreditación por año (dato disponible en las bases de 2021-2023)
    acr = a[a['anio'] >= 2021].pivot_table(index='codigo_programa', columns='anio', values='programa_acreditado_arm',
                                         aggfunc='max')
    acr.columns = [f'acreditado_{int(c)}' for c in acr.columns]
    ult = ult.drop(columns=['programa_acreditado_arm', 'ies_acreditada_arm', 'anio']).merge(
        acr.reset_index(), on='codigo_programa', how='left')
    # clasificación
    nom = ult['programa'].map(norm)
    univ = ult['nivel_formacion_arm'] == 'Universitario'
    ult['lic'] = (nom.str.contains('licenciatura') & univ).astype(int)
    educ = (ult['id_nbc'] == NBC_EDUCACION) | (ult['cine_amplio'].map(norm) == 'educacion')
    ult['grupo'] = 'otro'
    ult.loc[univ & (ult['id_nbc'] == NBC_ADMIN), 'grupo'] = 'administracion'
    ult.loc[univ & ult['id_nbc'].isin(NBC_PARES) & ~educ, 'grupo'] = 'par'
    ult.loc[univ & educ & (ult['lic'] == 0), 'grupo'] = 'educacion_no_licenciatura'   # excluidos
    ult.loc[ult['lic'] == 1, 'grupo'] = 'licenciatura'
    ult['familia'] = None
    ult.loc[ult['grupo'] == 'par', 'familia'] = ult.loc[ult['grupo'] == 'par', 'id_nbc'].map(NBC_PARES)
    ult.loc[ult['lic'] == 1, 'familia'] = ult.loc[ult['lic'] == 1, 'programa'].map(familia_lic)
    ult['par_condicional'] = ((ult['grupo'] == 'par') & ult['id_nbc'].isin(NBC_CONDICIONAL)).astype(int)
    ult['lic_fuera_nbc_educacion'] = ((ult['lic'] == 1) & (ult['id_nbc'] != NBC_EDUCACION)).astype(int)
    ult['oficial'] = (ult['sector_arm'] == 'Oficial').astype(int)
    ult['pdet'] = ult['cod_depto_prog'].isin(PDET).astype(int)
    # exposición (Anexo 2, Paso 11): años con graduados entre 2001 y 2014
    g = d[(d['poblacion'] == 'graduados') & (d['anio'] <= 2014)]
    coh = g.groupby('codigo_programa')['anio'].nunique()
    ult['cohortes_graduados_2001_2014'] = ult['codigo_programa'].map(coh).fillna(0).astype(int)
    lic = ult['lic'] == 1
    ult['exposicion'] = None
    ult.loc[lic & (ult['cohortes_graduados_2001_2014'] < 4), 'exposicion'] = 'E3'
    ult.loc[lic & (ult['cohortes_graduados_2001_2014'] >= 4) & (ult['pdet'] == 1), 'exposicion'] = 'E2'
    ult.loc[lic & (ult['cohortes_graduados_2001_2014'] >= 4) & (ult['pdet'] == 0), 'exposicion'] = 'E1'
    for k, v in ult['grupo'].value_counts().items():
        control('programas', f'grupo {k}', int(v))
    for k, v in ult.loc[lic, 'familia'].value_counts().items():
        control('programas', f'licenciaturas familia {k}', int(v))
    for k, v in ult.loc[lic, 'exposicion'].value_counts().items():
        control('programas', f'licenciaturas exposición {k}', int(v))
    control('programas', 'licenciaturas fuera del NBC de Educación (revisión manual)', int(ult['lic_fuera_nbc_educacion'].sum()))
    return ult


# --------------------------------------------------------------------------
# 3. Panel de oferta programa × año
# --------------------------------------------------------------------------
def panel_oferta(d, a, prog):
    x = d[d['anio'] >= 2010]
    t = x.pivot_table(index=['codigo_programa', 'anio'], columns='poblacion', values='valor', aggfunc='sum',
                      fill_value=0)
    mat = x[x['poblacion'] == 'matriculados'].pivot_table(index=['codigo_programa', 'anio'], columns='semestre',
                                                          values='valor', aggfunc='sum', fill_value=0)
    mat.columns = [f'matriculados_s{int(c)}' for c in mat.columns]
    muj = x[x['sexo_arm'] == 'Mujer'].pivot_table(index=['codigo_programa', 'anio'], columns='poblacion',
                                                  values='valor', aggfunc='sum', fill_value=0)
    muj.columns = [f'{c}_mujeres' for c in muj.columns]
    t = t.rename(columns={'matriculados': 'matriculados_suma_semestres'}).join(mat).join(muj).fillna(0).reset_index()
    t['matriculados'] = np.where(t['matriculados_s2'] > 0, t['matriculados_s2'], t['matriculados_s1'])
    t = t.merge(a[['codigo_programa', 'anio', 'modalidad_arm', 'cod_depto_prog', 'depto_prog_arm', 'sector_arm',
                   'programa_acreditado_arm']], on=['codigo_programa', 'anio'], how='left')
    t = t.rename(columns={'modalidad_arm': 'modalidad_anio', 'cod_depto_prog': 'cod_depto_anio',
                          'depto_prog_arm': 'depto_anio', 'sector_arm': 'sector_anio',
                          'programa_acreditado_arm': 'acreditado_anio'})
    fijos = ['codigo_programa', 'programa', 'codigo_ies', 'ies', 'nivel_formacion_arm', 'id_nbc', 'nbc', 'cine_amplio',
             'grupo', 'familia', 'lic', 'par_condicional', 'oficial', 'modalidad_arm', 'cod_depto_prog',
             'depto_prog_arm', 'pdet', 'exposicion']
    t = t.merge(prog[fijos], on='codigo_programa', how='left')
    t = t.sort_values(['codigo_programa', 'anio']).reset_index(drop=True)
    t['activo'] = ((t['primer_curso'] > 0) | (t['matriculados'] > 0)).astype(int)
    # cierre: dos años consecutivos sin primer curso después de haberlo tenido (desde 2013)
    t13 = t['anio'] >= 2013
    sin = ((t['primer_curso'] == 0) & t13).astype(int)
    prev = sin.groupby(t['codigo_programa']).shift(1).fillna(0)
    tuvo = ((t['primer_curso'] > 0) & t13).groupby(t['codigo_programa']).cummax()
    t['cierre'] = ((sin == 1) & (prev == 1) & tuvo).astype(int)
    t['cierre'] = t.groupby('codigo_programa')['cierre'].cummax()
    t['etapa'] = pd.cut(t['anio'], [2009, 2015, 2017, 2019, 2023],
                        labels=['E0 antes jun-2015', 'E1 2015-2017', 'E2 2017-2019', 'E3 2019-2023']).astype(str)
    control('panel_oferta', 'filas programa-año', len(t))
    control('panel_oferta', 'programas con cierre (2 años sin primer curso)', int(t.groupby('codigo_programa')['cierre'].max().sum()))
    return t


# --------------------------------------------------------------------------
# 4. Observatorio Laboral
# --------------------------------------------------------------------------
def ole():
    o = pd.read_parquet(INTER / 'ole_programas.parquet')
    o['nivel_formacion_arm'] = mapa(o['nivel_formacion'], nivel_formacion)
    o['sector_arm'] = mapa(o['sector_ies'], sector)
    o['marca_armonizada_smmlv'] = o['rango_armonizado'].map(MARCA_ARM)
    control('ole', 'filas de las bases por programa (cortes 2020-2023)', len(o))
    control('ole', 'filas con rango IBC sin armonizar', int((o['rango_armonizado'] == 'Sin armonizar').sum()))
    an = pd.read_parquet(INTER / 'ole_anexo_cine.parquet')
    return o, an


def panel_insercion(d, o, prog, oferta):
    g = d[(d['poblacion'] == 'graduados') & d['anio'].between(2018, 2022) & (d['nivel_academico_arm'] == 'Pregrado')]
    p = g.groupby(['codigo_programa', 'anio']).agg(graduados=('valor', 'sum')).reset_index()
    pm = g[g['sexo_arm'] == 'Mujer'].groupby(['codigo_programa', 'anio'])['valor'].sum().rename('graduados_mujeres')
    p = p.merge(pm.reset_index(), on=['codigo_programa', 'anio'], how='left').rename(columns={'anio': 'cohorte'})
    p['graduados_mujeres'] = p['graduados_mujeres'].fillna(0)
    acr = g.groupby(['codigo_programa', 'anio'])[['programa_acreditado_arm', 'ies_acreditada_arm']].max().reset_index()
    p = p.merge(acr.rename(columns={'anio': 'cohorte', 'programa_acreditado_arm': 'acreditado',
                                    'ies_acreditada_arm': 'ies_acreditada'}), on=['codigo_programa', 'cohorte'], how='left')
    op = o[o['id_nivel_academico'] == '1']
    for lag in (1, 2):
        s = op[op['lag'] == lag]
        agg = s.groupby(['codigo_programa', 'anio_grado']).agg(cot=('cotizantes', 'sum')).reset_index()
        s = s.assign(n_marca=s['cotizantes'] * s['marca_armonizada_smmlv'])
        agg = agg.merge(s.groupby(['codigo_programa', 'anio_grado'])['n_marca'].sum().reset_index(),
                        on=['codigo_programa', 'anio_grado'])
        dist = s.pivot_table(index=['codigo_programa', 'anio_grado'], columns='rango_armonizado', values='cotizantes',
                             aggfunc='sum', fill_value=0)
        agg = agg.merge(dist.reset_index(), on=['codigo_programa', 'anio_grado'], how='left')
        agg[f'cotizantes_t{lag}'] = agg['cot']
        agg[f'ibc_medio_t{lag}'] = agg['n_marca'] / agg['cot']
        r = sorted(MARCA_ARM)
        for c in r:
            if c not in agg:
                agg[c] = 0
        agg[f'prop_mas_1smmlv_t{lag}'] = agg[r[1:]].sum(axis=1) / agg['cot']
        agg[f'prop_mas_1_5smmlv_t{lag}'] = agg[r[2:]].sum(axis=1) / agg['cot']
        agg[f'prop_mas_2_5smmlv_t{lag}'] = agg[r[3:]].sum(axis=1) / agg['cot']
        keep = ['codigo_programa', 'anio_grado', f'cotizantes_t{lag}', f'ibc_medio_t{lag}', f'prop_mas_1smmlv_t{lag}',
                f'prop_mas_1_5smmlv_t{lag}', f'prop_mas_2_5smmlv_t{lag}']
        if lag == 1:
            ren = {c: f'cot_t1_r{c[:2]}' for c in r}
            agg = agg.rename(columns=ren)
            keep += list(ren.values())
        agg = agg[keep].rename(columns={'anio_grado': 'cohorte'})
        agg['cohorte'] = agg['cohorte'].astype(int)
        p = p.merge(agg, on=['codigo_programa', 'cohorte'], how='left')
        disponible = p['cohorte'] + lag <= 2023
        if lag == 1:
            disponible &= p['cohorte'] + 1 >= 2020     # el corte 2019 por programa no está en los archivos
        else:
            disponible &= p['cohorte'] + 2 >= 2020
        p[f'cotizantes_t{lag}'] = np.where(disponible, p[f'cotizantes_t{lag}'].fillna(0), np.nan)
        p[f'tasa_cotizacion_t{lag}'] = p[f'cotizantes_t{lag}'] / p['graduados']
    fijos = ['codigo_programa', 'programa', 'codigo_ies', 'ies', 'nivel_formacion_arm', 'id_nbc', 'nbc', 'cine_amplio',
             'grupo', 'familia', 'lic', 'par_condicional', 'oficial', 'modalidad_arm', 'cod_depto_prog',
             'depto_prog_arm', 'pdet', 'exposicion']
    p = p.merge(prog[fijos], on='codigo_programa', how='left')
    p['post'] = p['cohorte'].isin([2021, 2022]).astype(int)
    p['post22'] = (p['cohorte'] == 2022).astype(int)
    cierre = oferta.groupby('codigo_programa')['cierre'].max().rename('en_cierre')
    p = p.merge(cierre.reset_index(), on='codigo_programa', how='left')
    p['soporte'] = (p['graduados'] >= MIN_GRADUADOS).astype(int)
    p['alerta_cot_mayor_grad'] = (p['cotizantes_t1'] > p['graduados']).astype(int)
    p = p.sort_values(['codigo_programa', 'cohorte'])
    control('panel_insercion', 'filas programa-cohorte (pregrado, 2018-2022)', len(p))
    m = p[p['cohorte'] >= 2019]
    control('panel_insercion', 'programa-cohorte 2019-2022 con cotizantes en t+1 > 0',
            f"{(m['cotizantes_t1'] > 0).mean():.1%}")
    control('panel_insercion', 'alertas cotizantes t+1 > graduados', int(p['alerta_cot_mayor_grad'].sum()))
    return p


def diccionario():
    filas = [
        ('todas', 'codigo_programa', 'Código SNIES del programa (texto). Llave de unión entre todas las bases.'),
        ('todas', 'anio / cohorte', 'Año de referencia del SNIES; en el panel de inserción, año de graduación.'),
        ('01', 'poblacion', 'graduados, matriculados o primer_curso.'),
        ('01', 'semestre', '1 o 2. Los archivos 2000-2013 se pasaron de formato ancho a largo (se conservan 2010-2013).'),
        ('01', 'valor', 'Número de personas (filas con valor 0 o vacío se eliminan).'),
        ('01', 'sexo_arm', 'Hombre / Mujer (armoniza Hombre, Masculino, HOMBRE, etc.; en primer curso 2019 se toma de id_sexo).'),
        ('01-04', 'modalidad_arm', 'Presencial, Distancia (tradicional y «A distancia» desde 2021), Virtual (Distancia virtual y Virtual), Combinada o dual.'),
        ('01-04', 'nivel_formacion_arm', 'Universitario, Tecnológico, Técnico profesional, Especialización, Maestría, Doctorado.'),
        ('01-04', 'cod_depto_prog / depto_prog_arm', 'Departamento de oferta del programa, código DANE a dos dígitos y nombre normalizado.'),
        ('02', 'programa_acreditado_arm', '1 = programa acreditado; 0 = no. Solo existe en las bases de 2021 a 2023.'),
        ('03', 'grupo', 'licenciatura; par (pares disciplinares por NBC); administracion (robustez); educacion_no_licenciatura (excluido); otro.'),
        ('03', 'lic', '1 si el nombre contiene «licenciatura» y el nivel de formación es universitario.'),
        ('03', 'familia', 'Familia disciplinar: para licenciaturas, por palabras clave del nombre; para pares, por NBC.'),
        ('03', 'par_condicional', '1 si el par pertenece al NBC 558 (Deportes, educación física y recreación).'),
        ('03', 'lic_fuera_nbc_educacion', '1 si la licenciatura no está en el NBC 313 (revisión manual).'),
        ('03', 'pdet', '1 si el departamento de oferta es uno de los 19 de los considerandos del Decreto Ley 892 de 2017.'),
        ('03', 'cohortes_graduados_2001_2014', 'Número de años con graduados entre 2001 y 2014.'),
        ('03', 'exposicion', 'E1: ≥4 cohortes y fuera de PDET; E2: ≥4 cohortes en PDET; E3: <4 cohortes. Solo licenciaturas.'),
        ('03', 'acreditado_2021..2023', 'Condición de acreditación del programa reportada en cada año.'),
        ('04', 'matriculados', 'Matrícula del segundo semestre (o del primero si no hay segundo). También se entregan s1, s2 y la suma.'),
        ('04', 'primer_curso / graduados', 'Suma de ambos semestres y de ambos sexos.'),
        ('04', 'activo', '1 si hay primer curso o matrícula en el año.'),
        ('04', 'cierre', '1 desde el año en que el programa acumula dos años seguidos sin primer curso (desde 2013), después de haberlo tenido.'),
        ('04', 'etapa', 'Etapa regulatoria del año (E0 antes de junio de 2015; E1 2015-2017; E2 2017-2019; E3 2019-2023).'),
        ('04', '*_anio', 'Atributo observado en ese año (modalidad, departamento, sector, acreditación), que puede cambiar.'),
        ('05', 'corte', 'Año en que se observa la cotización (año de corte de la base del OLE).'),
        ('05', 'anio_grado / lag', 'Año de graduación y distancia corte − año de grado.'),
        ('05', 'cotizantes', 'Graduados que cotizan como dependientes en el año de corte (columna GRADUADOS del OLE).'),
        ('05', 'rango_ibc / rango_armonizado', 'Rango original y rango común a todos los cortes (1; 1-1,5; 1,5-2,5; 2,5-4; 4-6; 6-9; >9 SMMLV).'),
        ('05', 'marca_clase_smmlv / marca_armonizada_smmlv', 'Punto medio del rango; el tramo abierto toma límite + 0,5 (supuesto).'),
        ('06', 'cotizantes', 'Anexo agregado del OLE por nivel de formación y CINE campo amplio (cortes 2022 y 2023).'),
        ('07', 'graduados', 'Graduados de pregrado del programa en la cohorte (SNIES).'),
        ('07', 'cotizantes_t1 / tasa_cotizacion_t1', 'Cotizantes un año después del grado y tasa = cotizantes / graduados. Cohortes 2019-2022.'),
        ('07', 'cotizantes_t2 / tasa_cotizacion_t2', 'Lo mismo dos años después del grado. Cohortes 2018-2021 (sensibilidad).'),
        ('07', 'ibc_medio_t1', 'Salario de enganche: IBC medio en SMMLV con las marcas de los rangos armonizados.'),
        ('07', 'prop_mas_1smmlv_t1 / 1_5 / 2_5', 'Proporción de cotizantes con IBC por encima de 1; 1,5 y 2,5 SMMLV.'),
        ('07', 'cot_t1_r01..r07', 'Cotizantes en t+1 por rango armonizado.'),
        ('07', 'post / post22', 'Cohortes 2021-2022 (práctica ampliada) / solo 2022.'),
        ('07', 'en_cierre', '1 si el programa entró en cierre en algún año.'),
        ('07', 'alerta_cot_mayor_grad', '1 si los cotizantes en t+1 superan a los graduados de la cohorte (revisar).'),
        ('07', 'soporte', '1 si la cohorte tiene al menos 10 graduados.'),
    ]
    return pd.DataFrame(filas, columns=['base', 'variable', 'definicion'])


def main():
    import gc
    d = snies_largo()
    a = atributos_anio(d)
    a.to_csv(OUT / '02_programa_anio_atributos.csv', index=False, encoding='utf-8')
    prog = tabla_programas(a, d)
    prog.to_csv(OUT / '03_programas.csv', index=False, encoding='utf-8')
    oferta = panel_oferta(d, a, prog)
    oferta.to_csv(OUT / '04_panel_oferta.csv', index=False, encoding='utf-8')
    del a; gc.collect()
    d = d[['poblacion', 'anio', 'semestre', 'codigo_programa', 'codigo_ies', 'cod_depto_prog', 'cod_mpio_prog',
           'nivel_formacion_arm', 'nivel_academico_arm', 'modalidad_arm', 'sector_arm', 'programa_acreditado_arm',
           'ies_acreditada_arm', 'sexo_arm', 'valor', 'archivo']].copy()
    gc.collect()
    d.drop(columns=['nivel_academico_arm', 'ies_acreditada_arm']).to_csv(OUT / '01_snies_largo.csv', index=False, encoding='utf-8')
    o, an = ole()
    for c in o.columns:
        if o[c].dtype == object:
            o[c] = o[c].astype('category')
    # base larga del OLE: pregrado y años de grado 2010 en adelante (los nombres están en 03_programas)
    cols_o = ['corte', 'codigo_ies', 'codigo_programa', 'nivel_formacion_arm', 'sexo', 'anio_grado', 'lag',
              'rango_ibc', 'rango_armonizado', 'marca_clase_smmlv', 'marca_armonizada_smmlv', 'cotizantes']
    o[(o['id_nivel_academico'] == '1') & (o['anio_grado'] >= 2010)][cols_o].to_csv(OUT / '05_ole_ibc_largo.csv', index=False, encoding='utf-8', chunksize=200000)
    an.to_csv(OUT / '06_ole_anexo_cine.csv', index=False, encoding='utf-8')
    o = o[['codigo_programa', 'id_nivel_academico', 'lag', 'anio_grado', 'rango_armonizado', 'marca_armonizada_smmlv',
           'cotizantes']]
    o = o[(o['id_nivel_academico'] == '1') & o['lag'].isin([1, 2])].copy()
    for c in ['codigo_programa', 'id_nivel_academico', 'rango_armonizado']:
        o[c] = o[c].astype(str)
    o['marca_armonizada_smmlv'] = o['marca_armonizada_smmlv'].astype(float)
    gc.collect()
    ins = panel_insercion(d, o, prog, oferta)
    ins.to_csv(OUT / '07_panel_insercion.csv', index=False, encoding='utf-8')
    for df, n in [(oferta, '04_panel_oferta'), (ins, '07_panel_insercion')]:
        x = df.copy()
        for c in x.columns:
            if x[c].dtype == object:
                x[c] = x[c].fillna('').astype(str)
        x.to_stata(OUT / f'{n}.dta', write_index=False, version=118)
    pd.DataFrame(CONTROL).to_csv(OUT / 'control_calidad.csv', index=False, encoding='utf-8')
    diccionario().to_csv(OUT / 'diccionario_datos.csv', index=False, encoding='utf-8')
    print('Listo.')


if __name__ == '__main__':
    main()
