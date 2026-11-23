# -*- coding: utf-8 -*-
"""
ANÁLISIS DEL POLICY PAPER — RÉGIMEN DIFERENCIAL DE LAS LICENCIATURAS
====================================================================
Usa solo los cuatro libros de Excel de las bases depuradas (carpeta bases/):
  SNIES_primer_curso_2000_2023.xlsx   hoja Programa_anio_pregrado
  SNIES_matriculados_2000_2023.xlsx   hoja Programa_anio_pregrado
  SNIES_graduados_2001_2023.xlsx      hoja Programa_anio_pregrado
  IBC_OLE_consolidado.xlsx            hoja Pregrado_t1_programas

Paso 1. Construye dos paneles: oferta (programa × año, 2010-2023) e inserción (programa × cohorte, 2019-2022).
Paso 2. Componente A: series descriptivas.
Paso 3. Componente B: estudio de eventos de la oferta, ecuación (1), y diferencias por etapa regulatoria.
Paso 4. Componente C: inserción laboral, ecuaciones (2) a (5), y heterogeneidad por modalidad.
Paso 5. Robustez R1-R12 (R12: sustitución de registros).
Salidas: salidas/Resultados_policy_paper.xlsx, salidas/*.png, salidas/resumen.txt, datos/panel_*.csv

Requiere: pandas, numpy, statsmodels, matplotlib, python-calamine (o openpyxl, más lento).
"""
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.api as sm
import statsmodels.formula.api as smf
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

from config import BASES_EXCEL as BASES, SALIDAS as OUT, PANELES as DAT  # rutas en config.py
GRUPOS = ['licenciatura', 'par', 'administracion']
REF = 2014
MIN_GRAD = 10
RNG = np.random.default_rng(20261026)
LOG, TABLAS = [], {}


def log(t=''):
    print(t, flush=True)
    LOG.append(str(t))


def leer(archivo, hoja):
    try:
        return pd.read_excel(BASES / archivo, sheet_name=hoja, engine='calamine', dtype={'codigo_programa': str, 'codigo_ies': str})
    except Exception:
        return pd.read_excel(BASES / archivo, sheet_name=hoja, dtype={'codigo_programa': str, 'codigo_ies': str})


# --------------------------------------------------------------------------
# PASO 1. PANELES
# --------------------------------------------------------------------------
ATR = ['programa_nombre', 'codigo_ies', 'ies_nombre', 'sector_arm', 'nivel_formacion_arm', 'id_nbc_programa', 'nbc_programa',
       'cine_amplio_programa', 'depto_prog_arm', 'pdet_oferta', 'grupo', 'lic', 'familia', 'exposicion']


