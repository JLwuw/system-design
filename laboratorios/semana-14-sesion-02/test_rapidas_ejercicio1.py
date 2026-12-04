"""La suite heredada repartida entre pruebas unitarias, de integracion y e2e.

    pytest test_rapidas_ejercicio1.py --durations=0
"""

import pytest
from dominio import puntos_por_cancelar, semana_de
from repositorio import RepositorioEnMemoria, RepositorioSQLite
from servicio import ServicioDeReservas
from api import ApiDeReservas
from entorno_e2e import NavegadorSimulado


@pytest.fixture
def servicio():
    return ServicioDeReservas(RepositorioEnMemoria())


def test_cuarta_reserva_rechazada(servicio):
    servicio.reservar("r1", "pedro", "2026-11-26")
    servicio.reservar("r2", "pedro", "2026-11-26")
    servicio.reservar("r3", "pedro", "2026-11-26")

    assert servicio.motivo_de_rechazo("pedro", "2026-11-26") == "cupo semanal agotado"

    with pytest.raises(ValueError, match="cupo semanal agotado"):
        servicio.reservar("r4", "pedro", "2026-11-26")


def test_otra_semana_tiene_cupo_nuevo(servicio):
    for i, fecha in enumerate(["2026-11-23", "2026-11-24", "2026-11-25"]):
        servicio.reservar("r" + str(i), "pedro", fecha)
    assert servicio.motivo_de_rechazo("pedro", "2026-11-30") is None


def test_el_cupo_es_de_cada_estudiante(servicio):
    for i in range(3):
        servicio.reservar("r" + str(i), "ana", "2026-11-26")
    assert servicio.motivo_de_rechazo("beto", "2026-11-26") is None


@pytest.mark.parametrize("minutos, puntos", [(3000, 0), (600, 1), (30, 2)])
def test_cancelar_suma_los_puntos_del_tramo(servicio, minutos, puntos):
    servicio.reservar("r1", "ana", "2026-11-26")
    servicio.cancelar("r1", minutos)
    assert servicio.repositorio.puntos_de("ana") == puntos


def test_tres_puntos_bloquean_reservas(servicio):
    servicio.reservar("r1", "ana", "2026-11-26")
    servicio.cancelar("r1", 30)
    servicio.reservar("r2", "ana", "2026-11-26")
    servicio.cancelar("r2", 600)
    assert servicio.motivo_de_rechazo("ana", "2026-11-26") == "estudiante bloqueado"


def test_cancelar_reserva_desconocida_lanza_error(servicio):
    with pytest.raises(ValueError, match="reserva desconocida"):
        servicio.cancelar("no-existe", 3000)


def test_cancelar_libera_el_cupo(servicio):
    for i in range(3):
        servicio.reservar("r" + str(i), "ana", "2026-11-26")
    servicio.cancelar("r2", 3000)
    assert servicio.motivo_de_rechazo("ana", "2026-11-26") is None


def test_la_semana_iso_va_de_lunes_a_domingo():
    assert semana_de("2026-11-23") == semana_de("2026-11-29")
    assert semana_de("2026-11-29") != semana_de("2026-11-30")


def test_tramos_de_puntos_en_sus_limites():
    assert puntos_por_cancelar(1440) == 0
    assert puntos_por_cancelar(120) == 1
    assert puntos_por_cancelar(119) == 2


def test_sqlite_cuenta_por_estudiante_y_semana():
    repositorio = RepositorioSQLite(":memory:")
    repositorio.guardar("r1", "ana", "2026-11-23")
    repositorio.guardar("r2", "ana", "2026-11-29")
    repositorio.guardar("r3", "ana", "2026-11-30")
    repositorio.guardar("r4", "beto", "2026-11-23")
    assert repositorio.contar_en_semana("ana", "2026-48") == 2
    repositorio.cerrar()


def test_api_traduce_el_rechazo_a_409():
    repositorio = RepositorioSQLite(":memory:")
    api = ApiDeReservas(ServicioDeReservas(repositorio))
    for i in range(3):
        api.manejar({
            "metodo": "POST",
            "ruta": "/reservas",
            "cuerpo": {"id": "r" + str(i), "estudiante": "ana", "fecha": "2026-11-26"},
        })

    respuesta = api.manejar({
        "metodo": "POST",
        "ruta": "/reservas",
        "cuerpo": {"id": "r4", "estudiante": "ana", "fecha": "2026-11-27"},
    })

    assert respuesta == {"estado": 409, "cuerpo": {"error": "cupo semanal agotado"}}
    repositorio.cerrar()


def test_api_cancelar_reserva_desconocida_devuelve_404():
    repositorio = RepositorioSQLite(":memory:")
    api = ApiDeReservas(ServicioDeReservas(repositorio))

    respuesta = api.manejar({
        "metodo": "DELETE",
        "ruta": "/reservas/no-existe",
        "cuerpo": {"minutos_de_anticipacion": 3000},
    })

    assert respuesta["estado"] == 404
    repositorio.cerrar()


def test_reservar_cancelar_y_ver_puntos():
    navegador = NavegadorSimulado()

    navegador.iniciar_sesion("pedro")
    assert navegador.reservar("r1", "2026-11-26")["estado"] == 201
    assert navegador.cancelar("r1", 30)["estado"] == 200
    assert navegador.ver_puntos() == 2