"""Observatorio de licenciaturas • ejecutar desde la raíz con streamlit run tablero/app.py."""

from modelo import *
import plotly.express as px
import plotly.graph_objects as go
from html import escape

st.set_page_config(page_title="Licenciaturas · Colombia", page_icon="◈", layout="wide")
st.markdown(
    "<style>" + (ROOT / "tablero/estilo.css").read_text(encoding="utf8") + "</style>",
    unsafe_allow_html=True,
)
COL = {"verde": "#4d7b19", "amarillo": "#e7a900", "rojo": "#ba4945"}
TXT = {
    "verde": "Ventaja material",
    "amarillo": "Sin ventaja material ni rezago verificado",
    "rojo": "Rezago verificado",
}
COLORS = [
    "#00522c",
    "#ab6408",
    "#256e7d",
    "#9e4966",
    "#6f8a34",
    "#794797",
    "#148cab",
    "#8b583c",
    "#56716d",
    "#cc4566",
    "#202f46",
]
A = "A · Descripción. Los contrastes entre grupos no identifican efectos causales."
B = "Asociaciones condicionadas del estudio. No identifican efectos causales puros."
DOI = "https://doi.org/10.5281/zenodo.24456140"
GH = "https://github.com/duvanfernandokh/semaforo-licenciaturas"


def simbolo(color, fragil=False, tam=18):
    c = COL[color]
    relleno = "white" if fragil else c
    if color == "verde":
        forma = f'<polygon points="9,2 17,16 1,16" fill="{relleno}" stroke="{c}" stroke-width="2.2"/>'
    elif color == "rojo":
        forma = f'<polygon points="1,2 17,2 9,16" fill="{relleno}" stroke="{c}" stroke-width="2.2"/>'
    else:
        forma = f'<circle cx="9" cy="9" r="7" fill="{relleno}" stroke="{c}" stroke-width="2.2"/>'
    return f'<svg width="{tam}" height="{tam}" viewBox="0 0 18 18">{forma}</svg>'


def cifra(v, ee, y):
    if y == "tasa":
        s = f"{100 * v:+.1f} ({100 * ee:.1f})"
    else:
        s = f"{v:+.2f} ({ee:.2f})"
    return s.replace(".", ",").replace("-", "−")


def miles(n):
    return f"{int(n):,}".replace(",", ".")


def tabla(t, clave, conteo, encabezado, titulo_brecha, total, u_tasa, u_ibc):
    br = t[(t.resultado == "tasa") & (t.tipo == "brecha")].set_index(clave).coef
    filas = sorted(
        [k for k in t[clave].unique() if k != total], key=lambda k: -br.get(k, 0)
    ) + [total]
    cols = [
        ("brecha", "tasa"),
        ("brecha", "ibc_medio"),
        ("cambio", "tasa"),
        ("cambio", "ibc_medio"),
    ]
    sub_col = {
        "tasa": "Vinculación<br>(puntos)",
        "ibc_medio": "Salario de entrada<br>(salarios mínimos)",
    }
    h = (
        '<table class="sem"><tr><th class="izq"></th><th></th>'
        f'<th class="grupo" colspan="2">{titulo_brecha}</th><th class="grupo" colspan="2">Cambio en las cohortes 2021-2022</th></tr>'
        f'<tr><th class="izq">{encabezado.split(" · ")[0]}</th><th>{encabezado.split(" · ")[1]}</th>'
        + "".join(f"<th>{sub_col[y]}</th>" for _, y in cols)
        + "</tr>"
    )
    for k in filas:
        s = t[t[clave] == k]
        if not len(s):
            continue
        h += f'<tr class="{"total" if k == total else ""}"><td class="izq">{k}</td><td class="n">{conteo(s.iloc[0])}</td>'
        for tp, y in cols:
            r = s[(s.tipo == tp) & (s.resultado == y)]
            if not len(r):
                h += "<td></td>"
                continue
            r = r.iloc[0]
            u = u_tasa if y == "tasa" else u_ibc
            c = colorear(r.coef, r.li95, r.ls95, u)
            fragil = bool(r.get("fragil", False))
            h += f'<td>{simbolo(c, fragil)}{cifra(r.coef, r.ee, y)}{" †" if fragil else ""}</td>'
        h += "</tr>"
    h += "</table>"
    h += (
        '<div class="leyenda">'
        + "".join(
            f"<span>{simbolo(c)}{TXT[c]}</span>" for c in ("verde", "amarillo", "rojo")
        )
        + '<span><svg width="18" height="18" viewBox="0 0 18 18"><circle cx="9" cy="9" r="7" fill="white" stroke="#555" '
        'stroke-width="2.2"/></svg>† clasificación frágil</span></div>'
    )
    return h


def kicker(s):
    st.markdown(f'<div class="kicker">{s}</div>', unsafe_allow_html=True)


def stop(s):
    st.info(s)
    st.stop()


