"""Ejercicio 3: las pruebas de cancelar. Sin pruebas de partida: las
escribes tu, decidiendo de que tipo es cada una.

    pytest test_cancelar_ejercicio3.py --durations=0
"""

import pytest

from api import ApiDeReservas
from repositorio import RepositorioEnMemoria, RepositorioSQLite
from servicio import ServicioDeReservas


@pytest.mark.parametrize("minutos, puntos", [(3000, 0), (600, 1), (30, 2)])
def test_cancelar_elimina_la_reserva_y_suma_los_puntos(minutos, puntos):
    servicio = ServicioDeReservas(RepositorioEnMemoria())
    servicio.reservar("r1", "ana", "2026-11-26")

    servicio.cancelar("r1", minutos)

    assert servicio.repositorio.buscar("r1") is None
    assert servicio.repositorio.puntos_de("ana") == puntos


def test_cancelar_una_reserva_inexistente_lanza_error():
    servicio = ServicioDeReservas(RepositorioEnMemoria())
    with pytest.raises(ValueError, match="reserva desconocida"):
        servicio.cancelar("no-existe", 3000)


def test_api_cancelar_elimina_solo_la_reserva_indicada():
    repositorio = RepositorioSQLite(":memory:")
    servicio = ServicioDeReservas(repositorio)
    api = ApiDeReservas(servicio)
    repositorio.guardar("r1", "ana", "2026-11-26")
    repositorio.guardar("r2", "ana", "2026-11-27")

    respuesta = api.manejar({
        "metodo": "DELETE",
        "ruta": "/reservas/r1",
        "cuerpo": {"minutos_de_anticipacion": 600},
    })

    assert respuesta == {"estado": 200, "cuerpo": {}}
    assert repositorio.buscar("r1") is None
    assert repositorio.buscar("r2") == ("ana", "2026-11-27")
    assert repositorio.contar_en_semana("ana", "2026-48") == 1
    assert repositorio.puntos_de("ana") == 1
    repositorio.cerrar()


def test_api_cancelar_una_reserva_inexistente_devuelve_404():
    repositorio = RepositorioSQLite(":memory:")
    api = ApiDeReservas(ServicioDeReservas(repositorio))

    respuesta = api.manejar({
        "metodo": "DELETE",
        "ruta": "/reservas/no-existe",
        "cuerpo": {"minutos_de_anticipacion": 3000},
    })

    assert respuesta == {"estado": 404, "cuerpo": {"error": "reserva desconocida"}}
    repositorio.cerrar()
