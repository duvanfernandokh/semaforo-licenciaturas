# -*- coding: utf-8 -*-
"""
PASO 2. Depuración de las bases de Ingreso Base de Cotización (IBC) del Observatorio Laboral (OLE).

a) Bases por programa (cortes 2020-2023): una fila = corte × programa × sexo × año de grado × rango IBC,
   con el número de graduados que cotizan como dependientes en el año de corte.
b) Anexos agregados (cortes 2022 y 2023): tabla «IBC según nivel de formación y CINE campo amplio»
   en formato largo.

Salidas intermedias: datos/intermedio/ole_programas.parquet y datos/intermedio/ole_anexo_cine.parquet
"""
import re
import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd
from python_calamine import CalamineWorkbook

from config import RAIZ as BASE  # raíz del proyecto (config.py)
RUTA = BASE / 'descargas' / 'ole'
INTER = BASE / 'datos' / 'intermedio'
INTER.mkdir(parents=True, exist_ok=True)

BASES = {421351: 2020, 421353: 2021, 421354: 2022, 425926: 2023}
ANEXOS = {421349: 2022, 425928: 2023}

COLUMNAS = {
    'codigo de la institucion': 'codigo_ies', 'institucion de educacion superior (ies)': 'ies',
    'id sector ies': 'id_sector', 'sector ies': 'sector_ies', 'codigo snies del programa': 'codigo_programa',
    'programa academico': 'programa', 'id nivel academico': 'id_nivel_academico', 'nivel academico': 'nivel_academico',
    'id nivel de formacion': 'id_nivel_formacion', 'nivel de formacion': 'nivel_formacion', 'id area': 'id_area',
    'area de conocimiento': 'area', 'sexo': 'sexo', 'ano de grado': 'anio_grado', 'ingreso': 'rango_ibc',
    'graduados': 'cotizantes',
}
# Rangos armonizados: los cortes 2020-2021 usan tramos finos y los cortes 2022-2023 tramos gruesos.
# Los cortes comunes a todos los años son 1; 1,5; 2,5; 4; 6 y 9 SMMLV (se verifica abajo).
CORTES_COMUNES = [1, 1.5, 2.5, 4, 6, 9]


def norm(s):
    s = unicodedata.normalize('NFKD', str(s if s is not None else ''))
    s = ''.join(c for c in s if not unicodedata.combining(c))
    return re.sub(r'\s+', ' ', s).strip().lower()


def limites(etiqueta):
    """'Entre 2 y 2 ,5 SMMLV' -> (2, 2.5); '1 SMMLV' -> (None, 1); 'Más de 15 SMMLV' -> (15, None)"""
    r = norm(etiqueta).replace(' ,', ',').replace(',', '.')
    nums = [float(x) for x in re.findall(r'\d+(?:\.\d+)?', r)]
    if 'entre' in r and len(nums) >= 2:
        return nums[0], nums[1]
    if 'mas de' in r or 'mayor' in r:
        return nums[0], None
    if 'menos' in r:
        return None, nums[0]
    if len(nums) == 1:
        return None, nums[0]   # «1 SMMLV»: cotiza por un salario mínimo (límite superior 1)
    return None, None


def rango_armonizado(li, ls):
    if ls is not None and ls <= 1:
        return '01. 1 SMMLV'
    nombres = {(1, 1.5): '02. Más de 1 y hasta 1,5', (1.5, 2.5): '03. Más de 1,5 y hasta 2,5',
               (2.5, 4): '04. Más de 2,5 y hasta 4', (4, 6): '05. Más de 4 y hasta 6', (6, 9): '06. Más de 6 y hasta 9'}
    if li is not None and li >= 9:
        return '07. Más de 9'
    for (a, b), n in nombres.items():
        if li is not None and a <= li and (ls is None or ls <= b):
            return n
    return 'Sin armonizar'


def marca_clase(li, ls):
    if li is None and ls is not None:
        return ls             # 1 SMMLV
    if li is not None and ls is None:
        return li + 0.5 if li < 9 else li * 1.1   # tramo abierto: supuesto declarado
    return (li + ls) / 2