def export(d, key):
    if d.empty:
        stop(
            "Sin observaciones para esta selección. Amplíe el periodo o retire filtros."
        )
    with st.expander(f"Consultar y descargar · {len(d):,} filas · {key}"):
        st.dataframe(d, hide_index=True, width="stretch")
        a, b = st.columns(2)
        a.download_button(
            "Descargar CSV",
            d.to_csv(index=False).encode("utf-8-sig"),
            key + ".csv",
            "text/csv",
            key=key + "csv",
            on_click="ignore",
        )
        if len(d) < 1500 or b.checkbox("Preparar Excel", key=key + "prep"):
            b.download_button(
                "Excel + diccionario",
                excel(d),
                key + ".xlsx",
                key=key + "xls",
                on_click="ignore",
            )
        st.caption("Diccionario de la selección")
        st.dataframe(dictionary(d), hide_index=True, width="stretch")


def plot(fig, note):
    fig.update_layout(
        template="plotly_white",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        height=425,
        margin=dict(l=5, r=10, t=22, b=5),
        font=dict(color="#163843", size=13),
        legend=dict(orientation="h", title="", y=-0.22),
        hovermode="closest",
    )
    fig.update_yaxes(gridcolor="#dfe7e5", zerolinecolor="#9eb2af")
    st.plotly_chart(fig, width="stretch", theme=None, config={"displaylogo": False})
    st.caption(note)


def series(t, x, y, color, label, note):
    t = t.sort_values(x).copy()
    if t.empty or t[y].isna().all():
        stop("Sin valores observados para el indicador y periodo seleccionados.")
    fig = go.Figure()
    for i, (name, g) in enumerate(t.groupby(color, sort=False)):
        for j, (_, piece) in enumerate(g.groupby(g[x].diff().ne(1).cumsum())):
            fig.add_scatter(
                x=piece[x],
                y=piece[y],
                mode="lines+markers",
                line=dict(width=3, color=COLORS[i % len(COLORS)]),
                marker=dict(size=8),
                name=GR.get(name, name),
                legendgroup=str(name),
                showlegend=j == 0,
                hovertemplate="%{x} · %{y:,.2f}<extra>%{fullData.name}</extra>",
            )
    fig.update_xaxes(dtick=1, title=x.replace("anio", "año").capitalize())
    fig.update_yaxes(title=label)
    plot(fig, A + " " + note)


def home():
    st.markdown(
        """<div class="hero">
<h1>Licenciaturas<br>en Colombia<span> 2013–2023</span></h1>
<p>¿Cómo cambiaron la oferta y la acreditación de las licenciaturas? ¿Cómo se vinculan sus graduados al mercado laboral frente a otros profesionales?</p>
<div class="byline">Duvan Fernando Caleño Henao &nbsp; · &nbsp; Universidad Externado de Colombia &nbsp; · &nbsp; 2026</div></div>""",
        unsafe_allow_html=True,
    )
    st.caption(
        "Régimen diferencial de acreditación y práctica pedagógica en las licenciaturas colombianas, 2013–2023. Oferta, acreditación y vinculación laboral de los licenciados frente a otros profesionales. Asesora: Ángela Yanixa Duarte Pacheco."
    )
    kicker("Resultados nacionales · documento de referencia")
    for col, (label, value) in zip(
        st.columns(3),
        [
            ("Cotización dependiente · 2019–22", "51,9 %"),
            ("Brecha frente a pares", "+10,0 pp"),
            ("Brecha frente a otros campos", "−5,3 pp"),
        ],
    ):
        col.metric(label, value)
    st.caption(
        "La primera cifra describe a los licenciados un año después del grado en el universo CINE. Las dos brechas son estimaciones ajustadas frente a grupos distintos. "
        + B
    )
    st.subheader("¿Qué cambió para las licenciaturas?")
    st.write(
        "Desde 2018, el ingreso a primer curso se contrajo frente a los pares disciplinares. Parte de los registros que dejaron de recibir estudiantes tuvo reemplazo. Los licenciados cotizaron más que sus pares, aunque su IBC de entrada quedó por debajo del conjunto de los demás campos en 0,55 salarios mínimos. La evidencia no permite atribuir una mejora laboral a la ampliación de la práctica."
    )
    st.markdown("#### Recomendación · Paquete C + B")
    for col, h, t in zip(
        st.columns(2),
        [
            "C  /  Información pública · 12 meses",
            "B  /  Práctica supervisada · 18–36 meses",
        ],
        [
            "Publicar vinculación, IBC y Saber Pro por programa. Articular SNIES, OLE, ICFES y CNSC para orientar a aspirantes y equipos académicos.",
            "Ensayar la supervisión por modalidad en territorios con y sin municipios PDET. Definir línea de base y grupo de comparación antes de ampliar el piloto.",
        ],
    ):
        with col.container(border=True):
            st.markdown("**" + h + "**")
            st.write(t)
    st.write(
        "Se recomienda mantener la acreditación voluntaria y aplazar la alternativa de intervenir el acceso al empleo hasta conocer el programa de origen de los aspirantes."
    )
    with st.expander("Preguntas del documento y cronología normativa", expanded=True):
        st.markdown(
            """1. ¿Cómo variaron las exigencias de acreditación y práctica, y qué pasó con la oferta entre 2013 y 2023?
2. ¿Cómo se comparan la vinculación y el IBC de los licenciados con los de otros profesionales? ¿Qué asociación guardan con la acreditación y la exposición curricular?
3. ¿Conviene restablecer, modificar o dejar atrás la política diferencial?

| Periodo | Marco analizado en el documento |
|---|---|
| 2015 | La Ley 1753, art. 222, vinculó acreditación y registro calificado. El Decreto 2450 precisó condiciones para licenciaturas. |
| 2016–2017 | Las Resoluciones 2041 y 18583 fijaron sucesivamente 50 y 40 créditos de práctica. El Decreto Ley 892 amplió el plazo para programas cobijados por la disposición territorial. |
| 2019 | La Ley 1955, art. 336, derogó la exigencia diferencial. |
| 2024–2025 | El Decreto 529 de 2024 ajustó el régimen de registro calificado. El Acuerdo CESU 01 de 2025 actualizó el modelo de acreditación en alta calidad. Ambos son posteriores a la ventana empírica. |"""
        )
    st.markdown(f"[Depósito en Zenodo]({DOI}) · [Código en GitHub]({GH})")