def paneles():
    pc = leer('SNIES_primer_curso_2000_2023.xlsx', 'Programa_anio_pregrado').rename(columns={'graduados': 'primer_curso', 'mujeres': 'pc_mujeres'})
    ma = leer('SNIES_matriculados_2000_2023.xlsx', 'Programa_anio_pregrado').rename(columns={'matricula_anual': 'matriculados'})
    gr = leer('SNIES_graduados_2001_2023.xlsx', 'Programa_anio_pregrado').rename(columns={'mujeres': 'grad_mujeres'})
    ibc = leer('IBC_OLE_consolidado.xlsx', 'Pregrado_t1_programas')
    # atributos fijos del programa: el registro más reciente en cualquiera de las tres bases
    attr = pd.concat([x[['codigo_programa', 'anio'] + ATR] for x in (pc, ma, gr)]).sort_values('anio')
    attr = attr.groupby('codigo_programa')[ATR].last().reset_index()
    # modalidad y acreditación por año (pueden cambiar)
    anual = pd.concat([x[['codigo_programa', 'anio', 'modalidad_anio', 'acreditado_anio']] for x in (ma, pc, gr)])
    anual = anual.groupby(['codigo_programa', 'anio']).agg(modalidad_anio=('modalidad_anio', 'first'),
                                                         acreditado_anio=('acreditado_anio', 'max')).reset_index()
    # conteos programa × año (se suman las filas de convenios entre IES o de varios municipios)
    c_pc = pc.groupby(['codigo_programa', 'anio'])[['primer_curso', 'pc_mujeres']].sum()
    c_ma = ma.groupby(['codigo_programa', 'anio'])[['matriculados', 'mat_s1', 'mat_s2']].sum()
    c_gr = gr.groupby(['codigo_programa', 'anio'])[['graduados', 'grad_mujeres']].sum()
    of = c_pc.join(c_ma, how='outer').join(c_gr, how='outer').fillna(0).reset_index()
    of = of.merge(anual, on=['codigo_programa', 'anio'], how='left').merge(attr, on='codigo_programa', how='left')
    of = of[of['grupo'].isin(GRUPOS) & of['anio'].between(2010, 2023)].copy()
    of['familia'] = of['familia'].fillna('Administracion').replace('', 'Administracion')
    of['modalidad'] = of.groupby('codigo_programa')['modalidad_anio'].transform(lambda s: s.ffill().bfill()).fillna('Sin dato')
    of['oficial'] = (of['sector_arm'] == 'Oficial').astype(int)
    of['lic'] = (of['grupo'] == 'licenciatura').astype(int)
    of = of.sort_values(['codigo_programa', 'anio']).reset_index(drop=True)
    of['activo'] = ((of['primer_curso'] > 0) | (of['matriculados'] > 0)).astype(int)
    t13 = of['anio'] >= 2013
    sin = ((of['primer_curso'] == 0) & t13).astype(int)
    prev = sin.groupby(of['codigo_programa']).shift(1).fillna(0)
    tuvo = ((of['primer_curso'] > 0) & t13).groupby(of['codigo_programa']).cummax()
    of['inicio_cierre'] = ((sin == 1) & (prev == 1) & tuvo).astype(int)
    of['cierre'] = of.groupby('codigo_programa')['inicio_cierre'].cummax()
    # sustitución de registros: muchas licenciaturas «cierran» porque la IES obtuvo un registro nuevo (otro código SNIES)
    # con la denominación exigida por la Resolución 2041 de 2016. Se enlaza el código viejo con el nuevo cuando
    # coinciden IES, familia y departamento, y el nuevo aparece entre 2016 y 2021.
    primero = of[of['activo'] == 1].groupby('codigo_programa')['anio'].min()
    inicio = of[of['inicio_cierre'] == 1].groupby('codigo_programa')['anio'].min()
    k = ['codigo_ies', 'familia', 'depto_prog_arm']
    fijos = of.drop_duplicates('codigo_programa')[['codigo_programa'] + k + ['grupo']]
    viejos = fijos[fijos['codigo_programa'].isin(inicio[inicio.between(2016, 2021)].index)]
    nuevos = fijos[fijos['codigo_programa'].isin(primero[primero.between(2016, 2021)].index)]
    par_vn = viejos.merge(nuevos, on=k + ['grupo'], suffixes=('_viejo', '_nuevo'))
    par_vn = par_vn[par_vn['codigo_programa_viejo'] != par_vn['codigo_programa_nuevo']].drop_duplicates('codigo_programa_nuevo')
    linaje = dict(zip(par_vn['codigo_programa_nuevo'], par_vn['codigo_programa_viejo']))
    of['linaje'] = of['codigo_programa'].map(linaje).fillna(of['codigo_programa'])
    of['sustituido'] = of['codigo_programa'].isin(par_vn['codigo_programa_viejo']).astype(int)
    of['es_sustituto'] = of['codigo_programa'].isin(par_vn['codigo_programa_nuevo']).astype(int)
    par_vn.to_csv(DAT / 'sustitucion_de_registros.csv', index=False, encoding='utf-8')
    log(f'Sustitución de registros 2016-2021: {par_vn["codigo_programa_viejo"].nunique()} códigos viejos enlazados con {len(par_vn)} códigos nuevos '
        f'({par_vn.groupby("grupo").size().to_dict()})')
    of['etapa'] = pd.cut(of['anio'], [2009, 2015, 2017, 2019, 2023],
                         labels=['E0 hasta 2015', 'E1 2016-2017', 'E2 2018-2019', 'E3 2020-2023']).astype(str)

    # panel de inserción: graduados de la cohorte t y cotizantes en t+1 (corte t+1)
    ib = ibc.groupby(['codigo_programa', 'anio_grado']).agg(
        cotizantes=('cotizantes', 'sum'), **{c: (c, 'sum') for c in
                                             ['r01_1smmlv', 'r02_1a1_5', 'r03_1_5a2_5', 'r04_2_5a4', 'r05_4a6', 'r06_6a9', 'r07_mas9']}).reset_index()
    marcas = dict(zip(['r01_1smmlv', 'r02_1a1_5', 'r03_1_5a2_5', 'r04_2_5a4', 'r05_4a6', 'r06_6a9', 'r07_mas9'],
                      [1, 1.25, 2, 3.25, 5, 7.5, 9.5]))
    ib['ibc_medio'] = sum(ib[c] * m for c, m in marcas.items()) / ib['cotizantes']
    ib['prop_mas_1_5'] = ib[['r03_1_5a2_5', 'r04_2_5a4', 'r05_4a6', 'r06_6a9', 'r07_mas9']].sum(axis=1) / ib['cotizantes']
    ib['prop_mas_2_5'] = ib[['r04_2_5a4', 'r05_4a6', 'r06_6a9', 'r07_mas9']].sum(axis=1) / ib['cotizantes']
    ins = of[of['anio'].between(2019, 2022) & (of['graduados'] > 0)][
        ['codigo_programa', 'anio', 'graduados', 'grad_mujeres', 'acreditado_anio', 'modalidad', 'oficial', 'lic', 'grupo',
         'familia', 'id_nbc_programa', 'nbc_programa', 'codigo_ies', 'depto_prog_arm', 'pdet_oferta', 'exposicion', 'linaje']].rename(
        columns={'anio': 'cohorte', 'acreditado_anio': 'acreditado'})
    ins = ins.merge(ib.rename(columns={'anio_grado': 'cohorte'}), on=['codigo_programa', 'cohorte'], how='left')
    ins['cotizantes'] = ins['cotizantes'].fillna(0)
    ins['tasa'] = ins['cotizantes'] / ins['graduados']
    ins['tasa_trunc'] = ins['tasa'].clip(upper=1)
    ins['post'] = ins['cohorte'].isin([2021, 2022]).astype(int)
    ins['post22'] = (ins['cohorte'] == 2022).astype(int)
    ins['prop_mujeres'] = ins['grad_mujeres'] / ins['graduados']
    ins = ins.merge(of.groupby('codigo_programa')['cierre'].max().rename('en_cierre').reset_index(), on='codigo_programa', how='left')
    of.to_csv(DAT / 'panel_oferta.csv', index=False, encoding='utf-8')
    ins.to_csv(DAT / 'panel_insercion.csv', index=False, encoding='utf-8')
    log(f'Panel de oferta: {len(of):,} filas programa-año; {of["codigo_programa"].nunique():,} programas')
    log(f'Panel de inserción: {len(ins):,} filas programa-cohorte 2019-2022')
    log(of.groupby('grupo')['codigo_programa'].nunique().to_string())
    return of, ins


