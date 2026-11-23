# -*- coding: utf-8 -*-
"""Inserción laboral antes y después del régimen.
  Y1. Cohortes de grado 2011-2022 comparadas a igual antigüedad desde el grado (bases IBC del Observatorio, cortes
      2020-2023, que incluyen a todos los graduados desde 2001). Brecha licenciaturas - pares (y - Administración) por
      etapa de la cohorte (2011-2014 antes, 2017-2019 durante, 2020-2022 después; referencia 2015-2016) y por año.
  Y2. Serie de recién graduados del Compendio Estadístico (MEN, 2016), cohortes 2007-2014, frente a las cohortes 2019-2022.
  Y3. Tasa de cotizantes del acervo de graduados por nombre de programa, cortes 2017-2023 (tablero del Observatorio).
  Y4. Distribución salarial del acervo de cotizantes dependientes, cortes 2014-2016 (tablero) y 2020-2023 (bases).
  Y5. Encuestas de seguimiento a graduados de pregrado 2014-2016: Ciencias de la educación frente a las demás áreas.
Lee datos/panel_oferta.csv, datos/panel_campos.csv, las bases depuradas y fuentes_previas/*.csv.
Escribe salidas/Y1 a Y5, la figura de cohortes y las hojas Y del libro de resultados."""
import re
import unicodedata
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import statsmodels.formula.api as smf

from config import PANELES as DAT, SALIDAS as OUT, FUENTES_PREVIAS as FP, DATOS as BASES  # rutas en config.py
R = ['r01_1smmlv', 'r02_1a1_5', 'r03_1_5a2_5', 'r04_2_5a4', 'r05_4a6', 'r06_6a9', 'r07_mas9']
M = [1, 1.25, 2, 3.25, 5, 7.5, 9.5]


def wls(f, d, w='graduados'):
    return smf.wls(f, data=d, weights=d[w]).fit(cov_type='cluster', cov_kwds={'groups': pd.factorize(d['codigo_ies'])[0]})


# ------------------------------------------------------------------ Y1
ib = pd.read_parquet(BASES / 'ibc' / 'IBC_OLE_consolidado.parquet',
                     columns=['corte', 'anio_grado', 'lag', 'codigo_programa', 'nivel_formacion_arm', 'cotizantes'] + R)
ib = ib[ib.nivel_formacion_arm == 'Universitario']
ib['codigo_programa'] = pd.to_numeric(ib.codigo_programa, errors='coerce')
ib = ib.dropna(subset=['codigo_programa'])
ib['codigo_programa'] = ib.codigo_programa.astype('int64')
c = ib.groupby(['codigo_programa', 'anio_grado', 'corte', 'lag'], as_index=False)[['cotizantes'] + R].sum()
c['ibc_medio'] = sum(c[r] * m for r, m in zip(R, M)) / c.cotizantes
c['mas15'] = c[R[2:]].sum(axis=1) / c.cotizantes
of = pd.read_csv(DAT / 'panel_oferta.csv', low_memory=False,
                 usecols=['codigo_programa', 'anio', 'graduados', 'grupo', 'familia', 'oficial', 'modalidad', 'depto_prog_arm',
                          'codigo_ies', 'pdet_oferta'])
g = of[(of.graduados >= 10) & of.anio.between(2011, 2022) & of.grupo.isin(['licenciatura', 'par', 'administracion'])]
g = g.rename(columns={'anio': 'anio_grado'}).merge(pd.DataFrame({'corte': [2020, 2021, 2022, 2023]}), how='cross')
g['lag'] = g.corte - g.anio_grado
g = g[g.lag >= 1]
d = g.merge(c, on=['codigo_programa', 'anio_grado', 'corte', 'lag'], how='left')
d['cotizantes'] = d.cotizantes.fillna(0)
d['tasa'] = (d.cotizantes / d.graduados).clip(upper=1)
d['depto_prog_arm'] = d.depto_prog_arm.fillna('ND')
d['lic'] = (d.grupo == 'licenciatura').astype(int)
d['etapa'] = pd.cut(d.anio_grado, [2010, 2014, 2016, 2019, 2022], labels=['antes', 'ref', 'durante', 'despues']).astype(str)
for e in ['antes', 'durante', 'despues']:
    d[f'E_{e}'] = ((d.lic == 1) & (d.etapa == e)).astype(int)
