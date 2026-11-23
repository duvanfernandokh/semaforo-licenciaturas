# -*- coding: utf-8 -*-
"""Pruebas adicionales de inferencia y definición (complemento de analisis_policy_paper.py).
  P1. Ecuación (2) con errores agrupados en dos vías (institución y departamento).
  P2. Bootstrap wild por conglomerados (restringido, pesos de Rademacher) para la brecha de la ecuación (2)
      y para el cambio de la brecha de la ecuación (4).
  P3. Bootstrap wild por conglomerados para los coeficientes 2016-2023 del estudio de eventos (primer curso frente a pares).
  P4. Variante de definición del grupo tratado por campo detallado CINE-F (011x).
Uso: python pruebas_adicionales.py   (lee datos/panel_insercion.csv y datos/panel_oferta.csv)"""
from pathlib import Path

import numpy as np
import pandas as pd
import patsy
import statsmodels.formula.api as smf

from config import PANELES as DAT, SALIDAS as OUT, DATOS  # rutas en config.py
MIN_GRAD, REF, B, SEMILLA = 10, 2014, 9999, 20261110
CTRL = 'C(modalidad) + oficial + C(depto_prog_arm) + np.log(graduados) + C(cohorte)'
rng = np.random.default_rng(SEMILLA)
FILAS = []


def muestra(ins, comp='par'):
    d = ins[ins['grupo'].isin(['licenciatura', comp]) & (ins['graduados'] >= MIN_GRAD)].copy()
    if comp == 'par':
        d = d[d['familia'] != 'Sin par']
    d = d.dropna(subset=['tasa'])
    d['depto_prog_arm'] = d['depto_prog_arm'].fillna('ND')
    return d.reset_index(drop=True)


def wild(y, x, Z, grupos, w=None, reps=B):
    """Bootstrap wild por conglomerados con la nula impuesta (H0: beta = 0) para un solo coeficiente.
    y, x: vectores; Z: matriz de controles (incluye constante y efectos fijos); w: ponderadores."""
    y, x = np.asarray(y, float), np.asarray(x, float)
    if w is not None:
        s = np.sqrt(np.asarray(w, float))
        y, x, Z = y * s, x * s, Z * s[:, None]
    Q, _ = np.linalg.qr(Z)
    mz = lambda v: v - Q @ (Q.T @ v)
    xr, yr = mz(x), mz(y)                      # FWL
    sxx = xr @ xr
    g = pd.factorize(grupos)[0]
    G = g.max() + 1
    ind = np.zeros((len(y), G)); ind[np.arange(len(y)), g] = 1

    def t_de(yy):
        b = xr @ yy / sxx
        e = yy - xr * b
        sc = ind.T @ (xr * e)
        return b, b / np.sqrt((sc ** 2).sum() / sxx ** 2)

    b0, t0 = t_de(yr)
    ur = yr                                    # residuos del modelo restringido (beta = 0), ya sin Z
    ts = np.empty(reps)
    for r in range(reps):
        v = rng.choice([-1.0, 1.0], size=G)[g]
        ts[r] = t_de(mz(ur * v))[1]
    return b0, t0, float((np.abs(ts) >= abs(t0)).mean()), G


def guarda(prueba, detalle, coef, ee=np.nan, p=np.nan, p_wild=np.nan, G=np.nan, n=np.nan):
    FILAS.append(dict(prueba=prueba, detalle=detalle, coef=coef, ee=ee, p=p, p_wild=p_wild, conglomerados=G, n=n))
    print(f'{prueba:28s} {detalle:62s} coef={coef: .4f} ee={ee: .4f} p={p: .4f} p_wild={p_wild: .4f} G={G} n={n}', flush=True)


