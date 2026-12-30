# Metodología

## Principio

Una respuesta jurídica no debería aceptarse porque suena bien. Debe poder mostrar su fuente, la cita exacta cuando afirma literalidad y el apoyo de cada afirmación relevante.

## Proceso

1. Se extraen identificadores BOE y referencias a artículos.
2. Se separan las afirmaciones de la respuesta por frases.
3. Se normalizan acentos, mayúsculas y puntuación.
4. Se comparan los términos sustantivos de cada afirmación con la fuente.
5. Se comprueba si los números de la respuesta aparecen en la fuente, en cifra o en letra («diez días» equivale a «10 días»).
   También si la afirmación niega lo que la frase más parecida de la fuente afirma, o al revés.
6. Se verifica si cada cita entre comillas existe literalmente.
7. Se clasifica cada afirmación como apoyada, a revisar o sin apoyo suficiente.

## Redacción vigente

La API devuelve todas las redacciones de cada artículo. Se usa la última publicada entre las que ya han entrado en vigor, y se descartan las notas editoriales del BOE. Si dos reformas se solapan, compruébalo en el BOE: la elección es automática.

## Qué artículo se compara

Con una norma entera, cada afirmación se contrasta con el artículo que ella misma cita, aunque otro se parezca más: así una cita equivocada queda a la vista. Si no cita ninguno, se usa el más parecido. Si el artículo citado no está en la norma, el resultado nunca es «apoyada».

Si la afirmación cita un artículo de otra ley, se comparará por error con el del mismo número: contrasta cada norma por separado.

## Umbrales iniciales

- **Apoyada:** cobertura textual igual o superior al 65 %, sin números ausentes y con la misma negación que la fuente.
- **Revisar:** cobertura entre el 35 % y el 65 %, negación distinta de la fuente o artículo citado que no está en la norma.
- **Sin apoyo:** cobertura inferior al 35 % o algún número no encontrado en la fuente.

Son umbrales de triaje, no una medida de verdad jurídica. Una paráfrasis correcta puede puntuar bajo y una afirmación literal puede ser inaplicable al caso.

## Qué no hace todavía

- No interpreta normas ni resuelve conflictos entre fuentes.
- No comprueba jurisprudencia.
- No comprueba la redacción vigente en una fecha pasada ni el régimen transitorio.
- No sustituye la lectura completa de la norma.
- No debe usarse para calificar automáticamente a una persona sin revisión humana.
