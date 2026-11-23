# -*- coding: utf-8 -*-
"""Semáforo por familia disciplinar (Anexo 7).
Para cada familia estima, frente a su par disciplinar:
  (2f) la brecha de vinculación y de salario de enganche, y
  (4f) el cambio de esas brechas en las cohortes 2021-2022 (práctica ampliada), con efectos fijos de programa.
Clasifica cada estimación con la regla de la fase anterior: verde si el IC del 95 % está por encima de cero y la magnitud
alcanza el umbral de materialidad; rojo si el IC está por debajo de cero; amarillo en los demás casos.
Uso: python semaforo.py   (lee datos/panel_insercion.csv; escribe salidas/Semaforo_familias.csv y la hoja S_semaforo)"""
from pathlib import Path

import numpy as np
import pandas as pd
import patsy
import statsmodels.formula.api as smf

from pruebas_adicionales import wild, muestra

from config import PANELES as DAT, SALIDAS as OUT  # rutas en config.py
UMBRAL = {'tasa': 0.05, 'ibc_medio': 0.25}          # 5 puntos porcentuales; 0,25 SMMLV
SENS = {'tasa': (0.03, 0.07), 'ibc_medio': (0.15, 0.35)}
CTRL_F = 'C(modalidad) + oficial + np.log(graduados) + C(cohorte)'
NOMBRES = {'Artes': 'Artes', 'Ciencias naturales': 'Ciencias naturales', 'Ciencias sociales': 'Ciencias sociales',
           'Educacion fisica': 'Educación física', 'Filosofia': 'Filosofía', 'Lenguas': 'Lenguas', 'Matematicas': 'Matemáticas'}


def color(b, li, ls, u):
    if li > 0 and b >= u:
        return 'verde'
    if ls < 0:
        return 'rojo'
    return 'amarillo'


def estima(g, y, tipo, con_depto=False):
    g = g.dropna(subset=[y]).copy()
    grupos = pd.factorize(g['codigo_ies'])[0]
    if tipo == 'brecha':
        f = f'{y} ~ lic + {CTRL_F}' + (' + C(depto_prog_arm)' if con_depto else '')
        t = 'lic'
    else:
        g['licpost'] = g['lic'] * g['post']
        f = f'{y} ~ licpost + C(cohorte) + C(codigo_programa)'
        t = 'licpost'
    m = smf.wls(f, g, weights=g['graduados']).fit(cov_type='cluster', cov_kwds={'groups': grupos})
    yv, X = patsy.dmatrices(f, g, return_type='dataframe')
    _, _, pw, G = wild(yv.iloc[:, 0], X[t], X.drop(columns=t).to_numpy(), g['codigo_ies'], g['graduados'], reps=4999)
    return m.params[t], m.bse[t], m.pvalues[t], pw, G, len(g)


def main():
    ins = pd.read_csv(DAT / 'panel_insercion.csv', dtype={'codigo_programa': str, 'codigo_ies': str, 'linaje': str})
    d = muestra(ins, 'par')
    filas = []
    for fam, g in list(d.groupby('familia')) + [('Todas las familias', d)]:
        for y in ['tasa', 'ibc_medio']:
            for tipo in ['brecha', 'cambio']:
                if fam == 'Todas las familias' and tipo == 'brecha':
                    gg = g.dropna(subset=[y])
                    m = smf.wls(f'{y} ~ lic + C(familia) + {CTRL_F} + C(depto_prog_arm)', gg, weights=gg['graduados']).fit(
                        cov_type='cluster', cov_kwds={'groups': pd.factorize(gg['codigo_ies'])[0]})
                    b, ee, p, pw, G, n = m.params['lic'], m.bse['lic'], m.pvalues['lic'], np.nan, gg['codigo_ies'].nunique(), len(gg)
                    bd = b
                    c_alt = np.nan
                else:
                    # especificación principal: la de la ecuación (2), con departamento; alterna: sin departamento
                    b, ee, p, pw, G, n = estima(g, y, tipo, con_depto=(tipo == 'brecha'))
                    if tipo == 'brecha':
                        bd, ed = estima(g, y, 'brecha', False)[:2]
                        c_alt = color(bd, bd - 1.96 * ed, bd + 1.96 * ed, UMBRAL[y])
                    else:
                        bd, c_alt = np.nan, np.nan
                li, ls = b - 1.96 * ee, b + 1.96 * ee
                u = UMBRAL[y]
                c = color(b, li, ls, u)
                sens = len({color(b, li, ls, s) for s in (SENS[y][0], u, SENS[y][1])}) > 1
                # frágil: el IC convencional excluye el cero, pero el bootstrap wild no lo confirma al 5 %
                fragil = (c != 'amarillo') and (not np.isnan(pw)) and pw > 0.05
                filas.append(dict(familia=NOMBRES.get(fam, fam), resultado=y, tipo=tipo, coef=b, ee=ee, li95=li, ls95=ls, p=p,
                                  p_wild=pw, color=c, sensible_umbral=sens, fragil_bootstrap=fragil, coef_sin_depto=bd, color_sin_depto=c_alt,
                                  licenciaturas=g[g.lic == 1].codigo_programa.nunique(),
                                  pares=g[g.lic == 0].codigo_programa.nunique(), instituciones=G, n=n))
    t = pd.DataFrame(filas)
    # una clasificación es frágil si cambia con el umbral, con la especificación alterna o si el bootstrap no la confirma
    t['fragil'] = t['sensible_umbral'] | t['fragil_bootstrap'] | (t['color_sin_depto'].notna() & (t['color_sin_depto'] != t['color']))
    t.to_csv(OUT / 'Semaforo_familias.csv', index=False, encoding='utf-8')
    with pd.ExcelWriter(OUT / 'Resultados_policy_paper.xlsx', engine='openpyxl', mode='a', if_sheet_exists='replace') as xl:
        t.to_excel(xl, sheet_name='S_semaforo', index=False)
    pd.set_option('display.width', 250)
    print(t.round(3).to_string())


if __name__ == '__main__':
    main()
