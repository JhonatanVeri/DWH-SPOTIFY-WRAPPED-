"""
filename: year_filter.py
description: Filtro por año calendario para las consultas sobre fact_listening_history.
"""

from datetime import datetime, timedelta
from typing import Optional, Tuple

from app.models.models import FactListeningHistory

# played_at se guarda en UTC y Colombia es UTC-5 todo el año: el año empieza a las 05:00 UTC.
COLOMBIA_UTC_OFFSET = timedelta(hours=5)

MIN_YEAR = 2000
MAX_YEAR = 2100


def year_bounds(year: int) -> Tuple[datetime, datetime]:
    """Inicio (incluido) y fin (excluido) en UTC del año calendario en hora de Colombia."""
    return (
        datetime(year, 1, 1) + COLOMBIA_UTC_OFFSET,
        datetime(year + 1, 1, 1) + COLOMBIA_UTC_OFFSET,
    )


def year_conditions(year: Optional[int]) -> list:
    """Condiciones para .filter(); lista vacía (todo el historial) si no se indica año."""
    if year is None:
        return []
    start, end = year_bounds(year)
    return [FactListeningHistory.played_at >= start, FactListeningHistory.played_at < end]
