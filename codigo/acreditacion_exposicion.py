# -*- coding: utf-8 -*-
"""Acreditación y exposición al régimen sin historia de acreditación por programa.
Reconstruye, con las bases ya procesadas, lo que la historia por programa habría permitido describir:
 (a) el acervo de licenciaturas acreditadas en 2021-2023 frente a las cifras publicadas de 2016 y 2019;
 (b) la cobertura de la acreditación en 2021 por grupo de exposición definido por la norma (primera etapa);
 (c) la asociación entre acreditación e inserción dentro de cada grupo de exposición (cohortes 2021-2022).
Lee datos/panel_oferta.csv y datos/panel_insercion.csv; escribe salidas/X1 a X3 y las hojas X del libro de resultados."""
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf

from config import PANELES as DAT, SALIDAS as SAL  # rutas en config.py
MIN_GRAD = 10
of = pd.read_csv(DAT / 'panel_oferta.csv', low_memory=False)
ins = pd.read_csv(DAT / 'panel_insercion.csv', low_memory=False)

# exposición por linaje: el registro nuevo hereda la exposición del código al que reemplazó
exp_cod = of[of.lic == 1].drop_duplicates('codigo_programa').set_index('codigo_programa')['exposicion']
for d in (of, ins):
    d['exposicion_linaje'] = d['linaje'].map(exp_cod).fillna(d['exposicion'])
    d.loc[d.lic != 1, 'exposicion_linaje'] = np.nan

# ------------------------------------------------------------------ (a) acervo
L = of[of.lic == 1]
filas = []
for a in (2021, 2022, 2023):
    x = L[(L.anio == a) & (L.primer_curso > 0)]
    filas.append({'anio': a, 'fuente': 'SNIES, cálculo propio (licenciaturas que admiten estudiantes)',
                  'licenciaturas': len(x), 'acreditadas': int((x.acreditado_anio == 1).sum())})
x1 = pd.DataFrame([{'anio': 2016, 'fuente': 'Rodríguez-Ávila et al. (2021)', 'licenciaturas': 501, 'acreditadas': 89},
                   {'anio': 2019, 'fuente': 'Rodríguez-Ávila et al. (2021)', 'licenciaturas': 419, 'acreditadas': 211}] + filas)
x1['proporcion'] = x1.acreditadas / x1.licenciaturas
x1.to_csv(SAL / 'X1_acervo_acreditadas.csv', index=False)
print(x1.round(3).to_string())

# ------------------------------------------------------------------ (b) primera etapa: cobertura 2021 por exposición
filas = []
for var in ('exposicion', 'exposicion_linaje'):
    for universo, cond in [('admiten estudiantes en 2021', (L.anio == 2021) & (L.primer_curso > 0)),
                           ('con graduados en 2021 o 2022', L.anio.isin([2021, 2022]) & (L.graduados > 0))]:
        x = L[cond & L.acreditado_anio.notna()].sort_values('anio').drop_duplicates('codigo_programa', keep='last')
        for e, g in x.groupby(var):
            filas.append({'definicion': var, 'universo': universo, 'exposicion': e, 'licenciaturas': len(g),
                          'acreditadas': int(g.acreditado_anio.sum()), 'proporcion': g.acreditado_anio.mean(),
                          'oficial': g.oficial.mean(), 'pdet': g.pdet_oferta.mean()})
P_ = of[(of.grupo == 'par') & (of.anio == 2021) & (of.primer_curso > 0) & of.acreditado_anio.notna()]
filas.append({'definicion': 'referencia', 'universo': 'admiten estudiantes en 2021', 'exposicion': 'Pares disciplinares',
              'licenciaturas': len(P_), 'acreditadas': int(P_.acreditado_anio.sum()), 'proporcion': P_.acreditado_anio.mean(),
              'oficial': P_.oficial.mean(), 'pdet': P_.pdet_oferta.mean()})
x2 = pd.DataFrame(filas)
x2.to_csv(SAL / 'X2_cobertura_por_exposicion.csv', index=False)
print(x2.round(3).to_string())

# ------------------------------------------------------------------ (c) acreditación e inserción dentro de cada grupo
CTRL = 'C(modalidad) + oficial + C(depto_prog_arm) + np.log(graduados) + C(cohorte)'


