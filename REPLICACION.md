# Código y datos de replicación

**Régimen diferencial de acreditación y práctica pedagógica en las licenciaturas colombianas, 2013-2023: oferta, acreditación y vinculación laboral de los licenciados frente a otros profesionales**

Duvan Fernando Caleño Henao. Policy paper, trabajo de grado de la Maestría en Economía y Política de la Educación, Universidad Externado de Colombia, 2026. Asesora: Ángela Yanixa Duarte Pacheco.

Este paquete reproduce todas las cifras propias del documento principal y de sus anexos a partir de los archivos públicos del SNIES y del Observatorio Laboral para la Educación (OLE). Los archivos de origen se descargaron en noviembre de 2026. Ningún paso modifica a mano los archivos de origen.

## Estructura

```
ejecutar_todo.py        corre todas las etapas en orden y deja el registro en salidas/registro_ejecucion.txt
replicacion.txt        librerías de Python
codigo/                 guiones de Python (config.py fija todas las rutas)
stata/                  analisis_policy_paper.do: réplica de las estimaciones en Stata
descargas/              archivos tal como los publica el MEN (snies/, ole/, tablero/, encuestas/)
datos/                  bases depuradas, paneles y fuentes anteriores al régimen (se generan, salvo fuentes_previas/)
salidas/                resultados: Resultados_policy_paper.xlsx (una hoja por tabla), CSV y figuras
salidas_referencia/     resultados de la ejecución que sustenta el documento, para comparar
```

## Versión citable

- Código y libro de resultados: versión etiquetada `v1.0-entrega` de este repositorio (GitHub) y depósito en Zenodo con DOI 10.5281/zenodo.24456140, que conserva también los archivos de origen descargados.
- `descargas/sumas_verificacion.csv` registra el tamaño y la suma SHA-256 de cada archivo de origen con el que se produjeron los resultados (descargas de noviembre de 2026). `python codigo/verificar_descargas.py` confirma que un tercero usa los mismos archivos; el MEN puede reemplazar un archivo publicado sin cambiarle el nombre.

## Versiones y tiempos

Probado con Python 3.13.18 (pandas 3.0.5, numpy 2.5.3, statsmodels 0.15.0; el detalle está en `replicacion.txt`). El archivo .do está escrito para Stata 17 o posterior y no se ha ejecutado. Tiempos medidos en el equipo de prueba: análisis completo unos 6 minutos (campos.py, 3,5 minutos; analisis_policy_paper.py, 50 segundos; antes_despues.py, 14 segundos); pruebas_revision.py tarda varios minutos más por los bootstrap. La depuración es la etapa más larga y su tiempo depende del equipo.

## Orden de ejecución

`ejecutar_todo.py` corre las etapas en este orden: descarga (opcional) → depuración → fuentes previas → análisis → stata (opcional). Dentro del análisis: analisis_policy_paper.py → pruebas_adicionales.py → semaforo.py → campos.py → acreditacion_exposicion.py → antes_despues.py → figuras_semaforo.py → pruebas_revision.py.

## Cómo reproducir

1. Instale Python 3.11 o superior y las librerías: `pip install -r replicacion.txt`.
2. Descargue las bases: `python ejecutar_todo.py --etapas descarga`. Si un portal rechaza la descarga automática, el guion imprime la dirección; guarde el archivo en la carpeta indicada sin cambiarle el nombre.
3. Para el Anexo 11, guarde además a mano, desde el tablero y las tablas de salida del Observatorio:
   - `descargas/tablero/Tasa_de_Cotizantes_2014-2019.xlsx` (tablero de vinculación laboral: tasa de cotizantes e ingreso).
   - `descargas/encuestas/enc2014.xlsx`, `enc2015.xlsx` y `enc2016.xls` (tablas de salida de las encuestas de seguimiento a graduados, pregrado).

   Si no están, se usan los CSV ya extraídos que trae `datos/fuentes_previas/`.
4. Ejecute `python ejecutar_todo.py`. La depuración es la etapa más larga y ocupa unos 6 GB de disco. Para repetir solo el análisis: `python ejecutar_todo.py --etapas analisis`.
5. Stata (opcional): ajuste la ruta `global raiz` al inicio de `stata/analisis_policy_paper.do`, ejecútelo y luego corra `python ejecutar_todo.py --etapas stata`, que compara cada coeficiente con el de Python. Los paneles que lee el .do vienen incluidos en `datos/paneles/`, de modo que Stata puede correrse sin repetir la depuración. En Stata/BE ponga `global reghdfe 1` (requiere `ssc install reghdfe` y `ssc install ftools`).

Para guardar los datos en otra carpeta, defina la variable de entorno `PP_RAIZ` con la ruta de la raíz del proyecto.

## Etapas y guiones

