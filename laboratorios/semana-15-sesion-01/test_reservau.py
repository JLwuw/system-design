"""Las pruebas de ReservaU de la sesion pasada, ya repartidas en la
piramide: unitarias, de integracion y una de punta a punta. No las
modifiques.

    pytest -v                 todas
    pytest -m "not e2e" -v    sin la de punta a punta
    pytest -m e2e -v          solo la de punta a punta
"""

import pytest

from api import ApiDeReservas
from entorno_e2e import NavegadorSimulado
from repositorio import RepositorioEnMemoria, RepositorioSQLite
from servicio import ServicioDeReservas


# Unitarias: el servicio con el doble de prueba, sin base de datos.

@pytest.fixture
def servicio():
    return ServicioDeReservas(RepositorioEnMemoria())


def test_la_cuarta_reserva_de_la_semana_se_rechaza(servicio):
    servicio.reservar("r1", "ana", "2026-11-16")
    servicio.reservar("r2", "ana", "2026-11-17")
    servicio.reservar("r3", "ana", "2026-11-18")
    assert servicio.motivo_de_rechazo("ana", "2026-11-19") == "cupo semanal agotado"
    with pytest.raises(ValueError, match="cupo semanal agotado"):
        servicio.reservar("r4", "ana", "2026-11-19")


def test_otra_semana_tiene_cupo_nuevo(servicio):
    for i, fecha in enumerate(["2026-11-20", "2026-11-21", "2026-11-22"]):
        servicio.reservar("r" + str(i), "ana", fecha)
    assert servicio.motivo_de_rechazo("ana", "2026-11-23") is None


def test_el_cupo_es_de_cada_estudiante(servicio):
    for i in range(3):
        servicio.reservar("r" + str(i), "ana", "2026-11-17")
    assert servicio.motivo_de_rechazo("beto", "2026-11-17") is None


@pytest.mark.parametrize("minutos, puntos", [(3000, 0), (600, 1), (30, 2)])
def test_cancelar_suma_los_puntos_del_tramo(servicio, minutos, puntos):
    servicio.reservar("r1", "ana", "2026-11-17")
    servicio.cancelar("r1", minutos)
    assert servicio.repositorio.puntos_de("ana") == puntos


def test_tres_puntos_bloquean(servicio):
    servicio.reservar("r1", "ana", "2026-11-17")
    servicio.cancelar("r1", 30)
    servicio.reservar("r2", "ana", "2026-11-18")
    servicio.cancelar("r2", 600)
    assert servicio.motivo_de_rechazo("ana", "2026-11-19") == "estudiante bloqueado"


def test_cancelar_libera_el_cupo(servicio):
    for i in range(3):
        servicio.reservar("r" + str(i), "ana", "2026-11-17")
    servicio.cancelar("r2", 3000)
    assert servicio.motivo_de_rechazo("ana", "2026-11-18") is None


def test_cancelar_una_reserva_desconocida_lanza(servicio):
    with pytest.raises(ValueError, match="reserva desconocida"):
        servicio.cancelar("no-existe", 3000)


# Integracion: el repositorio con SQLite de verdad, y la API con el servicio.

def test_sqlite_cuenta_por_estudiante_y_semana():
    repositorio = RepositorioSQLite(":memory:")
    repositorio.guardar("r1", "ana", "2026-11-16")
    repositorio.guardar("r2", "ana", "2026-11-22")
    repositorio.guardar("r3", "ana", "2026-11-23")
    repositorio.guardar("r4", "beto", "2026-11-16")
    assert repositorio.contar_en_semana("ana", "2026-47") == 2


def test_api_traduce_el_rechazo_a_409():
    api = ApiDeReservas(ServicioDeReservas(RepositorioSQLite(":memory:")))
    for i in range(3):
        api.manejar({"metodo": "POST", "ruta": "/reservas",
                     "cuerpo": {"id": "r" + str(i), "estudiante": "ana", "fecha": "2026-11-17"}})
    respuesta = api.manejar({"metodo": "POST", "ruta": "/reservas",
                             "cuerpo": {"id": "r9", "estudiante": "ana", "fecha": "2026-11-18"}})
    assert respuesta == {"estado": 409, "cuerpo": {"error": "cupo semanal agotado"}}


def test_api_cancelar_desconocida_es_404():
    api = ApiDeReservas(ServicioDeReservas(RepositorioSQLite(":memory:")))
    respuesta = api.manejar({"metodo": "DELETE", "ruta": "/reservas/no-existe",
                             "cuerpo": {"minutos_de_anticipacion": 3000}})
    assert respuesta["estado"] == 404


# De punta a punta: una sola, el camino completo.

@pytest.mark.e2e
def test_reservar_cancelar_tarde_y_ver_los_puntos():
    navegador = NavegadorSimulado()
    navegador.iniciar_sesion("ana")
    assert navegador.reservar("r1", "2026-11-17")["estado"] == 201
    assert navegador.cancelar("r1", 30)["estado"] == 200
    assert navegador.ver_puntos() == 2
