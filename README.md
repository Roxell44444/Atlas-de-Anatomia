# ATLAS DE ANATOMÍA

Atlas anatómico educativo e interactivo, Android primero, desarrollado con Godot 4.7.2. Versión de trabajo: **0.1.0-dev**.

## Base de aplicación incorporada

- Proyecto Godot real: `project.godot`, escena principal y scripts GDScript.
- Interfaz en español rediseñada para móvil vertical: navegación en una sola columna, tarjetas claras, controles táctiles amplios, selector masculino/femenino y búsqueda visible.
- Identidad visual propia: icono vectorial principal y capas adaptativas de Android (fondo, primer plano y monocromo), generadas a PNG de alta resolución durante CI.
- Visor 3D con giro de 360°, inclinación, zoom, selección táctil y resaltado. Permite ocultar o aislar una estructura, restaurar la visibilidad previa y ajustar su transparencia.
- Exploración guiada por profundidad con pasos de piel, tejido subcutáneo, músculos, esqueleto, órganos, vasos y nervios. El paso subcutáneo se identifica expresamente como no disponible cuando la fuente no proporciona una malla independiente; no se inventa geometría.
- Materiales diferenciados por piel, huesos, músculos, órganos (tinte por órgano cuando la clave lo permite), vasos y nervios. La piel se muestra por defecto y los sistemas profundos se activan como capas. Es una paleta anatómica base, no texturas fotográficas ni una sustitución de modelos médicos especializados.
- Filtros por sistema y controles de visibilidad de piel, esqueleto, músculos, órganos, vasos y nervios.
- Índice local con 263 entradas: 147 entradas originales de Open Anatomy 3D y 116 entradas informativas adicionales sin malla 3D, con nombres en español e inglés, claves estables y cobertura organizada en 13 categorías de sistemas.
- Panel de ficha y guardado local de modo/selección.
- 262 fichas anatómicas profundas en español: 249 fichas previas más 13 nuevas sobre epidermis, dermis, folículos pilosos, uñas, glándulas sebáceas y sudoríparas, plasma, eritrocitos, leucocitos, plaquetas, médula ósea roja y tejido hematopoyético. Cada ficha conserva fuente, edición, licencia CC BY 4.0 y atribución específica. De las 116 entradas informativas sin malla 3D independiente, las 116 ya tienen ficha educativa profunda; queda pendiente una ficha de una entrada del catálogo base.
- Tutor anatómico local que busca en los índices y consulta las fichas profundas guardadas en el dispositivo. No necesita internet para ese contenido. La generación de respuestas con Gemini sigue siendo una función online opcional.
- Dedicatoria en Información: “para amorcito de parte de motito que te ama mucho”.

## Modelos 3D y licencias

La fuente seleccionada es **Open Anatomy 3D 0.1.0**. Sus modelos GLB se descargan durante CI, se verifican mediante tamaño y Git blob SHA-1 upstream, se decodifican para eliminar dependencias de `EXT_meshopt_compression` y se incluyen en la exportación Android.

- Modelo masculino y femenino: CC BY 4.0.
- Código de la fuente: MIT.
- Fuentes de los modelos: BodyParts3D © DBCLS (CC BY 4.0); órganos femeninos del Human Reference Atlas / HuBMAP (CC BY 4.0); superficie corporal femenina MakeHuman (CC0).
- Atribución y limitaciones: `docs/ATTRIBUTION_OPEN_ANATOMY_3D.md`.
- Manifiesto y hashes: `data/open_anatomy_3d_manifest.json`.
- Catálogo original: `data/open_anatomy_3d_catalog.json`.
- Catálogo localizado: `data/anatomy_catalog_es.json`.

La fuente declara 147 entradas; 12 son puntos de referencia articulares y no mallas. Declara 140 estructuras en el modelo masculino y 145 en el femenino. No representa por sí sola todos los órganos ni todos los sistemas del cuerpo.

## Contenido anatómico educativo

Las veinticinco fichas iniciales usan capítulos específicos de *Douglas College Human Anatomy and Physiology I (1st ed.)* y *II (1st ed.)*, que declaran CC BY 4.0. Cada ficha conserva URL del capítulo y la atribución digital obligatoria “Download for free at…”. Se redactaron como paráfrasis originales en español, sin reutilizar figuras; `docs/ATTRIBUTION_EDUCATIONAL_DATA.md` explica las licencias y sus límites.

Los nombres y la indexación de las 263 entradas están disponibles sin conexión. Las 116 entradas añadidas son informativas y no aparecen como mallas del modelo. Las 116 ya tienen ficha educativa profunda; queda pendiente una ficha de una entrada del catálogo base. La información pendiente se identifica explícitamente y no se rellena con afirmaciones genéricas.