def wls(f, d, cl='codigo_ies'):
    return smf.wls(f, data=d, weights=d['graduados']).fit(cov_type='cluster', cov_kwds={'groups': pd.factorize(d[cl])[0]})


m = ins[(ins.lic == 1) & (ins.cohorte >= 2021) & (ins.graduados >= MIN_GRAD) & ins.acreditado.notna()].dropna(subset=['tasa']).copy()
m['depto_prog_arm'] = m['depto_prog_arm'].fillna('ND')
filas = []
for var in ('exposicion', 'exposicion_linaje'):
    for y in ('tasa', 'ibc_medio'):
        d = m[m.cotizantes > 0] if y != 'tasa' else m
        d = d.copy()
        for e in ('E1', 'E2', 'E3'):
            d[f'ac_{e}'] = ((d[var] == e) & (d.acreditado == 1)).astype(int)
        mod = wls(f'{y} ~ ac_E1 + ac_E2 + ac_E3 + C({var}) + C(familia) + {CTRL}', d)
        m0 = wls(f'{y} ~ acreditado + C({var}) + C(familia) + {CTRL}', d)
        for e in ('E1', 'E2', 'E3'):
            g = d[d[var] == e]
            w = lambda s: np.average(g.loc[s, y], weights=g.loc[s, 'graduados'])
            filas.append({'definicion': var, 'resultado': y, 'exposicion': e, 'coef': mod.params[f'ac_{e}'],
                          'ee': mod.bse[f'ac_{e}'], 'p': mod.pvalues[f'ac_{e}'],
                          'prog_acred': g[g.acreditado == 1].codigo_programa.nunique(),
                          'prog_no_acred': g[g.acreditado == 0].codigo_programa.nunique(),
                          'media_acred': w(g.acreditado == 1), 'media_no_acred': w(g.acreditado == 0),
                          'no_acred_en_cierre': g[g.acreditado == 0].en_cierre.mean(), 'n': int(mod.nobs),
                          'instituciones': d.codigo_ies.nunique()})
        filas.append({'definicion': var, 'resultado': y, 'exposicion': 'Todas', 'coef': m0.params['acreditado'],
                      'ee': m0.bse['acreditado'], 'p': m0.pvalues['acreditado'],
                      'prog_acred': d[d.acreditado == 1].codigo_programa.nunique(),
                      'prog_no_acred': d[d.acreditado == 0].codigo_programa.nunique(), 'n': int(m0.nobs),
                      'instituciones': d.codigo_ies.nunique()})
        # contraste E1 frente a E2 y E3
        t = mod.t_test('ac_E1 - ac_E2 = 0'); t3 = mod.t_test('ac_E1 - ac_E3 = 0')
        filas.append({'definicion': var, 'resultado': y, 'exposicion': 'E1 − E2', 'coef': float(t.effect[0]), 'ee': float(t.sd[0][0]),
                      'p': float(t.pvalue)})
        filas.append({'definicion': var, 'resultado': y, 'exposicion': 'E1 − E3', 'coef': float(t3.effect[0]), 'ee': float(t3.sd[0][0]),
                      'p': float(t3.pvalue)})
x3 = pd.DataFrame(filas)
x3.to_csv(SAL / 'X3_acreditacion_por_exposicion.csv', index=False)
print(x3.round(3).to_string())

# sin los programas en cierre (solo los que siguen admitiendo)
d = m[m.en_cierre == 0].copy()
for e in ('E1', 'E2', 'E3'):
    d[f'ac_{e}'] = ((d['exposicion'] == e) & (d.acreditado == 1)).astype(int)
print('sin programas en cierre:', d.groupby(['exposicion', 'acreditado']).codigo_programa.nunique().to_dict())

libro = SAL / 'Resultados_policy_paper.xlsx'
if libro.exists():
    with pd.ExcelWriter(libro, mode='a', if_sheet_exists='replace', engine='openpyxl') as w:
        x1.to_excel(w, sheet_name='X1_acervo', index=False)
        x2.to_excel(w, sheet_name='X2_cobertura_exposicion', index=False)
        x3.to_excel(w, sheet_name='X3_acred_por_exposicion', index=False)
print('ok')
