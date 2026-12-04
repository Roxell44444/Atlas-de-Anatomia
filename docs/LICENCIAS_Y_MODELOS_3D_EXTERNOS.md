# Modelos anatómicos externos: integración y licencias

## Fuentes que se incorporan

### 1. Z-Anatomy / BodyParts3D — atlas masculino

- Cobertura declarada en el manifiesto de la distribución: 3.478 estructuras en 13 GLB por sistema.
- Licencia de los recursos masculinos adaptados: CC BY-SA 4.0. Las mallas y los datos derivados deben conservar atribución y la misma licencia.
- Cadena de atribución: BodyParts3D (DBCLS) → Z-Anatomy → mallas adaptadas distribuidas por Anatria3D.
- No se incorpora ni copia el código de Anatria3D. Solo se descarga el conjunto de modelos y su manifiesto de atribución.
- Los modelos se mantienen separados por sistema y por fuente.

### 2. HuBMAP / Human Reference Atlas — atlas femenino de órganos

- El manifiesto consultado enumera 264 estructuras en siete grupos GLB.
- Licencia: CC BY 4.0.
- Cobertura: columna, abdomen, pelvis, mama, órganos y vasos de referencia. **No es un cuerpo femenino completo**; el modelo corporal femenino que ya existe en el proyecto no debe sustituirse por este tronco.
- Los recursos se mantienen separados de los GLB masculinos CC BY-SA 4.0. No se mezclan ni se relicencian como una sola obra.
- Fuente: https://humanatlas.io/3d-reference-library

### 3. VOXEL-MAN / Visible Human Male — SIO

- 232 objetos anatómicos etiquetados, desde cuello hasta muslos superiores.
- Licencia confirmada: CC BY 4.0.
- Descarga original: volumen de cortes TIFF (fotografía criogénica, CT y etiquetas de 16 bits), no una malla GLB lista para Godot.
- Para mostrarlo como mallas hay que extraer superficies de las etiquetas, simplificarlas con cuidado y validar la geometría. No se debe anunciar como integrado visualmente hasta completar ese proceso.
- DOI: https://doi.org/10.5281/zenodo.15882019
- Referencia y descripción técnica: https://www.virtual-body.org/segmented-internal-organs/

### 4. HuBMAP CCF — HRA 3D Reference Object Library v1.2

- Se ha registrado la biblioteca de modelos GLB v1.2 del repositorio oficial `hubmapconsortium/ccf-3d-reference-object-library`.
- El manifiesto local `data/hra_v12_assets_manifest.json` registra 78 archivos fuente: 41 asociados al conjunto femenino y 37 al masculino. Se comprueban el tamaño y el Git blob SHA-1 de cada archivo antes de convertirlo.
- La tabla oficial `ASCT-B_3D_Models_Mapping.csv` v1.2 tiene 2.058 filas de origen, enlaza etiquetas anatómicas, nombres de nodo, identificadores ontológicos y archivos GLB, y declara CC BY 4.0. DOI: https://doi.org/10.48539/HBM858.DNFV.736.
- Los catálogos finales solo incluyen las filas cuyo GLB está disponible y cuyo nodo correspondiente tiene geometría comprobable. Por ello, 2.058 filas de mapeo no significa 2.058 estructuras seleccionables.
- Se excluyen `Allen_F_Brain` y `Allen_M_Brain`: la documentación de esos modelos especifica términos de uso de Allen Institute distintos de la licencia CC BY 4.0 de los demás activos incluidos.
- Los paquetes HRA v1.2 conservan el archivo LICENSE del repositorio de modelos, la atribución NOTICE y la tabla de mapeo ASCT+B utilizada.
- Los modelos unificados y los modelos de órganos individuales se mantienen dentro de su propia opción HRA v1.2. No se fusionan con Open Anatomy 3D ni con Z-Anatomy.

### 5. BoneHub — Visible Human Female, esqueleto por hueso

