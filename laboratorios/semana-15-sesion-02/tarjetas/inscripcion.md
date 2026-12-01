# Tarjeta del entrevistador: inscripción de materias

**Si eres candidato, no sigas leyendo.**

## Lo que dices al empezar

"Diseña el sistema de inscripción de materias de una universidad."

Responde solo lo que te pregunten, con los datos de abajo.

## Si pregunta

| Tema | Respuesta |
|---|---|
| Cuántos estudiantes | 20 000 |
| Cuántas materias | 2000 secciones por semestre, de unos 30 cupos cada una |
| Cuántas toma cada estudiante | 5 materias |
| Cómo se inscriben | Por turnos de 2000 estudiantes, ordenados por promedio. Cada turno abre a una hora fija |
| El pico | Al abrir cada turno: 80% de los estudiantes del turno entra en el primer minuto e inscribe sus 5 materias. Por cada materia que inscribe, consulta unas 20 veces la oferta (cupos, horarios) mientras arma su horario |
| Reglas | No se puede tomar una materia sin aprobar sus prerrequisitos, ni dos materias con choque de horario. Un cupo no se puede vender dos veces |
| Lista de espera | Sí: si una sección se llena, el estudiante puede quedar en espera, y si alguien se retira, entra el primero de la lista |
| Cupos que se ven | Puede tardar unos segundos en actualizarse; la inscripción, no |
| Latencia | Inscribir, en menos de dos segundos |
| Disponibilidad | Si el sistema se cae durante un turno, el turno se tiene que repetir: es lo peor que puede pasar |

**Fuera de alcance si lo pregunta:** pagos de matrícula, notas, el panel de los coordinadores.

## Lo que buscas en los primeros diez minutos

- Que pregunte por el pico y no solo por el total: el total (100 000 inscripciones por semestre) cabe en cualquier base de datos; el pico es lo que importa.
- Que llegue a algo cercano a 8000 inscripciones en un minuto, unas 130 por segundo, y unas 2700 consultas por segundo.
- Que diga que el cupo exige consistencia fuerte y la oferta que se ve no.
