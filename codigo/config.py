# -*- coding: utf-8 -*-
"""Rutas del proyecto. Todas parten de RAIZ, la carpeta que contiene codigo/, datos/, descargas/ y salidas/.
Para usar otra ubicación de los datos, defina la variable de entorno PP_RAIZ antes de ejecutar."""
import os
from pathlib import Path

RAIZ = Path(os.environ.get('PP_RAIZ', Path(__file__).resolve().parent.parent)).resolve()

DESCARGAS = RAIZ / 'descargas'                 # archivos tal como los publica el MEN (SNIES y Observatorio)
CRUDO = RAIZ / 'crudo'                         # copia reparada del archivo 391574 si llega truncado
DATOS = RAIZ / 'datos'                         # bases depuradas (parquet, csv, dta) y libros de Excel
INTER = DATOS / 'intermedio'
DEPURADAS = DATOS / 'bases_depuradas'
BASES_EXCEL = DATOS                            # SNIES_*_2000_2023.xlsx e IBC_OLE_consolidado.xlsx (excel_*.py)
PANELES = DATOS / 'paneles'                    # panel_oferta, panel_insercion, panel_campos, panel_cohortes_antiguedad
FUENTES_PREVIAS = DATOS / 'fuentes_previas'    # tablero, encuestas de seguimiento y compendio (Anexo 11)
SALIDAS = RAIZ / 'salidas'
LIBRO = SALIDAS / 'Resultados_policy_paper.xlsx'

for _d in (DESCARGAS / 'snies', DESCARGAS / 'ole', DESCARGAS / 'tablero', DESCARGAS / 'encuestas', CRUDO / 'reparado',
           INTER, DEPURADAS, PANELES, FUENTES_PREVIAS, SALIDAS):
    _d.mkdir(parents=True, exist_ok=True)
