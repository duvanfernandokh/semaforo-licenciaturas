from pathlib import Path
import io, json, zipfile
import numpy as np
import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
REF = ROOT / "salidas_referencia"
PAN = ROOT / "datos/paneles"
BOOK = REF / "Resultados_policy_paper.xlsx"
GEO = json.loads((ROOT / "tablero/colombia.json").read_text())
PDET = set(
    "Antioquia|Arauca|Bolívar|Cauca|Cesar|Chocó|Caquetá|Córdoba|Guaviare|Huila|La Guajira|Magdalena|Meta|Nariño|Norte de Santander|Putumayo|Sucre|Tolima|Valle del Cauca".split(
        "|"
    )
)
GR = {
    "licenciatura": "Licenciaturas",
    "par": "Pares disciplinares",
    "administracion": "Administración",
    "otro": "Otros",
    "educacion_no_licenciatura": "Otra educación",
}


@st.cache_data(show_spinner=False)
def read(path, sheet=None):
    return pd.read_excel(path, sheet_name=sheet) if sheet else pd.read_csv(path)


def ref(prefix):
    files = list(REF.glob(prefix + "*.csv"))
    if not files:
        raise FileNotFoundError(prefix)
    return read(files[0])


def panel(name):
    d = read(PAN / f"panel_{name}.csv")
    if name == "oferta":
        d["evento"] = d.inicio_cierre.eq(1) & d.groupby(
            "codigo_programa"
        ).inicio_cierre.cumsum().eq(1)
    if name == "campos":
        d["depto_prog_arm"] = d.depto
        d["pdet_oferta"] = d.depto.isin(PDET).astype(int)
        d["prop_mas_1_5"] = d.mas15
    if name in ["campos", "cohortes_antiguedad"]:
        if name == "cohortes_antiguedad":
            d["prop_mas_1_5"] = d.mas15
        d["prop_mas_2_5"] = d.filter(regex="^r0[4567]_").sum(
            axis=1, min_count=1
        ) / d.cotizantes.replace(0, np.nan)
        if (PAN / "panel_oferta.csv").exists():
            meta = (
                read(PAN / "panel_oferta.csv")
                .drop_duplicates("codigo_programa")
                .set_index("codigo_programa")
            )
            if name == "cohortes_antiguedad":
                marks = read(PAN / "panel_oferta.csv")[
                    ["codigo_programa", "anio", "acreditado_anio"]
                ].rename(
                    columns={"anio": "anio_grado", "acreditado_anio": "acreditado"}
                )
                d = d.merge(
                    marks,
                    on=["codigo_programa", "anio_grado"],
                    how="left",
                    validate="many_to_one",
                )
            for c in ["familia", "exposicion"]:
                if c not in d:
                    d[c] = d.codigo_programa.map(meta[c])
    return d


BASE = "codigo_programa codigo_ies grupo lic familia depto_prog_arm pdet_oferta graduados".split()


def required(kind):
    return (
        BASE
        + {
            "Oferta": ["anio", "matriculados"],
            "Inserción": ["cohorte", "cotizantes", "tasa", "ibc_medio"],
        }[kind]
    )


def validate(data, kind):
    if not data.strip():
        raise ValueError("El CSV está vacío.")
    d = pd.read_csv(
        io.BytesIO(data),
        encoding="utf-8-sig",
        sep=";" if b";" in data.splitlines()[0] else ",",
    )
    cols = required(kind)
    miss = set(cols) - set(d)
    if miss:
        raise ValueError("Faltan " + ", ".join(sorted(miss)))
    year = cols[len(BASE)]
    if (
        d.empty
        or d[cols].drop(columns=["ibc_medio"], errors="ignore").isna().any().any()
    ):
        raise ValueError("Panel vacío o campos obligatorios incompletos.")
    if d.columns.duplicated().any() or any("." in c for c in d):
        raise ValueError("Revise columnas duplicadas o con puntos.")
    d[year] = pd.to_numeric(d[year], errors="raise")
    for c in set(d) & set(
        "anio cohorte lic pdet_oferta matriculados graduados cotizantes tasa ibc_medio primer_curso activo acreditado acreditado_anio prop_mas_1_5 prop_mas_2_5".split()
    ):
        s = d[c] = pd.to_numeric(d[c], errors="raise")
        v = s.dropna()
        if not np.isfinite(v).all() or (v < 0).any():
            raise ValueError("Valores inválidos en " + c)
        if (
            c in ["lic", "pdet_oferta", "activo", "acreditado", "acreditado_anio"]
            and not v.isin([0, 1]).all()
        ):
            raise ValueError(c + " debe ser binaria.")
        if (
            c
            in [
                "anio",
                "cohorte",
                "matriculados",
                "graduados",
                "cotizantes",
                "primer_curso",
            ]
            and (v % 1 != 0).any()
        ):
            raise ValueError("Se requieren enteros en " + c)
        if c.startswith("prop_") and (v > 1).any():
            raise ValueError("Proporción fuera de rango.")
        if c.startswith("acreditado") and s[d[year] < 2021].notna().any():
            raise ValueError("Acreditación anterior a 2021.")
    if (
        d.duplicated(["codigo_programa", year]).any()
        or not d[year].between(2001, 2100).all()
    ):
        raise ValueError("Periodo inválido o programa-periodo duplicado.")
    if not d.grupo.isin(GR).all() or (d.grupo.eq("licenciatura") != d.lic).any():
        raise ValueError("Revise grupo y lic.")
    if (
        not d.depto_prog_arm.isin(GEO).all()
        or (d.depto_prog_arm.isin(PDET) != d.pdet_oferta).any()
    ):
        raise ValueError("Departamento o marca PDET inconsistente.")
    if kind == "Inserción" and (
        (d.graduados <= 0).any()
        or not np.allclose(d.tasa, d.cotizantes / d.graduados, atol=0.0001)
        or d.ibc_medio[d.cotizantes > 0].isna().any()
    ):
        raise ValueError("Revise tasa, graduados e IBC de cotizantes.")
    return d