def filters():

    st.markdown("**Selección de datos**")
    st.caption(
        "Vacío incluye todas las categorías. Los filtros se conservan al navegar."
    )
    if st.button("Limpiar selección"):
        for k in list(st.session_state):
            if k.startswith("f_"):
                del st.session_state[k]
        st.rerun()

    def multi(key, label, options, fmt=str):
        return st.multiselect(
            label,
            options,
            key="f_" + key,
            format_func=fmt,
            placeholder="Todas las opciones",
        )

    years = st.slider(
        "Año de oferta, corte o cohorte", 2007, 2023, (2007, 2023), key="f_time"
    )
    fs = {
        "depto_prog_arm": multi("dept", "Departamento", sorted(GEO)),
        "pdet_oferta": multi(
            "pdet",
            "Territorio",
            [1, 0],
            lambda x: "Con municipios PDET" if x else "Sin municipios PDET",
        ),
        "exposicion": multi(
            "exp",
            "Exposición de licenciaturas",
            ["E1", "E2", "E3"],
            lambda x: {
                "E1": "E1 · Exigencia plena",
                "E2": "E2 · Plazo PDET",
                "E3": "E3 · Nuevas",
            }[x],
        ),
        "grupo": multi(
            "grp",
            "Grupo de comparación",
            list(GR) + ["cine"],
            lambda x: GR.get(x, "Campos CINE · universo completo"),
        ),
        "familia": multi(
            "fam",
            "Familia disciplinar",
            [
                "Artes",
                "Ciencias naturales",
                "Ciencias sociales",
                "Educacion fisica",
                "Filosofia",
                "Lenguas",
                "Matematicas",
                "Sin par",
                "Administracion",
            ],
        ),
        "modalidad": multi(
            "mod",
            "Modalidad",
            ["Presencial", "Distancia", "Virtual", "Combinada o dual"],
        ),
        "acreditado": multi(
            "ac",
            "Acreditación observada · 2021–23",
            [1, 0],
            lambda x: "Acreditado" if x else "Sin acreditación",
        ),
    }
    return fs, years


def filtered(name):
    d = panel(name)
    fs = F.copy()
    if "cine" in fs["grupo"]:
        if name != "campos":
            stop(
                "El universo CINE está disponible en Explorador → Campos CINE. Retire esa opción para ver otros paneles."
            )
        fs["grupo"] = [g for g in fs["grupo"] if g != "cine"]
    period = {"oferta": "anio", "cohortes_antiguedad": "anio_grado"}.get(
        name, "cohorte"
    )
    d = subset(d, fs, period, Y)
    if d.empty:
        stop(
            "No hay observaciones con estos filtros. Revise el año, la exposición y la acreditación."
        )
    return d, period


SUP = {
    "programas": "Programas activos",
    "primer_curso": "Matrícula de primer curso",
    "matriculados": "Matrícula total",
    "graduados": "Graduados",
    "acreditacion_pct": "Acreditados con marca observada (%)",
}
LAB = {
    "tasa_pct": "Cotización dependiente (%)",
    "ibc_medio": "IBC medio (SMMLV)",
    "mas15_pct": "Por encima de 1,5 SMMLV (%)",
    "mas25_pct": "Por encima de 2,5 SMMLV (%)",
}
LNOTE = "OLE · Cotizantes dependientes / graduados. IBC y proporciones ponderados por cotizantes con información. El IBC aproxima el salario. Las razones originales pueden superar el 100 % por diferencias entre fuentes."
SNOTE = "SNIES · Programas con primer curso o matrícula positiva. Acreditación sobre marcas disponibles desde 2021."


