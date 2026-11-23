# -*- coding: utf-8 -*-
"""
BASE ÚNICA DE MATRICULADOS — SNIES, 2000-2023
=============================================
Une los once archivos de matriculados del SNIES (391580 con 2000-2013 en formato ancho y uno por año
de 2014 a 2023)
en una sola base limpia y armonizada.

Una fila = año × semestre × IES × programa × municipio de oferta × sexo, con el número de estudiantes matriculados en el semestre.
Se conservan las clasificaciones originales de cada año y se agregan versiones armonizadas y
«del programa» (la más reciente), que permiten comparar 2001-2023 con una sola clasificación.

Entradas: datos/intermedio/snies_matriculados_*.parquet (depurar_snies.py; 391580 con ANIO_MIN_ANCHO=2000)
          datos/bases_depuradas/03_programas.csv (grupo, familia, PDET y exposición del policy paper)
Salidas:  datos/matriculados/SNIES_matriculados_2000_2023.csv / .dta / .parquet
          datos/matriculados/matriculados_validacion.csv, matriculados_diccionario.csv
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from config import RAIZ as BASE  # raíz del proyecto (config.py)
sys.path.insert(0, str(BASE))
from consolidar_bases import (DEPTOS, PDET, norm, mapa, sexo, sector, nivel_formacion, modalidad, si_no)  # noqa: E402

INTER = BASE / 'datos' / 'intermedio'
OUT = BASE / 'datos' / 'matriculados'
OUT.mkdir(parents=True, exist_ok=True)
VALID = []
ARCHIVO_VIG = {391580: '2000-2013', 391579: '2014', 391578: '2015', 391577: '2016', 391576: '2017', 391575: '2018',
               401908: '2019', 406671: '2020', 411252: '2021', 416244: '2022', 421539: '2023'}


def validar(tema, detalle, valor, ok=None):
    VALID.append({'tema': tema, 'detalle': detalle, 'valor': valor,
                  'resultado': '' if ok is None else ('OK' if ok else 'REVISAR')})
    print(f'[{tema}] {detalle}: {valor} {"" if ok is None else ("OK" if ok else "REVISAR")}', flush=True)


def caracter(s):
    s = norm(s)
    if s.startswith('universidad'):
        return 'Universidad'
    if 'universitaria' in s:
        return 'Institución universitaria / escuela tecnológica'
    if 'tecnologica' in s:
        return 'Institución tecnológica'
    if 'tecnica' in s:
        return 'Institución técnica profesional'
    return None


def titulo(s):
    """Nombre en mayúscula sostenida sin espacios dobles (el SNIES alterna mayúsculas y minúsculas entre años)."""
    if s is None or (isinstance(s, float) and np.isnan(s)):
        return None
    return ' '.join(str(s).split()).upper()


def main():
    archivos = [INTER / ('snies_matriculados_391580_desde2000.parquet' if n == 391580 else f'snies_matriculados_{n}.parquet')
                for n in ARCHIVO_VIG]
    partes = [pd.read_parquet(f) for f in archivos]
    d = pd.concat(partes, ignore_index=True)
    for a, n in d.groupby('archivo')['valor'].sum().items():
        validar('lectura', f'matriculados leídos archivo {a} ({ARCHIVO_VIG[a]})', f'{n:,.0f}')
    total_fuente = d['valor'].sum()
    sin = d['anio'].isna() | d['semestre'].isna()
    validar('limpieza', 'filas sin año o semestre (se asigna el año del archivo; semestre sin dato = 0)', int(sin.sum()))
    vig = d['archivo'].map(ARCHIVO_VIG)
    d['anio'] = d['anio'].fillna(pd.to_numeric(vig, errors='coerce')).astype(int)
    d['semestre'] = d['semestre'].fillna(0).astype(int)
    d['vigencia_archivo'] = d['archivo'].map(ARCHIVO_VIG)

    # ---- armonización de categorías
    d['sexo_arm'] = mapa(d['sexo'], sexo)
    f = d['sexo_arm'].isna()
    d.loc[f, 'sexo_arm'] = d.loc[f, 'id_sexo'].map({'1': 'Hombre', '2': 'Mujer'})
    d['sector_arm'] = mapa(d['sector_ies'], sector)
    d['caracter_arm'] = mapa(d['caracter_ies'], caracter)
    d['tipo_ies_arm'] = mapa(d['tipo_ies'], lambda s: norm(s).capitalize() or None)
    d['nivel_formacion_arm'] = mapa(d['nivel_formacion'], nivel_formacion)
    d['nivel_academico_arm'] = np.where(d['nivel_formacion_arm'].isin(['Universitario', 'Tecnológico', 'Técnico profesional']),
                                        'Pregrado', 'Posgrado')
    d['modalidad_arm'] = mapa(d['modalidad_snies'], modalidad)
    d.loc[d['modalidad_arm'].isna() & d['modalidad_snies'].map(norm).str.contains('sin metodologia'), 'modalidad_arm'] = 'Sin definir (así en la fuente)'
    d['programa_acreditado_arm'] = mapa(d['programa_acreditado'], si_no)
    d['ies_acreditada_arm'] = mapa(d['ies_acreditada'], si_no)
    for c, n in [('cod_depto_prog', 2), ('cod_depto_ies', 2), ('cod_mpio_prog', 5), ('cod_mpio_ies', 5)]:
        d[c] = mapa(d[c], lambda v: str(int(float(v))).zfill(n) if str(v).replace('.0', '').isdigit() else None)
    # el archivo 2000-2013 trae solo nombres (sin códigos) para NBC y área, y algunos departamentos sin código:
    # se recuperan los códigos con la correspondencia nombre -> código de los demás años
    for cod, nom in [('id_nbc', 'nbc'), ('id_area', 'area'), ('cod_depto_prog', 'depto_prog')]:
        falta = d[cod].isna() & d[nom].notna()
        ref = d[d[cod].notna() & d[nom].notna()].assign(_n=lambda x: x[nom].map(norm)).groupby('_n')[cod].agg(lambda s: s.mode().iat[0])
        d.loc[falta, cod] = d.loc[falta, nom].map(norm).map(ref)
        validar('códigos', f'{cod} recuperado desde el nombre ({nom})', f'{int(d.loc[falta, cod].notna().sum()):,} de {int(falta.sum()):,} filas')
    d['depto_prog_arm'] = d['cod_depto_prog'].map(DEPTOS)
    d.loc[d['depto_prog_arm'].isna() & (d['depto_prog'].map(norm) == 'no identificado'), 'depto_prog_arm'] = 'No identificado (así en la fuente)'
    d['depto_ies_arm'] = d['cod_depto_ies'].map(DEPTOS)
    for c in ['sexo_arm', 'sector_arm', 'caracter_arm', 'nivel_formacion_arm', 'modalidad_arm', 'depto_prog_arm']:
        validar('armonización', f'filas sin {c}', int(d[c].isna().sum()), d[c].isna().sum() == 0)
    validar('armonización', 'categorías de sexo', ', '.join(f'{k}: {v:,.0f}' for k, v in d.groupby('sexo_arm')['valor'].sum().items()))

    # ---- nombres: una sola escritura por código (la del año más reciente)
    d = d.sort_values(['anio', 'semestre'])
    for cod, nom, nuevo in [('codigo_ies', 'ies', 'ies_nombre'), ('codigo_programa', 'programa', 'programa_nombre'),
                            ('cod_mpio_prog', 'mpio_prog', 'mpio_prog_nombre'), ('cod_mpio_ies', 'mpio_ies', 'mpio_ies_nombre')]:
        ult = d.groupby(cod)[nom].last().map(titulo)
        d[nuevo] = d[cod].map(ult)
        validar('nombres', f'códigos {cod} con más de una escritura de {nom} (se usa la más reciente)',
                int((d.groupby(cod)[nom].nunique() > 1).sum()))
    # ---- clasificaciones del programa (las más recientes, para comparar todo el periodo)
    valida_nbc = ~d['id_nbc'].fillna('0').isin(['0', 'Sin clasificar']) & ~d['id_nbc'].fillna('0').str.startswith('-')
    nbc = d[valida_nbc].groupby('codigo_programa')[['id_nbc', 'nbc']].last().rename(columns={'id_nbc': 'id_nbc_programa', 'nbc': 'nbc_programa'})
    nbc['nbc_programa'] = nbc['nbc_programa'].map(lambda s: ' '.join(str(s).split()).capitalize())
    cine = d[d['id_cine_amplio'].notna()].groupby('codigo_programa')[
        ['id_cine_amplio', 'cine_amplio', 'id_cine_especifico', 'cine_especifico', 'id_cine_detallado', 'cine_detallado']].last()
    cine.columns = [c + '_programa' for c in cine.columns]
    area = d.groupby('id_area')['area'].last().map(lambda s: ' '.join(str(s).split()).capitalize())
    d['area_arm'] = d['id_area'].map(area)
    d = d.merge(nbc, on='codigo_programa', how='left').merge(cine, on='codigo_programa', how='left')
    validar('clasificación', 'programas sin NBC válido en ningún año', int(d.loc[d['id_nbc_programa'].isna(), 'codigo_programa'].nunique()))
    validar('clasificación', 'programas sin CINE (solo tienen datos antes de 2019)', int(d.loc[d['id_cine_amplio_programa'].isna(), 'codigo_programa'].nunique()))

    # ---- atributos del policy paper
    p = pd.read_csv(BASE / 'datos' / 'bases_depuradas' / '03_programas.csv', dtype=str)
    p = p[['codigo_programa', 'grupo', 'lic', 'familia', 'par_condicional', 'lic_fuera_nbc_educacion', 'exposicion',
           'cohortes_graduados_2001_2014']]
    d = d.merge(p, on='codigo_programa', how='left')
    d['pdet_oferta'] = d['cod_depto_prog'].isin(PDET).astype(int)
    for c in ['lic', 'par_condicional', 'lic_fuera_nbc_educacion', 'cohortes_graduados_2001_2014']:
        d[c] = pd.to_numeric(d[c], errors='coerce')

    # ---- duplicados: filas idénticas en todo salvo el conteo (el SNIES las parte); se suman
    llave = ['anio', 'semestre', 'codigo_ies', 'codigo_programa', 'cod_mpio_prog', 'sexo_arm']
    dup = d.duplicated(llave, keep=False)
    validar('limpieza', 'filas con llave repetida (idénticas salvo el conteo; se suman)', int(dup.sum()))
    otras = [c for c in d.columns if c not in llave + ['valor']]
    if dup.any():
        g = d[dup].groupby(llave, as_index=False).agg({**{c: 'first' for c in otras}, 'valor': 'sum'})
        d = pd.concat([d[~dup], g], ignore_index=True)
    validar('limpieza', 'filas con conteos negativos', int((d['valor'] < 0).sum()), (d['valor'] >= 0).all())
    frac = d['valor'] % 1 != 0
    validar('limpieza', 'filas con matrícula no entera (así en la fuente; se conservan los decimales)', f"{int(frac.sum())} filas, {d.loc[frac, 'valor'].sum():,.1f} estudiantes; IES: {', '.join(d.loc[frac, 'ies'].dropna().unique()[:3])}; años: {sorted(d.loc[frac, 'anio'].unique().tolist())}")
    d['valor_fraccionario'] = frac.astype(int)
    validar('cuadre', 'total de matriculados = suma de los archivos', f'{d["valor"].sum():,.0f}', abs(d['valor'].sum() - total_fuente) < 0.5)
    d['matriculados'] = d['valor']
    d['periodo'] = d['anio'].astype(str) + '-' + d['semestre'].astype(str)
    d['etapa_regulatoria'] = pd.cut(d['anio'], [2000, 2015, 2017, 2019, 2023], labels=[
        'E0 hasta 2015', 'E1 2015-2017', 'E2 2017-2019', 'E3 2019-2023']).astype(str)
    # E0 llega a 2015-1 (antes de junio de 2015)
    d.loc[(d['anio'] == 2015) & (d['semestre'] == 2), 'etapa_regulatoria'] = 'E1 2015-2017'
    d.loc[(d['anio'] == 2015) & (d['semestre'] == 1), 'etapa_regulatoria'] = 'E0 hasta 2015'

    orden = ['anio', 'semestre', 'periodo', 'etapa_regulatoria', 'vigencia_archivo', 'archivo',
             'codigo_ies', 'ies_padre', 'ies_nombre', 'ies', 'tipo_ies_arm', 'id_sector', 'sector_arm', 'id_caracter',
             'caracter_arm', 'cod_depto_ies', 'depto_ies_arm', 'cod_mpio_ies', 'mpio_ies_nombre', 'ies_acreditada_arm',
             'codigo_programa', 'programa_nombre', 'programa', 'programa_acreditado_arm',
             'id_nivel_academico', 'nivel_academico_arm', 'id_nivel_formacion', 'nivel_formacion', 'nivel_formacion_arm',
             'id_modalidad', 'modalidad_snies', 'modalidad_arm', 'id_area', 'area_arm', 'id_nbc', 'nbc',
             'id_nbc_programa', 'nbc_programa', 'id_cine_amplio', 'cine_amplio', 'id_cine_especifico', 'cine_especifico',
             'id_cine_detallado', 'cine_detallado', 'id_cine_amplio_programa', 'cine_amplio_programa',
             'id_cine_especifico_programa', 'cine_especifico_programa', 'id_cine_detallado_programa', 'cine_detallado_programa',
             'cod_depto_prog', 'depto_prog_arm', 'cod_mpio_prog', 'mpio_prog_nombre', 'pdet_oferta',
             'id_sexo', 'sexo_arm', 'grupo', 'lic', 'familia', 'par_condicional', 'lic_fuera_nbc_educacion', 'exposicion',
             'cohortes_graduados_2001_2014', 'matriculados', 'valor_fraccionario']
    d = d[orden].rename(columns={'ies': 'ies_original_anio', 'programa': 'programa_original_anio',
                                 'nbc': 'nbc_original_anio', 'id_nbc': 'id_nbc_original_anio',
                                 'nivel_formacion': 'nivel_formacion_original'})
    d = d.sort_values(['anio', 'semestre', 'codigo_ies', 'codigo_programa', 'sexo_arm']).reset_index(drop=True)
    validar('resultado', 'filas de la base única', f'{len(d):,}')
    validar('resultado', 'programas distintos', f'{d["codigo_programa"].nunique():,}')
    validar('resultado', 'IES distintas', f'{d["codigo_ies"].nunique():,}')
    d.to_parquet(OUT / 'SNIES_matriculados_2000_2023.parquet', index=False)
    d.to_csv(OUT / 'SNIES_matriculados_2000_2023.csv', index=False, encoding='utf-8')
    pd.DataFrame(VALID).to_csv(OUT / 'matriculados_validacion.csv', index=False, encoding='utf-8')
    diccionario().to_csv(OUT / 'matriculados_diccionario.csv', index=False, encoding='utf-8')


def escribir_dta():
    """Stata: los textos largos van como variables numéricas con etiquetas de valor (ahorra memoria y disco);
    los códigos cortos (IES, programa, DANE) se mantienen como texto para poder unir bases."""
    import gc
    d = pd.read_parquet(OUT / 'SNIES_matriculados_2000_2023.parquet')
    for c in d.columns:
        if pd.api.types.is_numeric_dtype(d[c]):
            continue
        txt = d[c].fillna('').astype(str)
        if txt.str.len().max() <= 12:
            d[c] = txt
        else:
            d[c] = pd.Categorical(txt)
        gc.collect()
    d.to_stata(OUT / 'SNIES_matriculados_2000_2023.dta', write_index=False, version=118)


def diccionario():
    filas = [
        ('anio / semestre / periodo', 'Año y semestre de la matrícula (periodo = «2019-2»). La matrícula es un dato de cada semestre: para un total anual no se suman los dos semestres (se usa el segundo).'),
        ('etapa_regulatoria', 'E0 hasta el primer semestre de 2015; E1 2015-2017; E2 2017-2019; E3 2019-2023.'),
        ('vigencia_archivo / archivo', 'Archivo del SNIES del que viene la fila (391580 = 2000-2013, pasado de formato ancho a largo).'),
        ('codigo_ies / ies_padre', 'Código de la IES y de la IES principal (las seccionales tienen padre).'),
        ('ies_nombre / ies_original_anio', 'Nombre unificado (el más reciente, en mayúscula) y nombre tal como venía ese año.'),
        ('tipo_ies_arm', 'Principal / Seccional.'),
        ('sector_arm', 'Oficial / Privada.'),
        ('caracter_arm', 'Universidad; Institución universitaria / escuela tecnológica; Institución tecnológica; Institución técnica profesional.'),
        ('cod_depto_ies / depto_ies_arm / cod_mpio_ies / mpio_ies_nombre', 'Domicilio de la IES (códigos DANE).'),
        ('ies_acreditada_arm / programa_acreditado_arm', '1 = acreditada(o), 0 = no. El SNIES solo lo reporta desde 2021.'),
        ('codigo_programa / programa_nombre / programa_original_anio', 'Código SNIES; nombre unificado (el más reciente); nombre de ese año.'),
        ('nivel_academico_arm / nivel_formacion_arm', 'Pregrado o Posgrado; Universitario, Tecnológico, Técnico profesional, Especialización, Especialización médico-quirúrgica, Maestría, Doctorado. Hasta 2015 el SNIES agrupa todas las especializaciones en «Especialización».'),
        ('modalidad_snies / modalidad_arm', 'Modalidad original y armonizada: Presencial; Distancia (tradicional y «A distancia» desde 2021); Virtual (Distancia virtual y Virtual); Combinada o dual.'),
        ('id_area / area_arm', 'Área de conocimiento del SNIES.'),
        ('id_nbc_original_anio / nbc_original_anio', 'Núcleo básico del conocimiento tal como venía ese año (desde 2021 hay programas «sin clasificar»).'),
        ('id_nbc_programa / nbc_programa', 'NBC del programa: el último válido; permite comparar todo el periodo.'),
        ('id_cine_* / cine_*', 'CINE-F 2013 A.C. del año (solo existe desde 2019).'),
        ('*_programa (CINE)', 'CINE del programa: la última disponible, extendida a los años anteriores a 2019 para comparar.'),
        ('cod_depto_prog / depto_prog_arm / cod_mpio_prog / mpio_prog_nombre', 'Lugar de oferta del programa (códigos DANE).'),
        ('pdet_oferta', '1 si el departamento de oferta es uno de los 19 de los considerandos del Decreto Ley 892 de 2017.'),
        ('sexo_arm', 'Hombre / Mujer; «Otro / no informa» para las categorías No binario, Trans y No informa de 2023.'),
        ('grupo / lic / familia / par_condicional / exposicion', 'Clasificación del policy paper: licenciatura, par, administracion, educacion_no_licenciatura u otro; familia disciplinar; E1-E3.'),
        ('cohortes_graduados_2001_2014', 'Años con graduados entre 2001 y 2014 (base de la exposición).'),
        ('matriculados', 'Número de estudiantes matriculados en el semestre.'),
        ('valor_fraccionario', '1 si la fuente reporta una matrícula con decimales (57 filas de una IES en 2012-1).'),
    ]
    return pd.DataFrame(filas, columns=['variable', 'definicion'])


if __name__ == '__main__':
    if '--dta' in sys.argv:
        escribir_dta()
    else:
        main()