# --------------------------------------------------------------------------
# PASO 2. COMPONENTE A — DESCRIPTIVOS
# --------------------------------------------------------------------------
def componente_a(of, ins):
    log('\n=== COMPONENTE A: series descriptivas 2013-2023 ===')
    a = of[(of['activo'] == 1) & of['anio'].between(2013, 2023)]
    s = a.groupby(['grupo', 'anio']).agg(programas=('codigo_programa', 'nunique'), primer_curso=('primer_curso', 'sum'),
                                         matriculados=('matriculados', 'sum'), graduados=('graduados', 'sum')).reset_index()
    for v in ['programas', 'primer_curso', 'matriculados', 'graduados']:
        b = s[s['anio'] == REF].set_index('grupo')[v]
        s[f'{v}_indice_2014'] = 100 * s[v] / s['grupo'].map(b)
    TABLAS['A1_series_grupos'] = s
    lic = a[a['grupo'] == 'licenciatura']
    TABLAS['A2_lic_modalidad'] = lic.pivot_table(index='anio', columns='modalidad', values=['codigo_programa', 'primer_curso', 'matriculados'],
                                                 aggfunc={'codigo_programa': 'nunique', 'primer_curso': 'sum', 'matriculados': 'sum'}).reset_index()
    TABLAS['A2_lic_modalidad'].columns = [' | '.join(map(str, c)).strip(' |').replace('codigo_programa', 'programas') for c in TABLAS['A2_lic_modalidad'].columns]
    TABLAS['A3_lic_sector_pdet'] = lic.groupby(['anio', 'oficial', 'pdet_oferta']).agg(
        programas=('codigo_programa', 'nunique'), primer_curso=('primer_curso', 'sum'), matriculados=('matriculados', 'sum')).reset_index()
    ci = of[(of['inicio_cierre'] == 1)].drop_duplicates('codigo_programa').copy()
    ci['tipo'] = np.where(ci['sustituido'] == 1, 'sustituido por registro nuevo', 'cierre sin sustitución')
    TABLAS['A4_cierres'] = ci.groupby(['grupo', 'tipo', 'etapa']).size().unstack(fill_value=0).reset_index()
    base13 = of[(of['anio'] == 2013) & (of['activo'] == 1)].groupby('grupo')['codigo_programa'].nunique()
    TABLAS['A4_cierres']['activos_2013'] = TABLAS['A4_cierres']['grupo'].map(base13)
    ac = of[of['anio'].between(2021, 2023) & (of['activo'] == 1)]
    TABLAS['A5_acreditacion'] = ac.groupby(['anio', 'grupo']).apply(lambda g: pd.Series({
        'programas': g['codigo_programa'].nunique(),
        'prop_programas_acreditados': g['acreditado_anio'].fillna(0).mean(),
        'prop_matricula_en_acreditados': g.loc[g['acreditado_anio'] == 1, 'matriculados'].sum() / g['matriculados'].sum()})).reset_index()
    d = ins[ins['grupo'].isin(GRUPOS)]
    TABLAS['A6_insercion'] = d.groupby(['cohorte', 'grupo']).apply(lambda g: pd.Series({
        'programas': g['codigo_programa'].nunique(), 'graduados': g['graduados'].sum(), 'cotizantes_t1': g['cotizantes'].sum(),
        'tasa_cotizacion_t1': g['cotizantes'].sum() / g['graduados'].sum(),
        'ibc_medio_smmlv': np.average(g['ibc_medio'].fillna(0), weights=g['cotizantes']) if g['cotizantes'].sum() else np.nan,
        'prop_mas_1_5_smmlv': np.average(g['prop_mas_1_5'].fillna(0), weights=g['cotizantes']) if g['cotizantes'].sum() else np.nan})).reset_index()
    for k in ['A1_series_grupos', 'A4_cierres', 'A6_insercion']:
        log(f'\n{k}\n' + TABLAS[k].round(3).to_string(index=False))
    # figura
    fig, ax = plt.subplots(1, 3, figsize=(13, 3.6), dpi=200)
    col = {'licenciatura': '#2a78d6', 'par': '#eb6834', 'administracion': '#1baf7a'}
    for i, v in enumerate(['programas', 'primer_curso', 'matriculados']):
        for g, x in s.groupby('grupo'):
            ax[i].plot(x['anio'], x[f'{v}_indice_2014'], marker='o', lw=2, color=col[g], label=g)
        ax[i].axvspan(2015.5, 2019.5, color='#dbe5f3', zorder=0); ax[i].axhline(100, color='#999', lw=.6)
        ax[i].set_title({'programas': 'Programas activos', 'primer_curso': 'Primer curso', 'matriculados': 'Matrícula'}[v] + ' (2014 = 100)', fontsize=9)
        ax[i].tick_params(labelsize=8)
    ax[0].legend(fontsize=8, frameon=False)
    plt.tight_layout(); plt.savefig(OUT / 'Figura_A_indices_oferta.png'); plt.close()