def explore():
    st.title("Oferta e inserción laboral")
    options = ["Oferta", "Inserción", "Campos CINE", "Antigüedad", "Historia"]
    mode = st.radio(
        "Panel", options, index=2 if "cine" in F["grupo"] else 0, horizontal=True
    )
    if mode == "Historia":
        return history()
    name = ["oferta", "insercion", "campos", "cohortes_antiguedad"][options.index(mode)]
    d, x = filtered(name)
    if name == "cohortes_antiguedad":
        lag = st.selectbox("Años desde el grado", sorted(d.lag.unique()))
        d = d[d.lag == lag]
    if name == "oferta":
        d = d[d.activo == 1]
    if d.empty:
        stop("Sin programas activos en la selección.")
    cmp = "campo2" if name == "campos" else "grupo"
    if cmp == "campo2":
        fields = st.multiselect("Campos CINE-F 2013 A.C.", sorted(d.campo2.unique()))
        if fields:
            d = d[d.campo2.isin(fields)]
        st.caption(
            "Familia y exposición se enlazan por código SNIES cuando existe correspondencia con oferta."
        )
    labor = name != "oferta"
    labels = LAB if labor else SUP
    y = st.selectbox("Indicador", labels.keys(), format_func=labels.get)
    t = summarize(d, [x, cmp], labor)
    if labor and name != "cohortes_antiguedad":
        st.caption(
            "Cohortes 2019–2022 · observación al año siguiente, cortes OLE 2020–2023."
        )
    series(t, x, y, cmp, labels[y], LNOTE if labor else SNOTE)
    export(t, "serie_" + name)
    export(d, "registros_" + name)


def history():
    st.info(
        "Series nacionales publicadas. Solo aplican el periodo y, para el acervo, el grupo. Las fuentes y poblaciones cambian entre tramos."
    )
    opt = st.selectbox(
        "Serie histórica",
        [
            "Brecha de cotización · recién graduados",
            "Razón de ingresos · recién graduados",
            "Cotización del acervo (%)",
            "IBC del acervo (SMMLV)",
            "Acervo por encima de 1,5 SMMLV (%)",
        ],
    )
    i = ["Brecha", "Razón", "Cotización", "IBC", "Acervo"].index(opt.split()[0])
    t = ref(["Y2_", "Y2_", "Y3_", "Y4_", "Y4_"][i])
    x = "cohorte" if i < 2 else "corte"
    t = t[t[x].between(*Y)].copy()
    if i < 2:
        t["grupo"] = np.where(
            t.cohorte <= 2014, "Compendio MEN · educación", "OLE · licenciaturas"
        )
    elif F["grupo"] and "cine" not in F["grupo"]:
        t = t[t.grupo.isin(F["grupo"])]
    if i == 4:
        t["mas15_pct"] = 100 * t.mas15
    series(
        t,
        x,
        ["brecha_vinc", "razon_ingreso", "tasa", "ibc_medio", "mas15_pct"][i],
        "grupo",
        opt,
        "Y2 · 2007–14 incluye todos los cotizantes de educación. 2019–22 usa dependientes de licenciaturas. Y3–Y4 describen el acervo de graduados, no el primer empleo. Los vacíos se conservan.",
    )
    export(t, "historia")


