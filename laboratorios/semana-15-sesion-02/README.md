# Semana 15, Sesión 2: Entrevistas técnicas de diseño de sistemas: framework de respuesta

> Objetivo de la sesión: aplicar un framework estructurado (aclarar requerimientos, estimar escala, diseño de alto nivel, profundizar, cuellos de botella) para resolver un problema de diseño de sistemas en 35 a 40 minutos, como en una entrevista real.

**Lectura previa de esta sesión:** [The System Design Interview Trap: Why Engineers Fail and How to Succeed (Medium)](https://medium.com/@fahimulhaq/the-system-design-interview-trap-why-engineers-fail-and-how-to-succeed-a3984b16c35c)

**Referencia de esta sesión:** [System Design Delivery Framework (Hello Interview)](https://www.hellointerview.com/learn/system-design/in-a-hurry/delivery)

## Antes de empezar

Hoy no hay código. Necesitas papel, o una pizarra en línea (Excalidraw, tldraw), y un cronómetro. En esta carpeta:

- `hoja_de_evaluacion.md`: lo que anota quien entrevista.
- `tarjetas/`: una tarjeta por problema, con lo que sabe quien entrevista. **Si te toca ser candidato, no abras la tarjeta de tu problema.** Una entrevista en la que ya conoces las respuestas no te entrena en lo que se evalúa: preguntar.

## El framework

| Paso | Minutos | Lo que sale de aquí |
|---|---|---|
| 1. Requerimientos | 5 | Hasta 3 funcionales ("el usuario puede..."), y 3 a 5 no funcionales con un número cada uno |
| 2. Estimación | 3 | Solo los números que cambian el diseño: peticiones por segundo en el pico, datos por año |
| 3. Entidades | 2 | Una lista de sustantivos, sin columnas |
| 4. API | 5 | Los endpoints de los requerimientos funcionales, con lo que reciben y devuelven |
| 5. Diseño de alto nivel | 10 a 15 | Cajas y flechas, recorriendo cada endpoint de la petición a la respuesta |
| 6. Profundizar | 10 | Los requerimientos no funcionales, los cuellos de botella y lo que pasa cuando algo falla |

## Respuesta sobre la lectura

Según el artículo, ¿por qué un ingeniero que sabe diseñar sistemas puede fallar la entrevista? Nombra dos de las trampas que describe.

_(tu respuesta)_

## Respuesta sobre la pregunta de la sesión pasada

"Diseña ReservaU para un millón de estudiantes". ¿Qué es lo primero que dices, antes de dibujar nada?

_(tu respuesta)_

## Ejercicio 1: ReservaU para un millón de estudiantes

Este ejercicio se resuelve en vivo: soy el candidato, y alguien de la clase hace de entrevistador con [`tarjetas/reservau.md`](./tarjetas/reservau.md). El resto lleva el tiempo y llena la hoja de evaluación.

**Respuesta 1, al terminar el paso 1:** ¿qué preguntas hizo el candidato? ¿Cuál de las respuestas del entrevistador cambió más el diseño?

_(tu respuesta)_

**Respuesta 2, al terminar el paso 2:** antes de que se muestre la cuenta, ¿cuántas reservas por segundo esperas en el pico del lunes a las 7:00? ¿Hace falta partir la base de datos en varias?

_(tu respuesta)_

**Respuesta 3, al terminar el paso 6:** ¿cuál fue el cuello de botella principal? ¿Es el volumen de datos, el volumen de peticiones u otra cosa?

_(tu respuesta)_

**Tu hoja de evaluación del candidato:** llena [`hoja_de_evaluacion.md`](./hoja_de_evaluacion.md) mientras miras, y anota aquí el paso que más tiempo se pasó de lo previsto.

_(tu respuesta)_

## Durante los ConcepTests

**ConcepTest 1. Tu voto, antes de discutir en pareja** (A, B, C o D):

_(tu voto)_

**Tu razonamiento:**

_(tu respuesta)_

**ConcepTest 2. Tu voto, antes de discutir en pareja** (A, B, C o D):

_(tu voto)_

**Tu razonamiento:**

_(tu respuesta)_

## Ejercicio 2: los primeros diez minutos

En pareja. El problema: **"Diseña el sistema de inscripción de materias de la universidad."** Quien entrevista usa [`tarjetas/inscripcion.md`](./tarjetas/inscripcion.md); quien es candidato no la abre. Diez minutos, solo los pasos 1 y 2: requerimientos y estimación. Después cambian de rol con el mismo problema, y quien ahora es candidato trata de hacerlo mejor que lo que acaba de ver.

**Como candidato: tus requerimientos funcionales y no funcionales, con su número:**

_(tu respuesta)_

**Como candidato: tu estimación del pico, con la cuenta:**

_(tu respuesta)_

**Como entrevistador: ¿qué dato de la tarjeta no preguntó tu compañero, y qué habría cambiado en su diseño?**

_(tu respuesta)_

## Ejercicio 3: el simulacro completo

En pareja, 40 minutos por persona, en clase si alcanza el tiempo o fuera de clase antes de la Semana 16. El problema: **"Diseña la venta de entradas para un concierto en el estadio."** Quien entrevista usa [`tarjetas/entradas.md`](./tarjetas/entradas.md) y la hoja de evaluación; quien es candidato recorre los seis pasos y dibuja. Después cambian de rol con un problema distinto que elija quien entrevista.

### Entregables, en esta carpeta de tu fork

- `simulacro/diagrama.png` (o `.pdf`): tu diseño de alto nivel tal como quedó al minuto 40, sin pasarlo en limpio.
- `simulacro/evaluacion.md`: la hoja de evaluación que llenó tu compañero sobre ti.

**¿En qué paso te pasaste de tiempo? ¿Qué hiciste para recuperarlo?**

_(tu respuesta)_

**¿Qué número de tu estimación decidió algo de tu diseño? ¿Qué decidió?**

_(tu respuesta)_

**¿Qué te preguntó el entrevistador que te hizo cambiar algo del diseño? ¿Qué cambiaste?**

_(tu respuesta)_

### Checklist final

- [ ] Preguntaste antes de dibujar, y escribiste los requerimientos antes de la estimación.
- [ ] Cada requerimiento no funcional tiene un número.
- [ ] La estimación decidió algo del diseño, y dijiste qué.
- [ ] Recorriste cada endpoint por el diagrama, de la petición a la respuesta.
- [ ] Profundizaste en al menos un cuello de botella y en una falla.
- [ ] Terminaste un diseño completo en 40 minutos, aunque fuera simple.

## Antes de la próxima sesión

**Sin lectura nueva.** En la Semana 16, Sesión 1 presentas el diseño de tu Proyecto Final como una entrevista, en 7 a 8 minutos, y el resto de la clase es el panel. Prepara tu presentación siguiendo los seis pasos de hoy, sobre tu ReservaU.

¿Qué requerimiento no funcional de tu ReservaU vas a cuantificar, y con qué número?

_(tu respuesta)_
