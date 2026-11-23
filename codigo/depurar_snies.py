# -*- coding: utf-8 -*-
"""
PASO 1. Depuración de las bases consolidadas del SNIES (graduados, matriculados, primer curso).

Lee cada archivo tal como lo publica el SNIES (títulos y notas antes del encabezado,
nombres de columna distintos según la vigencia, formato ancho en los archivos 2000-2013)
y lo deja en un formato largo único:

  una fila = programa × año × semestre × sexo, con el conteo en 'valor'.

Salida intermedia: datos/intermedio/snies_<poblacion>_<archivo>.parquet

Uso: python depurar_snies.py
"""
import re
import sys
import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd
from python_calamine import CalamineWorkbook

from config import RAIZ as BASE  # raíz del proyecto (config.py)
RUTA = BASE / 'descargas' / 'snies'
INTER = BASE / 'datos' / 'intermedio'
INTER.mkdir(parents=True, exist_ok=True)

ARCHIVOS = {
    # número: (población, descripción)
    397883: ('graduados', '2001-2017'), 391581: ('graduados', '2018'), 401906: ('graduados', '2019'),
    408968: ('graduados', '2020'), 411250: ('graduados', '2021'), 416247: ('graduados', '2022'),
    421535: ('graduados', '2023'),
    391580: ('matriculados', '2000-2013'), 391579: ('matriculados', '2014'), 391578: ('matriculados', '2015'),
    391577: ('matriculados', '2016'), 391576: ('matriculados', '2017'), 391575: ('matriculados', '2018'),
    401908: ('matriculados', '2019'), 406671: ('matriculados', '2020'), 411252: ('matriculados', '2021'),
    416244: ('matriculados', '2022'), 421539: ('matriculados', '2023'),
    391574: ('primer_curso', '2000-2013'), 391573: ('primer_curso', '2014'), 391572: ('primer_curso', '2015'),
    391571: ('primer_curso', '2016'), 391570: ('primer_curso', '2017'), 391569: ('primer_curso', '2018'),
    401909: ('primer_curso', '2019'), 406672: ('primer_curso', '2020'), 411254: ('primer_curso', '2021'),
    416245: ('primer_curso', '2022'), 421541: ('primer_curso', '2023'),
}
ANIO_MIN_ANCHO = int(__import__('os').environ.get('ANIO_MIN_ANCHO', 2010))   # de los archivos 2000-2013 se conservan 2010-2013 (tendencias previas)


def norm(s):
    if s is None or (isinstance(s, float) and np.isnan(s)):
        return ''
    s = unicodedata.normalize('NFKD', str(s))
    s = ''.join(c for c in s if not unicodedata.combining(c))
    return re.sub(r'\s+', ' ', s).strip().lower()


# nombre normalizado en el archivo -> nombre estándar
COLUMNAS = {
    'codigo de la institucion': 'codigo_ies', 'ies padre': 'ies_padre', 'ies_padre': 'ies_padre',
    'institucion de educacion superior (ies)': 'ies', 'principal o seccional': 'tipo_ies', 'tipo ies': 'tipo_ies',
    'id sector ies': 'id_sector', 'id_sector': 'id_sector', 'sector ies': 'sector_ies',
    'id caracter': 'id_caracter', 'id_caracter': 'id_caracter', 'id caracter ies': 'id_caracter',
    'caracter ies': 'caracter_ies',
    'codigo del departamento (ies)': 'cod_depto_ies', 'departamento de domicilio de la ies': 'depto_ies',
    'codigo del municipio (ies)': 'cod_mpio_ies', 'codigo del municipio': 'cod_mpio_ies',
    'codigo del municipio ies': 'cod_mpio_ies', 'municipio de domicilio de la ies': 'mpio_ies',
    'ies acreditada': 'ies_acreditada',
    'codigo snies del programa': 'codigo_programa', 'programa academico': 'programa',
    'programa acreditado': 'programa_acreditado',
    'id nivel academico': 'id_nivel_academico', 'id_nivel': 'id_nivel_academico', 'nivel academico': 'nivel_academico',
    'id nivel de formacion': 'id_nivel_formacion', 'id_nivel_formacion': 'id_nivel_formacion',
    'nivel de formacion': 'nivel_formacion',
    'id metodologia': 'id_modalidad', 'id_metodologia': 'id_modalidad', 'id modalidad': 'id_modalidad',
    'metodologia': 'modalidad_snies', 'modalidad': 'modalidad_snies', 'metodologia del programa': 'modalidad_snies',
    'id area': 'id_area', 'id_area': 'id_area', 'area de conocimiento': 'area',
    'id nucleo': 'id_nbc', 'id_nucleo': 'id_nbc', 'nucleo basico del conocimiento (nbc)': 'nbc',
    'id cine campo amplio': 'id_cine_amplio', 'desc cine campo amplio': 'cine_amplio',
    'id cine campo especifico': 'id_cine_especifico', 'desc cine campo especifico': 'cine_especifico',
    'id cine campo detallado': 'id_cine_detallado', 'desc cine campo detallado': 'cine_detallado',
    'codigo del departamento (programa)': 'cod_depto_prog', 'departamento de oferta del programa': 'depto_prog',
    'codigo del municipio (programa)': 'cod_mpio_prog', 'municipio de oferta del programa': 'mpio_prog',
    'id sexo': 'id_sexo', 'id genero': 'id_sexo', 'sexo': 'sexo', 'genero': 'sexo',
    'ano': 'anio', 'ano*': 'anio', 'semestre': 'semestre',
    # variantes de 2019-2022
    'id cine codigo detallado': 'id_cine_detallado', 'desc cine codigo detallado': 'cine_detallado',
    'id cine campo amplio desc': 'id_cine_amplio', 'cine campo amplio': 'cine_amplio',
    'id area de conocimiento': 'id_area', 'cdigo del municipio (programa)': 'cod_mpio_prog',
}
CODIGOS = ['codigo_ies', 'ies_padre', 'codigo_programa', 'cod_depto_ies', 'cod_mpio_ies', 'cod_depto_prog',
           'cod_mpio_prog', 'id_sector', 'id_caracter', 'id_nivel_academico', 'id_nivel_formacion',
           'id_modalidad', 'id_area', 'id_nbc', 'id_cine_amplio', 'id_cine_especifico', 'id_cine_detallado', 'id_sexo']