for a in range(2011, 2023):
    d[f'C{a}'] = ((d.lic == 1) & (d.anio_grado == a)).astype(int)
d.to_csv(DAT / 'panel_cohortes_antiguedad.csv', index=False)
CTRL = 'C(lag)*lic + C(corte) + C(modalidad) + oficial + C(depto_prog_arm) + np.log(graduados)'
P = d[d.grupo.isin(['licenciatura', 'par']) & (d.familia != 'Sin par')]
A = d[d.grupo.isin(['licenciatura', 'administracion'])]
filas = []
especs = [('pares', P, ' + C(familia)'), ('administracion', A, ''),
          ('pares, departamentos no PDET', P[P.pdet_oferta == 0], ' + C(familia)'),
          ('pares, departamentos PDET', P[P.pdet_oferta == 1], ' + C(familia)'),
          ('pares, antigüedad de 1 a 6 años', P[P.lag <= 6], ' + C(familia)'),
          ('pares, sin cohortes 2019 y 2020', P[~P.anio_grado.isin([2019, 2020])], ' + C(familia)')]
for nombre, dd, fam in especs:
    for y in ['tasa', 'ibc_medio', 'mas15']:
        x = dd if y == 'tasa' else dd[dd.cotizantes > 0]
        if nombre.startswith('pares, sin cohortes'):
            x = x.copy()
        terms = ' + '.join(f'E_{e}' for e in ['antes', 'durante', 'despues'] if x[f'E_{e}'].sum())
        m = wls(f'{y} ~ lic + {terms} + {CTRL}{fam}', x, 'graduados' if y == 'tasa' else 'cotizantes')
        for e in ['antes', 'durante', 'despues']:
            if f'E_{e}' in m.params:
                filas.append({'comparacion': nombre, 'resultado': y, 'etapa': e, 'coef': m.params[f'E_{e}'],
                              'ee': m.bse[f'E_{e}'], 'p': m.pvalues[f'E_{e}'], 'n': int(m.nobs),
                              'programas': x.codigo_programa.nunique(), 'instituciones': x.codigo_ies.nunique()})
y1 = pd.DataFrame(filas)
y1.to_csv(OUT / 'Y1_cohortes_igual_antiguedad.csv', index=False)
# por año de cohorte (pares), referencia 2016
t = ' + '.join(f'C{a}' for a in range(2011, 2023) if a != 2016)
m = wls(f'tasa ~ lic + {t} + {CTRL} + C(familia)', P)
y1b = pd.DataFrame({'cohorte': [a for a in range(2011, 2023)],
                    'coef': [m.params.get(f'C{a}', 0.0) for a in range(2011, 2023)],
                    'ee': [m.bse.get(f'C{a}', 0.0) for a in range(2011, 2023)]})
y1b.to_csv(OUT / 'Y1b_cohortes_por_anio.csv', index=False)
# niveles a 4-6 años del grado
x = d[d.lag.between(4, 6)]
y1c = x.groupby(['anio_grado', 'grupo']).apply(
    lambda z: pd.Series({'tasa': np.average(z.tasa, weights=z.graduados), 'programas': z.codigo_programa.nunique()})).reset_index()
y1c.to_csv(OUT / 'Y1c_niveles_4a6.csv', index=False)
print(y1[y1.resultado == 'tasa'].round(4).to_string())
print(y1b.round(4).to_string())

