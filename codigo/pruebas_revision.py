# -*- coding: utf-8 -*-
"""Pruebas adicionales de la revisión de la asesora (diciembre de 2026).
  V1  Igualdad de los coeficientes de exposición E1 = E2 = E3 (ecuación 5).
  V2  Bootstrap wild por institución para todos los coeficientes de la Tabla 4 (Rademacher, nula impuesta).
  V3  Bootstrap wild por departamento con pesos de Webb para la brecha (2) y el cambio (4): cota conservadora.
  V4  Ecuaciones (2), (3) y (5) sin ponderar por graduados.
  V5  Ecuación (2) sin las cinco instituciones con más graduados y solo con programas presenciales.
  V6  Placebo con 1.000 reasignaciones de «licenciatura» dentro de cada familia.
  V7  Ecuación (1): seno hiperbólico inverso, Poisson pseudo-máxima verosimilitud, tendencia lineal propia de las
      licenciaturas y sensibilidad de magnitudes relativas a la Rambachan y Roth (2023).
  V8  Ecuación (6): igualdad PDET y no PDET, referencias alternativas y cortes sin el concurso de 2022.
  V9  Embudo de la muestra de licenciaturas.
  V10 Escenario de sensibilidad a la medición de los docentes oficiales (FOMAG).
  V11 Premio de la acreditación dentro de las licenciaturas (combinación lineal de la ecuación 3).
Uso: python pruebas_revision.py   (lee datos/paneles/; escribe salidas/Pruebas_revision.csv y la hoja V_revision)"""
import numpy as np
import pandas as pd
import patsy
import statsmodels.api as sm
import statsmodels.formula.api as smf

from config import PANELES as DAT, SALIDAS as OUT
from pruebas_adicionales import muestra

CTRL = 'C(modalidad) + oficial + C(depto_prog_arm) + np.log(graduados) + C(cohorte)'
REF, SEMILLA = 2014, 20261201
rng = np.random.default_rng(SEMILLA)
FILAS = []
WEBB = np.array([-np.sqrt(1.5), -1, -np.sqrt(.5), np.sqrt(.5), 1, np.sqrt(1.5)])


def guarda(bloque, detalle, coef=np.nan, ee=np.nan, p=np.nan, extra='', n=np.nan, **k):
    FILAS.append(dict(bloque=bloque, detalle=detalle, coef=coef, ee=ee, p=p, extra=extra, n=n, **k))
    print(f'{bloque:6s} {detalle:70s} {coef: .4f} ({ee: .4f}) p={p: .4f} {extra}', flush=True)


def wls(f, d, w=True, cl='codigo_ies'):
    mod = smf.wls(f, d, weights=d['graduados']) if w else smf.ols(f, d)
    return mod.fit(cov_type='cluster', cov_kwds={'groups': pd.factorize(d[cl])[0]})


def wild(f, d, termino, cl='codigo_ies', reps=4999, pesos='rademacher', w=True):
    """Bootstrap wild por conglomerados con la nula impuesta (beta = 0) para un coeficiente (FWL)."""
    yv, X = patsy.dmatrices(f, d, return_type='dataframe')
    dd = d.loc[X.index]
    y, x, Z = yv.iloc[:, 0].to_numpy(float), X[termino].to_numpy(float), X.drop(columns=termino).to_numpy(float)
    if w:
        s = np.sqrt(dd['graduados'].to_numpy(float))
        y, x, Z = y * s, x * s, Z * s[:, None]
    Q, _ = np.linalg.qr(Z)
    mz = lambda v: v - Q @ (Q.T @ v)
    xr, yr = mz(x), mz(y)
    sxx = xr @ xr
    g = pd.factorize(dd[cl])[0]
    G = g.max() + 1
    ind = np.zeros((len(y), G)); ind[np.arange(len(y)), g] = 1

    def t_de(yy):
        b = xr @ yy / sxx
        sc = ind.T @ (xr * (yy - xr * b))
        return b / np.sqrt((sc ** 2).sum() / sxx ** 2)

    t0 = t_de(yr)
    ts = np.empty(reps)
    for r in range(reps):
        v = (rng.choice([-1.0, 1.0], size=G) if pesos == 'rademacher' else rng.choice(WEBB, size=G))[g]
        ts[r] = t_de(mz(yr * v))
    return float((np.abs(ts) >= abs(t0)).mean()), G