def a_codigo(v):
    """1101.0 -> '1101'; '11' -> '11'; vacío -> NaN"""
    if v is None or v == '':
        return None
    if isinstance(v, float):
        if np.isnan(v):
            return None
        return str(int(v)) if v.is_integer() else str(v)
    s = str(v).strip()
    return re.sub(r'\.0$', '', s) or None


def es_valor(c, pob):
    c = c.replace('_', ' ')
    if pob == 'primer_curso':
        return 'primer curso' in c
    if pob == 'matriculados':
        return c.startswith('matriculados') and 'primer' not in c
    return c.startswith('graduados')


def leer_largo(ruta, pob):
    """Archivos 2014-2023 y graduados 2001-2017: ya vienen en formato largo."""
    wb = CalamineWorkbook.from_path(str(ruta))
    for hoja in wb.sheet_names:
        filas = wb.get_sheet_by_name(hoja).to_python()
        for i, fila in enumerate(filas[:40]):
            enc = [norm(x) for x in fila]
            if 'codigo snies del programa' in enc:
                break
        else:
            continue
        datos = pd.DataFrame(filas[i + 1:], columns=range(len(enc)))
        cols, nombres = [], []
        for j, c in enumerate(enc):
            if c in COLUMNAS and COLUMNAS[c] not in nombres:
                cols.append(j); nombres.append(COLUMNAS[c])
            elif c and es_valor(c, pob) and 'valor' not in nombres:
                cols.append(j); nombres.append('valor')
        df = datos[cols].copy()
        df.columns = nombres
        return df, hoja, i, enc
    raise ValueError(f'sin encabezado en {ruta.name}')


def leer_ancho(ruta, pob, textos=None):
    """Archivos 2000-2013: una columna por sexo y semestre ('Hombre 2013-1', 'Mujer 2013-1', 'Total 2013-1')."""
    if textos is not None:   # archivo reparado (primer curso 2000-2013): textos compartidos incompletos
        from pyxlsb import open_workbook
        with open_workbook(str(ruta)) as wb, wb.get_sheet(1) as sh:
            filas = [[c.v for c in r] for r in sh.rows()]
        # encabezado: mismo diseño que matriculados 2000-2013 (se verifica con Total = Hombre + Mujer)
        enc = ENC_ANCHO
        i = 6
        filas = [[(textos[v] if isinstance(v, int) and v < len(textos) else (None if isinstance(v, int) else v))
                  if j in COLS_TEXTO_ANCHO else v for j, v in enumerate(f)] for f in filas]
    else:
        wb = CalamineWorkbook.from_path(str(ruta))
        filas = wb.get_sheet_by_name(wb.sheet_names[0]).to_python()
        for i, fila in enumerate(filas[:40]):
            enc = [norm(x) for x in fila]
            if 'codigo snies del programa' in enc:
                break
    datos = pd.DataFrame(filas[i + 1:], columns=range(len(enc)))
    id_cols = {j: COLUMNAS[c] for j, c in enumerate(enc) if c in COLUMNAS}
    base = datos[list(id_cols)].copy()
    base.columns = list(id_cols.values())
    partes, verif = [], []
    for j, c in enumerate(enc):
        m = re.match(r'(hombre|mujer|total) (\d{4})-(\d)', c)
        if not m or int(m.group(2)) < ANIO_MIN_ANCHO:
            continue
        sexo, anio, sem = m.groups()
        v = pd.to_numeric(datos[j], errors='coerce')
        if sexo == 'total':
            verif.append((anio, sem, v))
            continue
        p = base.copy()
        p['sexo'] = 'Hombre' if sexo == 'hombre' else 'Mujer'
        p['anio'] = int(anio); p['semestre'] = int(sem); p['valor'] = v
        partes.append(p)
    df = pd.concat(partes, ignore_index=True)
    # verificación interna: Hombre + Mujer = Total
    dif = 0
    for anio, sem, tot in verif:
        suma = df[(df['anio'] == int(anio)) & (df['semestre'] == int(sem))]['valor'].fillna(0).values.reshape(2, -1).sum(0)
        dif += float(np.nansum(np.abs(suma - tot.fillna(0).values)))
    return df, 'ancho', i, enc, dif