| Etapa | Guion | Qué produce | Dónde se usa |
|---|---|---|---|
| descarga | `descargar_bases.py` | 35 archivos del SNIES y del OLE y `descargas/registro_descargas.csv` (fecha y tamaño de cada archivo) | Anexo 2 |
| depuración | `reparar_391574.py`, `leer_391574.py` | copia legible del archivo de primer curso 2000-2013 cuando llega truncado | Anexo 2 |
| | `depurar_snies.py`, `depurar_ole.py` | lectura de cada archivo en formato largo único, con controles de lectura | Anexo 2 |
| | `consolidar_bases.py` | bases depuradas 01 a 07, control de calidad y diccionario | Anexo 2 |
| | `consolidar_graduados.py`, `consolidar_matriculados.py`, `consolidar_primer_curso.py`, `consolidar_ibc.py` | bases únicas 2000/2001-2023 y IBC 2020-2023 (parquet, csv y dta) con validaciones | Anexo 2 |
| | `excel_*.py` | libros de Excel con las hojas que lee el análisis | Anexo 2 |
| fuentes previas | `parse_tablero_ole.py`, `parse_encuestas_ole.py` | CSV del tablero (rangos 2014-2016, tasas 2017-2023) y de las encuestas 2014-2016 | Anexo 11 |
| | `stock_tablero.py`, `validar_tablero.py` | acervo por grupo y validación del tablero frente a las bases por programa | Anexo 11 |
| análisis | `analisis_policy_paper.py` | paneles de oferta e inserción; componente A; ecuación (1); ecuaciones (2) a (5); pruebas R1 a R12 | Resultados 1, 3, 4 y 5; Anexos 1 y 4 |
| | `pruebas_adicionales.py` | errores en dos vías, bootstrap wild por departamento (semilla fija) y variante por campos CINE | Resultado 5; Anexo 1 |
| | `semaforo.py` | semáforo por familia disciplinar | Anexo 7 |
| | `campos.py` | brecha y cambio de las licenciaturas frente a cada campo amplio de la CINE; serie agregada 2018-2022 | Resultado 2, Figura 3; Anexo 8 |
| | `acreditacion_exposicion.py` | acervo de acreditadas, cobertura y asociación con la inserción por grupo de exposición | Anexo 8 (A8.5) |
| | `antes_despues.py` | ecuación (6), cohortes 2011-2022 a igual antigüedad; compendio 2007-2014; tablero; encuestas | Resultado 4; Anexo 11 |
| | `figuras_semaforo.py` | figuras de los semáforos por campo y por familia | Figura 3; Anexo 7 |
| | `pruebas_revision.py` | igualdad E1 = E2 = E3; bootstrap por institución de la Tabla 4; pesos de Webb; sin ponderar; sin las cinco mayores instituciones; solo presencial; placebo de 1.000 réplicas; ecuación (1) con seno hiperbólico inverso, Poisson y tendencia lineal; ecuación (6) con otras referencias, sin el corte 2023 y por PDET; embudo de la muestra; escenario FOMAG | Tabla 4, Tabla 7; Anexos 1, 8 y 11 |
| descarga | `verificar_descargas.py` | compara las sumas SHA-256 con `descargas/sumas_verificacion.csv` | Anexo 2 |
| stata | `comparar_stata_python.py` | `salidas/stata/comparacion_stata_python.csv` | réplica |

## Ecuaciones

- (1) Estudio de eventos de la oferta, celdas grupo × familia × departamento, 2010-2023, referencia 2014, errores agrupados por departamento.
- (2) Brecha condicionada de vinculación, salario de enganche y proporción con más de 1,5 SMMLV; programas con 10 o más graduados, cohortes 2019-2022; mínimos cuadrados ponderados por graduados, efecto fijo de familia, errores agrupados por institución.
- (3) Acreditación e interacción con licenciatura, cohortes 2021-2022.
- (4) Cambio de la brecha en las cohortes 2021-2022 con efectos fijos de programa (λ).
- (5) Grupos de exposición E1, E2 y E3.
- (6) Cohortes 2011-2022 a igual antigüedad desde el grado, cortes 2020-2023, referencia 2015-2016.

El archivo de Stata estima (1) a (6), la comparación con cada campo, la acreditación por grupo de exposición y cinco pruebas de robustez sobre los mismos paneles que construye Python (`datos/paneles/`). Usa `regress` con efectos fijos como indicadoras, para que la corrección de grados de libertad coincida con la de statsmodels. **El archivo .do no se ha ejecutado en Stata**: los resultados de referencia son los de Python, y `comparar_stata_python.py` informa cualquier diferencia. Pueden diferir levemente los valores p de la prueba conjunta de tendencias previas y el error estándar del modelo fraccional; los coeficientes deben coincidir.

## Consultas institucionales

La consulta sobre si el Observatorio Laboral cuenta a los docentes oficiales (tipo de cotizante del magisterio en la planilla de aportes desde diciembre de 2018) no tiene respuesta a la fecha de la entrega. Si llega, se guardará en `documentos/consultas/` y se citará en el Anexo 9 (A9.2).

## Fuentes y advertencias

- SNIES, bases consolidadas: `https://snies.mineducacion.gov.co/1778/articles-<número>_recurso.<ext>`; OLE, bases y anexos de IBC: `https://ole.mineducacion.gov.co/1769/articles-<número>_recurso_1.xlsx`. La lista completa de números está en `descargar_bases.py`.
- `datos/fuentes_previas/compendio_2016_educacion.csv` se transcribió de las Tablas 8.29, 8.30, 8.42 y 8.43 del *Compendio estadístico de la educación superior colombiana* (MEN, 2016), cohortes 2007-2014.
- `datos/fuentes_previas/indicadores_educacion.csv` reúne los indicadores de las encuestas de seguimiento que usa el Anexo 11, extraídos de `encuestas_largo.csv`.
- Los resultados son asociaciones condicionadas y no efectos causales; las limitaciones están en la sección A1.8 de los anexos.

## Tablero web del semáforo

`tablero/app.py` publica el semáforo por campo y por familia, con el umbral de materialidad ajustable, y la comparación de cohortes a igual antigüedad. Lee los paneles y las salidas de referencia de la edición publicada.

- En el equipo: `pip install -r tablero/requirements.txt` y luego `streamlit run tablero/app.py`.
- En internet: en Streamlit Community Cloud, cree una aplicación desde este repositorio, rama `main`, con `tablero/app.py` como archivo principal.
