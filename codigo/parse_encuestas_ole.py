import pandas as pd, re, sys
AREAS=['AGRONOMIA','BELLAS ARTES','CIENCIAS DE LA EDUCACION','CIENCIAS DE LA SALUD','CIENCIAS SOCIALES','ECONOMIA','INGENIERIA','MATEMATICAS','TOTAL GENERAL','TOTAL']
def area_de(v):
    u=v.upper().strip()
    for a in AREAS:
        if u.startswith(a): return 'TOTAL' if a.startswith('TOTAL') else a
    return None
def parse(f,s,anio):
    d=pd.read_excel(f,sheet_name=s,header=None,engine='calamine',dtype=str).fillna('')
    d=d.map(lambda x: x.strip())
    out=[]; n=len(d); i=0
    while i<n-3:
        row=d.iloc[i].tolist(); nxt=d.iloc[i+2].tolist()
        es_med=any(x in ('SUMA','Recuento') for x in nxt)
        titulo=[x for x in row if x]
        if es_med and titulo:
            tit=max(titulo,key=len)
            cats=d.iloc[i+1].tolist(); meds=nxt
            cols=[]; cur=None
            for j,(c,m) in enumerate(zip(cats,meds)):
                if c: cur=c
                if m in ('SUMA','Recuento') and cur and cur!='Total': cols.append((cur,j))
            k=i+3; mom=None
            while k<n and any(d.iloc[k].tolist()):
                r=d.iloc[k].tolist()
                for v in r[:4]:
                    mm=re.search(r'(MOMENTO|Año)\s*(\d)',v)
                    if mm: mom=int(mm.group(2))
                ar=None
                for v in r[:4]:
                    a=area_de(v)
                    if a: ar=a
                if ar is None and any(re.search(r'(MOMENTO|Año)\s*\d',v) for v in r[:4]): ar='TOTAL'
                if ar and mom:
                    for c,j in cols:
                        try: out.append((anio,tit,mom,ar,c,float(r[j]),float(r[j+1]) if r[j+1] else None))
                        except: pass
                k+=1
            i=k
        else: i+=1
    return pd.DataFrame(out,columns=['encuesta','pregunta','momento','area','categoria','n','pct'])
from config import DESCARGAS, FUENTES_PREVIAS
A=str(DESCARGAS/'encuestas')+'/'   # enc2014.xlsx, enc2015.xlsx y enc2016.xls (tablas de salida de las encuestas)
t=pd.concat([parse(A+'enc2014.xlsx','CONOCIMIENTO-IES',2014),parse(A+'enc2015.xlsx','AREACONOC',2015),parse(A+'enc2016.xls','TABLAS POR AREAS',2016)])
t.to_csv(FUENTES_PREVIAS/'encuestas_largo.csv',index=False)
print(t.groupby('encuesta').agg(preguntas=('pregunta','nunique'),filas=('n','size')))
print(t[(t.area=='CIENCIAS DE LA EDUCACION')].groupby('encuesta').momento.unique())