def tabla4(ins):
    """V1, V2, V4, V5 y V11 sobre la muestra de la Tabla 4."""
    for comp in ['par', 'administracion']:
        fam = ' + C(familia)' if comp == 'par' else ''
        for y in ['tasa', 'ibc_medio', 'prop_mas_1_5']:
            d = muestra(ins, comp)
            d = d.dropna(subset=[y])
            if y != 'tasa':
                d = d[d['cotizantes'] > 0]
            d = d.reset_index(drop=True)
            cuenta = dict(lic=d[d.lic == 1].codigo_programa.nunique(), comp=d[d.lic == 0].codigo_programa.nunique(),
                          ies=d.codigo_ies.nunique())
            guarda('N', f'{comp} {y}: licenciaturas, programas de comparación, instituciones', extra=str(cuenta), n=len(d))
            especs = {}
            f2 = f'{y} ~ lic{fam} + {CTRL}'
            especs['(2) lic'] = (f2, d, 'lic')
            d['licpost'] = d['lic'] * d['post']
            especs['(4) lic x post'] = (f'{y} ~ licpost + C(codigo_programa) + C(cohorte)', d, 'licpost')
            if comp == 'par':
                d3 = d[(d.cohorte >= 2021) & d.acreditado.notna()].copy()
                d3['licacred'] = d3['lic'] * d3['acreditado']
                f3 = f'{y} ~ lic + acreditado + licacred{fam} + {CTRL}'
                especs['(3) lic x acred'] = (f3, d3, 'licacred')
                for e in ['E1', 'E2', 'E3']:
                    d[f'lic_{e}'] = ((d.lic == 1) & (d.exposicion == e)).astype(int)
                f5 = f'{y} ~ lic_E1 + lic_E2 + lic_E3{fam} + {CTRL}'
                for e in ['E1', 'E2', 'E3']:
                    especs[f'(5) lic x {e}'] = (f5, d, f'lic_{e}')
                d['lic_pres'] = ((d.lic == 1) & (d.modalidad == 'Presencial')).astype(int)
                d['lic_dv'] = ((d.lic == 1) & d.modalidad.isin(['Distancia', 'Virtual'])).astype(int)
                f6 = f'{y} ~ lic_pres + lic_dv{fam} + {CTRL}'
                especs['(2b) lic presencial'] = (f6, d, 'lic_pres')
                especs['(2b) lic distancia o virtual'] = (f6, d, 'lic_dv')
            for nombre, (f, dd, t) in especs.items():
                m = wls(f, dd)
                pw, G = wild(f, dd, t)
                guarda('V2', f'{comp} {y} {nombre}: wild por institución', m.params[t], m.bse[t], m.pvalues[t],
                       f'p_wild={pw:.4f}; G={G}', int(m.nobs), p_wild=pw)
            if comp != 'par':
                continue
            # V1 igualdad E1 = E2 = E3
            m5 = wls(f5, d)
            w = m5.wald_test('lic_E1 = lic_E2, lic_E2 = lic_E3', use_f=True, scalar=True)
            guarda('V1', f'{y}: igualdad E1 = E2 = E3 (F, EE por institución)', float(w.statistic), np.nan, float(w.pvalue),
                   f'E1-E3 = {m5.params["lic_E1"] - m5.params["lic_E3"]:.4f}', int(m5.nobs))
            # V11 premio de acreditación dentro de las licenciaturas (pares, 2021-2022)
            m3 = wls(f3, d3)
            c = m3.t_test('acreditado + licacred = 0')
            guarda('V11', f'{y}: acreditación en licenciaturas (acreditado + lic x acred), pares', float(np.ravel(c.effect)[0]),
                   float(np.ravel(c.sd)[0]), float(np.ravel(c.pvalue)[0]), n=int(m3.nobs))
            # V4 sin ponderar
            for nombre, f, dd, t in [('(2) lic', f2, d, 'lic'), ('(3) lic x acred', f3, d3, 'licacred'),
                                     ('(3) acreditado', f3, d3, 'acreditado'), ('(5) lic x E1', f5, d, 'lic_E1'),
                                     ('(5) lic x E2', f5, d, 'lic_E2'), ('(5) lic x E3', f5, d, 'lic_E3')]:
                m = wls(f, dd, w=False)
                guarda('V4', f'{y} {nombre}: sin ponderar', m.params[t], m.bse[t], m.pvalues[t], n=int(m.nobs))
            # V5 sin las cinco mayores instituciones y solo presencial
            top = d.groupby('codigo_ies').graduados.sum().nlargest(5)
            m = wls(f2, d[~d.codigo_ies.isin(top.index)])
            guarda('V5', f'{y} (2) sin las cinco instituciones con más graduados', m.params['lic'], m.bse['lic'],
                   m.pvalues['lic'], f'IES excluidas: {list(top.index)}; {top.sum() / d.graduados.sum():.1%} de los graduados',
                   int(m.nobs))
            dp = d[d.modalidad == 'Presencial']
            m = wls(f2, dp)
            guarda('V5', f'{y} (2) solo programas presenciales', m.params['lic'], m.bse['lic'], m.pvalues['lic'],
                   f'lic={dp[dp.lic == 1].codigo_programa.nunique()}', int(m.nobs))
            for nombre, (f, dd, t) in [('(3) lic x acred', (f3, d3[~d3.codigo_ies.isin(top.index)], 'licacred')),
                                       ('(5) lic x E1', (f5, d[~d.codigo_ies.isin(top.index)], 'lic_E1'))]:
                m = wls(f, dd)
                guarda('V5', f'{y} {nombre} sin las cinco mayores', m.params[t], m.bse[t], m.pvalues[t], n=int(m.nobs))
            if y == 'tasa':
                # V3 Webb por departamento
                for nombre, (f, dd, t) in [('(2) lic', especs['(2) lic']), ('(4) lic x post', especs['(4) lic x post'])]:
                    m = wls(f, dd, cl='depto_prog_arm')
                    for pesos in ['rademacher', 'webb']:
                        pw, G = wild(f, dd, t, cl='depto_prog_arm', reps=9999, pesos=pesos)
                        guarda('V3', f'{nombre}: wild por departamento, pesos {pesos}', m.params[t], m.bse[t], m.pvalues[t],
                               f'p_wild={pw:.4f}; G={G}', int(m.nobs), p_wild=pw)
                # V6 placebo 1.000
                obs = wls(f2, d).params['lic']
                progs = d[['codigo_programa', 'familia', 'lic']].drop_duplicates('codigo_programa')
                sims = []
                for _ in range(1000):
                    p = progs.copy()
                    p['lic'] = p.groupby('familia')['lic'].transform(lambda s: rng.permutation(s.values))
                    dd = d.drop(columns='lic').merge(p[['codigo_programa', 'lic']], on='codigo_programa')
                    sims.append(smf.wls(f2, dd, weights=dd['graduados']).fit().params['lic'])
                sims = np.array(sims)
                k = int((np.abs(sims) >= abs(obs)).sum())
                guarda('V6', 'Placebo: 1.000 reasignaciones de «licenciatura» dentro de cada familia', sims.mean(), sims.std(),
                       (k + 1) / 1001, f'réplicas >= |obs|: {k}; máximo |placebo| = {np.abs(sims).max():.4f}; obs = {obs:.4f}')
                print('Cinco mayores instituciones:', top.to_dict())