def main():
    ins = pd.read_csv(DAT / 'panel_insercion.csv', dtype={'codigo_programa': str, 'codigo_ies': str, 'linaje': str})
    of = pd.read_csv(DAT / 'panel_oferta.csv', dtype={'codigo_programa': str, 'codigo_ies': str}, low_memory=False)
    d = muestra(ins, 'par')
    f2 = f'tasa ~ lic + C(familia) + {CTRL}'

    # ---- P1. dos vías
    gi, gd = pd.factorize(d['codigo_ies'])[0], pd.factorize(d['depto_prog_arm'])[0]
    m_ies = smf.wls(f2, d, weights=d['graduados']).fit(cov_type='cluster', cov_kwds={'groups': gi})
    m_dep = smf.wls(f2, d, weights=d['graduados']).fit(cov_type='cluster', cov_kwds={'groups': gd})
    m_2v = smf.wls(f2, d, weights=d['graduados']).fit(cov_type='cluster', cov_kwds={'groups': np.column_stack([gi, gd])})
    guarda('P1 Dos vías', 'Ec. (2), errores agrupados por institución y departamento', m_2v.params['lic'], m_2v.bse['lic'],
           m_2v.pvalues['lic'], G=f'{gi.max() + 1} x {gd.max() + 1}', n=int(m_2v.nobs))

    # ---- P2. wild, ecuación (2)
    yv, X = patsy.dmatrices(f2, d, return_type='dataframe')
    Z = X.drop(columns='lic').to_numpy()
    for nombre, grp, m in [('institución', d['codigo_ies'], m_ies), ('departamento', d['depto_prog_arm'], m_dep)]:
        b, t, pw, G = wild(yv.iloc[:, 0], X['lic'], Z, grp, d['graduados'])
        guarda('P2 Wild ec. (2)', f'Brecha de vinculación; conglomerados por {nombre}', b, m.bse['lic'], m.pvalues['lic'], pw, G, len(d))
    # ---- P2b. wild, ecuación (4) con efectos fijos de programa (transformación intragrupo ponderada)
    d4 = d.copy()
    d4['licpost'] = d4['lic'] * d4['post']
    yv4, X4 = patsy.dmatrices('tasa ~ licpost + C(cohorte) + C(codigo_programa)', d4, return_type='dataframe')
    m4 = smf.wls('tasa ~ licpost + C(cohorte) + C(codigo_programa)', d4, weights=d4['graduados']).fit(
        cov_type='cluster', cov_kwds={'groups': gi})
    b, t, pw, G = wild(yv4.iloc[:, 0], X4['licpost'], X4.drop(columns='licpost').to_numpy(), d4['codigo_ies'], d4['graduados'])
    guarda('P2 Wild ec. (4)', 'Cambio de la brecha (Lic x Post); conglomerados por institución', b, m4.bse['licpost'],
           m4.pvalues['licpost'], pw, G, len(d4))

    # ---- P3. wild, estudio de eventos (primer curso frente a pares)
    c = of[of['grupo'].isin(['licenciatura', 'par'])].copy()
    c['celda'] = c['grupo'] + '|' + c['familia'] + '|' + c['depto_prog_arm'].fillna('ND')
    g = c.groupby(['celda', 'anio']).agg(primer_curso=('primer_curso', 'sum'), lic=('lic', 'max'),
                                         depto=('depto_prog_arm', 'first')).reset_index()
    full = pd.MultiIndex.from_product([g['celda'].unique(), range(2010, 2024)], names=['celda', 'anio'])
    g = g.set_index(['celda', 'anio']).reindex(full).reset_index()
    g['primer_curso'] = g['primer_curso'].fillna(0)
    g['lic'] = g.groupby('celda')['lic'].transform('max'); g['depto'] = g.groupby('celda')['depto'].transform('first').fillna('ND')
    g['y'] = np.log1p(g['primer_curso'])
    terminos = []
    for k in range(2010, 2024):
        if k != REF:
            g[f'lic_{k}'] = ((g['lic'] == 1) & (g['anio'] == k)).astype(int); terminos.append(f'lic_{k}')
    fe = ' + '.join(terminos) + ' + C(celda) + C(anio)'
    me = smf.ols('y ~ ' + fe, g).fit(cov_type='cluster', cov_kwds={'groups': pd.factorize(g['depto'])[0]})
    yv, X = patsy.dmatrices('y ~ ' + fe, g, return_type='dataframe')
    for k in range(2016, 2024):
        t = f'lic_{k}'
        b, tt, pw, G = wild(yv.iloc[:, 0], X[t], X.drop(columns=t).to_numpy(), g['depto'], reps=2999)
        guarda('P3 Wild eventos', f'Primer curso frente a pares, coeficiente de {k}', b, me.bse[t], me.pvalues[t], pw, G, len(g))
    for e, (a, z) in {'E1': (2016, 2017), 'E2': (2018, 2019), 'E3': (2020, 2023)}.items():
        g[f'lic_{e}'] = ((g['lic'] == 1) & g['anio'].between(a, z)).astype(int)
    fet = 'lic_E1 + lic_E2 + lic_E3 + C(celda) + C(anio)'
    mt = smf.ols('y ~ ' + fet, g).fit(cov_type='cluster', cov_kwds={'groups': pd.factorize(g['depto'])[0]})
    yv, X = patsy.dmatrices('y ~ ' + fet, g, return_type='dataframe')
    for e in ['E1', 'E2', 'E3']:
        t = f'lic_{e}'
        b, tt, pw, G = wild(yv.iloc[:, 0], X[t], X.drop(columns=t).to_numpy(), g['depto'], reps=2999)
        guarda('P3 Wild etapas', f'Primer curso frente a pares, etapa {e}', b, mt.bse[t], mt.pvalues[t], pw, G, len(g))

    # ---- P4. definición por campo detallado CINE-F
    gr = pd.read_parquet(DATOS / 'graduados' / 'SNIES_graduados_2001_2023.parquet',
                         columns=['codigo_programa', 'anio', 'id_cine_detallado_programa'])
    gr['codigo_programa'] = gr['codigo_programa'].astype(str)
    cine = gr.dropna(subset=['id_cine_detallado_programa']).sort_values('anio').groupby('codigo_programa')[
        'id_cine_detallado_programa'].last().astype(str).str.replace('.0', '', regex=False)
    d['cine_det'] = d['codigo_programa'].map(cine)
    print(d[d['lic'] == 1].drop_duplicates('codigo_programa')['cine_det'].value_counts(dropna=False).to_string())
    for nombre, cods in [('CINE 0112-0114 (formación de docentes)', ['112', '113', '114']),
                         ('CINE 0111-0114 (campo específico Educación)', ['111', '112', '113', '114'])]:
        dd = d[(d['lic'] == 0) | d['cine_det'].isin(cods)]
        m = smf.wls(f2, dd, weights=dd['graduados']).fit(cov_type='cluster', cov_kwds={'groups': pd.factorize(dd['codigo_ies'])[0]})
        guarda('P4 Definición CINE', f'Ec. (2), licenciaturas en {nombre}; {dd[dd.lic == 1].codigo_programa.nunique()} lic.',
               m.params['lic'], m.bse['lic'], m.pvalues['lic'], G=dd['codigo_ies'].nunique(), n=int(m.nobs))

    t = pd.DataFrame(FILAS)
    t.to_csv(OUT / 'Pruebas_adicionales.csv', index=False, encoding='utf-8')
    with pd.ExcelWriter(OUT / 'Resultados_policy_paper.xlsx', engine='openpyxl', mode='a', if_sheet_exists='replace') as xl:
        t.to_excel(xl, sheet_name='R_adicionales', index=False)
    print('ok')


if __name__ == '__main__':
    main()
