# -*- coding: utf-8 -*-
"""
Ejecuta, en orden, todo el procesamiento del policy paper
«Régimen diferencial de acreditación y práctica pedagógica en las licenciaturas colombianas, 2013-2023».

  python ejecutar_todo.py                    depuración + fuentes previas + análisis (no descarga)
  python ejecutar_todo.py --etapas analisis  solo una o varias etapas, separadas por comas
  python ejecutar_todo.py --listar           muestra las etapas y los guiones de cada una
  python ejecutar_todo.py --desde campos.py  retoma la ejecución desde un guion

Etapas:
  descarga        descarga las bases del SNIES y del Observatorio Laboral (opcional; algunos portales exigen el navegador)
  depuracion      bases únicas de graduados, matriculados, primer curso e ingreso base de cotización (parquet, csv, dta, xlsx)
  fuentes_previas lee el tablero del Observatorio y las encuestas de seguimiento, si sus archivos están en descargas/
  analisis        paneles, ecuaciones (1) a (6), pruebas de robustez, semáforos, campos, exposición y antes y después
  stata           compara los resultados de Stata con los de Python (después de correr stata/analisis_policy_paper.do)

Cada guion se corre como un proceso aparte desde la carpeta codigo/, y el registro queda en salidas/registro_ejecucion.txt.
"""
import os
import subprocess
import sys
import time
import zipfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
CODIGO = RAIZ / 'codigo'
sys.path.insert(0, str(CODIGO))
from config import DESCARGAS, CRUDO, SALIDAS, FUENTES_PREVIAS  # noqa: E402

PC2013 = DESCARGAS / 'snies' / 'articles-391574_recurso.xlsb'


def reparar_si_hace_falta():
    """El archivo de primer curso 2000-2013 (391574) se ha publicado truncado; si no abre como zip se repara."""
    if PC2013.exists() and not zipfile.is_zipfile(PC2013):
        return [('reparar_391574.py', [str(PC2013), str(CRUDO / 'reparado' / 'pc2013.xlsb'),
                                       str(CRUDO / 'reparado' / 'sharedStrings_parcial.bin')], {})]
    return []


def etapas():
    tablero = DESCARGAS / 'tablero' / 'Tasa_de_Cotizantes_2014-2019.xlsx'
    encuestas = all((DESCARGAS / 'encuestas' / f).exists() for f in ('enc2014.xlsx', 'enc2015.xlsx', 'enc2016.xls'))
    previas = []
    if tablero.exists():
        previas.append(('parse_tablero_ole.py', [], {}))
    if encuestas:
        previas.append(('parse_encuestas_ole.py', [], {}))
    previas += [('stock_tablero.py', [], {}), ('validar_tablero.py', [], {})]
    return {
        'descarga': [('descargar_bases.py', [], {}), ('verificar_descargas.py', [], {})],
        'depuracion': reparar_si_hace_falta() + [
            ('depurar_snies.py', [], {}),
            # los archivos 2000-2013 de matriculados y primer curso se leen también desde 2000 (series largas)
            ('depurar_snies.py', ['391580', '391574'], {'ANIO_MIN_ANCHO': '2000'}),
            ('depurar_ole.py', [], {}),
            ('consolidar_bases.py', [], {}),
            ('consolidar_graduados.py', ['--dta'], {}),
            ('consolidar_matriculados.py', ['--dta'], {}),
            ('consolidar_primer_curso.py', ['--dta'], {}),
            ('consolidar_ibc.py', ['--dta'], {}),
            ('excel_graduados.py', [], {}), ('excel_matriculados.py', [], {}),
            ('excel_primer_curso.py', [], {}), ('excel_ibc.py', [], {}),
        ],
        'fuentes_previas': previas,
        'analisis': [
            ('analisis_policy_paper.py', [], {}),      # paneles; componentes A, B y C; ecuaciones (1) a (5); R1-R12
            ('pruebas_adicionales.py', [], {}),        # errores en dos vías, bootstrap wild, variante CINE
            ('semaforo.py', [], {}),                   # semáforo por familia (Anexo 7)
            ('campos.py', [], {}),                     # licenciaturas frente a cada campo CINE (Anexo 8)
            ('acreditacion_exposicion.py', [], {}),    # acreditación por grupo de exposición (A8.5)
            ('antes_despues.py', [], {}),              # ecuación (6) y fuentes anteriores al régimen (Anexo 11)
            ('figuras_semaforo.py', [], {}),           # Figura 3 y figura del Anexo 7
            ('pruebas_revision.py', [], {}),           # pruebas de la revisión de diciembre de 2026 (Anexo 1, A1.6 y A1.7)
        ],
        'stata': [('comparar_stata_python.py', [], {})],
    }


def main():
    args = sys.argv[1:]
    E = etapas()
    if '--listar' in args:
        for k, v in E.items():
            print(k + ':', ', '.join(g for g, *_ in v))
        return
    pedidas = ['depuracion', 'fuentes_previas', 'analisis']
    if '--etapas' in args:
        pedidas = args[args.index('--etapas') + 1].split(',')
    cola = [(e, g, a, env) for e in pedidas for g, a, env in E[e]]
    if '--desde' in args:
        desde = args[args.index('--desde') + 1]
        cola = cola[next(i for i, c in enumerate(cola) if c[1] == desde):]
    registro = open(SALIDAS / 'registro_ejecucion.txt', 'a', encoding='utf-8')
    registro.write(f'\n==== {time.strftime("%Y-%m-%d %H:%M")} etapas: {", ".join(pedidas)}\n')
    for etapa, guion, a, env in cola:
        t0 = time.time()
        print(f'[{etapa}] {guion} {" ".join(a)}', flush=True)
        r = subprocess.run([sys.executable, guion] + a, cwd=CODIGO, env={**os.environ, **env, 'PYTHONIOENCODING': 'utf-8'},
                           capture_output=True, text=True)
        registro.write(f'--- [{etapa}] {guion} {" ".join(a)} ({time.time() - t0:.0f} s, código {r.returncode})\n')
        registro.write(r.stdout[-20000:] + ('\n' + r.stderr[-5000:] if r.returncode else ''))
        registro.flush()
        if r.returncode:
            print(r.stderr[-3000:])
            sys.exit(f'Falló {guion}; el detalle está en salidas/registro_ejecucion.txt')
        print(f'    listo en {time.time() - t0:.0f} s', flush=True)
    print('Terminado. Resultados en salidas/ (Resultados_policy_paper.xlsx, CSV y figuras).')


if __name__ == '__main__':
    main()
