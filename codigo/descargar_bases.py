# -*- coding: utf-8 -*-
"""
Descarga las bases que necesita el policy paper y deja un registro con la fecha
y el tamaño de cada archivo (para documentar la versión del panel).

  python descargar_bases.py              descarga lo que usa el procesamiento (prioridades 1 y 2: 35 archivos)
  python descargar_bases.py --esenciales solo los archivos de prioridad 1 (graduados, primer curso y Observatorio)
  python descargar_bases.py --todo       agrega inscritos y admitidos (prioridad 3; no los usa el análisis)
  python descargar_bases.py --listar   solo muestra la lista de archivos y direcciones

Solo usa la librería estándar de Python. Si un portal rechaza la descarga
automática, abra la dirección que aparece en pantalla en el navegador y guarde
el archivo en la carpeta indicada, sin cambiarle el nombre.
"""
import csv
import sys
import time
import urllib.request
import zipfile
from datetime import datetime
from pathlib import Path

from config import RAIZ as BASE  # raíz del proyecto (config.py)
SNIES = 'https://snies.mineducacion.gov.co/1778/articles-{n}_recurso.{ext}'
OLE = 'https://ole.mineducacion.gov.co/1769/articles-{n}_recurso_1.{ext}'

# (prioridad, carpeta, número, extensión, plantilla, descripción)
#   1 = esenciales: sin ellos no hay estimación (23 archivos)
#   2 = matriculados: precisan cuándo un programa sigue activo (11 archivos)
#   3 = inscritos y admitidos: solo para el control de selectividad (22 archivos)
ARCHIVOS = []
for n, desc in [(421349, 'OLE anexo IBC estimado 2019-2022 (corte 2019)'), (421351, 'OLE base IBC 2020'),
                (421353, 'OLE base IBC 2021'), (421354, 'OLE base IBC 2022'), (425926, 'OLE base IBC 2023'),
                (425928, 'OLE anexo IBC estimado 2020-2023 (respaldo)')]:
    ARCHIVOS.append((1, 'ole', n, 'xlsx', OLE, desc))
for n, desc, ext in [(397883, 'graduados 2001-2017', 'xlsb'), (391581, 'graduados 2018', 'xlsx'),
                     (401906, 'graduados 2019', 'xlsx'), (408968, 'graduados 2020', 'xlsx'),
                     (411250, 'graduados 2021', 'xlsx'), (416247, 'graduados 2022', 'xlsx'),
                     (421535, 'graduados 2023', 'xlsx')]:
    ARCHIVOS.append((1, 'snies', n, ext, SNIES, desc))
POBLACIONES = [
    (1, 'primer curso', [391574, 391573, 391572, 391571, 391570, 391569, 401909, 406672, 411254, 416245, 421541]),
    (2, 'matriculados', [391580, 391579, 391578, 391577, 391576, 391575, 401908, 406671, 411252, 416244, 421539]),
    (3, 'inscritos',    [391562, 391561, 391560, 391559, 391558, 391557, 401907, 406670, 411251, 416246, 421538]),
    (3, 'admitidos',    [391568, 391567, 391566, 391565, 391564, 391563, 401905, 406666, 411249, 416248, 421540]),
]
for prio, pob, nums in POBLACIONES:
    for anio, n in zip(range(2013, 2024), nums):
        ext = 'xlsb' if anio == 2013 else 'xlsx'
        ARCHIVOS.append((prio, 'snies', n, ext, SNIES, f'{pob} {anio}'))
ARCHIVOS.append((1, 'otros', 425929, 'pdf', OLE, 'OLE nota técnica corte 2023'))
ARCHIVOS.sort(key=lambda a: a[0])


def es_valido(ruta, ext):
    if not ruta.exists() or ruta.stat().st_size < 1024:
        return False
    if ext in ('xlsx', 'xlsb'):
        return zipfile.is_zipfile(ruta)   # ambos formatos son contenedores zip
    return ruta.read_bytes()[:4] == b'%PDF'


def main():
    listar = '--listar' in sys.argv
    tope = 1 if '--esenciales' in sys.argv else (3 if '--todo' in sys.argv else 2)
    registro = []
    for prio, carpeta, n, ext, plantilla, desc in ARCHIVOS:
        if prio > tope:
            continue
        url = plantilla.format(n=n, ext=ext)
        destino_dir = BASE / 'descargas' / carpeta
        destino_dir.mkdir(parents=True, exist_ok=True)
        destino = destino_dir / url.rsplit('/', 1)[1]
        if listar:
            print(f'[{prio}] {desc:45s} {url}  ->  descargas/{carpeta}/')
            continue
        if es_valido(destino, ext):
            estado = 'ya existía'
        else:
            estado = 'error'
            for intento in range(3):
                try:
                    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 (descarga academica)'})
                    with urllib.request.urlopen(req, timeout=180) as r, open(destino, 'wb') as f:
                        f.write(r.read())
                    estado = 'descargado' if es_valido(destino, ext) else 'archivo no válido'
                    if estado == 'descargado':
                        break
                except Exception as e:
                    estado = f'error: {e}'
                time.sleep(3)
        tam = destino.stat().st_size if destino.exists() else 0
        print(f'{estado:18s} {desc:45s} {tam/1e6:8.1f} MB')
        registro.append({'descripcion': desc, 'url': url, 'archivo': str(destino.relative_to(BASE)),
                         'estado': estado, 'bytes': tam, 'fecha': datetime.now().isoformat(timespec='seconds')})
    if not listar:
        with open(BASE / 'descargas' / 'registro_descargas.csv', 'w', newline='', encoding='utf-8') as f:
            w = csv.DictWriter(f, fieldnames=list(registro[0]))
            w.writeheader(); w.writerows(registro)
        fallas = [r for r in registro if not r['estado'] in ('descargado', 'ya existía')]
        print(f'\n{len(registro) - len(fallas)} de {len(registro)} archivos listos.')
        for r in fallas:
            print('DESCARGAR A MANO:', r['url'], '->', r['archivo'])


if __name__ == '__main__':
    main()