# --------------------------------------------------------------------------
# PASO 3. COMPONENTE B — ESTUDIO DE EVENTOS DE LA OFERTA, ECUACIÓN (1)
# --------------------------------------------------------------------------
def celdas(of, comp, solo_familias_con_par=False):
    d = of[of['grupo'].isin(['licenciatura', comp])].copy()
    if solo_familias_con_par:
        d = d[d['familia'] != 'Sin par']
    d['celda'] = d['grupo'] + '|' + d['familia'] + '|' + d['depto_prog_arm'].fillna('ND')
    g = d.groupby(['celda', 'anio']).agg(primer_curso=('primer_curso', 'sum'), programas=('activo', 'sum'),
                                         matriculados=('matriculados', 'sum'), lic=('lic', 'max'),
                                         depto=('depto_prog_arm', 'first')).reset_index()
    # panel balanceado de celdas (años sin programas = 0)
    full = pd.MultiIndex.from_product([g['celda'].unique(), range(2010, 2024)], names=['celda', 'anio'])
    g = g.set_index(['celda', 'anio']).reindex(full).reset_index()
    for c in ['primer_curso', 'programas', 'matriculados']:
        g[c] = g[c].fillna(0)
    g['lic'] = g.groupby('celda')['lic'].transform('max'); g['depto'] = g.groupby('celda')['depto'].transform('first')
    g['log_primer_curso'] = np.log1p(g['primer_curso'])
    g['log_matriculados'] = np.log1p(g['matriculados'])
    return g


