import pandas as pd, numpy as np, re, unicodedata
from config import DATOS, FUENTES_PREVIAS as FP  # rutas en config.py
def norm(s):
    s=unicodedata.normalize('NFKD',str(s)).encode('ascii','ignore').decode().upper()
    return re.sub(r'\s+',' ',re.sub(r'[^A-Z0-9 ]',' ',s)).strip()
ib=pd.read_parquet(DATOS / 'ibc' / 'IBC_OLE_consolidado.parquet',columns=['corte','anio_grado','programa','codigo_programa','nivel_academico_arm','nivel_formacion_arm','cotizantes'])
ib['pn']=ib.programa.map(norm)
gr=pd.read_parquet(DATOS / 'graduados' / 'SNIES_graduados_2001_2023.parquet',columns=['anio','codigo_programa','programa_nombre','nivel_academico_arm','nivel_formacion_arm','graduados','grupo','familia'])
gr['pn']=gr.programa_nombre.map(norm)
T=pd.read_csv(FP / 'tablero_tasas_2017_2023.csv'); T=T[T.hoja=='2019-2023']
for nivel in ['Pregrado']:
    c=ib[ib.nivel_academico_arm==nivel].groupby(['corte','pn']).cotizantes.sum()
    g=gr[gr.nivel_academico_arm==nivel]
    for corte in [2020,2023]:
        for hasta in [corte-1, corte]:
            den=g[g.anio<=hasta].groupby('pn').graduados.sum()
            m=pd.DataFrame({'cot':c.loc[corte],'den':den}).dropna()
            m['tasa_base']=100*m.cot/m.den
            t=T[T.corte==corte].set_index('programa_norm').tasa
            j=m.join(t,how='inner'); j=j[(j.den>=200)&(j.tasa>0)]
            print(nivel,corte,'graduados hasta',hasta,'n',len(j),'mediana dif',round((j.tasa_base-j.tasa).median(),2),'corr',round(j[['tasa_base','tasa']].corr().iloc[0,1],3))
            if hasta==corte-1 and corte==2020:
                print(j.sort_values('den',ascending=False).head(8)[['cot','den','tasa_base','tasa']].round(1).to_string())
