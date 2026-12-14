# -*- coding: utf-8 -*-
"""Calcula la suma de verificación SHA-256 de cada archivo de descargas/ y la compara con descargas/sumas_verificacion.csv,
que registra los archivos con los que se produjeron los resultados del documento (descargados en noviembre de 2026).
Uso: python verificar_descargas.py           compara
     python verificar_descargas.py --crear   reescribe el registro con los archivos presentes"""
import hashlib
import sys

import pandas as pd

from config import DESCARGAS

REG = DESCARGAS / 'sumas_verificacion.csv'


def sha256(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def main():
    archivos = sorted(p for p in DESCARGAS.rglob('*') if p.is_file() and p.suffix.lower() in ('.xlsx', '.xls', '.xlsb', '.pdf'))
    actual = pd.DataFrame([{'archivo': p.relative_to(DESCARGAS).as_posix(), 'bytes': p.stat().st_size, 'sha256': sha256(p)}
                           for p in archivos])
    if '--crear' in sys.argv or not REG.exists():
        actual.to_csv(REG, index=False)
        print(f'Registro escrito: {REG} ({len(actual)} archivos)')
        return
    ref = pd.read_csv(REG)
    m = ref.merge(actual, on='archivo', how='left', suffixes=('_ref', ''))
    m['estado'] = (m['sha256'] == m['sha256_ref']).map({True: 'igual', False: 'DISTINTO'})
    m.loc[m['sha256'].isna(), 'estado'] = 'falta'
    print(m[['archivo', 'estado']].to_string(index=False))
    print(m['estado'].value_counts().to_string())


if __name__ == '__main__':
    main()