def mapview():
    st.title("Distribución territorial")
    labels = {
        **SUP,
        "cierres": "Cierres sin sustitución",
        "reemplazos": "Códigos sustituidos",
        **LAB,
    }
    y = st.selectbox("Indicador territorial", labels.keys(), format_func=labels.get)
    labor = y in LAB
    d, x = filtered("insercion" if labor else "oferta")
    groups = sorted(d.grupo.unique(), key=lambda g: g != "licenciatura")
    a, b = st.columns([2, 1])
    gr = a.selectbox("Grupo en el mapa", groups, format_func=GR.get)
    d = d[d.grupo == gr]
    closing = y in ("cierres", "reemplazos")
    if closing:
        d = d[d.anio >= 2015]
    elif not labor:
        d = d[d.activo == 1]
    if y == "acreditacion_pct":
        d = d[d.acreditado_anio.notna()]
    if d.empty:
        stop(
            "Sin observaciones para el indicador. La acreditación comienza en 2021 y las señales de cierre en 2015."
        )
    yr = b.selectbox("Cohorte" if labor else "Año", sorted(d[x].unique(), reverse=True))
    d = d[d[x] == yr].copy()
    k = "depto_prog_arm"
    if closing:
        for name, flag in [("cierres", 0), ("reemplazos", 1)]:
            d[name] = (d.evento & d.sustituido.eq(flag)).astype(int)
        t = d.groupby(k)[["cierres", "reemplazos"]].sum().reset_index()
    else:
        t = summarize(d, [k], labor)
    t["territorio"] = np.where(t[k].isin(PDET), "PDET", "No PDET")
    t = t.sort_values(y, ascending=False)
    vals = t.set_index(k)[y].dropna()
    if vals.empty:
        stop("Sin valores para este indicador.")
    lo, hi = vals.min(), vals.max()
    paths = ""
    for n, items in GEO.items():
        p = n in PDET
        color = "#e2e8e6"
        label = "Sin dato en la selección"
        if n in vals:
            z = (vals[n] - lo) / (hi - lo) if hi > lo else 0.65
            color = "#" + "".join(
                f"{int(a+(b-a)*z):02x}" for a, b in zip((191, 230, 217), (0, 77, 79))
            )
            label = f"{vals[n]:,.2f}"
        info = escape(f'{n} · {"PDET" if p else "No PDET"} · {label}')
        paths += f'<path tabindex="0" aria-label="{info}" fill="{color}" stroke="{"#b76d14" if p else "#fff"}" stroke-width="{1.3 if p else .8}" fill-rule="evenodd" d="{" ".join(items)}"><title>{info}</title></path>'
    a, b = st.columns([1.2, 1])
    with a:
        st.components.v1.html(
            f"""<style>body{{margin:0;font:15px sans-serif;color:#113746}}#info{{position:absolute;top:12px;right:14px;background:white;padding:8px;border-radius:6px;pointer-events:none}}.colmap path:hover,.colmap path:focus{{stroke:#162f52;stroke-width:3;outline:none;cursor:crosshair}}</style><svg class="colmap" viewBox="0 0 480 560" style="width:100%;height:510px;background:#f1f6f6;border-radius:14px" xmlns="http://www.w3.org/2000/svg">{paths}</svg><div id="info">Seleccione un territorio</div>
<script>
const info=document.getElementById("info");
document.querySelectorAll("path").forEach(el=>{{
 for (const event of ["mouseenter","focus","click"]) el.addEventListener(event,()=>{{info.textContent=el.getAttribute("aria-label")}});
}});
</script>""",
            height=514,
        )
        st.html(
            f'<div style="display:flex;gap:12px;align-items:center">{lo:,.2f}<div style="flex:1;height:10px;background:linear-gradient(90deg,#bfe6d9,#004d4f)"></div>{hi:,.2f}</div>'
        )
        st.caption(
            "Borde ocre · 19 departamentos PDET. Gris · sin dato en la selección. Pase el cursor sobre un departamento para consultar el valor."
        )
    with b:
        st.markdown("**" + labels[y] + " · " + str(yr) + "**")
        st.dataframe(
            t[[k, "territorio", y]],
            height=485,
            hide_index=True,
            width="stretch",
            column_config={
                k: "Departamento",
                y: st.column_config.NumberColumn("Valor", format="%.2f"),
            },
        )
    st.caption(
        A
        + " "
        + (
            "Primera señal después de dos años consecutivos sin entrantes tras haberlos registrado desde 2013. Sustitución probable según el enlace del estudio."
            if closing
            else LNOTE if labor else SNOTE
        )
    )
    st.caption(
        "La ubicación es la del programa. El grupo PDET aproxima el alcance territorial del Decreto Ley 892. El panel de oferta cubre 18 de los 19 departamentos PDET, sin Guaviare. Geometría simplificada de Natural Earth 1:10m."
    )
    export(t, "mapa")
    export(d, "registros_mapa")


def traffic():
    st.title("Semáforo de las licenciaturas")
    st.caption(
        "C · Cohortes 2019–2022 · Estimaciones nacionales fijas. Los filtros de microdatos no reestiman los modelos."
    )
    fam = (
        st.radio(
            "Comparación", ["Campos CINE", "Familias disciplinares"], horizontal=True
        )
        == "Familias disciplinares"
    )
    a, b = st.columns(2)
    u = a.slider("Vinculación · puntos porcentuales", 3.0, 7.0, 5.0, 0.5)
    v = b.slider("IBC · SMMLV", 0.15, 0.35, 0.25, 0.05)
    t = signals(ref("Semaforo_" if fam else "K2_"), u, v)
    key = "familia" if fam else "campo"
    if fam and F["familia"]:
        selected = [
            {
                "Matematicas": "Matemáticas",
                "Educacion fisica": "Educación física",
                "Filosofia": "Filosofía",
            }.get(k, k)
            for k in F["familia"]
        ]
        t = t[t.familia.isin(selected)]
    if t.empty:
        stop("No hay par disciplinar en esta selección.")
    args = (
        (
            key,
            lambda r: f"{miles(r.licenciaturas)} / {miles(r.pares)}",
            "Familia · lic. / pares",
            "Brecha frente a pares",
            "Todas las familias",
        )
        if fam
        else (
            key,
            lambda r: miles(r.programas_campo),
            "Campo · programas",
            "Brecha frente al campo",
            "Todos los demás campos",
        )
    )
    st.markdown(
        '<div class="figura">' + tabla(t, *args, u / 100, v) + "</div>",
        unsafe_allow_html=True,
    )
    st.caption(
        "C · "
        + B
        + " Coeficiente y error estándar entre paréntesis. Cambio de 2021–22 frente a 2019–20. La brecha controla por modalidad, sector, departamento, tamaño y cohorte. El cambio incorpora efectos fijos de programa. Errores agrupados por IES."
    )
    st.markdown(
        "Verde exige IC del 95 % positivo y alcanzar el umbral. Rojo exige IC completamente negativo. Amarillo reúne los demás casos. **†** conserva la fragilidad reportada ante cambios de umbral, control territorial o bootstrap."
    )
    if fam:
        st.markdown("**Inferencia por familia** · p de bootstrap wild")
        st.dataframe(
            t.pivot(index=key, columns=["tipo", "resultado"], values="p_wild").round(4),
            width="stretch",
        )
        st.caption("Celdas vacías indican que no se publicó ese valor p.")
    else:
        st.caption(
            "K2 informa p convencional. No contiene p de bootstrap wild por campo."
        )
    export(t, "semaforo_" + key)