def oferta(of):
    """V7: sensibilidad de la ecuación (1), primer curso frente a pares."""
    c = of[of['grupo'].isin(['licenciatura', 'par'])].copy()
    c['celda'] = c['grupo'] + '|' + c['familia'] + '|' + c['depto_prog_arm'].fillna('ND')
    g = c.groupby(['celda', 'anio']).agg(primer_curso=('primer_curso', 'sum'), lic=('lic', 'max'),
                                         depto=('depto_prog_arm', 'first')).reset_index()
    full = pd.MultiIndex.from_product([g['celda'].unique(), range(2010, 2024)], names=['celda', 'anio'])
    g = g.set_index(['celda', 'anio']).reindex(full).reset_index()
    g['primer_curso'] = g['primer_curso'].fillna(0)
    g['lic'] = g.groupby('celda')['lic'].transform('max')
    g['depto'] = g.groupby('celda')['depto'].transform('first').fillna('ND')
    g['log1p'] = np.log1p(g.primer_curso)
    g['asinh'] = np.arcsinh(g.primer_curso)
    guarda('V7', f'Celdas con primer curso cero: {(g.primer_curso == 0).mean():.1%} de las celda-año', n=len(g))
    anios = [k for k in range(2010, 2024) if k != REF]
    for k in anios:
        g[f'L{k}'] = ((g.lic == 1) & (g.anio == k)).astype(int)
    for e, (a, z) in {'E1': (2016, 2017), 'E2': (2018, 2019), 'E3': (2020, 2023)}.items():
        g[f'L{e}'] = ((g.lic == 1) & g.anio.between(a, z)).astype(int)
    g['L2015b'] = ((g.lic == 1) & (g.anio == 2015)).astype(int)
    cl = {'groups': pd.factorize(g['depto'])[0]}
    fe = ' + C(celda) + C(anio)'
    ev = ' + '.join(f'L{k}' for k in anios)
    et = 'L2015b + LE1 + LE2 + LE3'
    res = {}
    for y in ['log1p', 'asinh']:
        m = smf.ols(f'{y} ~ {ev}{fe}', g).fit(cov_type='cluster', cov_kwds=cl)
        res[y] = m
        for k in anios:
            guarda('V7', f'{y} eventos {k}', m.params[f'L{k}'], m.bse[f'L{k}'], m.pvalues[f'L{k}'],
                   f'cambio % aprox = {100 * (np.exp(m.params[f"L{k}"]) - 1):.1f}')
        me = smf.ols(f'{y} ~ L2010 + L2011 + L2012 + L2013 + {et}{fe}', g).fit(cov_type='cluster', cov_kwds=cl)
        for e in ['LE1', 'LE2', 'LE3']:
            guarda('V7', f'{y} etapa {e[1:]}', me.params[e], me.bse[e], me.pvalues[e],
                   f'cambio % aprox = {100 * (np.exp(me.params[e]) - 1):.1f}')
    # PPML con efectos fijos de celda y año
    ev_pp = ' + '.join(f'L{k}' for k in anios)
    gp = g[g.groupby('celda').primer_curso.transform('sum') > 0]
    pp = smf.glm(f'primer_curso ~ {ev_pp}{fe}', gp, family=sm.families.Poisson()).fit(
        cov_type='cluster', cov_kwds={'groups': pd.factorize(gp['depto'])[0]}, maxiter=200)
    for k in anios:
        guarda('V7', f'PPML eventos {k}', pp.params[f'L{k}'], pp.bse[f'L{k}'], pp.pvalues[f'L{k}'],
               f'cambio % = {100 * (np.exp(pp.params[f"L{k}"]) - 1):.1f}')
    ppe = smf.glm(f'primer_curso ~ L2010 + L2011 + L2012 + L2013 + {et}{fe}', gp, family=sm.families.Poisson()).fit(
        cov_type='cluster', cov_kwds={'groups': pd.factorize(gp['depto'])[0]}, maxiter=200)
    for e in ['LE1', 'LE2', 'LE3']:
        guarda('V7', f'PPML etapa {e[1:]}', ppe.params[e], ppe.bse[e], ppe.pvalues[e],
               f'cambio % = {100 * (np.exp(ppe.params[e]) - 1):.1f}')
    # tendencia lineal propia de las licenciaturas, identificada con 2010-2014
    g['tend'] = g.lic * (g.anio - REF)
    post = ' + '.join(f'L{k}' for k in range(2015, 2024))
    mt = smf.ols(f'log1p ~ tend + {post}{fe}', g).fit(cov_type='cluster', cov_kwds=cl)
    guarda('V7', 'Tendencia lineal de las licenciaturas (por año, 2010-2014)', mt.params['tend'], mt.bse['tend'], mt.pvalues['tend'])
    for k in range(2015, 2024):
        guarda('V7', f'Con tendencia lineal: eventos {k}', mt.params[f'L{k}'], mt.bse[f'L{k}'], mt.pvalues[f'L{k}'],
               f'cambio % aprox = {100 * (np.exp(mt.params[f"L{k}"]) - 1):.1f}')
    mte = smf.ols(f'log1p ~ tend + {et}{fe}', g).fit(cov_type='cluster', cov_kwds=cl)
    for e in ['LE1', 'LE2', 'LE3']:
        guarda('V7', f'Con tendencia lineal: etapa {e[1:]}', mte.params[e], mte.bse[e], mte.pvalues[e],
               f'cambio % aprox = {100 * (np.exp(mte.params[e]) - 1):.1f}')
    # magnitudes relativas (Rambachan y Roth, 2023), cota conservadora: |delta_k| <= Mbar * maxDelta_pre * (k - 2014)
    m = res['log1p']
    pre = [m.params[f'L{k}'] for k in range(2010, 2014)] + [0.0]
    dmax = max(abs(b - a) for a, b in zip(pre[:-1], pre[1:]))
    guarda('V7', 'Mayor cambio entre años consecutivos antes de 2015 (log)', dmax)
    for k in range(2016, 2024):
        b, s = m.params[f'L{k}'], m.bse[f'L{k}']
        quiebre = max(0.0, (abs(b) - 1.96 * s) / (dmax * (k - REF)))
        guarda('V7', f'Magnitudes relativas {k}: Mbar de quiebre', b, s, m.pvalues[f'L{k}'], f'Mbar*={quiebre:.2f}',
               mbar=quiebre)