# figura
plt.rcParams['font.family'] = 'Liberation Serif'
fig, ax = plt.subplots(figsize=(6.5, 2.9), dpi=300)
ax.axvspan(2016.5, 2019.5, color='#ececea', zorder=0)
ax.axhline(0, color='#8a8984', lw=0.8)
ax.errorbar(y1b.cohorte, 100 * y1b.coef, yerr=196 * y1b.ee, fmt='o', color='#2a2a28', ecolor='#8a8984', elinewidth=1,
            capsize=2.5, ms=4.5)
ax.set_xticks(range(2011, 2023))
ax.set_xlabel('Cohorte de grado', fontsize=9)
ax.set_ylabel('Diferencia frente a la\ncohorte 2016 (puntos)', fontsize=9)
ax.tick_params(labelsize=8.5)
for s in ('top', 'right'):
    ax.spines[s].set_visible(False)
ax.text(2018, ax.get_ylim()[1] * 0.92, 'Vigencia del régimen', ha='center', va='top', fontsize=8.5, color='#52514e')
fig.tight_layout()
fig.savefig(OUT / 'Figura_cohortes_igual_antiguedad.png', dpi=300, facecolor='white')
plt.close(fig)

# ------------------------------------------------------------------ Y2
comp = pd.read_csv(FP / 'compendio_2016_educacion.csv')
comp['brecha_vinc'] = comp.vinc_educ_univ - comp.vinc_univ_total
comp['razon_ingreso'] = comp.ingreso_educ_univ / comp.ingreso_univ_total
comp['fuente'] = 'Compendio estadístico (MEN, 2016); todos los cotizantes; Ciencias de la educación, universitario'
pc = pd.read_csv(DAT / 'panel_campos.csv', low_memory=False)
pc = pc[pc.campo2 != 'Educación (no licenciaturas)']
rec = []
for a in range(2019, 2023):
    x = pc[pc.cohorte == a]
    L, O = x[x.lic == 1], x[x.lic == 0]
    il = np.average(L.ibc_medio.dropna(), weights=L.loc[L.ibc_medio.notna(), 'cotizantes'])
    io = np.average(O.ibc_medio.dropna(), weights=O.loc[O.ibc_medio.notna(), 'cotizantes'])
    rec.append({'cohorte': a, 'brecha_vinc': 100 * (L.cotizantes.sum() / L.graduados.sum() - O.cotizantes.sum() / O.graduados.sum()),
                'razon_ingreso': il / io, 'fuente': 'Bases IBC del Observatorio; dependientes; licenciaturas frente a los demás universitarios'})
y2 = pd.concat([comp[['cohorte', 'brecha_vinc', 'razon_ingreso', 'fuente']], pd.DataFrame(rec)])
y2.to_csv(OUT / 'Y2_serie_larga_recien_graduados.csv', index=False)
print(y2.round(3).to_string())


# ------------------------------------------------------------------ Y3 y Y4
def norm(s):
    s = unicodedata.normalize('NFKD', str(s)).encode('ascii', 'ignore').decode().upper()
    return re.sub(r'\s+', ' ', re.sub(r'[^A-Z0-9 ]', ' ', s)).strip()


gr = pd.read_parquet(BASES / 'graduados' / 'SNIES_graduados_2001_2023.parquet',
                     columns=['programa_nombre', 'nivel_academico_arm', 'graduados', 'grupo'])
gr = gr[gr.nivel_academico_arm == 'Pregrado']
gr['pn'] = gr.programa_nombre.map(norm)
mapa = (gr.groupby(['pn', 'grupo']).graduados.sum().reset_index().sort_values('graduados')
        .drop_duplicates('pn', keep='last').set_index('pn').grupo)


def grupo(pn):
    if pn.startswith('LICENCIATURA'):
        return 'licenciatura'
    g_ = mapa.get(pn)
    return g_ if g_ in ('par', 'administracion') else ('otro' if g_ else 'sin_cruce')


