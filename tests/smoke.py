from pathlib import Path
import sys

sys.path.insert(0, str(Path("tablero").resolve()))
from streamlit.testing.v1 import AppTest

a = AppTest.from_file("tablero/app.py", default_timeout=35).run()


def check():
    assert not a.exception and not a.error, (a.exception, a.error)
    print(
        a.sidebar.radio[0].value,
        [s.value for s in a.main.radio],
        len(a.get("plotly_chart")),
        flush=True,
    )


check()
for page in a.sidebar.radio[0].options[1:]:
    a.sidebar.radio[0].set_value(page).run()
    check()
    if a.main.radio:
        for op in a.main.radio[0].options[1:]:
            a.main.radio[0].set_value(op).run()
            check()