def componente_b(of, comp='par', y='log_primer_curso', solo_par=False, etiqueta=None):
    g = celdas(of, comp, solo_par)
    terminos = []
    for k in range(2010, 2024):
        if k != REF:
            g[f'lic_{k}'] = ((g['lic'] == 1) & (g['anio'] == k)).astype(int); terminos.append(f'lic_{k}')
    m = smf.ols(f'{y} ~ ' + ' + '.join(terminos) + ' + C(celda) + C(anio)', data=g).fit(
        cov_type='cluster', cov_kwds={'groups': pd.factorize(g['depto'])[0]})
    coef = pd.DataFrame({'anio': [int(t[4:]) for t in terminos], 'beta': [m.params[t] for t in terminos],
                         'ee': [m.bse[t] for t in terminos]})
    coef['li95'] = coef['beta'] - 1.96 * coef['ee']; coef['ls95'] = coef['beta'] + 1.96 * coef['ee']
    coef['pct_aprox'] = 100 * (np.exp(coef['beta']) - 1) if y.startswith('log') else np.nan
    pre = [t for t in terminos if int(t[4:]) < 2015]
    f = m.f_test(' = 0, '.join(pre) + ' = 0')
    nombre = etiqueta or f'B_eventos_{comp}_{y}'
    coef.attrs['nota'] = f'R1 tendencias previas 2010-2013: F = {float(f.fvalue):.2f}, p = {float(f.pvalue):.3f}; celdas = {g["celda"].nunique()}, N = {int(m.nobs)}'
    TABLAS[nombre] = coef.assign(nota=coef.attrs['nota'])
    log(f'\n=== {nombre} ===\n{coef.attrs["nota"]}\n' + coef.round(3).to_string(index=False))
    # diferencias por etapa regulatoria (E0 = referencia)
    g['etapa'] = pd.cut(g['anio'], [2009, 2015, 2017, 2019, 2023], labels=['E0', 'E1', 'E2', 'E3']).astype(str)
    for e in ['E1', 'E2', 'E3']:
        g[f'lic_{e}'] = ((g['lic'] == 1) & (g['etapa'] == e)).astype(int)
    m2 = smf.ols(f'{y} ~ lic_E1 + lic_E2 + lic_E3 + C(celda) + C(anio)', data=g).fit(
        cov_type='cluster', cov_kwds={'groups': pd.factorize(g['depto'])[0]})
    et = pd.DataFrame({'termino': ['lic_E1 (2016-2017)', 'lic_E2 (2018-2019)', 'lic_E3 (2020-2023)'],
                       'coef': [m2.params[f'lic_{e}'] for e in ['E1', 'E2', 'E3']],
                       'ee': [m2.bse[f'lic_{e}'] for e in ['E1', 'E2', 'E3']],
                       'p': [m2.pvalues[f'lic_{e}'] for e in ['E1', 'E2', 'E3']]})
    TABLAS[nombre.replace('eventos', 'etapas')] = et
    log(et.round(3).to_string(index=False))
    fig, ax = plt.subplots(figsize=(6.5, 3.3), dpi=200)
    ax.errorbar(coef['anio'], coef['beta'], yerr=1.96 * coef['ee'], fmt='o', color='#2a78d6', capsize=3)
    ax.axhline(0, color='#999', lw=.6); ax.axvline(REF, color='#999', ls=':', lw=.8)
    ax.axvspan(2015.5, 2019.5, color='#dbe5f3', zorder=0)
    ax.set_title(f'Licenciaturas frente a {comp}: {y} (referencia 2014)', fontsize=9)
    plt.tight_layout(); plt.savefig(OUT / f'Figura_{nombre}.png'); plt.close()
    return m


# --------------------------------------------------------------------------
# PASO 4. COMPONENTE C — INSERCIÓN, ECUACIONES (2) A (5)
# --------------------------------------------------------------------------
CTRL = 'C(modalidad) + oficial + C(depto_prog_arm) + np.log(graduados) + C(cohorte)'


