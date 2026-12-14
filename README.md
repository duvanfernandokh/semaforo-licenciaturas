# Licenciaturas en Colombia · 2013–2023

**Régimen diferencial de acreditación y práctica pedagógica en las licenciaturas colombianas, 2013-2023: oferta, acreditación y vinculación laboral de los licenciados frente a otros profesionales**

Duvan Fernando Caleño Henao · Maestría en Economía y Política de la Educación, Universidad Externado de Colombia · 2026

[Documento](documentos/Policy_paper.pdf) · [Anexos](documentos/Anexos.pdf) · [Presentación](documentos/Presentacion.pdf) · [Zenodo](https://doi.org/10.5281/zenodo.24456140) · [Replicación](REPLICACION.md)

## Ejecutar el tablero

En la raíz, con Python 3.12 y un entorno virtual nuevo, ejecute lo siguiente.

~~~sh
python -m pip install -r requirements.txt
python -m streamlit run tablero/app.py
~~~

Abra http://localhost:8501. Las dependencias de raíz y tablero son idénticas. Para regenerar las estimaciones use un entorno aparte con replicacion.txt y REPLICACION.md. El tablero consulta datos/paneles y salidas_referencia de forma explícita. Los resultados calculados en salidas no sustituyen la edición pública automáticamente.

## Publicar en Streamlit Community Cloud

El paquete contiene la actualización completa para la rama main del [repositorio](https://github.com/duvanfernandokh/semaforo-licenciaturas). Se comparó con el commit 8265aec70efbc58312edeb6411a6ed2df298b8e9. No incluye credenciales. Revise los tres PDF antes de hacerlos públicos. La exportación de Word omite comentarios y puede cambiar saltos de página.

### 1. Actualizar GitHub desde Windows

Necesita Git y permiso de escritura. Guarde Licenciaturas_Externado.zip en una carpeta vacía, abra PowerShell allí y ejecute el bloque. El control de versión evita sobrescribir novedades que se hayan incorporado después de esta entrega.

~~~powershell
Expand-Archive -LiteralPath .\Licenciaturas_Externado.zip -DestinationPath .\entrega
git clone --branch main https://github.com/duvanfernandokh/semaforo-licenciaturas.git
Set-Location .\semaforo-licenciaturas
if ((git rev-parse HEAD) -ne "8265aec70efbc58312edeb6411a6ed2df298b8e9") { throw "La rama cambió. Compare los archivos antes de integrar la entrega." }
Get-ChildItem -LiteralPath ..\entrega -Force | Copy-Item -Destination . -Recurse -Force
git add --all
git diff --cached --stat
~~~

Confirme que aparecen tablero/app.py, tablero/modelo.py, tablero/colombia.json, .streamlit/config.toml, los dos requirements.txt, documentos y descargas/sumas_verificacion.csv. Si el cambio es correcto, publique con su cuenta de GitHub.

~~~powershell
git commit -m "Amplía el tablero de licenciaturas y publica los recursos del estudio"
git push origin main
~~~

Si main exige revisión, cree una rama con git switch -c tablero-publico, publique con git push -u origin tablero-publico y fusione la solicitud de cambios desde GitHub. No fuerce la actualización de main.

### 2. Crear la aplicación

1. Ingrese en [Streamlit Community Cloud](https://share.streamlit.io/) y conecte la cuenta de GitHub con acceso al repositorio. Si ya hay un despliegue de esta rama y archivo, consulte sus registros después del push y evite duplicarlo.
2. Seleccione **Create app** y la opción de desplegar desde GitHub. Use estos valores.

| Campo | Valor |
|---|---|
| Repository | duvanfernandokh/semaforo-licenciaturas |
| Branch | main |
| Main file path | tablero/app.py |
| Advanced settings → Python | 3.12 |
| Secrets | Vacío |
| App URL | Deje el valor automático o elija un subdominio disponible |

3. Pulse **Deploy** y espere a que termine la instalación. En la configuración de uso compartido confirme el acceso público. Copie la URL asignada por Streamlit.
4. En una ventana privada sin sesión, abra el enlace. Verifique Inicio, el mapa de licenciaturas de 2023, las 42 filas de la serie de oferta sin filtros, el cambio del semáforo y las descargas CSV, XLSX y PDF. Si aparece una pantalla de acceso, revise la visibilidad. El estado del servidor por sí solo no demuestra que todas las vistas funcionen.
5. Tras verificar el enlace puede añadirlo al campo Website del repositorio.

[Guía de despliegue](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy) · [Visibilidad](https://docs.streamlit.io/deploy/streamlit-community-cloud/share-your-app)

## Lectura y cobertura

- Los filtros laterales se conservan entre vistas. Vacío significa todas las categorías. El mapa usa un grupo y un periodo dentro de la selección. La opción Campos CINE dirige al universo ampliado en Explorador. Las series históricas nacionales no permiten filtros individuales.
- Las tablas por programa y los resúmenes tienen botones propios. Para tablas grandes active Preparar Excel. El XLSX lleva diccionario. El CSV mantiene una única tabla. Los archivos de Repositorio son completos.
- Las estimaciones de referencia se consultan sin reestimación. La ec. 1 omite 2014. La ec. 6 por etapas omite 2015–16. La especificación anual de pares usa 2016. Los valores p wild solo se muestran donde el archivo los proporciona. Los modelos no sustentan una atribución causal pura.
- La geometría es una simplificación de [Natural Earth, Admin 1, escala 1:10m](https://naturalearth.s3.amazonaws.com/10m_cultural/ne_10m_admin_1_states_provinces.zip), de dominio público. Los valores son exclusivamente los del proyecto. Las 33 unidades incluyen Bogotá. PDET se define según codigo/consolidar_bases.py. La pertenencia departamental no determina elegibilidad municipal.
- El tablero conserva las decisiones del procesamiento original, incluidos ceros de cotizantes sin enlace en el panel. Los años históricos agregados no sustituyen cortes OLE por programa.

## Importar actualizaciones

Cargar CSV admite UTF-8 con separador coma o punto y coma y punto decimal. No incluya datos personales. Tamaño máximo 35 MB. Se valida el archivo en memoria y se visualiza por separado. No se modifica la edición de referencia. Los filtros de categorías se conservan y el control temporal del archivo admite años posteriores.

Cada fila representa un programa y un periodo. Los campos comunes son codigo_programa, codigo_ies, grupo, lic, familia, depto_prog_arm, pdet_oferta y graduados. Oferta requiere además anio y matriculados. Inserción requiere cohorte, cotizantes, tasa e ibc_medio. La tasa se expresa como razón. Con cero cotizantes se acepta IBC vacío. Use las plantillas de la vista para ver los encabezados y los nombres departamentales. Los campos de modalidad, exposición, acreditación y distribución de ingresos son opcionales. La acreditación previa a 2021 se rechaza. No se regeneran ecuaciones con archivos alternativos.

## Pruebas

~~~sh
python tests/calculos.py
python tests/smoke.py
python tests/controles.py
~~~

Las pruebas comparan las series con A1 y A6, comprueban señales originales y sensibilidad, validan esquema y descargas, recorren secciones y comprueban indicadores y modelos. SHA256.csv registra los archivos de esta distribución, excluyendo el propio manifiesto. descargas/sumas_verificacion.csv identifica los insumos fuente de la replicación, disponibles por separado.

## Diseño editorial

La navegación reproduce la estructura en bloques de la referencia visual suministrada. Los verdes #00522c, #4d7b19 y #78b92f se tomaron de la [hoja de estilos del portal del Externado](https://pattern-lab-externado-prod.web.app/css/style.css?ver=2.66.2). El fondo marfil y los matices claros son ajustes editoriales. Esta es una aplicación académica del autor. No es un portal oficial de la Universidad.

En documentos se incluye la Figura 2 extraída del documento original y las vistas del semáforo con los umbrales de 5 puntos y 0,25 SMMLV. Las imágenes son estáticas y mantienen la clasificación de referencia.