def econom():
    st.title("Tendencias y asociaciones")
    st.caption(
        "Resultados de referencia. El periodo recorta las series anuales. Las estimaciones por etapas mantienen la muestra del estudio. "
        + B
    )
    m = st.radio(
        "Modelo",
        ["Oferta · ec. 1", "Cohortes · ec. 6", "Inserción · ec. 2–5"],
        horizontal=True,
    )
    if m.startswith("Inserción"):
        t = read(BOOK, "C_insercion")
        eq = st.selectbox("Especificación", t.ecuacion.unique())
        t = t[t.ecuacion == eq]
        var = st.selectbox("Resultado", t.resultado.unique())
        t = t[t.resultado == var].copy()
        t["contraste"] = t.comparacion + " · " + t.termino
        fig = px.scatter(
            t,
            x="coef",
            y="contraste",
            error_x=1.96 * t.ee,
            hover_data=["p", "n"],
            color_discrete_sequence=COLORS,
        )
        fig.add_vline(x=0, line_dash="dot")
        plot(fig, "C · Coeficientes en escala original e IC 95 %. " + B)
        export(t, "insercion_modelo")
        return
    if m.startswith("Oferta"):
        a, b = st.columns(2)
        comp = a.selectbox("Comparación", ["par", "administracion"], format_func=GR.get)
        kind = b.selectbox(
            "Resultado",
            ["log_primer_curso", "programas", "log_matriculados"],
            format_func=lambda x: {
                "log_primer_curso": "Primer curso",
                "programas": "Programas activos",
                "log_matriculados": "Matrícula total",
            }[x],
        )
        t = read(BOOK, ("B_eventos_" + comp + "_" + kind)[:31])
        x = "anio"
        base = 2014
        t["etapa"] = pd.cut(
            t.anio, [2009, 2015, 2017, 2019, 2023], labels=["E0", "E1", "E2", "E3"]
        )
        unit = "Programas por celda" if kind == "programas" else "Cambio relativo (%)"
        convert = lambda s: s if kind == "programas" else np.expm1(s) * 100
        t["valor"] = convert(t.beta)
        t["sup"] = convert(t.ls95) - t.valor
        t["inf"] = t.valor - convert(t.li95)
        note = (
            "B · Referencia 2014 (omitida). Efectos fijos de celda y año. Errores agrupados por departamento. "
            + (
                "Conteos en niveles."
                if kind == "programas"
                else "Transformación 100 × (exp(β) − 1) del modelo log(1 + y)."
            )
        )
        st.write(
            "E0 · Régimen general hasta 2015  /  E1 · Exigencia 2016–17  /  E2 · Vencimiento y transición 2018–19  /  E3 · Retorno al régimen general 2020–23"
        )
        st.caption(t.nota.iloc[0])
    else:
        st.markdown("**Comparación por etapas · referencia 2015–2016**")
        q = ref("Y1_")
        a, b = st.columns(2)
        comp = a.selectbox("Comparación", q.comparacion.unique())
        result = b.selectbox("Variable", q.resultado.unique())
        q = q[(q.comparacion == comp) & (q.resultado == result)].copy()
        scale = 1 if result == "ibc_medio" else 100
        q["valor"] = scale * q.coef
        q["error95"] = scale * 1.96 * q.ee
        q["periodo"] = q.etapa.map(
            {
                "antes": "Antes · 2011–14",
                "durante": "Durante · 2017–19",
                "despues": "Después · 2020–22",
            }
        )
        fig = px.scatter(
            q,
            x="periodo",
            y="valor",
            error_y="error95",
            hover_data=["p", "n"],
            labels={"valor": "SMMLV" if scale == 1 else "Puntos porcentuales"},
            color_discrete_sequence=COLORS,
        )
        fig.add_hline(y=0, line_dash="dot")
        fig.update_traces(marker_size=14)
        plot(
            fig,
            "D · Cortes OLE 2020–23 a igual antigüedad desde el grado. IC 95 %. " + B,
        )
        export(q, "etapas")
        st.markdown("**Serie anual · vinculación frente a pares · referencia 2016**")
        t = ref("Y1b_")
        x = "cohorte"
        base = 2016
        unit = "Puntos porcentuales"
        t["valor"] = 100 * t.coef
        t["sup"] = t["inf"] = 196 * t.ee
        t["etapa"] = pd.cut(
            t.cohorte,
            [2010, 2014, 2016, 2019, 2022],
            labels=["Antes", "Referencia", "Durante", "Después"],
        )
        note = "D · Y1b fija 2016 en cero. La caída desde 2017 coincide con concursos docentes y con planes anteriores al aumento de práctica."
    t = t[t[x].between(*Y)]
    if t.empty:
        stop("El periodo seleccionado no contiene estimaciones anuales.")
    fig = px.scatter(
        t,
        x=x,
        y="valor",
        color="etapa",
        error_y="sup",
        error_y_minus="inf",
        labels={"valor": unit, x: "Año" if x == "anio" else "Cohorte"},
        color_discrete_sequence=COLORS,
    )
    fig.update_traces(marker_size=12)
    fig.add_hline(y=0, line_dash="dot")
    fig.update_xaxes(dtick=1)
    if Y[0] <= base <= Y[1]:
        fig.add_vline(x=base, line_dash="dot", annotation_text="Base")
    plot(fig, note + " IC 95 %. " + B)
    export(t, "eventos_" + x)