ENC_ANCHO, COLS_TEXTO_ANCHO = None, set()


def estandarizar(df, pob, num):
    for c in COLUMNAS.values():
        if c not in df:
            df[c] = None
    for c in CODIGOS:
        df[c] = df[c].map(a_codigo)
    df['valor'] = pd.to_numeric(df['valor'], errors='coerce')
    df['anio'] = pd.to_numeric(df['anio'], errors='coerce')
    df['semestre'] = pd.to_numeric(df['semestre'], errors='coerce')
    texto = [c for c in dict.fromkeys(COLUMNAS.values()) if c not in CODIGOS + ['anio', 'semestre']]
    for c in texto:
        df[c] = df[c].map(lambda v: None if v is None or (isinstance(v, float) and np.isnan(v)) or str(v).strip() == ''
                          else re.sub(r'\s+', ' ', str(v)).strip())
    df = df[df['codigo_programa'].notna() & df['valor'].notna() & (df['valor'] != 0)].copy()
    df['poblacion'] = pob
    df['archivo'] = num
    orden = ['poblacion', 'archivo', 'anio', 'semestre'] + [c for c in dict.fromkeys(COLUMNAS.values())
                                                            if c not in ('anio', 'semestre')] + ['valor']
    return df[orden]


def main():
    global ENC_ANCHO, COLS_TEXTO_ANCHO
    control = []
    pendientes = sys.argv[1:] and [int(x) for x in sys.argv[1:]] or list(ARCHIVOS)
    # el encabezado del formato ancho se toma de matriculados 2000-2013 (archivo completo)
    wb = CalamineWorkbook.from_path(str(RUTA / 'articles-391580_recurso.xlsb'))
    filas = wb.get_sheet_by_name(wb.sheet_names[0]).to_python(nrows=8)
    ENC_ANCHO = [norm(x) for x in filas[6]]
    COLS_TEXTO_ANCHO = {j for j, c in enumerate(ENC_ANCHO) if c in COLUMNAS and COLUMNAS[c] not in CODIGOS}
    for num in pendientes:
        pob, desc = ARCHIVOS[num]
        sufijo = '' if ANIO_MIN_ANCHO == 2010 else f'_desde{ANIO_MIN_ANCHO}'
        salida = INTER / f'snies_{pob}_{num}{sufijo}.parquet'
        ruta = next(RUTA.glob(f'articles-{num}_recurso.*'))
        dif = None
        if desc == '2000-2013':
            import zipfile
            if num == 391574 and not zipfile.is_zipfile(ruta):   # archivo truncado: se usa la copia reparada
                from leer_391574 import strings
                textos = strings(str(BASE / 'crudo' / 'reparado' / 'sharedStrings_parcial.bin'))
                df, hoja, fila, enc, dif = leer_ancho(BASE / 'crudo' / 'reparado' / 'pc2013.xlsb', pob, textos)
            else:
                df, hoja, fila, enc, dif = leer_ancho(ruta, pob)
        else:
            df, hoja, fila, enc = leer_largo(ruta, pob)
        filas_crudas = len(df)
        df = estandarizar(df, pob, num)
        df.to_parquet(salida, index=False)
        reg = {'archivo': num, 'poblacion': pob, 'vigencia_archivo': desc, 'hoja': hoja, 'fila_encabezado': fila + 1,
               'filas_leidas': filas_crudas, 'filas_validas': len(df),
               'anios': f"{int(df['anio'].min())}-{int(df['anio'].max())}", 'total': float(df['valor'].sum()),
               'programas': df['codigo_programa'].nunique(),
               'verif_hombre_mujer_total': dif,
               'columnas_sin_dato': ', '.join(c for c in COLUMNAS.values() if df[c].isna().all())}
        print(reg, flush=True)
        control.append(reg)
    pd.DataFrame(control).to_csv(INTER / f'control_lectura_{"_".join(map(str, pendientes)) if sys.argv[1:] else "todo"}.csv',
                                 index=False)


if __name__ == '__main__':
    main()
