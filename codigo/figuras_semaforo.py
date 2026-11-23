# -*- coding: utf-8 -*-
"""
Figuras de los semáforos: por campo de conocimiento (Figura 3 del documento principal, desde K2_brechas_por_campo.csv)
y por familia disciplinar (Anexo 7, desde Semaforo_familias.csv). Va después de campos.py y semaforo.py.

Cada celda muestra el coeficiente y su error estándar; el símbolo indica la categoría (verde: ventaja verificada;
amarillo: sin diferencia material; rojo: rezago verificado) y el contorno hueco con † marca una clasificación frágil.
"""
import logging
import matplotlib
matplotlib.use('Agg')
logging.getLogger('matplotlib.font_manager').setLevel(logging.ERROR)
import matplotlib.pyplot as plt
import pandas as pd

from config import SALIDAS

plt.rcParams['font.family'] = ['Liberation Serif', 'Times New Roman', 'DejaVu Serif']
COL = {'verde': '#13a10e', 'amarillo': '#f6b21b', 'rojo': '#d13f3f'}
MARCA = {'verde': '^', 'amarillo': 'o', 'rojo': 'v'}


def fmt(v, ee, y):
    if y == 'tasa':
        return f'{100 * v:+.1f} ({100 * ee:.1f})'.replace('.', ',').replace('-', '−')
    return f'{v:+.2f} ({ee:.2f})'.replace('.', ',').replace('-', '−')


def miles(n):
    return f'{int(n):,}'.replace(',', '.')


def dibujar(t, clave, conteo, titulo_filas, titulo_brecha, total, archivo):
    filas = [k for k in t[clave].drop_duplicates() if k != total] + [total]
    # orden: brecha de vinculación de mayor a menor, con el total al final
    br = t[(t.resultado == 'tasa') & (t.tipo == 'brecha')].set_index(clave).coef
    filas = sorted(filas[:-1], key=lambda k: -br.get(k, 0)) + [total]
    cols = [('brecha', 'tasa'), ('brecha', 'ibc_medio'), ('cambio', 'tasa'), ('cambio', 'ibc_medio')]
    xs = [0.43, 0.585, 0.745, 0.90]
    alto = 0.55 * len(filas) + 1.6
    fig, ax = plt.subplots(figsize=(12, alto), dpi=200)
    ax.set_xlim(0, 1); ax.set_ylim(-len(filas) - 0.9, 1.6); ax.axis('off')
    ax.text(0.53, 1.35, titulo_brecha, ha='center', fontsize=12, weight='bold')
    ax.text(0.845, 1.35, 'Cambio en las cohortes 2021-2022', ha='center', fontsize=12, weight='bold')
    for x0, x1 in ((0.39, 0.68), (0.70, 0.99)):
        ax.plot([x0, x1], [1.12, 1.12], color='#bbbbb3', lw=1)
    ax.text(0.005, 0.65, titulo_filas, fontsize=10.5, color='#555', va='center')
    for x, (tp, y) in zip(xs, cols):
        ax.text(x + 0.03, 0.65, 'Vinculación\n(puntos)' if y == 'tasa' else 'Salario de entrada\n(salarios mínimos)',
                ha='center', va='center', fontsize=10.5, color='#555')
    ax.plot([0, 1], [0.15, 0.15], color='#bbbbb3', lw=1.2)
    for i, k in enumerate(filas):
        yv = -i - 0.45
        negrita = 'bold' if k == total else 'normal'
        if k == total:
            ax.plot([0, 1], [yv + 0.5, yv + 0.5], color='#bbbbb3', lw=1.2)
        elif i:
            ax.plot([0, 1], [yv + 0.5, yv + 0.5], color='#e5e5df', lw=0.8)
        ax.text(0.005, yv, k, va='center', fontsize=11.5, weight=negrita)
        sub = t[t[clave] == k]
        if len(sub):
            ax.text(0.37, yv, conteo(sub.iloc[0]), va='center', ha='right', fontsize=10, color='#555')
        for x, (tp, y) in zip(xs, cols):
            r = sub[(sub.tipo == tp) & (sub.resultado == y)]
            if not len(r):
                continue
            r = r.iloc[0]
            c = r.color
            fragil = bool(r.get('fragil', False))
            ax.scatter([x - 0.035], [yv], marker=MARCA[c], s=110, color='white' if fragil else COL[c],
                       edgecolors=COL[c], linewidths=2, zorder=3)
            ax.text(x - 0.015, yv, fmt(r.coef, r.ee, y) + (' †' if fragil else ''), va='center', fontsize=11)
    ly = -len(filas) - 0.6
    for x, c, txt in ((0.02, 'verde', 'Verde: ventaja verificada'), (0.27, 'amarillo', 'Amarillo: sin diferencia material'),
                      (0.56, 'rojo', 'Rojo: rezago verificado')):
        ax.scatter([x], [ly], marker=MARCA[c], s=90, color=COL[c]); ax.text(x + 0.02, ly, txt, va='center', fontsize=10.5)
    ax.scatter([0.81], [ly], marker='o', s=90, color='white', edgecolors='#555', linewidths=2)
    ax.text(0.83, ly, '† clasificación frágil', va='center', fontsize=10.5)
    fig.savefig(SALIDAS / archivo, bbox_inches='tight', facecolor='white')
    plt.close(fig)
    print('figura:', SALIDAS / archivo)


def main():
    k2 = pd.read_csv(SALIDAS / 'K2_brechas_por_campo.csv')
    dibujar(k2, 'campo', lambda r: miles(r.programas_campo), 'Campo de comparación\n(programas del campo)',
            'Brecha de las licenciaturas frente al campo', 'Todos los demás campos', 'Figura_Semaforo_campos.png')
    sf = pd.read_csv(SALIDAS / 'Semaforo_familias.csv')
    dibujar(sf, 'familia', lambda r: f'{miles(r.licenciaturas)} / {miles(r.pares)}',
            'Familia disciplinar\n(licenciaturas / pares)', 'Brecha frente al par disciplinar', 'Todas las familias',
            'Figura_Semaforo_familias.png')


if __name__ == '__main__':
    main()
