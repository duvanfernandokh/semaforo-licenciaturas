# -*- coding: utf-8 -*-
"""
Compara los coeficientes de stata/analisis_policy_paper.do con los de Python.

Lee salidas/stata/resultados_stata.csv (lo escribe el .do) y salidas/Resultados_policy_paper.xlsx (Python), empareja
cada coeficiente por bloque, comparación, resultado, ecuación y término, y escribe salidas/stata/comparacion_stata_python.csv
con las diferencias. Un coeficiente se da por replicado si difiere en menos de 1e-6 (en puntos de la variable); el error
estándar puede diferir levemente en la prueba de tendencias previas, en el modelo fraccional y si se usa reghdfe.

uso: python comparar_stata_python.py
"""
import sys

import numpy as np
import pandas as pd

from config import SALIDAS, LIBRO

ST = SALIDAS / 'stata' / 'resultados_stata.csv'
TOL_B, TOL_SE = 1e-6, 1e-4
Y_B = ['log_primer_curso', 'log_matriculados', 'programas']


def python_largo():
    x = pd.ExcelFile(LIBRO)
    filas = []
    # componente B (los nombres de hoja están truncados a 31 caracteres)
    for h in x.sheet_names:
        for pref, bloque in (('B_eventos_', 'B'), ('B_etapas_', 'B_etapas')):
            if not h.startswith(pref):
                continue
            resto = h[len(pref):]
            comp = 'par' if resto.startswith('par_') else 'administracion'
            cola = resto[len(comp) + 1:]
            y = next(v for v in Y_B if v.startswith(cola) or cola.startswith(v))
            d = x.parse(h)
            if bloque == 'B':
                for _, r in d.iterrows():
                    filas.append((bloque, comp, y, '(1) estudio de eventos', str(int(r.anio)), r.beta, r.ee))
            else:
                for _, r in d.iterrows():
                    filas.append((bloque, comp, y, '(1) etapas regulatorias', r.termino.split(' ')[0], r.coef, r.ee))
    for _, r in x.parse('C_insercion').iterrows():
        filas.append(('C', r.comparacion, r.resultado, r.ecuacion, r.termino, r.coef, r.ee))
    rob = x.parse('R_robustez')
    for cod, ecu, term in (('R3 ', 'R3 sin cohorte 2019', 'lic'), ('R5 ', 'R5 EE por departamento', 'lic'),
                           ('R7 ', 'R7 sin programas en cierre', 'lic'), ('R10 ', 'R10 Post solo 2022', 'lic:post22'),
                           ('R9 ', 'R9 fraccional (efecto marginal)', 'lic')):
        r = rob[rob.prueba.str.startswith(cod)].iloc[0]
        filas.append(('R', 'par', 'tasa', ecu, term, r.coef, r.ee))
    x3 = x.parse('X3_acred_por_exposicion')
    for _, r in x3[(x3.definicion == 'exposicion') & x3.exposicion.isin(['E1', 'E2', 'E3', 'Todas'])].iterrows():
        filas.append(('X', 'exposicion', r.resultado, 'acreditación por exposición', r.exposicion, r.coef, r.ee))
    y1 = x.parse('Y1_cohortes_antiguedad')
    for _, r in y1[y1.comparacion.isin(['pares', 'administracion'])].iterrows():
        filas.append(('D', r.comparacion, r.resultado, '(6) cohortes a igual antigüedad', r.etapa, r.coef, r.ee))
    for _, r in x.parse('Y1b_cohortes_por_anio').iterrows():
        if int(r.cohorte) != 2016:
            filas.append(('D_cohorte', 'pares', 'tasa', '(6) por cohorte, referencia 2016', str(int(r.cohorte)), r.coef, r.ee))
    for _, r in x.parse('K2_brechas_por_campo').iterrows():
        filas.append(('K', r.campo, r.resultado, r.tipo, 'lic' if r.tipo == 'brecha' else 'licpost', r.coef, r.ee))
    return pd.DataFrame(filas, columns=['bloque', 'comparacion', 'resultado', 'ecuacion', 'termino', 'coef_py', 'ee_py'])


def main():
    if not ST.exists():
        sys.exit(f'No existe {ST}: ejecute primero stata/analisis_policy_paper.do')
    st = pd.read_csv(ST, dtype={'termino': str})
    st = st.rename(columns={'coef': 'coef_stata', 'ee': 'ee_stata', 'n': 'n_stata'})
    py = python_largo()
    k = ['bloque', 'comparacion', 'resultado', 'ecuacion', 'termino']
    m = py.merge(st[k + ['coef_stata', 'ee_stata', 'n_stata']], on=k, how='outer', indicator=True)
    m['dif_coef'] = (m.coef_stata - m.coef_py).abs()
    m['dif_ee'] = (m.ee_stata - m.ee_py).abs()
    m['replica_coef'] = m.dif_coef < TOL_B
    m['replica_ee'] = m.dif_ee < TOL_SE
    salida = SALIDAS / 'stata' / 'comparacion_stata_python.csv'
    m.to_csv(salida, index=False, encoding='utf-8')
    ambos = m[m._merge == 'both']
    print(f'Coeficientes emparejados: {len(ambos)}; solo en Python: {(m._merge == "left_only").sum()}; '
          f'solo en Stata: {(m._merge == "right_only").sum()}')
    print(ambos.groupby('bloque').agg(n=('replica_coef', 'size'), coef_replicados=('replica_coef', 'sum'),
                                      ee_replicados=('replica_ee', 'sum'), max_dif_coef=('dif_coef', 'max'),
                                      max_dif_ee=('dif_ee', 'max')).to_string())
    malos = ambos[~ambos.replica_coef]
    if len(malos):
        print('\nCoeficientes que no coinciden:')
        print(malos[k + ['coef_py', 'coef_stata']].to_string(index=False))
    print(f'\nDetalle en {salida}')


if __name__ == '__main__':
    main()