## Compilación Android

El flujo `.github/workflows/android-build.yml` realiza estos pasos:

1. Valida el catálogo local, los sistemas y las fichas con sus licencias.
2. Descarga, verifica y prepara los modelos externos Z-Anatomy y HuBMAP; simplifica su geometría para móviles y crea paquetes ZIP independientes.
3. Publica los paquetes externos en la rama `atlas-model-assets`, sin mezclarlos con el código ni con las licencias de otras fuentes.
4. Descarga y verifica los modelos base masculino y femenino.
5. Importa los recursos con Godot 4.7.2 y valida los nodos anatómicos y sus mallas.
6. Prueba la descarga de ambos paquetes, la extracción ZIP y la reconstrucción GLTF en tiempo de ejecución.
7. Retira los paquetes externos del APK de instalación y vuelve a importar solo los recursos base.
8. Exporta la APK Android de depuración y la publica como artefacto.

La instalación Android incluye los paquetes completos de Z-Anatomy y HuBMAP dentro de la APK, junto con sus licencias y avisos. En el primer uso de cada atlas, la aplicación extrae localmente sus GLB optimizados a user://external_atlases/; después los carga desde el almacenamiento privado. La selección inicial de estos atlas no requiere conexión ni descarga. La APK será considerablemente más grande para priorizar el funcionamiento offline.

## Atlas externos y licencias independientes

Se incorporó un registro verificable de siete fuentes externas en `data/third_party_anatomy_sources.json` y su análisis en `docs/LICENCIAS_Y_MODELOS_3D_EXTERNOS.md`:

- Z-Anatomy / BodyParts3D: 3.478 estructuras masculinas, 13 GLB por sistema, CC BY-SA 4.0.
- HuBMAP / Human Reference Atlas: 264 estructuras del tronco femenino, siete GLB por sistema, CC BY 4.0. No es un cuerpo femenino completo.
- VOXEL-MAN / Visible Human Male: 232 objetos de torso, CC BY 4.0; la fuente original es un volumen TIFF etiquetado, no una malla lista para importar.
- BoneHub / Visible Human Female: fuente CC BY 4.0 con 143 huesos individuales derivados de CT. La rama `visible-human-female-bones` prepara un GLB con cada hueso como nodo seleccionable y un ZIP offline independiente. No incluye tejidos blandos y documenta las ausencias de la fuente.
- BoneHub / Visible Human Male: fuente CC BY 4.0 con 142 huesos individuales derivados de CT; cada hueso tendrá su propio nodo seleccionable en un paquete offline separado.
- HuBMAP / Human Reference Atlas Female v1.5: atlas femenino con 866 mallas nombradas y verificadas frente al GLB de referencia; licencia CC BY 4.0. Veintidós registros fuente sin nombre/ID se excluyen expresamente.
- Visible Human Female / Andreassen et al.: 76 músculos de cadera, muslo y pierna, CC BY 4.0. Se extraen de dos chunks publicados con hashes fijados y se convierten en un GLB de 76 nodos. Esta referencia muscular permanece separada: no está registrada al esqueleto BoneHub ni al HRA v1.2.

El selector del visor permite elegir el modelo base, Z-Anatomy masculino, HuBMAP femenino, HRA v1.2 de ambos sexos y, en la rama de integración, cuatro atlas adicionales: 142 huesos masculinos BoneHub, 143 huesos femeninos BoneHub, 76 músculos femeninos del miembro inferior y 866 mallas femeninas HuBMAP/HRA v1.5. Los catálogos externos se pueden buscar y filtrar por sistema; cada estructura enlaza con el nombre del nodo 3D del modelo de origen. La rama de integración prepara los paquetes offline; se incorporarán a la APK solo tras superar las pruebas Android. El visor conserva los materiales originales de estos atlas y centra automáticamente el modelo.

Los paquetes completos están publicados también en la rama `atlas-model-assets` y se incluyen dentro de la APK para funcionamiento offline:
- Z-Anatomy masculino: 3.478 estructuras, 13 GLB por sistema, paquete ZIP de aproximadamente 88,9 MB, CC BY-SA 4.0.
- HuBMAP femenino: 264 estructuras, siete GLB por sistema, paquete ZIP de aproximadamente 26,3 MB, CC BY 4.0.

Los paquetes se extraen localmente a `user://external_atlases/`; la primera selección y los usos posteriores no dependen de conexión. Cada paquete conserva sus avisos de licencia y atribución. Las fuentes no se fusionan ni se relicencian como una sola obra.

VOXEL-MAN sigue pendiente: sus 232 objetos proceden de un volumen Visible Human etiquetado y requieren extracción de superficies y validación espacial antes de incorporarse al visor.


## Última compilación Android validada