- Fuente: `BoneHub/visible-human-3d-models`, carpeta `visible_human_3d_models/CT/Mesh/02_Female`.
- 143 mallas STL individuales; licencia CC BY 4.0. DOI del conjunto: https://doi.org/10.57967/hf/10464. También debe citarse Andreassen et al. (2023), DOI https://doi.org/10.1038/s41597-022-01905-2.
- La compilación fija la revisión del dataset, verifica tamaño y SHA-256 disponibles, registra cada archivo fuente y genera un GLB con un nodo independiente por hueso. El ZIP preserva NOTICE, LICENSE y `SOURCE_MANIFEST.json`.
- Es un atlas esquelético femenino real derivado de CT. **No** es un cuerpo femenino completo ni contiene músculos, vasos, nervios u órganos blandos.
- Limitaciones publicadas: codo incompleto; falanges por dedo; cráneo con maxilar agrupados; sacro con cóccix; esternón indiviso; hioides, otros sesamoideos y cartílagos costales ausentes. Se muestran en la ficha de cada malla.
- Se mantiene como atlas independiente de HRA y Open Anatomy porque los sujetos, coordenadas y cobertura no son iguales. No se superpone hasta realizar un registro espacial independiente.

### 6. BoneHub — Visible Human Male, 142 huesos individuales

- Fuente: `BoneHub/visible-human-3d-models`, carpeta `visible_human_3d_models/CT/Mesh/01_Male`.
- 142 mallas STL individuales derivadas de CT; licencia CC BY 4.0. DOI del conjunto: https://doi.org/10.57967/hf/10464. También se cita Andreassen et al. (2023), DOI https://doi.org/10.1038/s41597-022-01905-2.
- Se mantiene un nodo por hueso, con revisión fuente, hashes, atribución y licencia en el ZIP. Se conserva como atlas independiente de Z-Anatomy/HRA.
- Limitaciones documentadas: codo incompleto, falanges agrupadas, cráneo con maxilar, sacro con cóccix, esternón indiviso, hioides, otros sesamoideos y cartílagos costales ausentes.

### 7. Visible Human Female — 76 músculos de cadera y miembro inferior

- Publicación primaria: Andreassen et al. (2023), *Three Dimensional Lower Extremity Musculoskeletal Geometry of the Visible Human Female and Male*, Scientific Data 10, 34. DOI: https://doi.org/10.1038/s41597-022-01905-2. Licencia CC BY 4.0.
- Se distribuyen 76 geometrías femeninas de músculos individuales de cadera, muslo y pierna, extraídas de los chunks `female-13.bin` y `female-14.bin` del atlas derivado Human-Atlas. La revisión, manifiesto y hashes se fijan en el script de compilación.
- Se conservan 76 nodos independientes para selección. No se reutiliza el código de la aplicación Human-Atlas.
- La fuente derivada documenta que estas mallas se registraron con transformaciones de escala, rotación y traslación sobre otro modelo femenino HRA v1.10. Por eso se mantienen como atlas independiente. No se afirman coincidencias espaciales con el esqueleto BoneHub ni con HRA v1.2.
- Cobertura limitada: no incluye musculatura del miembro superior, tronco ni cuello. No debe mostrarse como musculatura femenina completa.

### 8. HuBMAP / Human Reference Atlas Female v1.5 — 866 mallas nombradas

- Geometría de referencia: HuBMAP Consortium / Human Reference Atlas, `3D Reference Organ Set for Female v1.5`, united female GLB. DOI https://doi.org/10.48539/HBM352.BTSQ.586. Licencia CC BY 4.0.
- Se integra una versión optimizada y comprimida con Meshopt distribuida por Femora Atlas (repositorio `zer01dollars/female-body-atlas`, revisión `df09cbf3ef8b62dd9ec3d41571d03b86080b08f6`). Se conserva la atribución a HuBMAP/HRA; BodyParts3D/FMA se usa solo para enriquecer nombres, no se redistribuye geometría masculina.
- El catálogo fuente declara 888 registros: 866 tienen ID y nombre y se verifican uno a uno contra nodos GLB con malla; 22 sin ID/nombre se excluyen de selección y no se renombran artificialmente.
- Sistemas identificados en la fuente: esquelético, muscular, circulatorio, respiratorio, digestivo, urinario, reproductor, nervioso, linfático e integumentario. Las fichas locales se enlazan únicamente cuando la correspondencia anatómica exacta está validada.
- Se mantiene como atlas femenino independiente de HRA v1.2 y de los modelos Visible Human porque los releases y especímenes son distintos.

### Licencias de nomenclatura y ontología usadas por los catálogos