T = pd.read_csv(FP / 'tablero_tasas_2017_2023.csv')
T = pd.concat([T[T.hoja.isin(['2017', '2018'])], T[T.hoja == '2019-2023']])
T = T[T.tasa > 0].copy()
T['grupo'] = T.programa_norm.map(grupo)
T['peso'] = T.programa_norm.map(gr.groupby('pn').graduados.sum())
T = T.dropna(subset=['peso'])
y3 = (T[T.grupo.isin(['licenciatura', 'par', 'administracion', 'otro'])].groupby(['corte', 'grupo'])
      .apply(lambda x: pd.Series({'nombres': x.programa_norm.nunique(), 'tasa': np.average(x.tasa, weights=x.peso)}))
      .reset_index())
y3.to_csv(OUT / 'Y3_acervo_tasa_tablero.csv', index=False)
print(y3.pivot(index='corte', columns='grupo', values='tasa').round(1).to_string())

MID = dict(zip(['1 SMMLV', 'Entre 1 y 1,5 SMMLV', 'Entre 1,5 y 2,5 SMMLV', 'Entre 2,5 y 4 SMMLV', 'Entre 4 y 6 SMMLV',
                'Entre 6 y 9 SMMLV', 'Más de 9 SMMLV'], M))
Rt = pd.read_csv(FP / 'tablero_rangos_2014_2016.csv')
Rt['fuente'] = 'tablero'
ibp = pd.read_parquet(BASES / 'ibc' / 'IBC_OLE_consolidado.parquet', columns=['corte', 'programa', 'nivel_academico_arm'] + R)
ibp = ibp[ibp.nivel_academico_arm == 'Pregrado']
ibp['programa_norm'] = ibp.programa.map(norm)
B = ibp.groupby(['corte', 'programa_norm'])[R].sum().reset_index().melt(['corte', 'programa_norm'], var_name='r', value_name='cotizantes')
B['rango'] = B.r.map(dict(zip(R, MID)))
B['fuente'] = 'bases'
AA = pd.concat([Rt[['corte', 'programa_norm', 'rango', 'cotizantes', 'fuente']], B[['corte', 'programa_norm', 'rango', 'cotizantes', 'fuente']]])
AA['grupo'] = AA.programa_norm.map(grupo)
AA['mid'] = AA.rango.map(MID)
AA['alto'] = AA.mid >= 2
cob = AA.groupby('corte').apply(lambda x: x.loc[x.grupo != 'sin_cruce', 'cotizantes'].sum() / x.cotizantes.sum())
y4 = (AA[AA.grupo.isin(['licenciatura', 'par', 'administracion', 'otro'])].groupby(['corte', 'grupo'])
      .apply(lambda x: pd.Series({'cotizantes': x.cotizantes.sum(), 'ibc_medio': np.average(x.mid, weights=x.cotizantes),
                                  'mas15': x.loc[x.alto, 'cotizantes'].sum() / x.cotizantes.sum()})).reset_index())
y4['cobertura_nombres'] = y4.corte.map(cob)
y4.to_csv(OUT / 'Y4_acervo_ibc.csv', index=False)
print(y4.round(3).to_string())

# ------------------------------------------------------------------ Y5
y5 = pd.read_csv(FP / 'indicadores_educacion.csv')
y5 = y5[~y5.indicador.str.startswith('Ya venía')]
y5.to_csv(OUT / 'Y5_encuestas_seguimiento.csv', index=False)

libro = OUT / 'Resultados_policy_paper.xlsx'
with pd.ExcelWriter(libro, mode='a', if_sheet_exists='replace', engine='openpyxl') as w:
    y1.to_excel(w, sheet_name='Y1_cohortes_antiguedad', index=False)
    y1b.to_excel(w, sheet_name='Y1b_cohortes_por_anio', index=False)
    y1c.to_excel(w, sheet_name='Y1c_niveles_4a6', index=False)
    y2.to_excel(w, sheet_name='Y2_serie_larga', index=False)
    y3.to_excel(w, sheet_name='Y3_acervo_tasa', index=False)
    y4.to_excel(w, sheet_name='Y4_acervo_ibc', index=False)
    y5.to_excel(w, sheet_name='Y5_encuestas', index=False)
print('ok')