def subset(d, filters, period, years):
    d = d[d[period].between(*years)]
    for c, values in filters.items():
        if not values:
            continue
        if c == "acreditado" and "acreditado_anio" in d:
            c = "acreditado_anio"
        if c not in d:
            raise ValueError("La fuente carece de " + c + ". Retire ese filtro.")
        d = d[d[c].isin(values)]
    return d


def summarize(d, keys, labor=False):
    g = d.groupby(keys, observed=True)
    out = g.codigo_programa.nunique().to_frame("programas")
    if not labor:
        for c in ["matriculados", "primer_curso", "graduados"]:
            if c in d:
                out[c] = g[c].sum(min_count=1)
        if "acreditado_anio" in d:
            out["con_marca"] = g.acreditado_anio.count()
            out["acreditacion_pct"] = 100 * g.acreditado_anio.mean()
    else:
        out["graduados"] = g.graduados.sum(min_count=1)
        out["cotizantes"] = g.cotizantes.sum(min_count=1)
        out["tasa_pct"] = 100 * out.cotizantes / out.graduados.replace(0, np.nan)
        for c, key in [
            ("ibc_medio", "ibc_medio"),
            ("prop_mas_1_5", "mas15_pct"),
            ("prop_mas_2_5", "mas25_pct"),
        ]:
            if c not in d:
                continue
            v = d[d[c].notna() & d.cotizantes.gt(0)].copy()
            v["wx"] = v[c] * v.cotizantes
            w = v.groupby(keys)[["wx", "cotizantes"]].sum()
            out[key] = w.wx / w.cotizantes * (1 if c == "ibc_medio" else 100)
    return out.reset_index()


def colorear(b, li, ls, umbral):
    return "verde" if li > 0 and b >= umbral else ("rojo" if ls < 0 else "amarillo")


def signals(d, u, v):
    d = d[d.resultado.isin(["tasa", "ibc_medio"])].copy()
    d["señal"] = [
        colorear(r.coef, r.li95, r.ls95, u / 100 if r.resultado == "tasa" else v)
        for r in d.itertuples()
    ]
    d["umbral"] = np.where(d.resultado == "tasa", u / 100, v)
    return d


DIC = dict(
    codigo_programa="Código SNIES",
    codigo_ies="Identificador de institución",
    anio="Año de oferta",
    cohorte="Año de grado",
    anio_grado="Año de grado",
    grupo="Grupo de comparación",
    lic="1 si es licenciatura",
    familia="Disciplina emparejada",
    depto_prog_arm="Departamento armonizado de oferta",
    pdet_oferta="1 si hay municipios PDET",
    matriculados="Matrícula anual, máximo semestral",
    graduados="Graduados del periodo",
    cotizantes="Cotizantes dependientes",
    tasa="Razón cotizantes / graduados en paneles. Y3 en %",
    ibc_medio="IBC medio estimado en SMMLV",
    tasa_pct="Cotizantes / graduados × 100",
    mas15_pct="% de cotizantes sobre 1,5 SMMLV",
    mas25_pct="% de cotizantes sobre 2,5 SMMLV",
    modalidad="Modalidad del programa",
    exposicion="E1 antigua general, E2 antigua PDET, E3 nueva",
    activo="1 con matrícula o primer curso",
    evento="Primera señal de cierre del código",
    acreditado="Marca en año del grado, 1 sí",
    acreditado_anio="Marca SNIES anual, 1 sí",
    programas="Códigos distintos",
    acreditacion_pct="% acreditado entre programas con marca",
    con_marca="Registros con marca observada",
    primer_curso="Entrantes al programa",
    coef="Estimación en unidades originales",
    beta="Coeficiente del evento",
    ee="Error estándar",
    p="Valor p",
    p_wild="Valor p del bootstrap wild",
    li95="Límite inferior IC 95 %",
    ls95="Límite superior IC 95 %",
    fragil="Sensibilidad publicada",
    lag="Años desde el grado",
    corte="Año de observación OLE",
    campo2="Campo CINE agrupado",
    prop_mas_1_5="Fracción sobre 1,5 SMMLV",
    prop_mas_2_5="Fracción sobre 2,5 SMMLV",
    n="Observaciones",
    linaje="Identificador de continuidad entre registros",
    sustituido="Registro con reemplazo probable",
    inicio_cierre="Dos periodos consecutivos sin entrantes tras tenerlos",
    etapa="Periodo del modelo correspondiente",
    oficial="1 si la IES es oficial",
    brecha_vinc="Diferencia en puntos porcentuales",
    razon_ingreso="Ingreso relativo de educación",
    valor="Estimación en unidades del gráfico",
    error95="Semiamplitud del IC normal al 95 %",
)


