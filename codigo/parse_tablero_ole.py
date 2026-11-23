# -*- coding: utf-8 -*-
"""Lee la descarga del tablero del Observatorio (Tasa_de_Cotizantes_2014-2019.xlsx):
hojas 2014-2016: cotizantes dependientes por nombre de programa y rango salarial (todos los años de grado);
hojas 2017-2019 y 2019-2023: tasa de cotizantes por nombre de programa (todos los años de grado)."""
import re, sys, unicodedata
import pandas as pd
from config import DESCARGAS, FUENTES_PREVIAS
# uso: python parse_tablero_ole.py [archivo_descargado.xlsx] [carpeta_salida]
F = sys.argv[1] if len(sys.argv) > 1 else str(DESCARGAS / 'tablero' / 'Tasa_de_Cotizantes_2014-2019.xlsx')
OUT = sys.argv[2] if len(sys.argv) > 2 else str(FUENTES_PREVIAS)
def norm(s):
    s = unicodedata.normalize('NFKD', str(s)).encode('ascii', 'ignore').decode().upper()
    return re.sub(r'\s+', ' ', re.sub(r'[^A-Z0-9 ]', ' ', s)).strip()
x = pd.ExcelFile(F, engine='calamine')
rangos, tasas = [], []
for s in x.sheet_names:
    d = x.parse(s, header=None, dtype=str)
    if s in ('2014', '2015', '2016'):
        prog = None
        for _, r in d.iloc[8:].iterrows():
            if isinstance(r[0], str) and r[0].strip(): prog = r[0]
            if prog and isinstance(r[1], str) and 'SMMLV' in r[1]:
                rangos.append((int(s), prog, norm(prog), r[1].strip(), float(r[2])))
    else:
        cortes = [int(v) for v in d.iloc[6, 1:].dropna()]
        for _, r in d.iloc[8:].iterrows():
            if not (isinstance(r[0], str) and r[0].strip()): continue
            for j, c in enumerate(cortes, start=1):
                v = r[j]
                if v is not None and str(v) not in ('nan', ''):
                    tasas.append((c, s, r[0], norm(r[0]), float(v)))
R = pd.DataFrame(rangos, columns=['corte', 'programa', 'programa_norm', 'rango', 'cotizantes'])
T = pd.DataFrame(tasas, columns=['corte', 'hoja', 'programa', 'programa_norm', 'tasa'])
R.to_csv(OUT + '/tablero_rangos_2014_2016.csv', index=False)
T.to_csv(OUT + '/tablero_tasas_2017_2023.csv', index=False)
print(R.groupby('corte').agg(programas=('programa_norm', 'nunique'), cotizantes=('cotizantes', 'sum')))
print(T.groupby(['hoja', 'corte']).agg(programas=('programa_norm', 'nunique'), ceros=('tasa', lambda v: (v == 0).sum())))
print(R.rango.unique())
