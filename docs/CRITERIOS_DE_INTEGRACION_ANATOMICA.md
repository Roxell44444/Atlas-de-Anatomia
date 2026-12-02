# Criterios de integración de anatomía 3D

## Objetivo

Aumentar la cobertura sin presentar geometrías de sujetos distintos como si fueran un único espécimen ni atribuir al cuerpo femenino geometrías masculinas transformadas sin indicarlo.

## Reglas obligatorias

1. Cada atlas conserva su identidad, sujeto de referencia, sexo documentado, licencia, atribución, revisión de origen y sistema de coordenadas.
2. No se fusionan mallas de atlas distintos por semejanza visual o por compartir nombres. Toda transformación espacial necesita puntos anatómicos de registro, validación de error y trazabilidad.
3. La geometría de una estructura sexualmente dimórfica debe proceder del sexo de referencia declarado o mostrarse explícitamente como referencia comparativa/adaptada.
4. Las estructuras compartidas entre sexos pueden reutilizarse solo cuando la fuente y la evidencia anatómica lo permitan; el origen de cada malla debe seguir visible.
5. No se crean geometrías ficticias para cubrir huecos. Los puntos de anclaje, conceptos de ontología y fichas informativas no cuentan como mallas seleccionables.
6. Cada estructura seleccionable debe tener una clave estable, nombre original, sistema, nodo de malla, archivo fuente, licencia y una prueba de carga.
7. Las estructuras compuestas o agrupadas se declaran como tales; no se presentan como huesos, músculos o partes independientes.
8. El modo sin conexión debe contener el paquete y sus avisos de licencia, y debe superar pruebas de extracción y carga sin red.

## Evaluación de atlas candidatos

### Female Atlas (HiMahendraBeniwal/female-atlas)

- Repositorio: https://github.com/HiMahendraBeniwal/female-atlas
- La documentación del proyecto declara 3.004 piezas seleccionables, 2.557 conceptos anatómicos y 16 sistemas.
- Su atribución declara que los órganos y estructuras reproductoras proceden de HuBMAP/HRA Female v1.5, mientras que el esqueleto, la musculatura y parte de la vasculatura proceden de BodyParts3D.
- BodyParts3D es una referencia adulta masculina; el proyecto describe adaptaciones morfológicas de sus mallas para construir una presentación femenina.
- Decisión: **no se incorpora como geometría canónica del modelo femenino en esta fase**. La transformación puede ser útil para una referencia docente compuesta, pero no equivale a geometría segmentada de una mujer y requiere validación anatómica independiente antes de utilizarse para afirmar diferencias sexuales correctas.
- Se conserva como candidato de investigación. No se descarta la posibilidad de ofrecerlo en el futuro como atlas compuesto independiente, con su procedencia y limitaciones visibles.

### Human-Atlas (slorksmo/Human-Atlas)

- Repositorio: https://github.com/slorksmo/Human-Atlas
- Su documentación distingue las fuentes masculina y femenina y reconoce que la referencia femenina tiene cobertura parcial de esqueleto y musculatura.
- La documentación también describe el uso de huesos procedentes del sujeto masculino para cubrir regiones ausentes en la referencia femenina, además de músculos de miembro inferior de una fuente femenina distinta.
- Decisión: no fusionar esas piezas con el cuerpo femenino principal. Podrían evaluarse como atlas compuesto independiente, pero las piezas prestadas deben conservar una etiqueta de procedencia inequívoca.

## Política de aceptación

Un candidato solo pasa a integración cuando se cumplen todas estas condiciones:

- Licencia compatible y atribución completa verificadas.
- Fuente y revisión fijadas (commit, versión, DOI o hash).
- Catálogo con identificadores únicos y nombres originales.
- Todas las entradas seleccionables apuntan a nodos que contienen geometría real.
- Sexo, sujeto y limitaciones están documentados.
- No hay mezcla espacial no validada.
- El modelo puede cargarse en Godot y en Android.
- El paquete offline incluye geometría y licencias.
- Las pruebas automáticas verifican recuentos, integridad y selección.

Este documento es una política de calidad: no sustituye la validación de las mallas ni afirma que la cobertura anatómica esté completa.
