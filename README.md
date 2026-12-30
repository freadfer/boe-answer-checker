# BOE Answer Checker for Spanish Law

[![Tests](https://github.com/freadfer/boe-answer-checker/actions/workflows/tests.yml/badge.svg)](https://github.com/freadfer/boe-answer-checker/actions/workflows/tests.yml)

Herramienta abierta para **cotejar respuestas jurídicas españolas con legislación consolidada del BOE** antes de confiar en ellas.

Nació de una pregunta práctica: si una IA responde una cuestión de derecho español, ¿podemos comprobar de forma transparente qué afirmaciones tienen apoyo en la fuente, qué citas son literales y qué plazos o cifras se ha inventado?

> No es un examinador que ponga nota definitiva ni asesoramiento jurídico. Es una capa de verificación previa: separa lo apoyado por el texto, lo que debe revisar una persona y lo que no encuentra apoyo suficiente.

## Un ejemplo

Una IA afirma que el artículo 14 de la Constitución da 30 días para reclamar. Suena bien, pero:

```text
Artículos citados: 14
Resumen: 0 apoyadas, 0 a revisar, 1 sin apoyo suficiente
- [SIN APOYO 0%] El artículo 14 de la Constitución (BOE-A-1978-31229) establece un plazo
  de 30 días para reclamar desde la notificación. | números no hallados: 30
```

## Qué comprueba

- Si cada afirmación tiene apoyo en el artículo que cita, o en el más parecido si no cita ninguno.
- Si las cifras y los plazos aparecen en la fuente, escritos en número o en letra.
- Si la respuesta niega lo que la norma afirma, o al revés.
- Si las citas entre comillas son literales.

No usa un modelo de IA para juzgar a otro. Las reglas son explícitas y el mismo texto da siempre el mismo resultado.

## Instalación

Requiere Python 3.11 o superior y no tiene dependencias externas.

```bash
pip install git+https://github.com/freadfer/boe-answer-checker
```

## Uso

Guarda la respuesta que quieres comprobar en un archivo de texto y compárala con un artículo del BOE:

```bash
boe-answer-checker check --answer respuesta.txt --boe-id BOE-A-1978-31229 --article 14
```

El identificador `BOE-A-…` aparece en la ficha de cada norma en [boe.es](https://www.boe.es/buscar/legislacion.php).

- Sin `--article` se descarga la norma entera y el informe dice con qué artículo ha comparado cada afirmación.
- Con `--source-file fuente.txt` compara con un texto tuyo, sin conexión.
- Con `--markdown` genera un informe para guardar; con `--json`, uno para otros programas.

Para probarlo sin conexión con los ejemplos del repositorio:

```bash
git clone https://github.com/freadfer/boe-answer-checker.git
cd boe-answer-checker
boe-answer-checker check --answer examples/answer-unsupported.json \
  --source-file examples/source-constitucion-art14.txt
```

## Fuente y límites

La herramienta usa la API de datos abiertos de legislación consolidada de la Agencia Estatal Boletín Oficial del Estado. El texto consolidado tiene carácter informativo y no sustituye la publicación oficial. Para fines jurídicos debe consultarse el BOE y valorar vigencia, contexto, interpretación, jurisprudencia y aplicabilidad al caso.

Consulta:

- [Metodología](docs/metodologia.md)
- [Fuentes y límites](docs/fuentes-y-limites.md)
- [Hoja de ruta](docs/roadmap.md)

## Casos de uso

- Revisar respuestas de IA antes de usarlas en estudio o trabajo.
- Preparar exámenes con preguntas, respuesta candidata y fuente esperada.
- Detectar citas inventadas, plazos no apoyados y afirmaciones demasiado seguras.
- Crear conjuntos de evaluación para sistemas jurídicos con trazabilidad a la fuente.

## English summary

An open-source checker for Spanish legal answers. It compares claims and quotations with consolidated legislation from Spain's official gazette (BOE), flags unsupported numbers and deadlines, and produces a transparent report for human review. It does not replace legal judgment.

## Licencia

Apache-2.0. Consulta [LICENSE](LICENSE).

## Contribuir / Contributing

**Good first issues:** busca la etiqueta `good first issue`. Titular en inglés y detalle en español. Sin datos reales ni de clientes: solo ejemplos sintéticos o anonimizados.