def cohortes():
    """V8: ecuación (6)."""
    d = pd.read_csv(DAT / 'panel_cohortes_antiguedad.csv', low_memory=False)
    d['depto_prog_arm'] = d.depto_prog_arm.fillna('ND')
    P = d[d.grupo.isin(['licenciatura', 'par']) & (d.familia != 'Sin par')].copy()
    CT = 'C(lag)*lic + C(corte) + C(modalidad) + oficial + C(depto_prog_arm) + np.log(graduados) + C(familia)'

    def etapas(x, cortes):
        x = x.copy()
        x['et'] = pd.cut(x.anio_grado, cortes[0], labels=cortes[1]).astype(str)
        ts = []
        for e in ['antes', 'transicion', 'durante', 'despues']:
            x[f'E_{e}'] = ((x.lic == 1) & (x.et == e)).astype(int)
            if x[f'E_{e}'].sum():
                ts.append(f'E_{e}')
        return x, ts

    base = ([2010, 2014, 2016, 2019, 2022], ['antes', 'ref', 'durante', 'despues'])
    variantes = {
        'Base: referencia 2015-2016': (P, base),
        'Referencia 2014-2016 (antes = 2011-2013)': (P, ([2010, 2013, 2016, 2019, 2022], ['antes', 'ref', 'durante', 'despues'])),
        'Referencia 2016 (antes = 2011-2015)': (P, ([2010, 2015, 2016, 2019, 2022], ['antes', 'ref', 'durante', 'despues'])),
        'Referencia 2013-2014 (antes = 2011-2012; 2015-2016 aparte)': (P, ([2010, 2012, 2014, 2016, 2019, 2022], ['antes', 'ref', 'transicion', 'durante', 'despues'])),
        'Cortes 2020-2022 (antes de los nombramientos del concurso de 2022)': (P[P.corte <= 2022], base),
        'Sin cohortes 2019 y 2020 (pandemia)': (P[~P.anio_grado.isin([2019, 2020])], base),
        'Sin ponderar': (P, base),
    }
    for nombre, (x, cortes) in variantes.items():
        x, ts = etapas(x, cortes)
        m = wls(f'tasa ~ lic + {" + ".join(ts)} + {CT}', x, w=(nombre != 'Sin ponderar'))
        for t in ts:
            guarda('V8', f'{nombre}: {t[2:]}', m.params[t], m.bse[t], m.pvalues[t], n=int(m.nobs))
    # igualdad PDET y no PDET (modelo conjunto con interacciones)
    x, ts = etapas(P, base)
    x['pdet'] = x.pdet_oferta.fillna(0).astype(int)
    inter = []
    for t in ts:
        x[f'{t}_pdet'] = x[t] * x.pdet
        inter.append(f'{t}_pdet')
    m = wls(f'tasa ~ lic + lic:pdet + {" + ".join(ts + inter)} + {CT} + C(lag):lic:pdet', x)
    for t in inter:
        guarda('V8', f'Diferencia PDET menos no PDET: {t[2:-5]}', m.params[t], m.bse[t], m.pvalues[t], n=int(m.nobs))
    w = m.wald_test(', '.join(f'{t} = 0' for t in inter[1:]), use_f=True, scalar=True)
    guarda('V8', 'Prueba conjunta PDET = no PDET (durante y después)', float(w.statistic), np.nan, float(w.pvalue))


