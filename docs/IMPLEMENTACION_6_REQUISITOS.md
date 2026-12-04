# Plan de implementación verificable — ATLAS DE ANATOMÍA

Este documento convierte los seis requisitos funcionales en criterios de aceptación. No declara funciones implementadas hasta que exista código ejecutable y pruebas.

## Principios

- Android primero; motor objetivo Godot 4.x (versión exacta fijada al crear el proyecto).
- Coste de licencia e infraestructura: 0 USD para la primera versión.
- Datos anatómicos, modelos, traducciones, fichas, índices y evaluaciones se empaquetan localmente.
- Ninguna pantalla principal debe depender de CDN, API o conexión.
- Gemini es una función opcional en línea; nunca bloquea la consulta local.
- No inventar detalles ni completar campos anatómicos con texto genérico. Cada dato tendrá fuente, licencia, idioma y estado de revisión.
- Uso educativo, no diagnóstico.

## Los seis requisitos y su aceptación

### 1. Modelos masculino y femenino

- Selector persistente y visible de modelo masculino/femenino.
- Cada modo carga su propio GLB local, nunca una URL en tiempo de ejecución.
- El manifiesto registra tamaño, SHA-256, procedencia, licencia, versión, escala, orientación y estado de validación.
- Validar importación, materiales, normales, escala, orientación, jerarquía y rendimiento en Android.
- Mostrar límites conocidos de cada modelo. No inferir diferencias universales a partir de una malla promedio o de un espécimen individual.

**Aceptación:** ambos modelos se abren en modo avión en un dispositivo Android y el selector cambia entre ellos sin pérdida de estado ni errores.

### 2. Cobertura anatómica

El catálogo se organiza por sistemas y regiones, incluyendo como mínimo:

- Tegumentario.
- Esquelético y articulaciones.
- Muscular y tendones.
- Nervioso central y periférico.
- Cardiovascular: corazón, arterias, venas y microcirculación cuando existan datos licenciados.
- Linfático e inmunitario.
- Respiratorio.
- Digestivo y órganos accesorios.
- Urinario.
- Reproductor masculino y femenino.
- Endocrino.
- Órganos de los sentidos.
- Sangre y tejidos; histología y microanatomía.
- Embriología y desarrollo, vinculados a etapas y estructuras.

No se presentará como cobertura completa un recurso parcial. El catálogo distingue: `available_3d`, `available_info_only`, `planned` y `not_in_source`.

### 3. Selección individual en 3D

Cada estructura tendrá un identificador estable independiente del nombre traducido. El índice local enlaza identificador con nodos/mallas reales por modelo y con sus estructuras relacionadas.

- Toque/clic selecciona la malla; resalta sin ocultar el contexto.
- Lista y búsqueda permiten seleccionar también estructuras que no estén segmentadas como malla independiente.
- Filtros por sistema, región, lado, profundidad y modelo.
- Las estructuras agrupadas se declaran como agrupadas; no se simula selección individual donde la malla no lo permite.
- Se admiten selección, aislamiento, ocultar/mostrar, transparencia y centrar cámara.

**Aceptación:** prueba automatizada que comprueba que cada ID seleccionable apunta a una malla existente o está marcado explícitamente como ficha sin malla.

### 4. Fichas anatómicas profundas

Esquema de ficha versionado, con campos opcionales y aplicables según el tipo:

- Nombre español, término latino, sinónimos y término inglés.
- Definición, ubicación, región, lateralidad, relaciones y límites.
- Partes, subdivisiones, caras/superficies, bordes, ángulos, apófisis, forámenes, conductos, surcos y accidentes óseos.
- Origen, inserción, acción, inervación e irrigación para músculos.
- Origen, trayecto, ramas, territorio y relaciones para nervios y vasos.
- Función, estructura, drenaje, irrigación, inervación y relaciones para órganos.
- Articulaciones: superficies, cápsula, ligamentos, movimientos y estabilizadores.
- Histología: tejido, células, organización y microfotografías licenciadas.
- Embriología: origen, semanas/etapas, derivados y correlaciones.
- Bibliografía, licencia, fecha de revisión, revisor/estado y nivel de confianza.

No se rellenan campos irrelevantes con “N/A” ni se inventan medidas. Las medidas deben incluir fuente y referencia anatómica.

**Aceptación:** validación de esquema, enlaces internos válidos, referencias por afirmación y fichas de ejemplo revisadas antes de ampliar masivamente.

### 5. Funcionamiento sin internet

Recursos locales obligatorios:
- Modelos 3D y texturas.
- Catálogo, traducciones y fichas.
- Índices de selección, sistemas y relaciones.
- Imágenes y microfotografías con licencia.
- Cursos, glosario, cuestionarios y progreso.
- Ayuda, créditos y avisos educativos.

Persistencia local con migraciones de esquema. Búsqueda e índice disponibles sin red. El modo avión debe permitir explorar, seleccionar, consultar, buscar y estudiar.

La app solo consulta red si el usuario abre voluntariamente funciones en línea. Si no hay conexión, el tutor informa que no está disponible y conserva el resto de la app.

**Aceptación:** pruebas de instrumentación en modo avión después de instalación limpia; bloquear red y verificar navegación, selección, búsqueda, fichas y progreso.

### 6. Tutor anatómico contextual

- En línea: enviar a Gemini solo la pregunta, el ID/nombre seleccionado y el extracto local relevante; nunca enviar fotos ni datos personales por defecto.
- Incluir fuentes de las fichas locales en la respuesta.
- Distinguir hechos del catálogo, inferencias y dudas.
- Si no hay internet/API, ofrecer búsqueda local y explicación basada en fichas descargadas.
- No diagnosticar ni sustituir profesionales.
- La clave Gemini se guarda en backend/secretos, nunca en APK ni repositorio.