def muestra(ins, comp='par', min_grad=MIN_GRAD, y='tasa'):
    d = ins[ins['grupo'].isin(['licenciatura', comp]) & (ins['graduados'] >= min_grad)].copy()
    if comp == 'par':
        d = d[d['familia'] != 'Sin par']
    d = d.dropna(subset=[y])
    d['depto_prog_arm'] = d['depto_prog_arm'].fillna('ND')
    return d


def wls(f, d, cl='codigo_ies'):
    return smf.wls(f, data=d, weights=d['graduados']).fit(cov_type='cluster', cov_kwds={'groups': pd.factorize(d[cl])[0]})


def fila(eq, termino, m, y, comp):
    b, e = m.params[termino], m.bse[termino]
    return {'comparacion': comp, 'resultado': y, 'ecuacion': eq, 'termino': termino, 'coef': b, 'ee': e,
            'p': m.pvalues[termino], 'li95': b - 1.96 * e, 'ls95': b + 1.96 * e, 'efecto_minimo_detectable': 2.8 * e,
            'n': int(m.nobs)}


def componente_c(ins):
    filas = []
    for comp in ['par', 'administracion']:
        fam = ' + C(familia)' if comp == 'par' else ''
        for y in ['tasa', 'ibc_medio', 'prop_mas_1_5']:
            d = muestra(ins, comp, y=y)
            if y != 'tasa':
                d = d[d['cotizantes'] > 0]
            m2 = wls(f'{y} ~ lic{fam} + {CTRL}', d); filas.append(fila('(2) brecha condicionada', 'lic', m2, y, comp))
            d3 = d[(d['cohorte'] >= 2021) & d['acreditado'].notna()]
            m3 = wls(f'{y} ~ lic * acreditado{fam} + {CTRL}', d3)
            for t in ['lic', 'acreditado', 'lic:acreditado']:
                filas.append(fila('(3) acreditación, cohortes 2021-2022', t, m3, y, comp))
            m4 = wls(f'{y} ~ lic:post + C(codigo_programa) + C(cohorte)', d); filas.append(fila('(4) EF programa, Post', 'lic:post', m4, y, comp))
            d5 = d.copy()
            pres = []
            for e in ['E1', 'E2', 'E3']:
                d5[f'lic_{e}'] = ((d5['lic'] == 1) & (d5['exposicion'] == e)).astype(int)
                if d5[f'lic_{e}'].sum():
                    pres.append(f'lic_{e}')
            m5 = wls(f'{y} ~ ' + ' + '.join(pres) + f'{fam} + {CTRL}', d5)
            for t in pres:
                filas.append(fila('(5) exposición', t, m5, y, comp))
            # heterogeneidad por modalidad (dimensión del documento)
            d6 = d.copy()
            d6['lic_presencial'] = ((d6['lic'] == 1) & (d6['modalidad'] == 'Presencial')).astype(int)
            d6['lic_distancia_virtual'] = ((d6['lic'] == 1) & d6['modalidad'].isin(['Distancia', 'Virtual'])).astype(int)
            m6 = wls(f'{y} ~ lic_presencial + lic_distancia_virtual{fam} + {CTRL}', d6)
            for t in ['lic_presencial', 'lic_distancia_virtual']:
                filas.append(fila('(2b) heterogeneidad por modalidad', t, m6, y, comp))
    t = pd.DataFrame(filas)
    TABLAS['C_insercion'] = t
    log('\n=== COMPONENTE C: inserción (WLS por graduados, EE agrupados por IES) ===\n' + t.round(4).to_string(index=False))
    return t


