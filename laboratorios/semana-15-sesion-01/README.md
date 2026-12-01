# Semana 15, Sesión 1: DevOps: integración y despliegue continuo (CI/CD)

> Objetivo de la sesión: diseñar un pipeline de CI/CD que ejecute las pruebas automáticamente en cada cambio, y explicar qué riesgo reduce integrar código con frecuencia frente a integrarlo una vez al mes.

**Lectura previa de esta sesión:** [Continuous Integration (Martin Fowler)](https://martinfowler.com/articles/continuousIntegration.html)

**Referencia de esta sesión:** [GitHub Actions documentation (GitHub)](https://docs.github.com/en/actions)

## Antes de empezar

Sincroniza tu fork y entra a esta carpeta:

```
cd laboratorios/semana-15-sesion-01
```

ReservaU es el de la sesión pasada, ya con el error de `borrar` corregido: `dominio.py`, `repositorio.py`, `servicio.py`, `api.py`, `entorno_e2e.py` y `test_reservau.py`, con las 13 pruebas de la pirámide. La de punta a punta está marcada con `@pytest.mark.e2e`, así que se puede correr sola o dejar fuera:

```
pytest -v
pytest -m "not e2e" -v
pytest -m e2e -v
```

Ninguno de estos archivos se modifica hoy. Lo nuevo son los workflows de GitHub Actions: `ejercicio1_ci.yml` y `ejercicio2_ci.yml`. GitHub solo lee los workflows de la carpeta `.github/workflows/` en la raíz del repositorio, así que cada ejercicio empieza copiando su archivo ahí.

En tu fork, GitHub Actions viene apagado. Actívalo una vez: en la página de tu fork, pestaña **Actions**, presiona "I understand my workflows, go ahead and enable them".

## Respuesta sobre la lectura

Según Fowler, ¿por qué integrar una vez al mes duele más que integrar todos los días? ¿Qué es un conflicto semántico, y por qué el control de versiones no lo detecta?

_(tu respuesta)_

## Respuesta sobre la pregunta de la sesión pasada

Seis personas trabajan cada una en su rama durante un mes y juntan todo el último día. ¿Qué cambiarías en la forma de trabajar, y qué tendría que pasar automáticamente cada vez que alguien sube un cambio?

_(tu respuesta)_

## Ejercicio 1: las pruebas en cada push

Este ejercicio se resuelve en vivo. Copia el archivo a `.github/workflows/` y resuélvelo ahí:

```
mkdir -p .github/workflows
cp laboratorios/semana-15-sesion-01/ejercicio1_ci.yml .github/workflows/
```

Desde la raíz del repositorio. El archivo ya es un workflow válido, con 3 `TODO`: cuándo corre, qué Python instala y qué comando corre las pruebas.

**Respuesta 1 (TODO 1):** el workflow de partida tiene `on: workflow_dispatch`. Si haces push así, ¿qué pasa en la pestaña Actions? ¿Quién corre las pruebas?

_(tu respuesta)_

**Respuesta 2 (TODO 3):** el último paso de partida es `echo "Aqui van las pruebas"`. Si lo corres a mano desde la pestaña Actions, ¿de qué color queda el check? ¿Qué comprobó?

_(tu respuesta)_

**Respuesta 3:** con el workflow resuelto, hago push de un cambio que pone `CUPO_SEMANAL = 2` en `dominio.py`. Antes de mirar: ¿qué prueba falla, y qué dice GitHub junto al commit?

_(tu respuesta)_

**Pega el enlace a una ejecución en verde y a una en rojo de tu fork:**

_(los enlaces)_

## Durante los ConcepTests

**ConcepTest 1. Tu voto, antes de discutir en pareja** (A, B, C o D):

_(tu voto)_

**Tu razonamiento:**

_(tu respuesta)_

**ConcepTest 2. Tu voto, antes de discutir en pareja** (A, B, C o D):

_(tu voto)_

**Tu razonamiento:**

_(tu respuesta)_

## Ejercicio 2: el pipeline en dos etapas

Solo o en pareja. Copia el archivo como en el Ejercicio 1:

```
cp laboratorios/semana-15-sesion-01/ejercicio2_ci.yml .github/workflows/
```

Tiene la etapa `rapidas` y 3 `TODO`: cuándo corre, qué pruebas corre `rapidas`, y una segunda etapa, `punta_a_punta`, que solo corre si `rapidas` terminó bien. Antes de hacer push, revisa tu archivo:

```
python laboratorios/semana-15-sesion-01/comprobar_ci.py .github/workflows/ejercicio2_ci.yml
```

Cuando los tres `TODO` digan `OK`, haz push y mira el grafo del workflow en la pestaña Actions.

**Respuesta 1:** ¿cuánto tardó cada etapa? Si `rapidas` falla, ¿cuánto esperas para saberlo, comparado con el Ejercicio 1?

_(tu respuesta)_

**Respuesta 2:** cuando el Ejercicio 2 queda en verde, borra `.github/workflows/ejercicio1_ci.yml` y haz push. ¿Por qué tener los dos workflows activos haría correr las mismas pruebas dos veces?

_(tu respuesta)_

**Si terminas antes:** la prueba de punta a punta falla una vez de cada cien acciones por algo ajeno a ReservaU. Si falla en `main` por esa razón, ¿qué debería hacer el equipo: volver a correrla, quitarla del pipeline o arreglarla? ¿Qué le pasa a un equipo que se acostumbra a volver a correr hasta que quede verde?

_(tu respuesta)_

## Ejercicio 3: CI/CD de tu ReservaU

Trabajas sobre el ReservaU de tu Proyecto Final, en la carpeta de tu fork donde lo tienes. Esta vez no hay archivo de partida.

### Entregable 1: `.github/workflows/reservau.yml`

Un workflow que, en cada push y en cada pull request que toque tu ReservaU, corra sus pruebas en al menos dos etapas (las rápidas primero), y una etapa de entrega que, solo en un push a `main` y solo si las pruebas pasaron, construya la imagen de Docker de ReservaU, la pruebe con `docker run` y la publique en GitHub Container Registry (`ghcr.io/<tu-usuario>/reservau`), etiquetada con el commit. Para publicar, la etapa necesita `permissions: packages: write` y la acción `docker/login-action` con `secrets.GITHUB_TOKEN`.

### Entregable 2: el `Dockerfile` de tu ReservaU

En la carpeta de tu ReservaU. Al correr la imagen sin argumentos, ejecuta algo que termina con código 0 si ReservaU funciona y distinto de 0 si no: tu `simulacion.py` del PSet 1, o una versión nueva.

**Pega el enlace a la ejecución donde corrieron las tres etapas, y el de la imagen publicada (pestaña Packages de tu perfil):**

_(los enlaces)_

**¿Qué hace tu pipeline con un pull request, y qué hace con un push a `main`? ¿Por qué no publica la imagen desde un pull request?**

_(tu respuesta)_

**Tu pipeline, ¿es entrega continua o despliegue continuo? ¿Qué le faltaría para ser el otro?**

_(tu respuesta)_

### Checklist final

- [ ] Las pruebas de tu ReservaU corren solas en cada push y en cada pull request.
- [ ] Las pruebas rápidas corren primero; las lentas, solo si las rápidas pasaron.
- [ ] La imagen se publica solo desde `main` y solo si todas las pruebas pasaron.
- [ ] La imagen se prueba con `docker run` antes de publicarse.
- [ ] Un commit que rompe una prueba deja una X roja y no publica nada.

## Antes de la próxima sesión

**Lectura:** [The System Design Interview Trap: Why Engineers Fail and How to Succeed (Medium)](https://medium.com/@fahimulhaq/the-system-design-interview-trap-why-engineers-fail-and-how-to-succeed-a3984b16c35c)

En una entrevista te dicen: "diseña ReservaU para un millón de estudiantes". Tienes 40 minutos. ¿Qué es lo primero que dices, antes de dibujar nada?

_(tu respuesta)_