def embudo(of, ins):
    lic = of[of.grupo == 'licenciatura']
    a = lic.codigo_programa.nunique()
    act = lic[(lic.anio >= 2013) & (lic.activo == 1)].codigo_programa.nunique()
    il = ins[ins.lic == 1]
    b = il.codigo_programa.nunique()
    c = il[il.familia != 'Sin par'].codigo_programa.nunique()
    m = muestra(ins, 'par')
    e = m[m.lic == 1].codigo_programa.nunique()
    for k, v in [('Licenciaturas en el panel de oferta 2010-2023', a), ('Activas en algún año 2013-2023', act),
                 ('Con graduados en alguna cohorte 2019-2022', b), ('De ellas, en una familia con par disciplinar', c),
                 ('Con al menos diez graduados en alguna cohorte (muestra de la Tabla 4)', e)]:
        guarda('V9', k, v)
    sp = il[il.familia == 'Sin par'].drop_duplicates('codigo_programa')
    guarda('V9', 'Licenciaturas con graduados sin par (familias sin programa disciplinar)', sp.codigo_programa.nunique(),
           extra=str(sp.nbc_programa.value_counts().head(6).to_dict()))
    # acreditadas: con graduados 2021-2022 frente a las que admiten estudiantes en 2021
    lg = il[il.cohorte.isin([2021, 2022])].groupby('codigo_programa').acreditado.max()
    adm = lic[(lic.anio == 2021) & (lic.primer_curso > 0)].groupby('codigo_programa').acreditado_anio.max()
    guarda('V9', 'Acreditadas entre licenciaturas con graduados 2021-2022', lg.mean(), extra=f'{int(lg.sum())} de {lg.notna().sum()}')
    guarda('V9', 'Acreditadas entre licenciaturas que admiten estudiantes en 2021', adm.mean(), extra=f'{int(adm.sum())} de {adm.notna().sum()}')
    cierre = of[of.grupo == 'licenciatura'].groupby('codigo_programa').cierre.max()
    gr_cierre = cierre.reindex(lg.index)
    guarda('V9', 'Licenciaturas con graduados 2021-2022 que estaban en cierre', gr_cierre.mean(),
           extra=f'acreditadas entre ellas: {lg[gr_cierre == 1].mean():.3f}; entre las demás: {lg[gr_cierre == 0].mean():.3f}')