def repository():
    st.title("Repositorio digital")
    st.markdown(
        f"[Zenodo · 10.5281/zenodo.24456140]({DOI})　 /　 [Repositorio en GitHub]({GH})"
    )
    st.caption(
        "Archivos completos de referencia. Para descargar una selección, utilice la tabla de cada gráfico."
    )
    for heading, files in [
        ("Documento y anexos", list(sorted((ROOT / "documentos").glob("*.pdf")))),
        ("Imágenes del tablero · umbrales de referencia",sorted((ROOT / "documentos").glob("*.png"))),
        ("Paneles de replicación", sorted(PAN.glob("*.csv"))),
        (
            "Resultados y verificación",
            [BOOK, ROOT / "descargas/sumas_verificacion.csv", ROOT / "SHA256.csv"],
        ),
    ]:
        st.subheader(heading)
        for i, f in enumerate(files):
            if f.exists():
                st.download_button(
                    f.name + "  ·  " + f"{f.stat().st_size/1e6:.2f} MB",
                    f.read_bytes(),
                    f.name,
                    on_click="ignore",
                )
            else:
                st.warning("Archivo ausente · " + f.name)
    st.caption(
        "sumas_verificacion.csv documenta archivos originales del MEN. SHA256.csv identifica los archivos incluidos en esta edición."
    )
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
        for f in [
            *ROOT.glob("codigo/*.py"),
            *ROOT.glob("stata/*.do"),
            ROOT / "ejecutar_todo.py",
            ROOT / "replicacion.txt",
            ROOT / "REPLICACION.md",
        ]:
            if f.exists():
                z.write(f, f.relative_to(ROOT))
    st.download_button(
        "Guiones Python y Stata · ZIP", b.getvalue(), "guiones.zip", on_click="ignore"
    )
    st.download_button(
        "Diccionario · CSV",
        pd.DataFrame(DIC.items(), columns=["variable", "definición"])
        .to_csv(index=False)
        .encode("utf-8-sig"),
        "diccionario.csv",
        on_click="ignore",
    )
    st.caption(
        "Los PDF del documento y los anexos se exportaron de los Word suministrados sin comentarios de revisión. La paginación puede variar."
    )


def upload():
    st.title("Explorar un CSV alternativo")
    st.info(
        "Sesión independiente del estudio. Los datos se procesan temporalmente en el servidor. Use solo información pública agregada. Esta vista no modifica los archivos ni reestima modelos."
    )
    kind = st.radio("Estructura", ["Oferta", "Inserción"], horizontal=True)
    cols = required(kind)
    st.code(",".join(cols), language=None)
    st.download_button(
        "Plantilla CSV", (",".join(cols) + "\n").encode(), "plantilla.csv"
    )
    st.write(
        "UTF-8 con coma o punto y coma, decimales con punto. Una fila por programa y periodo. Grupo admite licenciatura, par, administracion, otro o educacion_no_licenciatura. Use 0/1 para lic y pdet_oferta. La tasa es cotizantes / graduados. IBC en SMMLV. Opcionales: modalidad, exposicion, activo, primer_curso, acreditado_anio (oferta), acreditado (inserción), prop_mas_1_5, prop_mas_2_5."
    )
    with st.expander("Nombres territoriales admitidos"):
        st.write(" · ".join(sorted(GEO)))
    f = st.file_uploader("Elegir archivo CSV", type="csv")
    if not f:
        return
    try:
        d = validate(f.getvalue(), kind)
    except (ValueError, IndexError, TypeError) as e:
        st.error("No se pudo validar el CSV. " + str(e))
        return
    st.success(
        f"{len(d)} registros validados. El periodo se elige aquí e incluye cortes futuros."
    )
    labor = kind == "Inserción"
    x = "cohorte" if labor else "anio"
    years = sorted(d[x].unique())
    rng = (
        st.select_slider(
            "Periodo del archivo", options=years, value=(years[0], years[-1])
        )
        if len(years) > 1
        else (years[0], years[0])
    )
    fs = F.copy()
    fs["grupo"] = [g for g in fs["grupo"] if g != "cine"]
    d = subset(d, fs, x, rng)
    if d.empty:
        stop("Ninguna fila coincide con los filtros.")
    t = summarize(d, [x, "grupo"], labor)
    labs = LAB if labor else dict(SUP, programas="Programas reportados")
    y = st.selectbox(
        "Indicador cargado", [k for k in labs if k in t], format_func=labs.get
    )
    series(
        t,
        x,
        y,
        "grupo",
        labs[y],
        "Archivo aportado por el visitante. Procedencia sin verificar.",
    )
    export(t, "serie_externa")
    export(d, "panel_externo")