- Ejecución de GitHub Actions: [#46292120548](https://github.com/Roxell44444/Atlas-de-Anatomia/actions/runs/46292120548), resultado **success**.
- En la APK anterior de `main`, la validación confirmó que los cuatro paquetes externos originales estaban empaquetados físicamente y se reconstruían sin conexión. Los cuatro atlas nuevos descritos arriba están pendientes de la nueva validación CI.
- Z-Anatomy masculino: 3.478 estructuras, 13 GLB, 88.951.779 bytes.
- HRA femenino anterior: 264 estructuras, 7 GLB, 26.262.344 bytes.
- HRA CCF v1.2 masculino: 627 estructuras, 2 GLB, 87.600.783 bytes.
- HRA CCF v1.2 femenino: 569 estructuras, 4 GLB, 88.565.014 bytes.
- Total comprobado: 26 modelos GLB y 291.379.920 bytes de atlas externos dentro del APK. El APK de depuración exportado mide 1.285.733.533 bytes.
- El índice UBERON offline contiene 15.047 términos y 2.311 correspondencias enriquecidas con definiciones/relaciones jerárquicas validadas.
- Artefacto de CI: `atlas-anatomia-android-debug`. Es una compilación de depuración validada por el flujo automatizado; todavía requiere instalación y prueba funcional en un teléfono Android real.

## Ampliación anatómica A/B en curso

### Modelos y selección 3D

- Se mantiene el modelo corporal base masculino y femenino de Open Anatomy 3D.
- Z-Anatomy permanece como atlas masculino independiente, CC BY-SA 4.0.
- HuBMAP/HRA v1.5 femenino anterior permanece como conjunto independiente de órganos de referencia, CC BY 4.0; no representa un cuerpo femenino completo.
- Se incorpora una segunda opción de referencia HRA CCF v1.2 masculina y otra femenina, basadas en la biblioteca oficial 3D Reference Object Library y su tabla ASCT+B 3D Models Mapping v1.2 (DOI 10.48539/HBM858.DNFV.736), ambas CC BY 4.0.
- La compilación validada genera un paquete masculino HRA v1.2 con 627 estructuras seleccionables en 2 GLB y un paquete femenino con 569 estructuras en 4 GLB. Se prefiere el cuerpo unificado cuando contiene el nodo anatómico, evitando duplicar superficies con los GLB individuales; estos se usan como respaldo cuando corresponde.
- El visor dispone de capas independientes para cardiovascular, respiratorio, digestivo, urinario, reproductor y endocrino, además de piel, huesos, músculos, órganos, vasos, sistema linfático, nervios y sentidos.
- La nomenclatura española se resuelve contra TA2 cuando hay equivalencia comprobable; el resto conserva su etiqueta original y no se presenta como traducción verificada. La atribución de TA2 CC BY-SA 4.0 se mantiene separada de la licencia CC BY 4.0 de los modelos HRA.
- La compilación incorpora un índice UBERON offline con 15.047 términos y 2.311 estructuras enriquecidas; conserva identificadores, definiciones y relaciones jerárquicas de la ontología.
- El registro de HRA v1.2 identifica 78 modelos originales (41 femeninos y 37 masculinos). La tabla de mapeo tiene 2.058 filas de origen; la cantidad final de estructuras seleccionables se calcula después de comprobar cada nodo y su malla, y no debe equipararse automáticamente al número de filas.
- Se excluyen los modelos cerebrales de Allen Institute porque sus metadatos de objeto indican condiciones distintas a CC BY 4.0.
- Los atlas se mantienen en espacios de coordenadas separados. No se superponen ni se combinan geometrías de fuentes distintas sin una validación independiente de ejes, unidades, orientación, escala y registro anatómico.
- El visor aplica una paleta anatómica cuando una malla carece de material o trae un material prácticamente blanco. Conserva materiales originales útiles y texturas; la paleta no se anuncia como textura fotográfica ni como sustituto de una revisión anatómica.

### Nomenclatura y fichas

- `data/ta2_spanish_terms.json` contiene 7.298 términos de Terminologia Anatomica 2 con identificador, inglés, latín y español. La nomenclatura TA2 se distribuye bajo CC BY-SA 4.0 y conserva su atribución separada.
- Los catálogos externos usan TA2 solo cuando hay una equivalencia exacta; si no existe, muestran el término latino o inglés de origen y marcan la traducción española como pendiente.
- La construcción UBERON genera un índice offline de definiciones originales en inglés, identificadores y relaciones jerárquicas, con licencia CC BY 3.0. Estas relaciones ontológicas no se presentan como inserciones, irrigación o inervación.
- La ficha externa muestra la fuente, nombre del nodo, identificador ontológico y datos del mapeo oficial cuando están disponibles.
- El catálogo local mantiene 263 entradas y 262 fichas anatómicas profundas con fuente y atribución. Solo queda pendiente una ficha: músculos del suelo pélvico, que requiere una fuente detallada compatible con la licencia del proyecto. Las 116 entradas informativas añadidas ya tienen ficha, pero no por ello adquieren geometría 3D. La nomenclatura, el índice ontológico y una malla 3D no equivalen por sí solos a una ficha anatómica completa.

### Distribución sin conexión

La instalación Android validada previamente incluye cuatro paquetes offline separados: Z-Anatomy masculino, HRA/HuBMAP femenino anterior, HRA CCF v1.2 masculino y HRA CCF v1.2 femenino. La rama `visible-human-female-bones` incorpora la compilación y la prueba del quinto paquete, con 143 huesos femeninos; todavía no debe anunciarse como parte de una APK hasta que finalice la CI. Cada paquete conserva su licencia, avisos, y, cuando corresponda, la tabla de mapeo ASCT+B. La primera extracción y la carga posterior se realizan desde el almacenamiento privado, sin descargar modelos desde internet.

## Estado y límites actuales

- El proyecto Godot y su interfaz inicial ya están en el repositorio.
- Los modelos base masculino y femenino y los paquetes externos Z-Anatomy, HuBMAP y HRA CCF v1.2 para ambos sexos se incluyen en la APK validada anteriormente. Los paquetes nuevos BoneHub (142 huesos masculinos y 143 femeninos), Visible Human Female Muscles (76 músculos) y HuBMAP/HRA v1.5 Female (866 mallas nombradas) están en la rama de integración y pendientes de CI. La aplicación extrae cada paquete de forma local al seleccionarlo por primera vez.
- La prueba de CI confirmó 128 estructuras seleccionables del modelo base masculino y 133 del femenino, además de la correspondencia de los 3.478 nodos Z-Anatomy y los 264 nodos HuBMAP con geometría 3D. La nueva rama añade validación reproducible de cuatro atlas: 142 huesos masculinos, 143 femeninos, 76 músculos femeninos y 866 estructuras femeninas HRA v1.5; todos siguen pendientes de CI.
- La prueba offline comprueba que los ZIP integrados existan en `res://`, que contengan todos los GLB requeridos y sus licencias, y que Godot pueda reconstruir las escenas sin solicitar archivos por internet.
- APK Android de depuración generada y validada por CI el 26 de noviembre de 2026: ejecución [45896481734](https://github.com/Roxell44444/Atlas-de-Anatomia/actions/runs/45896481734), artefacto `atlas-anatomia-android-debug`, APK de aproximadamente 90 MB. El artefacto temporal se conserva durante 14 días.
- Hay 249 fichas profundas con fuente y atribución: 25 iniciales, 19 de la ampliación general y las ampliaciones cardiovasculares, urinarias, endocrinas, linfáticas, reproductivas, nerviosas, esqueléticas, respiratorias, digestivas, musculares y sensoriales. Las 14 entradas del catálogo sin ficha profunda permanecen pendientes. En el sistema muscular tienen ficha 50 de 51 entradas; el suelo pélvico continúa pendiente de una fuente compatible. Los términos de nomenclatura y ontología no se cuentan como fichas completas.
- VOXEL-MAN aún no está integrado: sus 232 objetos están disponibles como volumen etiquetado y requieren conversión a superficies, asignación anatómica y validación antes de incorporarse. El paquete previo de 20 STL óseos es solo piloto.
- La interfaz está orientada a móvil y el proyecto configura orientación vertical. Todavía falta validar gestos, calidad visual, navegación táctil y rendimiento en un teléfono Android físico. El tutor local funciona sin red sobre los índices y fichas incorporados; Gemini no está conectado y requerirá backend y conexión.

## Regla de calidad

No se marca una función como completada hasta que exista código en el repositorio, importación o prueba reproducible y evidencia de ejecución. La aplicación es educativa: no diagnostica ni sustituye una evaluación profesional.


## Correspondencia entre fichas y modelos 3D

El proceso de CI genera `data/anatomy_mesh_crosswalk.json`. Este índice relaciona cada clave del catálogo local, por sexo, con nodos concretos de malla de Z-Anatomy, HRA femenino y HRA v1.2 masculino/femenino. Se aceptan identificadores UBERON coincidentes o nombres ingleses/latinos exactos; la lateralidad y el sexo deben concordar. El panel de cada ficha muestra enlaces para abrir una malla alternativa verificada en el atlas correspondiente. Las entradas sin correspondencia inequívoca permanecen pendientes: no reciben geometría inventada ni se mezclan sistemas de coordenadas de fuentes diferentes.
