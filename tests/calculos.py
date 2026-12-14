from pathlib import Path
import sys

sys.path.insert(0, str(Path("tablero").resolve()))
from modelo import *

assert len(GEO) == 33 and len(PDET) == 19 and PDET <= GEO.keys()
o = panel("oferta")
assert set(o.depto_prog_arm) <= GEO.keys()
assert o.depto_prog_arm.isin(PDET).eq(o.pdet_oferta).all()
assert o[o.anio < 2021].acreditado_anio.isna().all()
a = summarize(o.query("activo==1 and anio>=2013"), ["grupo", "anio"])
r = read(BOOK, "A1_series_grupos")
for k in ["programas", "primer_curso", "matriculados", "graduados"]:
    assert np.allclose(a[k], r[k]), k
i = panel("insercion")
l = summarize(i, ["cohorte", "grupo"], True)
r = read(BOOK, "A6_insercion")
for k, j in [
    ("tasa_pct", "tasa_cotizacion_t1"),
    ("ibc_medio", "ibc_medio_smmlv"),
    ("mas15_pct", "prop_mas_1_5_smmlv"),
]:
    assert np.allclose(l[k], r[j] * (1 if k == "ibc_medio" else 100)), k
assert i.cohorte.min() == 2019 and i.cohorte.max() == 2022
assert set(panel("cohortes_antiguedad").corte) == set(range(2020, 2024))
assert len(panel("campos")) == 15710
for p in ["Semaforo_", "K2_"]:
    d = ref(p)
    assert signals(d, 5, 0.25)["señal"].eq(d.color).all()
    print(p, (signals(d, 3, 0.15)["señal"] != signals(d, 7, 0.35)["señal"]).sum())
for k, d in [("Oferta", o), ("Inserción", i)]:
    sample = d[required(k)].head(50)
    validate(sample.to_csv(index=False).encode(), k)
    for bad in [sample.iloc[:, 1:], pd.concat([sample, sample])]:
        try:
            validate(bad.to_csv(index=False).encode(), k)
        except ValueError:
            continue
        raise AssertionError("CSV no rechazado")
f = [
    "depto_prog_arm",
    "pdet_oferta",
    "grupo",
    "exposicion",
    "modalidad",
    "familia",
    "acreditado",
]
row = i.query("lic==1 and cohorte==2021 and acreditado==1").iloc[0]
t = subset(i, {c: [row[c]] for c in f}, "cohorte", (2021, 2021))
assert len(t) > 0 and t.cohorte.eq(2021).all()
for c in f:
    assert t[c].eq(row[c]).all()
for data in [
    pd.read_excel(io.BytesIO(excel(t))),
    pd.read_csv(io.StringIO(t.to_csv(index=False))),
]:
    pd.testing.assert_frame_equal(t.reset_index(drop=True), data, check_dtype=False)
print(
    "OK: A1, A6, filtros combinados, periodos, geografía, señales, validación y exportación"
)