# --------------------------------------------------------------------------
# PASO 5. ROBUSTEZ
# --------------------------------------------------------------------------
def robustez(ins, of):
    R = []
    ec2 = lambda d, fam=True, cl='codigo_ies', y='tasa': wls(f'{y} ~ lic' + (' + C(familia)' if fam else '') + f' + {CTRL}', d, cl)
    def guarda(p, det, m, t='lic'):
        R.append({'prueba': p, 'detalle': det, 'coef': m.params[t], 'ee': m.bse[t], 'p': m.pvalues[t], 'n': int(m.nobs)})
    base = muestra(ins)
    guarda('Base', 'Ecuación (2), pares disciplinares, tasa t+1', ec2(base))
    obs = ec2(base).params['lic']; sims = []
    progs = base[['codigo_programa', 'familia', 'lic']].drop_duplicates('codigo_programa')
    for _ in range(200):
        p = progs.copy(); p['lic'] = p.groupby('familia')['lic'].transform(lambda s: RNG.permutation(s.values))
        sims.append(ec2(base.drop(columns='lic').merge(p[['codigo_programa', 'lic']], on='codigo_programa')).params['lic'])
    sims = np.array(sims)
    R.append({'prueba': 'R2 Placebo', 'detalle': f'200 reasignaciones de «licenciatura» dentro de cada familia; p empírico = {np.mean(np.abs(sims) >= abs(obs)):.3f}',
              'coef': sims.mean(), 'ee': sims.std(), 'p': np.mean(np.abs(sims) >= abs(obs)), 'n': len(base)})
    guarda('R3 Pandemia', 'Excluye la cohorte 2019 (vinculación medida en 2020)', ec2(base[base['cohorte'] != 2019]))
    for u in [1, 5, 20, 50]:
        guarda('R4 Umbral', f'Mínimo {u} graduados', ec2(muestra(ins, min_grad=u)))
    guarda('R5 Errores', 'EE agrupados por departamento', ec2(base, cl='depto_prog_arm'))
    guarda('R6/R11 Comparación', 'Administración (inserción mayoritariamente privada; primer empleo)', ec2(muestra(ins, 'administracion'), fam=False))
    guarda('R7 Supervivencia', 'Excluye programas que entraron en cierre', ec2(base[base['en_cierre'] != 1]))
    guarda('R8 Definición', 'Solo licenciaturas del NBC de Educación (313)', ec2(base[(base['lic'] == 0) | (pd.to_numeric(base['id_nbc_programa'], errors='coerce') == 313)]))
    guarda('R8b Tasa truncada', 'Tasa truncada en 1', ec2(base, y='tasa_trunc'))
    g = smf.glm(f'tasa_trunc ~ lic + C(familia) + {CTRL}', data=base, family=sm.families.Binomial(), var_weights=base['graduados']).fit(
        cov_type='cluster', cov_kwds={'groups': pd.factorize(base['codigo_ies'])[0]})
    pr = g.predict(base); f = float(np.average(pr * (1 - pr), weights=base['graduados']))
    R.append({'prueba': 'R9 Fraccional', 'detalle': f'Logit fraccional (Papke y Wooldridge); efecto marginal promedio; coef. logit {g.params["lic"]:.3f}',
              'coef': f * g.params['lic'], 'ee': f * g.bse['lic'], 'p': g.pvalues['lic'], 'n': int(g.nobs)})
    guarda('R10 Post', 'Post = solo cohorte 2022', wls('tasa ~ lic:post22 + C(codigo_programa) + C(cohorte)', base), 'lic:post22')
    guarda('R12 Sustitución', 'Ecuación (4) con efecto fijo de linaje (código viejo + código nuevo)',
           wls('tasa ~ lic:post + C(linaje) + C(cohorte)', base), 'lic:post')
    m = componente_b(of, 'par', 'log_primer_curso', solo_par=True, etiqueta='R1b_eventos_familias_con_par')
    t = pd.DataFrame(R)
    t['li95'] = t['coef'] - 1.96 * t['ee']; t['ls95'] = t['coef'] + 1.96 * t['ee']
    TABLAS['R_robustez'] = t
    log('\n=== ROBUSTEZ ===\n' + t.round(4).to_string(index=False))


def exportar():
    with pd.ExcelWriter(OUT / 'Resultados_policy_paper.xlsx', engine='openpyxl') as x:
        pd.DataFrame({'resumen': LOG}).to_excel(x, sheet_name='LEEME_log', index=False)
        for k, v in TABLAS.items():
            v.to_excel(x, sheet_name=k[:31], index=False)
    (OUT / 'resumen.txt').write_text('\n'.join(LOG), encoding='utf-8')


def main():
    of, ins = paneles()
    componente_a(of, ins)
    for comp in ['par', 'administracion']:
        for y in ['log_primer_curso', 'programas', 'log_matriculados']:
            componente_b(of, comp, y)
    componente_c(ins)
    robustez(ins, of)
    exportar()


if __name__ == '__main__':
    main()