def fomag(ins):
    """V10: cuánto tendría que subir la tasa medida de los licenciados para cambiar cada conclusión."""
    pc = pd.read_csv(DAT / 'panel_campos.csv', low_memory=False)
    pc = pc[pc.campo2 != 'Educación (no licenciaturas)']
    L = pc[pc.lic == 1]
    tasa_l = L.cotizantes.sum() / L.graduados.sum()
    guarda('V10', 'Tasa de los licenciados, cohortes 2019-2022 (universo de campos)', tasa_l, n=int(L.graduados.sum()))
    for nombre, brecha in [('frente a los demás campos (-5,3 pp)', 0.053), ('cambio a igual antigüedad, durante (-5,6 pp)', 0.056),
                           ('cambio a igual antigüedad, después (-3,9 pp)', 0.039)]:
        guarda('V10', f'Aumento necesario de la tasa de licenciados para anular la brecha {nombre}', brecha, extra=(
            f'{brecha / tasa_l:.1%} más cotizantes que los medidos; {brecha * L.graduados.sum() / 4:,.0f} graduados por cohorte'))


def main():
    ins = pd.read_csv(DAT / 'panel_insercion.csv', dtype={'codigo_programa': str, 'codigo_ies': str, 'linaje': str})
    of = pd.read_csv(DAT / 'panel_oferta.csv', dtype={'codigo_programa': str, 'codigo_ies': str}, low_memory=False)
    embudo(of, ins)
    fomag(ins)
    cohortes()
    oferta(of)
    tabla4(ins)
    t = pd.DataFrame(FILAS)
    t.to_csv(OUT / 'Pruebas_revision.csv', index=False, encoding='utf-8')
    libro = OUT / 'Resultados_policy_paper.xlsx'
    if libro.exists():
        with pd.ExcelWriter(libro, engine='openpyxl', mode='a', if_sheet_exists='replace') as xl:
            t.to_excel(xl, sheet_name='V_revision', index=False)
    print('ok')


if __name__ == '__main__':
    main()