def leer_base(num, corte):
    ruta = next(RUTA.glob(f'articles-{num}_recurso*.xlsx'))
    wb = CalamineWorkbook.from_path(str(ruta))
    filas = wb.get_sheet_by_name(wb.sheet_names[0]).to_python()
    for i, f in enumerate(filas[:30]):
        enc = [norm(x) for x in f]
        if 'codigo snies del programa' in enc:
            break
    d = pd.DataFrame(filas[i + 1:], columns=range(len(enc)))
    cols = {j: COLUMNAS[c] for j, c in enumerate(enc) if c in COLUMNAS}
    d = d[list(cols)]
    d.columns = list(cols.values())
    for c in ['codigo_ies', 'codigo_programa', 'id_sector', 'id_nivel_academico', 'id_nivel_formacion', 'id_area']:
        d[c] = pd.to_numeric(d[c], errors='coerce').astype('Int64').astype(str).replace('<NA>', None)
    d['anio_grado'] = pd.to_numeric(d['anio_grado'], errors='coerce').astype('Int64')
    d['cotizantes'] = pd.to_numeric(d['cotizantes'], errors='coerce')
    d = d[d['codigo_programa'].notna() & d['cotizantes'].notna()].copy()
    d.insert(0, 'corte', corte)
    d.insert(1, 'archivo', num)
    d['lag'] = corte - d['anio_grado']
    d['sexo'] = d['sexo'].map(lambda s: {'femenino': 'Mujer', 'masculino': 'Hombre'}.get(norm(s), s))
    lim = d['rango_ibc'].map(limites)
    d['ibc_li'] = lim.map(lambda t: t[0]); d['ibc_ls'] = lim.map(lambda t: t[1])
    d['rango_armonizado'] = [rango_armonizado(a, b) for a, b in lim]
    d['marca_clase_smmlv'] = [marca_clase(a, b) for a, b in lim]
    return d, i + 1


def leer_anexo(num, corte):
    ruta = next(RUTA.glob(f'articles-{num}_recurso*.xlsx'))
    wb = CalamineWorkbook.from_path(str(ruta))
    hoja = [h for h in wb.sheet_names if 'cine' in norm(h)][0]
    filas = wb.get_sheet_by_name(hoja).to_python()
    out, nivel, mapa, i = [], None, None, 0
    while i < len(filas):
        f = filas[i]
        c0 = norm(f[0])
        if c0.startswith('nivel de formacion'):
            nivel = str(f[0]).replace('Nivel de formación', '').strip()
        elif c0 == 'rango salarial':
            # columnas de conteos: entre la primera y la segunda 'RANGO SALARIAL' (la segunda es el bloque de %)
            fin = next(j for j in range(1, len(f)) if norm(f[j]) == 'rango salarial')
            anio, mapa = None, {}
            cine = filas[i + 1]
            for j in range(1, fin):
                if f[j] not in ('', None):
                    m = re.search(r'graduados en (\d{4})', norm(f[j]))
                    anio = int(m.group(1)) if m else None
                if cine[j] not in ('', None):
                    mapa[j] = (anio, str(cine[j]).strip())
            i += 2
            continue
        elif mapa and c0 and c0 not in ('total',) and 'smmlv' in c0:
            for j, (anio, campo) in mapa.items():
                v = f[j]
                if isinstance(v, (int, float)):
                    li, ls = limites(f[0])
                    out.append({'corte_anexo': corte, 'archivo': num, 'nivel_formacion': nivel, 'cine_amplio': campo,
                                'anio_grado': anio, 'anio_vinculacion': anio + 1 if anio else None,
                                'rango_ibc': str(f[0]).strip(), 'rango_armonizado': rango_armonizado(li, ls),
                                'marca_clase_smmlv': marca_clase(li, ls), 'cotizantes': v})
        i += 1
    return pd.DataFrame(out)


def main():
    partes, control = [], []
    for num, corte in BASES.items():
        d, fila = leer_base(num, corte)
        partes.append(d)
        etiquetas = sorted(d['rango_ibc'].dropna().unique(), key=lambda e: (limites(e)[0] or 0))
        control.append({'archivo': num, 'corte': corte, 'fila_encabezado': fila, 'filas': len(d),
                        'programas': d['codigo_programa'].nunique(), 'cotizantes': float(d['cotizantes'].sum()),
                        'anios_grado': f"{d['anio_grado'].min()}-{d['anio_grado'].max()}",
                        'rangos_originales': ' | '.join(etiquetas),
                        'sin_armonizar': int((d['rango_armonizado'] == 'Sin armonizar').sum())})
        print(control[-1], flush=True)
    ole = pd.concat(partes, ignore_index=True)
    ole.to_parquet(INTER / 'ole_programas.parquet', index=False)
    anexos = pd.concat([leer_anexo(n, c) for n, c in ANEXOS.items()], ignore_index=True)
    anexos.to_parquet(INTER / 'ole_anexo_cine.parquet', index=False)
    print('anexos', len(anexos), anexos.groupby(['corte_anexo', 'nivel_formacion'])['cotizantes'].sum())
    pd.DataFrame(control).to_csv(INTER / 'control_lectura_ole.csv', index=False)


if __name__ == '__main__':
    main()
