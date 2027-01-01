"""
filename: test_year_filter.py
description: Pruebas del parámetro `year` que separa las estadísticas por año calendario.
"""

from datetime import datetime

import pytest

from app.v1.routers import history
from app.v1.services.year_filter import year_bounds, year_conditions

YEAR_ENDPOINTS = [
    "/v1/artists/top",
    "/v1/tracks/top",
    "/v1/history/stats",
    "/v1/history/genres",
    "/v1/history/peak-hour",
    "/v1/history/peak-hour/distribution",
    "/v1/history/wrapped",
]


def _filter_values(mock_db):
    """Valores comparados en todas las llamadas a .filter() de la petición."""
    calls = mock_db.query.return_value.filter.call_args_list
    return [getattr(getattr(c, "right", None), "value", None) for call in calls for c in call.args]


def test_los_anios_son_contiguos_en_hora_de_colombia():
    assert year_bounds(2026) == (datetime(2026, 1, 1, 5), datetime(2027, 1, 1, 5))
    assert year_bounds(2026)[1] == year_bounds(2027)[0]


def test_sin_anio_no_hay_condiciones():
    assert year_conditions(None) == []


@pytest.mark.parametrize("path", YEAR_ENDPOINTS)
@pytest.mark.parametrize("year", [2026, 2027])
def test_endpoint_filtra_por_anio(test_client, mock_db, valid_token, path, year):
    res = test_client.get(path, params={"year": year}, headers={"Authorization": f"Bearer {valid_token}"})
    assert res.status_code == 200
    values = _filter_values(mock_db)
    start, end = year_bounds(year)
    assert start in values and end in values


@pytest.mark.parametrize("path", YEAR_ENDPOINTS)
def test_anio_invalido(test_client, valid_token, path):
    res = test_client.get(path, params={"year": 1}, headers={"Authorization": f"Bearer {valid_token}"})
    assert res.status_code == 422


def test_periodo_de_un_anio_terminado_se_cuenta_desde_su_cierre():
    assert history._period_cutoff("day", 2025) == datetime(2025, 12, 31, 5)
