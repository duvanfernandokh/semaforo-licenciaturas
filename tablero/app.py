# -*- coding: utf-8 -*-
"""
Semáforo de las licenciaturas: tablero web del policy paper
«Régimen diferencial de acreditación y práctica pedagógica en las licenciaturas colombianas, 2013-2023».

Lee las salidas del análisis (salidas/ si se ejecutó el código; si no, salidas_referencia/) y muestra:
  - el semáforo por campo de conocimiento (Figura 3) y por familia disciplinar (Anexo 7), con el umbral de materialidad ajustable;
  - la comparación de cohortes a igual antigüedad desde el grado (ecuación 6, Anexo 11).

Ejecutar en el equipo:   streamlit run tablero/app.py
Publicar: Streamlit Community Cloud, con tablero/app.py como archivo principal (ver README).
"""
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

RAIZ = Path(__file__).resolve().parent.parent
DATOS = RAIZ / 'salidas' if (RAIZ / 'salidas' / 'K2_brechas_por_campo.csv').exists() else RAIZ / 'salidas_referencia'

COL = {'verde': '#13a10e', 'amarillo': '#f6b21b', 'rojo': '#d13f3f'}
TXT = {'verde': 'Verde: ventaja verificada', 'amarillo': 'Amarillo: sin diferencia material', 'rojo': 'Rojo: rezago verificado'}

st.set_page_config(page_title='Semáforo de las licenciaturas', page_icon='🚦', layout='wide')
st.markdown("""
<style>
html, body, [class*="css"], .stMarkdown, .stRadio, .stSlider, h1, h2, h3, p, li, td, th {
  font-family: 'Times New Roman', 'Liberation Serif', Tinos, Georgia, serif !important; }
.sem {border-collapse: collapse; width: 100%; font-size: 17px; border: none;}
.sem th, .sem td {border-left: none !important; border-right: none !important; border-top: none;}
.sem th {font-weight: normal; color: #555; text-align: center; padding: 6px 8px; border-bottom: 2px solid #bbbbb3;}
.sem th.grupo {font-weight: bold; color: #000; font-size: 18px; border-bottom: 2px solid #bbbbb3;}
.sem th.izq, .sem td.izq {text-align: left;}
.sem td {padding: 9px 8px; border-bottom: 1px solid #e5e5df; white-space: nowrap;}
.sem td.n {color: #555; text-align: right; font-size: 15px;}
.sem tr.total td {border-top: 2px solid #bbbbb3; font-weight: bold;}
.sem svg {vertical-align: -3px; margin-right: 8px;}
.leyenda {font-size: 15px; margin-top: 10px;}
.leyenda span {margin-right: 26px; white-space: nowrap;}
.leyenda svg {vertical-align: -3px; margin-right: 6px;}
</style>""", unsafe_allow_html=True)


def simbolo(color, fragil=False, tam=18):
    c = COL[color]
    relleno = 'white' if fragil else c
    if color == 'verde':
        forma = f'<polygon points="9,2 17,16 1,16" fill="{relleno}" stroke="{c}" stroke-width="2.2"/>'
    elif color == 'rojo':
        forma = f'<polygon points="1,2 17,2 9,16" fill="{relleno}" stroke="{c}" stroke-width="2.2"/>'
    else:
        forma = f'<circle cx="9" cy="9" r="7" fill="{relleno}" stroke="{c}" stroke-width="2.2"/>'
    return f'<svg width="{tam}" height="{tam}" viewBox="0 0 18 18">{forma}</svg>'


def colorear(b, li, ls, umbral):
    return 'verde' if (li > 0 and b >= umbral) else ('rojo' if ls < 0 else 'amarillo')


def cifra(v, ee, y):
    if y == 'tasa':
        s = f'{100 * v:+.1f} ({100 * ee:.1f})'
    else:
        s = f'{v:+.2f} ({ee:.2f})'
    return s.replace('.', ',').replace('-', '−')


def miles(n):
    return f'{int(n):,}'.replace(',', '.')


@st.cache_data
def leer():
    k2 = pd.read_csv(DATOS / 'K2_brechas_por_campo.csv')
    sf = pd.read_csv(DATOS / 'Semaforo_familias.csv')
    y1 = pd.read_csv(DATOS / 'Y1_cohortes_igual_antiguedad.csv')
    y1b = pd.read_csv(DATOS / 'Y1b_cohortes_por_anio.csv')
    return k2, sf, y1, y1b


