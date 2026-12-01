# Tarjeta del entrevistador: ReservaU para un millón de estudiantes

**Si eres candidato, no sigas leyendo.**

## Lo que dices al empezar

"Diseña ReservaU, la plataforma de reservas de espacios de un campus, para una red de universidades con un millón de estudiantes. Tienes 40 minutos."

No digas nada más hasta que pregunte. Responde solo lo que te pregunten, con los datos de abajo. Si te pregunta algo que no está aquí, inventa una respuesta razonable y anótala.

## Si pregunta

| Tema | Respuesta |
|---|---|
| Qué se reserva | Canchas, salas de estudio y equipos. Unos 3000 espacios en total, entre todas las sedes |
| Franjas | De una hora, de 7:00 a 22:00: 15 por día y por espacio |
| Cuándo se puede reservar | La semana siguiente se abre el lunes a las 7:00 |
| Cuánto se usa | 40% de los estudiantes reserva alguna vez por semana, unas 2 reservas cada uno |
| El pico | El lunes a las 7:00: un cuarto de las reservas de la semana se hace en los primeros 10 minutos. En ese momento, cada persona consulta la disponibilidad unas 10 veces por cada reserva que logra |
| Lo más pedido | Las canchas de fútbol de 18:00 a 21:00: unas 50 canchas |
| Reglas | Las de siempre: cupo de 3 por semana, puntos por cancelar tarde, prioridad del equipo oficial antes de las 18:00 |
| Doble reserva | Nunca: dos personas no pueden tener la misma franja del mismo espacio |
| Disponibilidad | Puede tardar unos segundos en verse actualizada; la reserva, no |
| Pagos | No hay pagos |
| Notificaciones | Un correo de confirmación, que puede llegar minutos después |
| Latencia | Reservar, en menos de un segundo en el pico |

**Fuera de alcance si lo pregunta:** inicio de sesión (lo da la universidad), aplicación móvil, el panel del administrador.

## Para el paso 6

Si no lo encontró solo, pregunta en este orden:

1. "Las 50 canchas de fútbol de 18:00 a 21:00 son unas 1000 franjas por semana. ¿Qué pasa cuando miles de personas intentan reservar la misma a las 7:00:01?"
2. "La consulta de disponibilidad, ¿la sirve la base de datos? ¿Cuántas consultas por segundo son en el pico?"
3. "Se cae el servicio de correos durante el pico. ¿Qué le pasa a una reserva?"

## Señales que anotas

- Dibuja balanceadores, réplicas y particiones antes de preguntar cuánta gente usa el sistema.
- Dice "muchos usuarios" sin un número.
- Propone partir la base de datos por volumen sin haber calculado el volumen.
- No menciona la doble reserva hasta que se la preguntas.