def notes():
    st.title("Cómo leer los resultados")
    st.markdown(
        """### A · Estadísticas descriptivas
SNIES 2010–2023 registra la oferta por código y año. El panel principal comprende licenciaturas, pares y Administración. El panel CINE amplía el universo universitario. El departamento corresponde al **lugar de oferta**. No identifica el municipio de residencia, trabajo o elegibilidad de cada estudiante.

El OLE permite observar por programa los cortes **2020–2023**. La inserción al año del grado cubre cohortes 2019–2022. Los cortes incluyen también graduados anteriores, lo que permite comparar antigüedades. Las series históricas agregadas tienen otra cobertura. No se interpolan años ni se extrapola la marca de acreditación a años previos a 2021.

El IBC es una aproximación basada en rangos de cotización y se expresa en salarios mínimos mensuales legales vigentes (SMMLV). La tasa agregada divide las sumas de cotizantes y graduados. El panel procesado de inserción codifica como cero los recuentos sin coincidencia con IBC. Se conserva esa decisión del autor y no se rellenan cortes. Tasas puntuales superiores al 100 % ameritan revisar el enlace de fuentes.

### B, C y D · Asociaciones condicionadas
- **B** compara trayectorias de oferta con 2014 como base. Una celda combina grupo, familia y departamento. El estudio balancea celdas de oferta en la estimación original. El explorador usa registros observados.
- **C** estudia brechas, acreditación, interacción por cohorte y exposición. El semáforo usa los modelos publicados para programas con al menos diez graduados por cohorte. Sus umbrales cambian la clasificación, sin modificar los coeficientes.
- **D** compara cohortes a igual antigüedad, con controles por corte. Las ventanas de graduación difieren de las etapas normativas. La práctica recibida individualmente no se observa.

**Exposición de programas.** E1 y E2 distinguen licenciaturas con al menos cuatro cohortes de graduados en 2001–2014 fuera y dentro de departamentos PDET. E3 identifica las que no alcanzaban cuatro cohortes. Estas categorías son diferentes de las etapas cronológicas E0–E3.

### Límites de interpretación
- Cotizar como dependiente no equivale a estar empleado como docente. Se excluyen independientes. La afiliación al FOMAG puede dejar docentes oficiales fuera del registro de PILA.
- La pandemia de 2020–2021 y el calendario de concursos de la CNSC alteran las oportunidades de vinculación. La acreditación puede recoger selección previa.
- Dos años sin primer curso aproximan una salida. Un cambio de código SNIES puede dar continuidad a la oferta. Los enlaces son probables y no certifican cierres administrativos.
- Ninguna estimación permite aislar por sí sola el efecto causal del régimen ni medir aprendizaje escolar."""
    )
    st.dataframe(
        pd.DataFrame(DIC.items(), columns=["Variable", "Lectura"]),
        hide_index=True,
        width="stretch",
    )


pages = {
    "Inicio": home,
    "Mapa territorial": mapview,
    "Explorador": explore,
    "Semáforo": traffic,
    "Econometría": econom,
    "Repositorio": repository,
    "Notas técnicas": notes,
    "Cargar CSV": upload,
}
with st.sidebar:
    st.markdown('<div class="navhead">Panorama</div>', unsafe_allow_html=True)
    page = st.radio("Secciones", list(pages), label_visibility="collapsed")
with st.sidebar.expander(
    "Filtros globales",
    expanded=page in ["Explorador", "Mapa territorial", "Cargar CSV"],
):
    F, Y = filters()
st.sidebar.caption("Documento de política pública · 2026")
kicker(
    "Maestría en Economía y Política de la Educación"
    if page == "Inicio"
    else "Universidad Externado de Colombia   /   Licenciaturas   /   " + page
)
try:
    pages[page]()
except FileNotFoundError as e:
    st.warning(
        "Fuente no disponible. Abra Cargar CSV para explorar otro panel descriptivo. "
        + str(e)
    )
except ValueError as e:
    st.error(str(e))
