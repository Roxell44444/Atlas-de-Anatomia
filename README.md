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
- Veinticinco fichas anatómicas profundas iniciales: corazón, ambos fémures, ambos riñones, piel, sangre, ganglios linfáticos, tiroides, hipófisis, suprarrenales, intestino delgado, hígado, páncreas, vesícula biliar, sistema reproductor, testículos, útero, ovarios, vagina, clítoris y articulación de la cadera. Están redactadas como paráfrasis en español, con fuente CC BY 4.0 y atribución específica en cada una.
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

Los nombres y la indexación de las 263 entradas están disponibles sin conexión. Las 116 entradas añadidas son informativas, no aparecen como mallas del modelo y mantienen la ficha ampliada en estado pendiente. La información profunda aún no está completada para todas las estructuras: las fichas sin contenido ampliado se identifican de forma explícita y no se rellenan con afirmaciones genéricas.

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

Se incorporó un registro verificable de tres fuentes externas en `data/third_party_anatomy_sources.json` y su análisis en `docs/LICENCIAS_Y_MODELOS_3D_EXTERNOS.md`:

- Z-Anatomy / BodyParts3D: 3.478 estructuras masculinas, 13 GLB por sistema, CC BY-SA 4.0.
- HuBMAP / Human Reference Atlas: 264 estructuras del tronco femenino, siete GLB por sistema, CC BY 4.0. No es un cuerpo femenino completo.
- VOXEL-MAN / Visible Human Male: 232 objetos de torso, CC BY 4.0; la fuente original es un volumen TIFF etiquetado, no una malla lista para importar.

El selector del visor permite elegir el modelo base, Z-Anatomy masculino o HuBMAP femenino. Los catálogos externos se pueden buscar y filtrar por sistema; cada estructura enlaza con el nombre del nodo 3D del modelo de origen. Los paquetes completos están incluidos en la instalación y se extraen localmente. El visor conserva los materiales originales de estos atlas y centra automáticamente el modelo.

Los paquetes completos están publicados también en la rama `atlas-model-assets` y se incluyen dentro de la APK para funcionamiento offline:
- Z-Anatomy masculino: 3.478 estructuras, 13 GLB por sistema, paquete ZIP de aproximadamente 88,9 MB, CC BY-SA 4.0.
- HuBMAP femenino: 264 estructuras, siete GLB por sistema, paquete ZIP de aproximadamente 26,3 MB, CC BY 4.0.

Los paquetes se extraen localmente a `user://external_atlases/`; la primera selección y los usos posteriores no dependen de conexión. Cada paquete conserva sus avisos de licencia y atribución. Las fuentes no se fusionan ni se relicencian como una sola obra.

VOXEL-MAN sigue pendiente: sus 232 objetos proceden de un volumen Visible Human etiquetado y requieren extracción de superficies y validación espacial antes de incorporarse al visor.


## Estado y límites actuales

- El proyecto Godot y su interfaz inicial ya están en el repositorio.
- Los modelos base masculino y femenino y los paquetes externos completos Z-Anatomy y HuBMAP se incluyen en la APK. La aplicación extrae cada paquete de forma local al seleccionarlo por primera vez.
- La prueba de CI confirmó 128 estructuras seleccionables del modelo base masculino y 133 del femenino, además de la correspondencia de los 3.478 nodos Z-Anatomy y los 264 nodos HuBMAP con geometría 3D.
- La prueba offline comprueba que los ZIP integrados existan en `res://`, que contengan todos los GLB requeridos y sus licencias, y que Godot pueda reconstruir las escenas sin solicitar archivos por internet.
- APK Android de depuración generada y validada por CI el 26 de noviembre de 2026: ejecución [45896481734](https://github.com/Roxell44444/Atlas-de-Anatomia/actions/runs/45896481734), artefacto `atlas-anatomia-android-debug`, APK de aproximadamente 90 MB. El artefacto temporal se conserva durante 14 días.
- Hay 25 fichas profundas con fuente y atribución CC BY 4.0. Las demás entradas del índice continúan pendientes de documentación anatómica profunda.
- VOXEL-MAN aún no está integrado: sus 232 objetos están disponibles como volumen etiquetado y requieren conversión a superficies, asignación anatómica y validación antes de incorporarse. El paquete previo de 20 STL óseos es solo piloto.
- La interfaz está orientada a móvil y el proyecto configura orientación vertical. Todavía falta validar gestos, calidad visual, navegación táctil y rendimiento en un teléfono Android físico. El tutor local funciona sin red sobre los índices y fichas incorporados; Gemini no está conectado y requerirá backend y conexión.

## Regla de calidad

No se marca una función como completada hasta que exista código en el repositorio, importación o prueba reproducible y evidencia de ejecución. La aplicación es educativa: no diagnostica ni sustituye una evaluación profesional.