**Aceptación:** pruebas con estructura seleccionada, contexto correcto, citas locales, ausencia de secreto en APK, timeout y fallback sin conexión.

## Arquitectura de datos local

Cada estructura usa un registro equivalente a:

```json
{
  "id": "bone.femur",
  "system_id": "skeletal",
  "region_ids": ["lower_limb", "thigh"],
  "names": {
    "es": "Fémur",
    "la": "Femur",
    "en": "Femur"
  },
  "models": {
    "male": {"mesh_ids": [], "availability": "info_only"},
    "female": {"mesh_ids": [], "availability": "info_only"}
  },
  "content_ref": "entries/bone.femur.json",
  "relations": [],
  "sources": [],
  "review_status": "needs_review"
}
```

Los IDs no cambian al traducir. Las mallas se enlazan mediante IDs verificados, nunca por coincidencia aproximada de nombres durante la ejecución.

## Plan de trabajo en orden

1. Crear proyecto Godot real y fijar versión, renderer, estructura de carpetas y exportación Android.
2. Descargar los dos GLB desde la fuente licenciada, verificar hashes/tamaño y probar conversión si meshopt no es compatible.
3. Importar ambos modelos y construir selector de modo, visor, selección y filtros por sistema.
4. Crear índice de mallas y catálogo local traducido; detectar cobertura real y huecos.
5. Implementar fichas versionadas y búsqueda sin conexión.
6. Ampliar modelos/datos por sistema con fuentes abiertas y licencias verificadas; priorizar esqueleto, músculos, órganos, nervios y vasos.
7. Añadir histología, embriología, cursos y tutor contextual con fallback local.
8. Automatizar validación de datos, licencias, enlaces, importación y pruebas Android.
9. Generar APK candidata, probar en Android físico en modo avión y conectado, corregir fallos y publicar créditos.

## Estado verificado del proyecto — 4 de diciembre de 2026

Este estado distingue el contenido existente de la implementación validada en ejecución. No se considera una declaración de finalización global.

| Requisito | Estado | Evidencia / brecha |
|---|---|---|
| 1. Modelos masculino y femenino | Parcial | GLB base masculino y femenino declarados; 128 y 133 mallas seleccionables según catálogo. Los atlas externos están separados por espécimen/sexo. Falta validar importación y uso en Android físico. |
| 2. Cobertura anatómica | Parcial | 263 entradas en 13 sistemas y 263 fichas profundas. 116 entradas informativas no tienen malla propia. La base no equivale a anatomía completa. |
| 3. Selección individual 3D | Parcial | Se conserva un crosswalk local↔atlas externo y pruebas de nombre/nodo. Solo cuentan como seleccionables las mallas que superen validación de nodo y geometría. Hay regiones y estructuras todavía sin malla independiente. |
| 4. Fichas anatómicas profundas | Catálogo completo | 263/263 entradas tienen ficha con fuente y licencia. 262 fichas usan Douglas College CC BY 4.0; la ficha del suelo pélvico usa un estudio anatómico de *Journal of Anatomy* CC BY 4.0 (DOI 10.1111/joa.13968), con limitación explícita de que el estudio se basa en especímenes femeninos. |
| 5. Funcionamiento sin internet | Parcial / pendiente de CI | Hay paquetes ZIP independientes con manifiestos y avisos de licencia previstos para uso offline. La prueba de CI debe confirmar que todos los paquetes están dentro del proyecto/exportación y se extraen/cargan sin red. No hay todavía evidencia de prueba en Android físico en modo avión. |
| 6. Tutor y aprendizaje | Parcial | Existe búsqueda local y base de contenidos. El servicio Gemini y el tutor contextual conectado aún no están configurados; no se declara como función terminada. |

### Cobertura 3D externa registrada

- Z-Anatomy masculino: 3.478 estructuras catalogadas.
- HuBMAP/HRA femenino anterior: 264 estructuras catalogadas.
- HRA CCF v1.2: paquetes masculino y femenino con validación específica de descarga.
- Visible Human masculino: 142 huesos.
- Visible Human femenino: 143 huesos.
- Visible Human femenino: 76 músculos de miembro inferior.
- HuBMAP/HRA v1.5 femenino: 866 mallas nombradas.

Estos números pertenecen a atlas independientes. No se suman como si fueran un único cuerpo, ni demuestran que todas las piezas puedan superponerse o seleccionarse desde el modelo base. El conjunto femenino de músculos Visible Human solo cubre miembro inferior; no completa la musculatura femenina.

### Brechas estructurales conocidas

- El modelo base continúa en 128 mallas seleccionables masculinas y 133 femeninas; no representa individualmente todas las estructuras humanas.
- La musculatura femenina de tronco y miembros superiores sigue siendo una brecha relevante.
- Los atlas HRA son referencias independientes y no sustituyen automáticamente al cuerpo base ni completan todos los tejidos.
- VOXEL-MAN conserva 232 objetos etiquetados en volumen, pero no está integrado como atlas de superficies seleccionables.
- Histología, microfotografías y embriología por etapas no están completas.
- La app aún necesita pruebas de importación Godot, exportación APK y funcionamiento real en Android conectado y en modo avión.
- El tutor contextual local y la conexión opcional a Gemini necesitan implementación y validación adicional.

## Regla de finalización

Un requisito solo cambia a “completado” cuando existe implementación en el repositorio, prueba reproducible y evidencia de ejecución. La presencia de documentación, un catálogo o un modelo descargable por separado no basta.
