# Tarjeta del entrevistador: venta de entradas para un concierto

**Si eres candidato, no sigas leyendo.**

## Lo que dices al empezar

"Diseña la venta de entradas para un concierto en el estadio. Tienes 40 minutos."

Responde solo lo que te pregunten, con los datos de abajo.

## Si pregunta

| Tema | Respuesta |
|---|---|
| Cuántos asientos | 40 000, numerados. Cada persona compra hasta 4; en promedio, 2 |
| Cuánta gente | 500 000 personas esperando cuando abre la venta, a las 10:00 |
| Cómo llegan | Casi todas en los primeros 5 minutos |
| Qué hace una persona | Ve el mapa de asientos, elige, y tiene 10 minutos para pagar. Mientras paga, esos asientos quedan apartados para ella |
| El mapa | Si se muestra, la página lo vuelve a pedir cada 2 segundos |
| Pagos | Los procesa un proveedor externo, que a veces tarda o falla |
| Reglas | Un asiento nunca se vende dos veces. Si el pago no llega en 10 minutos, los asientos se liberan |
| Equidad | Quien llegó antes, entra antes |
| Latencia | Apartar un asiento, en menos de un segundo |
| Lo que puede fallar | El proveedor de pagos; un servidor cualquiera |

**Fuera de alcance si lo pregunta:** reventa, entradas digitales con código QR, varios conciertos a la vez.

## Para el paso 6

Si no lo encontró solo, pregunta en este orden:

1. "500 000 personas viendo el mapa, que se pide cada 2 segundos: ¿cuántas peticiones por segundo son? ¿Quién las sirve?"
2. "Dos personas eligen el mismo asiento en el mismo segundo. ¿Qué pasa?"
3. "El pago tarda 20 segundos y la persona aprieta el botón otra vez. ¿Cuántas veces se le cobra?"
4. "Una persona aparta 4 asientos y cierra el navegador. ¿Cuándo vuelven a estar disponibles?"

## Señales que anotas

- Diseña para 40 000 compras y no para 500 000 personas mirando.
- Usa la palabra "caché" sin decir qué guarda ni cuándo se invalida.
- No dice qué ve una persona mientras espera.
- No trata el reintento del pago.