def dictionary(d):
    return pd.DataFrame(
        {
            "variable": d.columns,
            "definición": [DIC.get(c, c.replace("_", " ")) for c in d],
            "tipo": d.dtypes.astype(str).values,
        }
    )


def excel(d):
    b = io.BytesIO()
    with pd.ExcelWriter(
        b,
        engine="xlsxwriter",
        engine_kwargs={
            "options": {"strings_to_formulas": False, "strings_to_urls": False}
        },
    ) as x:
        for name, t in [("Datos", d), ("Diccionario", dictionary(d))]:
            t.to_excel(x, sheet_name=name, index=False)
            s = x.sheets[name]
            s.freeze_panes(1, 1)
            s.autofilter(0, 0, len(t), len(t.columns) - 1)
            s.set_column(0, len(t.columns) - 1, 22)
            if name == "Diccionario":
                s.set_column(1, 1, 60)
    return b.getvalue()


DIC.update(
    pc_mujeres="Mujeres de primer curso",
    mat_s1="Matrícula de primer semestre",
    mat_s2="Matrícula de segundo semestre",
    grad_mujeres="Graduadas",
    modalidad_anio="Modalidad reportada en el año",
    programa_nombre="Denominación del programa",
    ies_nombre="Nombre de la institución",
    sector_arm="Sector armonizado de la IES",
    nivel_formacion_arm="Nivel de formación armonizado",
    id_nbc_programa="Código del núcleo básico de conocimiento",
    nbc_programa="Núcleo básico de conocimiento",
    cine_amplio_programa="Campo amplio de educación y formación",
    cierre="Desde la primera señal de cierre",
    es_sustituto="Código nuevo vinculado a un registro anterior",
    en_cierre="Alguna señal de cierre en la ventana",
    tasa_trunc="Tasa limitada a uno por el guion original",
    post="Cohortes 2021 y 2022",
    post22="Cohorte 2022",
    prop_mujeres="Proporción de graduadas",
    campo="Campo de comparación",
    sector="Sector de la institución",
    depto="Departamento del programa en CINE",
    mas15="Fracción de cotizantes sobre 1,5 SMMLV",
    tipo="Brecha o variación entre cohortes",
    resultado="Variable dependiente",
    color="Clasificación original",
    señal="Clasificación con el umbral seleccionado",
    umbral="Materialidad en escala de coeficiente",
    sensible_umbral="Cambia de señal en el intervalo de umbrales",
    fragil_bootstrap="Fragilidad según bootstrap wild",
    coef_sin_depto="Coeficiente sin control por departamento",
    color_sin_depto="Señal sin control por departamento",
    licenciaturas="Número de licenciaturas",
    pares="Número de pares",
    instituciones="Número de IES",
    programas_campo="Programas del campo",
    cierres="Primeras señales sin reemplazo",
    reemplazos="Primeras señales con reemplazo",
    territorio="Clasificación departamental PDET",
    sup="Distancia al límite superior del IC",
    inf="Distancia al límite inferior del IC",
    nombres="Nombres de programas enlazados",
    cobertura_nombres="Cobertura del enlace por nombre",
    pct_aprox="100 × (exp(beta) − 1)",
    nota="Contraste de tendencias previas",
    termino="Término del modelo",
    comparacion="Grupo o especificación de contraste",
    efecto_minimo_detectable="Magnitud mínima detectable según el estudio",
)
for c, lim in zip(
    [
        "r01_1smmlv",
        "r02_1a1_5",
        "r03_1_5a2_5",
        "r04_2_5a4",
        "r05_4a6",
        "r06_6a9",
        "r07_mas9",
    ],
    ["1", "1 a 1,5", "1,5 a 2,5", "2,5 a 4", "4 a 6", "6 a 9", "más de 9"],
):
    DIC[c] = "Cotizantes en el rango de " + lim + " SMMLV"
for y in range(2011, 2023):
    DIC["C" + str(y)] = (
        "Interacción de licenciatura y cohorte " + str(y) + " (2016 omitida)"
    )
for s in ["antes", "durante", "despues"]:
    DIC["E_" + s] = "Interacción de licenciatura y etapa " + s