def tabla(t, clave, conteo, encabezado, titulo_brecha, total, u_tasa, u_ibc):
    br = t[(t.resultado == 'tasa') & (t.tipo == 'brecha')].set_index(clave).coef
    filas = sorted([k for k in t[clave].unique() if k != total], key=lambda k: -br.get(k, 0)) + [total]
    cols = [('brecha', 'tasa'), ('brecha', 'ibc_medio'), ('cambio', 'tasa'), ('cambio', 'ibc_medio')]
    sub_col = {'tasa': 'Vinculación<br>(puntos)', 'ibc_medio': 'Salario de entrada<br>(salarios mínimos)'}
    h = ('<table class="sem"><tr><th class="izq"></th><th></th>'
         f'<th class="grupo" colspan="2">{titulo_brecha}</th><th class="grupo" colspan="2">Cambio en las cohortes 2021-2022</th></tr>'
         f'<tr><th class="izq">{encabezado}</th><th></th>' + ''.join(f'<th>{sub_col[y]}</th>' for _, y in cols) + '</tr>')
    for k in filas:
        s = t[t[clave] == k]
        if not len(s):
            continue
        h += f'<tr class="{"total" if k == total else ""}"><td class="izq">{k}</td><td class="n">{conteo(s.iloc[0])}</td>'
        for tp, y in cols:
            r = s[(s.tipo == tp) & (s.resultado == y)]
            if not len(r):
                h += '<td></td>'
                continue
            r = r.iloc[0]
            u = u_tasa if y == 'tasa' else u_ibc
            c = colorear(r.coef, r.li95, r.ls95, u)
            fragil = bool(r.get('fragil', False))
            h += f'<td>{simbolo(c, fragil)}{cifra(r.coef, r.ee, y)}{" †" if fragil else ""}</td>'
        h += '</tr>'
    h += '</table>'
    h += ('<div class="leyenda">' + ''.join(f'<span>{simbolo(c)}{TXT[c]}</span>' for c in ('verde', 'amarillo', 'rojo')) +
          '<span><svg width="18" height="18" viewBox="0 0 18 18"><circle cx="9" cy="9" r="7" fill="white" stroke="#555" '
          'stroke-width="2.2"/></svg>† clasificación frágil</span></div>')
    return h


k2, sf, y1, y1b = leer()

st.title('Semáforo de las licenciaturas')
st.markdown('Inserción laboral de los licenciados frente a otros profesionales, cohortes de graduación 2019-2022. '
            'Policy paper *Régimen diferencial de acreditación y práctica pedagógica en las licenciaturas colombianas, '
            '2013-2023*, Duvan Fernando Caleño Henao, Maestría en Economía y Política de la Educación, Universidad Externado '
            'de Colombia.')

with st.sidebar:
    st.header('Opciones')
    vista = st.radio('Comparar las licenciaturas con', ['Cada campo de conocimiento', 'Su par disciplinar'])
    st.markdown('**Umbral de materialidad**')
    u_tasa = st.slider('Vinculación (puntos porcentuales)', 3.0, 7.0, 5.0, 0.5) / 100
    u_ibc = st.slider('Salario de entrada (salarios mínimos)', 0.15, 0.35, 0.25, 0.05)
    st.caption('Una brecha es verde solo si su intervalo de confianza del 95 % está por encima de cero y alcanza el umbral; '
               'es roja si el intervalo está por debajo de cero; en los demás casos, amarilla. Los valores del documento son '
               '5 puntos y 0,25 salarios mínimos.')

pest = st.tabs(['Semáforo', 'Cohortes a igual antigüedad', 'Cómo leerlo'])

with pest[0]:
    if vista == 'Cada campo de conocimiento':
        html = tabla(k2, 'campo', lambda r: miles(r.programas_campo), 'Campo de comparación<br>(programas del campo)',
                     'Brecha de las licenciaturas frente al campo', 'Todos los demás campos', u_tasa, u_ibc)
        nota = ('Programas universitarios con al menos diez graduados por cohorte. La brecha controla por modalidad, sector, '
                'departamento, tamaño y cohorte; el cambio compara las cohortes 2021-2022 con las 2019-2020 con efectos fijos '
                'de programa. Error estándar agrupado por institución entre paréntesis (Figura 3 y Anexo 8).')
    else:
        html = tabla(sf, 'familia', lambda r: f'{miles(r.licenciaturas)} / {miles(r.pares)}',
                     'Familia disciplinar<br>(licenciaturas / pares)', 'Brecha frente al par disciplinar',
                     'Todas las familias', u_tasa, u_ibc)
        nota = ('Cada licenciatura frente a los programas de su misma disciplina (por ejemplo, Licenciatura en Matemáticas '
                'frente a Matemáticas). Mismos controles y errores que la ecuación (2) del documento (Anexo 7).')
    st.markdown(html, unsafe_allow_html=True)
    st.caption(nota + ' † La clasificación cambia con umbrales entre 3 y 7 puntos, sin el control por departamento o con '
                      'bootstrap. Son asociaciones condicionadas, no efectos causales del régimen.')

