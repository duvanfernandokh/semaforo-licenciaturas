from pathlib import Path
import sys

sys.path.insert(0, str(Path("tablero").resolve()))
from streamlit.testing.v1 import AppTest

a = AppTest.from_file("tablero/app.py", default_timeout=55).run()


def check():
    a.run()
    assert not a.exception and not a.error, (a.exception, a.error)


a.sidebar.radio[0].set_value("Mapa territorial")
check()
for k in ["cierres", "reemplazos", "acreditacion_pct", "tasa_pct", "ibc_medio"]:
    a.main.selectbox[0].set_value(k)
    check()
    assert len(a.get("iframe")) == 1
    print("Mapa", k, flush=True)
a.sidebar.radio[0].set_value("Explorador")
check()
a.sidebar.slider[0].set_range(2021, 2022)
for widget, value in zip(
    a.sidebar.multiselect,
    ["Norte de Santander", 1, "E3", "licenciatura", "Matematicas", "Presencial", 1],
):
    widget.set_value([value])
check()
assert len(a.get("plotly_chart")) == 1
print("Filtros combinados OK", flush=True)
a.sidebar.button[0].click()
check()
a.sidebar.radio[0].set_value("Econometría")
check()
for g in ["par", "administracion"]:
    for y in ["programas", "log_primer_curso", "log_matriculados"]:
        a.main.selectbox[0].set_value(g)
        a.main.selectbox[1].set_value(y)
        check()
        assert a.get("plotly_chart")
        print(g, y, flush=True)
