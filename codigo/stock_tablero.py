import pandas as pd, numpy as np, re, unicodedata
from config import DATOS, FUENTES_PREVIAS as FP  # rutas en config.py
def norm(s):
    s=unicodedata.normalize('NFKD',str(s)).encode('ascii','ignore').decode().upper()
    return re.sub(r'\s+',' ',re.sub(r'[^A-Z0-9 ]',' ',s)).strip()
MID={'1 SMMLV':1,'Entre 1 y 1,5 SMMLV':1.25,'Entre 1,5 y 2,5 SMMLV':2,'Entre 2,5 y 4 SMMLV':3.25,'Entre 4 y 6 SMMLV':5,'Entre 6 y 9 SMMLV':7.5,'Más de 9 SMMLV':9.5}
ALTO=['Entre 1,5 y 2,5 SMMLV','Entre 2,5 y 4 SMMLV','Entre 4 y 6 SMMLV','Entre 6 y 9 SMMLV','Más de 9 SMMLV']
gr=pd.read_parquet(DATOS / 'graduados' / 'SNIES_graduados_2001_2023.parquet',columns=['programa_nombre','nivel_academico_arm','graduados','grupo','familia'])
gr=gr[gr.nivel_academico_arm=='Pregrado']; gr['pn']=gr.programa_nombre.map(norm)
mapa=gr.groupby(['pn','grupo']).graduados.sum().reset_index().sort_values('graduados').drop_duplicates('pn',keep='last').set_index('pn')
fam=gr[gr.grupo=='par'].groupby(['pn','familia']).graduados.sum().reset_index().sort_values('graduados').drop_duplicates('pn',keep='last').set_index('pn').familia
def grupo(pn):
    if pn.startswith('LICENCIATURA'): return 'licenciatura'
    g=mapa.grupo.get(pn); return g if g in ('par','administracion') else ('otro' if g else 'sin_cruce')
# --- A. distribución salarial del acervo de cotizantes dependientes
R=pd.read_csv(FP / 'tablero_rangos_2014_2016.csv'); R['fuente']='tablero'
ib=pd.read_parquet(DATOS / 'ibc' / 'IBC_OLE_consolidado.parquet',columns=['corte','programa','nivel_academico_arm','rango_armonizado','cotizantes'] if False else ['corte','programa','nivel_academico_arm','cotizantes','r01_1smmlv','r02_1a1_5','r03_1_5a2_5','r04_2_5a4','r05_4a6','r06_6a9','r07_mas9'])
ib=ib[ib.nivel_academico_arm=='Pregrado']; ib['programa_norm']=ib.programa.map(norm)
cols=['r01_1smmlv','r02_1a1_5','r03_1_5a2_5','r04_2_5a4','r05_4a6','r06_6a9','r07_mas9']
B=ib.groupby(['corte','programa_norm'])[cols].sum().reset_index().melt(['corte','programa_norm'],var_name='r',value_name='cotizantes')
B['rango']=B.r.map(dict(zip(cols,list(MID)))); B['fuente']='bases'
A=pd.concat([R[['corte','programa_norm','rango','cotizantes','fuente']],B[['corte','programa_norm','rango','cotizantes','fuente']]])
A['grupo']=A.programa_norm.map(grupo); A['mid']=A.rango.map(MID); A['alto']=A.rango.isin(ALTO)
print('cruce de nombres (cotizantes):'); print((A.groupby(['corte','grupo']).cotizantes.sum().unstack().div(A.groupby('corte').cotizantes.sum(),axis=0)*100).round(1).to_string())
S=A[A.grupo.isin(['licenciatura','par','administracion','otro'])].groupby(['corte','grupo']).apply(lambda x: pd.Series({'cotizantes':x.cotizantes.sum(),'ibc_medio':np.average(x.mid,weights=x.cotizantes),'mas15':100*x.loc[x.alto,'cotizantes'].sum()/x.cotizantes.sum()})).reset_index()
P=S.pivot(index='corte',columns='grupo',values=['ibc_medio','mas15'])
P[('ibc_medio','lic/par')]=P[('ibc_medio','licenciatura')]/P[('ibc_medio','par')]
P[('ibc_medio','lic/otro')]=P[('ibc_medio','licenciatura')]/P[('ibc_medio','otro')]
P[('mas15','lic-par')]=P[('mas15','licenciatura')]-P[('mas15','par')]
P[('mas15','lic-otro')]=P[('mas15','licenciatura')]-P[('mas15','otro')]
pd.set_option('display.width',250)
print(P.round(3).to_string())
S.to_csv(FP / 'T1_acervo_ibc_por_grupo.csv',index=False)
# --- B. tasa de cotizantes del acervo, por nombre de programa, cortes 2017-2023
T=pd.read_csv(FP / 'tablero_tasas_2017_2023.csv')
T=pd.concat([T[T.hoja.isin(['2017','2018'])],T[(T.hoja=='2019-2023')]])
T=T[T.tasa>0]; T['grupo']=T.programa_norm.map(grupo)
w=gr.groupby('pn').graduados.sum()
T['peso']=T.programa_norm.map(w)
T=T.dropna(subset=['peso'])
Q=T[T.grupo.isin(['licenciatura','par','administracion','otro'])].groupby(['corte','grupo']).apply(lambda x: pd.Series({'nombres':x.programa_norm.nunique(),'tasa_pond':np.average(x.tasa,weights=x.peso),'tasa_mediana':x.tasa.median()})).reset_index()
Qp=Q.pivot(index='corte',columns='grupo',values='tasa_pond')
Qp['lic-par']=Qp.licenciatura-Qp.par; Qp['lic-otro']=Qp.licenciatura-Qp.otro; Qp['lic-adm']=Qp.licenciatura-Qp.administracion
print(Qp.round(1).to_string())
print(Q.pivot(index='corte',columns='grupo',values='nombres').to_string())
Q.to_csv(FP / 'T2_acervo_tasa_por_grupo.csv',index=False)