- **Terminologia Anatomica 2 (TA2.csv): CC BY-SA 4.0.** El proyecto incorpora 7.298 términos con identificador, inglés, latín y español en `data/ta2_spanish_terms.json`. La equivalencia española se asigna por coincidencia exacta con el inglés o latín del término fuente; cuando no se encuentra, el atlas conserva el nombre latino/inglés y marca la traducción como pendiente. Las traducciones TA2 mantienen su atribución/licencia separada y no cambian la licencia de las mallas HRA.
- **Uberon: CC BY 3.0.** El flujo de compilación genera un índice local de identificadores, definiciones originales en inglés y relaciones jerárquicas para las estructuras que se pueden asociar sin ambigüedad. No se presentan las relaciones `is_a` o relaciones ontológicas como inserciones musculares, irrigación o inervación.

## Regla de integración

Los tres atlas no comparten necesariamente origen, escala, orientación, anatomía de referencia ni cobertura. No se superponen en el mismo cuerpo hasta verificar:
1. ejes y unidades;
2. orientación anatómica y coordenadas;
3. escala y posición respecto al modelo base;
4. identidad y nombres de cada nodo;
5. correspondencia entre manifest y geometría;
6. selección táctil y colisiones;
7. rendimiento y memoria en Android.

Los modelos se mantienen como atlas separados, con selector visible. Z-Anatomy, HRA y Visible Human Female no se superponen ni se fusionan en un solo cuerpo porque su cobertura, origen, orientación y licencia son distintos. Cada uno conserva sus materiales y atribución.

## Distribución offline

Los paquetes preparados se publican en la rama `atlas-model-assets` del repositorio:
- `packs/z_anatomy_male.zip` — 88.951.779 bytes, Z-Anatomy, CC BY-SA 4.0.
- `packs/hubmap_hra_female.zip` — 26.262.344 bytes, Human Reference Atlas, CC BY 4.0.

La APK validada anteriormente integra cuatro paquetes de atlas anatómicos principales: Z-Anatomy masculino, HuBMAP/HRA femenino anterior, HRA CCF v1.2 masculino y HRA CCF v1.2 femenino. La rama de integración añade cuatro atlas independientes —142 huesos masculinos, 143 huesos femeninos, 76 músculos femeninos y 866 mallas HRA v1.5 femeninas—, que todavía deben superar CI antes de considerarse incluidos en una APK. La aplicación extrae los GLB preparados en `user://external_atlases/<atlas_id>/` al seleccionar cada atlas por primera vez y carga las escenas mediante `GLTFDocument`. La extracción y la carga posteriores no requieren internet. Cada ZIP conserva `NOTICE`, `LICENSE` y, para HRA v1.2, la tabla oficial ASCT+B usada para vincular estructuras y modelos.

## Estado

El registro de fuentes y licencias está en `data/third_party_anatomy_sources.json`. CI verifica los hashes de los archivos originales, convierte y simplifica las mallas y comprueba los nodos de los atlas incluidos. La rama `visible-human-female-bones` incorpora cuatro pipelines y sus pruebas para 142 huesos masculinos, 143 huesos femeninos, 76 músculos femeninos y 866 mallas HRA femeninas; la importación y el empaquetado Android todavía deben pasar CI antes de declararse completados. VOXEL-MAN está identificado y su licencia documentada, pero la extracción de superficies y la alineación espacial siguen pendientes.


## Correspondencia entre el catálogo local y los nodos 3D

La CI crea un cruce separado entre las claves locales y los nodos reales de cada atlas externo. Cada correspondencia conserva el atlas de origen, la clave externa, el nodo, el archivo GLB y la licencia de la malla. El cruce solo acepta identidad UBERON coincidente o etiqueta inglesa/latina exacta con lateralidad y sexo concordantes. No se transfiere una licencia entre atlas: Z-Anatomy conserva CC BY-SA 4.0 y los paquetes HuBMAP/HRA, BoneHub, Visible Human Female Muscles y HRA v1.5 Female conservan CC BY 4.0. Los sistemas de coordenadas permanecen separados.

En la ficha local, las mallas externas verificadas se ofrecen como enlaces para abrir el atlas que contiene el nodo correspondiente. Las estructuras que todavía no tengan una correspondencia inequívoca se identifican como pendientes de malla y no reciben geometría sintética.
