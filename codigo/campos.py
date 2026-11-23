# -*- coding: utf-8 -*-
"""Licenciaturas frente a los demás campos de conocimiento (CINE-F, campo amplio), cohortes 2019-2022.
Universo: todos los programas universitarios con graduados en el SNIES y cotizantes en la base IBC del Observatorio (t+1).
  K1. Descriptivo por campo y cohorte.
  K2. Brecha condicionada de las licenciaturas frente a cada campo y frente a todos los demás (ecuación 2 sin familia).
  K3. Cambio de la brecha en las cohortes 2021-2022 (ecuación 4, efectos fijos de programa).
  K4. Por modalidad.
  K5. Acreditación y vinculación en todo el universo (2021-2022).
  K6. Cohorte 2018 con el anexo agregado del Observatorio (solo distribución de ingreso).
Uso: python campos.py"""
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf

from config import PANELES as DAT, SALIDAS as OUT, DATOS as BASES  # rutas en config.py
MIN_GRAD = 10
RANGOS = ['r01_1smmlv', 'r02_1a1_5', 'r03_1_5a2_5', 'r04_2_5a4', 'r05_4a6', 'r06_6a9', 'r07_mas9']
MARCAS = [1, 1.25, 2, 3.25, 5, 7.5, 9.5]
UMBRAL = {'tasa': 0.05, 'ibc_medio': 0.25}
SENS = {'tasa': (0.03, 0.07), 'ibc_medio': (0.15, 0.35)}
CORTO = {'Administración de Empresas y Derecho': 'Administración y derecho',
         'Ingeniería, Industria y Construcción': 'Ingeniería y construcción',
         'Ciencias Sociales, Periodismo e Información': 'Ciencias sociales y periodismo',
         'Salud y Bienestar': 'Salud y bienestar', 'Arte y Humanidades': 'Arte y humanidades',
         'Tecnologías de la Información y la Comunicación (TIC)': 'TIC',
         'Agropecuario, Silvicultura, Pesca y Veterinaria': 'Agropecuario y veterinaria',
         'Ciencias Naturales, Matemáticas y Estadística': 'Ciencias naturales y matemáticas', 'Servicios': 'Servicios',
         'Educación': 'Educación (no licenciaturas)'}
TABLAS = {}


def norm(s):
    m = {k.upper(): k for k in CORTO}
    return s.map(lambda v: m.get(str(v).upper(), v) if pd.notna(v) else v)


def color(b, li, ls, u):
    return 'verde' if (li > 0 and b >= u) else ('rojo' if ls < 0 else 'amarillo')


def panel():
    gr = pd.read_parquet(BASES / 'graduados/SNIES_graduados_2001_2023.parquet',
                         columns=['anio', 'codigo_programa', 'codigo_ies', 'nivel_formacion_arm', 'cine_amplio_programa',
                                  'graduados', 'lic', 'grupo', 'modalidad_arm', 'programa_acreditado_arm', 'sector_arm',
                                  'depto_prog_arm'])
    gr = gr[gr['nivel_formacion_arm'].astype(str).str.lower().str.contains('universit') & gr['anio'].between(2018, 2022)].copy()
    gr['codigo_programa'] = gr['codigo_programa'].astype(str)
    gr['campo'] = norm(gr['cine_amplio_programa'])
    attr = gr.sort_values('anio').groupby('codigo_programa').agg(
        codigo_ies=('codigo_ies', 'last'), campo=('campo', 'last'), lic=('lic', 'max'), grupo=('grupo', 'last'),
        sector=('sector_arm', 'last'), depto=('depto_prog_arm', 'last')).reset_index()
    pa = gr.groupby(['codigo_programa', 'anio']).agg(graduados=('graduados', 'sum'), modalidad=('modalidad_arm', 'first'),
                                                     acreditado=('programa_acreditado_arm', 'max')).reset_index()
    pa = pa.merge(attr, on='codigo_programa')
    ibc = pd.read_parquet(BASES / 'ibc/IBC_OLE_consolidado.parquet',
                          columns=['anio_grado', 'lag', 'codigo_programa', 'nivel_formacion_arm', 'cotizantes'] + RANGOS)
    ibc = ibc[(ibc['lag'] == 1) & ibc['nivel_formacion_arm'].astype(str).str.lower().str.contains('universit')]
    ibc['codigo_programa'] = ibc['codigo_programa'].astype(str)
    ib = ibc.groupby(['codigo_programa', 'anio_grado'])[['cotizantes'] + RANGOS].sum().reset_index().rename(
        columns={'anio_grado': 'anio'})
    d = pa[pa['anio'].between(2019, 2022)].merge(ib, on=['codigo_programa', 'anio'], how='left').rename(columns={'anio': 'cohorte'})
    d['cotizantes'] = d['cotizantes'].fillna(0)
    d['tasa'] = d['cotizantes'] / d['graduados']
    d['ibc_medio'] = sum(d[c] * m for c, m in zip(RANGOS, MARCAS)) / d['cotizantes'].where(d['cotizantes'] > 0)
    d['mas15'] = d[RANGOS[2:]].sum(axis=1) / d['cotizantes'].where(d['cotizantes'] > 0)
    d['oficial'] = (d['sector'] == 'Oficial').astype(int)
    d['post'] = d['cohorte'].isin([2021, 2022]).astype(int)
    d['depto'] = d['depto'].fillna('ND')
    d['modalidad'] = d['modalidad'].fillna('Sin dato').replace({'Combinada o dual': 'Presencial'})
    d['lic'] = d['lic'].fillna(0).astype(int)
    d['campo2'] = np.where(d['lic'] == 1, 'Licenciaturas', d['campo'].map(CORTO))
    d = d[d['campo2'].notna()].copy()
    d.to_csv(DAT / 'panel_campos.csv', index=False, encoding='utf-8')
    return d, gr