with pest[1]:
    st.subheader('Ventaja de vinculación de los licenciados frente a sus pares, por cohorte de graduación')
    d = y1b.copy()
    d['coef'] = 100 * d.coef
    d['li'] = d.coef - 196 * d.ee
    d['ls'] = d.coef + 196 * d.ee
    ETAPAS = ['Antes (2011-2014)', 'Referencia (2015-2016)', 'Durante (2017-2019)', 'Después (2020-2022)']
    d['etapa'] = pd.cut(d.cohorte, [2010, 2014, 2016, 2019, 2022], labels=ETAPAS).astype(str)
    base = alt.Chart(d).encode(x=alt.X('cohorte:O', title='Cohorte de graduación', axis=alt.Axis(labelAngle=0)))
    graf = (base.mark_rule(color='#1F3864').encode(y=alt.Y('li:Q', title='Diferencia frente a la cohorte 2016 (puntos)'),
                                                   y2='ls:Q') +
            base.mark_point(filled=True, size=90).encode(
                y='coef:Q', color=alt.Color('etapa:N', title='Etapa',
                                            scale=alt.Scale(domain=ETAPAS, range=['#7f7f7f', '#1F3864', '#d13f3f', '#f6b21b']),
                                            sort=ETAPAS),
                tooltip=[alt.Tooltip('cohorte:O', title='Cohorte'), alt.Tooltip('coef:Q', title='Puntos', format='.1f'),
                         alt.Tooltip('etapa:N', title='Etapa')]) +
            alt.Chart(pd.DataFrame({'y': [0]})).mark_rule(strokeDash=[4, 4], color='#999').encode(y='y:Q'))
    st.altair_chart(graf.properties(height=380), use_container_width=True)
    t = y1[(y1.resultado == 'tasa') & y1.comparacion.isin(['pares', 'administracion'])].copy()
    t['Diferencia (puntos)'] = (100 * t.coef).map(lambda v: f'{v:+.1f}'.replace('.', ',').replace('-', '−'))
    t['Error estándar'] = (100 * t.ee).map(lambda v: f'{v:.1f}'.replace('.', ','))
    t['Etapa'] = t.etapa.map({'antes': 'Antes (2011-2014)', 'durante': 'Durante (2017-2019)', 'despues': 'Después (2020-2022)'})
    t['Comparación'] = t.comparacion.map({'pares': 'Pares disciplinares', 'administracion': 'Administración'})
    st.dataframe(t[['Comparación', 'Etapa', 'Diferencia (puntos)', 'Error estándar']], hide_index=True,
                 use_container_width=True)
    st.caption('Cohortes 2011-2022 observadas en los cortes 2020-2023 a la misma antigüedad desde el grado; referencia: '
               'cohortes 2015-2016 (ecuación 6 y Anexo 11). La caída desde la cohorte 2017 coincide con el calendario de los '
               'concursos docentes y con planes de estudio anteriores a la práctica ampliada, por lo que no se atribuye al '
               'régimen.')

with pest[2]:
    st.markdown("""
**Qué compara.** La tasa de vinculación es la proporción de graduados que cotiza como dependiente al año siguiente del
grado, según el Observatorio Laboral para la Educación; el salario de entrada es el ingreso base de cotización, en
salarios mínimos. La brecha compara a los licenciados con otro grupo; el cambio indica si esa brecha se movió en las
cohortes potencialmente expuestas al ajuste curricular del régimen (2021-2022).

**Cómo se colorea.** El color no depende solo de la significancia estadística: una brecha es verde o roja cuando el
intervalo de confianza descarta el cero, y además, para ser verde, debe alcanzar el umbral de materialidad. Mueva los
umbrales en el panel lateral para ver qué clasificaciones son estables.

**Qué no dice.** Son asociaciones condicionadas, no efectos causales. No se observa cuánta práctica recibió cada cohorte,
parte de las cohortes se graduó en pandemia y la vinculación de los docentes oficiales depende del calendario de los
concursos.

**Fuentes.** SNIES (bases consolidadas de graduados, matriculados y primer curso) y Observatorio Laboral para la
Educación (bases de ingreso base de cotización por programa, cortes 2020 a 2023), Ministerio de Educación Nacional.
Código y datos de replicación en el repositorio del proyecto.
""")