def wls(f, g, cl='codigo_ies'):
    return smf.wls(f, g, weights=g['graduados']).fit(cov_type='cluster', cov_kwds={'groups': pd.factorize(g[cl])[0]})


def main():
    d, gr = panel()
    print('Universo:', len(d), 'filas programa-cohorte;', d.codigo_programa.nunique(), 'programas')
    m = d[d['graduados'] >= MIN_GRAD].copy()

    # ---- K1 descriptivo (todos los programas, sin umbral, para que cuadre con los totales del Observatorio)
    k1 = d.groupby('campo2').apply(lambda g: pd.Series({
        'programas': g.codigo_programa.nunique(), 'graduados': g.graduados.sum(), 'cotizantes': g.cotizantes.sum(),
        'tasa': g.cotizantes.sum() / g.graduados.sum(),
        'ibc_medio': sum(g[c].sum() * mk for c, mk in zip(RANGOS, MARCAS)) / g.cotizantes.sum(),
        'mas15': g[RANGOS[2:]].sum().sum() / g.cotizantes.sum(),
        **{f'tasa_{c}': g[g.cohorte == c].cotizantes.sum() / g[g.cohorte == c].graduados.sum() for c in [2019, 2020, 2021, 2022]},
        'prop_distancia_virtual': g[g.modalidad.isin(['Distancia', 'Virtual'])].graduados.sum() / g.graduados.sum(),
        'prop_oficial': g[g.oficial == 1].graduados.sum() / g.graduados.sum(),
    })).reset_index().sort_values('tasa', ascending=False)
    tot = d[d.lic == 0]
    TABLAS['K1_campos_descriptivo'] = k1
    print(k1.round(3).to_string())

    # ---- K2 y K3: brecha y cambio de las licenciaturas frente a cada campo
    CTRL = 'C(modalidad) + oficial + np.log(graduados) + C(cohorte)'
    filas = []
    otros = [c for c in k1['campo2'] if c not in ('Licenciaturas', 'Educación (no licenciaturas)')]
    for campo in otros + ['Todos los demás campos']:
        g = m[(m.lic == 1) | ((m.campo2 == campo) if campo != 'Todos los demás campos' else (m.lic == 0))].copy()
        for y in ['tasa', 'ibc_medio']:
            gg = g.dropna(subset=[y])
            extra = ' + C(campo2)' if False else ''
            mp = wls(f'{y} ~ lic + {CTRL} + C(depto)', gg)
            ms = wls(f'{y} ~ lic + {CTRL}', gg)
            gg = gg.assign(licpost=gg.lic * gg.post)
            mc = wls(f'{y} ~ licpost + C(cohorte) + C(codigo_programa)', gg)
            for tipo, mod, t, alt in [('brecha', mp, 'lic', ms), ('cambio', mc, 'licpost', None)]:
                b, ee = mod.params[t], mod.bse[t]
                li, ls = b - 1.96 * ee, b + 1.96 * ee
                c = color(b, li, ls, UMBRAL[y])
                sens = len({color(b, li, ls, s) for s in (SENS[y][0], UMBRAL[y], SENS[y][1])}) > 1
                if alt is not None:
                    ba, ea = alt.params['lic'], alt.bse['lic']
                    ca = color(ba, ba - 1.96 * ea, ba + 1.96 * ea, UMBRAL[y])
                else:
                    ba, ca = np.nan, None
                filas.append(dict(campo=campo, resultado=y, tipo=tipo, coef=b, ee=ee, li95=li, ls95=ls, p=mod.pvalues[t],
                                  color=c, sensible_umbral=sens, coef_sin_depto=ba, color_sin_depto=ca,
                                  fragil=bool(sens or (ca is not None and ca != c)),
                                  licenciaturas=gg[gg.lic == 1].codigo_programa.nunique(),
                                  programas_campo=gg[gg.lic == 0].codigo_programa.nunique(),
                                  instituciones=gg.codigo_ies.nunique(), n=len(gg)))
    k2 = pd.DataFrame(filas)
    TABLAS['K2_brechas_por_campo'] = k2
    pd.set_option('display.width', 250)
    print(k2.round(3).to_string())

    # ---- K4 modalidad
    filas = []
    for mod_, g in m.groupby('modalidad'):
        if mod_ == 'Sin dato':
            continue
        for y in ['tasa', 'ibc_medio']:
            gg = g.dropna(subset=[y])
            desc = gg.groupby('lic').apply(lambda x: np.average(x[y], weights=x.graduados))
            mm = wls(f'{y} ~ lic + oficial + np.log(graduados) + C(cohorte) + C(depto)', gg)
            filas.append(dict(modalidad=mod_, resultado=y, media_lic=desc.get(1, np.nan), media_otros=desc.get(0, np.nan),
                              brecha=mm.params['lic'], ee=mm.bse['lic'], p=mm.pvalues['lic'],
                              lic=gg[gg.lic == 1].codigo_programa.nunique(), otros=gg[gg.lic == 0].codigo_programa.nunique(),
                              graduados_lic=gg[gg.lic == 1].graduados.sum(), graduados_otros=gg[gg.lic == 0].graduados.sum()))
    k4 = pd.DataFrame(filas)
    TABLAS['K4_modalidad'] = k4
    print(k4.round(3).to_string())

    # ---- K5 acreditación, cohortes 2021-2022
    a = m[m.cohorte.isin([2021, 2022]) & m.acreditado.notna()].copy()
    a['campo_fe'] = a['campo'].fillna('ND')
    filas = []
    for y in ['tasa', 'ibc_medio']:
        aa = a.dropna(subset=[y])
        m5 = wls(f'{y} ~ lic * acreditado + C(campo_fe) + {CTRL} + C(depto)', aa)
        for t in ['acreditado', 'lic:acreditado']:
            filas.append(dict(resultado=y, termino=t, coef=m5.params[t], ee=m5.bse[t], p=m5.pvalues[t], n=int(m5.nobs),
                              instituciones=aa.codigo_ies.nunique()))
        comb = m5.t_test('acreditado + lic:acreditado = 0')
        filas.append(dict(resultado=y, termino='acreditado en licenciaturas (suma)', coef=float(comb.effect[0]),
                          ee=float(comb.sd[0][0]), p=float(comb.pvalue), n=int(m5.nobs), instituciones=aa.codigo_ies.nunique()))
    k5 = pd.DataFrame(filas)
    TABLAS['K5_acreditacion'] = k5
    print(k5.round(4).to_string())
    k5b = a.groupby('campo2').apply(lambda g: pd.Series({
        'programas': g.codigo_programa.nunique(),
        'prop_programas_acreditados': g.groupby('codigo_programa').acreditado.max().mean(),
        'prop_graduados_en_acreditados': g[g.acreditado == 1].graduados.sum() / g.graduados.sum(),
        'tasa_acreditados': g[g.acreditado == 1].cotizantes.sum() / max(g[g.acreditado == 1].graduados.sum(), 1),
        'tasa_no_acreditados': g[g.acreditado == 0].cotizantes.sum() / max(g[g.acreditado == 0].graduados.sum(), 1)})).reset_index()
    TABLAS['K5b_acreditacion_campo'] = k5b
    print(k5b.round(3).to_string())

    # ---- K6 cohorte 2018 con el anexo agregado (distribución de ingreso; sin tasa por programa)
    an = pd.read_csv(BASES / 'ibc/IBC_OLE_anexos_agregados.csv')
    an = an[(an.hoja == 'IBC Nivel formación - CINE') & (an.nivel == 'Universitario')]
    mk = dict(zip(sorted(an.rango_armonizado.dropna().unique()), MARCAS))
    an = an.assign(mk=an.rango_armonizado.map(mk), campo=norm(an.categoria))
    an = an[an['archivo'] == an.groupby('anio_grado')['archivo'].transform('max')]   # el anexo más reciente por cohorte
    k6 = an.groupby(['campo', 'anio_grado']).apply(lambda g: pd.Series({
        'cotizantes': g.cotizantes.sum(), 'ibc_medio': (g.mk * g.cotizantes).sum() / g.cotizantes.sum(),
        'mas15': g.loc[g.mk > 1.5, 'cotizantes'].sum() / g.cotizantes.sum()})).reset_index()
    den = gr.groupby([norm(gr['cine_amplio_programa']).rename('campo'), 'anio']).graduados.sum().reset_index().rename(
        columns={'anio': 'anio_grado'})
    k6 = k6.merge(den, on=['campo', 'anio_grado'], how='left')
    k6['tasa_aprox'] = k6['cotizantes'] / k6['graduados']
    TABLAS['K6_cohorte2018_agregado'] = k6
    print(k6[k6.campo.isin(['Educación', 'Ciencias Naturales, Matemáticas y Estadística', 'Administración de Empresas y Derecho',
                            'Ingeniería, Industria y Construcción'])].round(3).to_string())

    with pd.ExcelWriter(OUT / 'Resultados_policy_paper.xlsx', engine='openpyxl', mode='a', if_sheet_exists='replace') as xl:
        for k, v in TABLAS.items():
            v.to_excel(xl, sheet_name=k[:31], index=False)
            v.to_csv(OUT / f'{k}.csv', index=False, encoding='utf-8')
    print('ok')


if __name__ == '__main__':
    main()
