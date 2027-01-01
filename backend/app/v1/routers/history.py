"""
filename: history.py
author: Suley Suárez y Jhonatan Vera
date: 2026-05-15
version: 1.0
description: Router de historial de escucha. Expone /recently-played, /stats, /genres,
             /peak-hour y /peak-hour/distribution sobre fact_listening_history. Requiere JWT.
"""
import logging
from collections import Counter
from datetime import datetime, timedelta
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session
from sqlalchemy import func, desc
from app.core.database import get_db
from app.models.models import DimUsers, DimArtists, DimTracks, FactListeningHistory
from app.v1.schemas.history import HistoryResponse, HistoryItemResponse
from app.v1.services.auth_service import AuthService
from app.v1.services.year_filter import MAX_YEAR, MIN_YEAR, year_bounds, year_conditions

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/history", tags=["history"])
bearer_scheme = HTTPBearer()


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> DimUsers:
    """
    Dependencia FastAPI: valida el JWT Bearer y retorna el registro DimUsers.

    Args:
        credentials (HTTPAuthorizationCredentials): Token Bearer extraído del header Authorization.
        db (Session): Sesión de SQLAlchemy inyectada por get_db.

    Returns:
        DimUsers: Instancia ORM del usuario autenticado.

    Raises:
        HTTPException: 401 si el token es inválido, expirado o el usuario no existe en BD.
    """
    try:
        payload = AuthService.verify_jwt_token(credentials.credentials)
        spotify_id: str = payload.get("sub")
        if not spotify_id:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED)
    except Exception:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED)
    user = db.query(DimUsers).filter_by(spotify_id=spotify_id).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED)
    return user


@router.get("/recently-played", response_model=HistoryResponse)
def get_recently_played(
    limit: int = 50,
    current_user: DimUsers = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Obtiene los últimos N registros de reproducción del usuario desde fact_listening_history.

    Args:
        limit (int): Número máximo de registros a retornar (default 50).
        current_user (DimUsers): Usuario autenticado via JWT.
        db (Session): Sesión de SQLAlchemy.

    Returns:
        HistoryResponse: Lista de items de historial con total, ordenados por played_at DESC.
    """
    logger.info(f"Obteniendo historial reciente para {current_user.spotify_id}")
    history = db.query(FactListeningHistory).filter_by(
        user_id=current_user.user_id
    ).order_by(
        FactListeningHistory.played_at.desc()
    ).limit(limit).all()
    items = [HistoryItemResponse.model_validate(h) for h in history]
    return HistoryResponse(items=items, total=len(items))


@router.get("/stats")
def get_history_stats(
    year: Optional[int] = Query(None, ge=MIN_YEAR, le=MAX_YEAR),
    current_user: DimUsers = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Estadísticas rápidas del historial del usuario desde el DWH.

    Args:
        year (int | None): Año calendario (hora de Colombia); sin él usa todo el historial.
        current_user (DimUsers): Usuario autenticado via JWT.
        db (Session): Sesión de SQLAlchemy.

    Returns:
        dict: Contiene total_tracks, total_artists, total_plays, total_minutes,
              last_sync (ISO 8601), etl_status, top_track, top_track_artist y top_track_plays.
    """
    logger.info(f"Obteniendo stats para {current_user.spotify_id}")
    in_year = year_conditions(year)

    total_tracks = db.query(func.count(func.distinct(FactListeningHistory.track_id))).filter(
        FactListeningHistory.user_id == current_user.user_id, *in_year
    ).scalar() or 0

    total_artists = db.query(func.count(func.distinct(FactListeningHistory.artist_id))).filter(
        FactListeningHistory.user_id == current_user.user_id, *in_year
    ).scalar() or 0

    total_plays = db.query(func.count(FactListeningHistory.id)).filter(
        FactListeningHistory.user_id == current_user.user_id, *in_year
    ).scalar() or 0

    # El estado de sincronización es global: no depende del año consultado.
    last_play = db.query(func.max(FactListeningHistory.played_at)).filter_by(
        user_id=current_user.user_id
    ).scalar()

    # Cancion mas escuchada con numero de veces
    top_track_row = db.query(
        DimTracks.name,
        DimArtists.name.label("artist_name"),
        func.count(FactListeningHistory.id).label("play_count"),
        DimTracks.album_image_url,
        DimTracks.spotify_id,
        DimArtists.image_url.label("artist_image_url"),
        DimArtists.spotify_id.label("artist_spotify_id"),
    ).join(
        DimTracks, FactListeningHistory.track_id == DimTracks.track_id
    ).join(
        DimArtists, FactListeningHistory.artist_id == DimArtists.artist_id
    ).filter(
        FactListeningHistory.user_id == current_user.user_id, *in_year
    ).group_by(
        FactListeningHistory.track_id, DimTracks.name, DimArtists.name,
        DimTracks.album_image_url, DimTracks.spotify_id,
        DimArtists.image_url, DimArtists.spotify_id,
    ).order_by(desc("play_count")).first()

    # Total de minutos reproducidos (usando duration_ms de dim_tracks)
    total_ms = db.query(func.sum(DimTracks.duration_ms)).join(
        FactListeningHistory, FactListeningHistory.track_id == DimTracks.track_id
    ).filter(
        FactListeningHistory.user_id == current_user.user_id,
        *in_year,
        DimTracks.duration_ms.isnot(None)
    ).scalar() or 0

    total_minutes = round(total_ms / 60000, 1)

    return {
        "total_tracks": total_tracks,
        "total_artists": total_artists,
        "total_plays": total_plays,
        "total_minutes": total_minutes,
        "last_sync": last_play.isoformat() + "+00:00" if last_play else None,
        "etl_status": "success" if last_play else "idle",
        "top_track": top_track_row[0] if top_track_row else None,
        "top_track_artist": top_track_row[1] if top_track_row else None,
        "top_track_plays": top_track_row[2] if top_track_row else 0,
        "top_track_image": top_track_row[3] if top_track_row else None,
        "top_track_id": top_track_row[4] if top_track_row else None,
        "top_track_artist_image": top_track_row[5] if top_track_row else None,
        "top_track_artist_id": top_track_row[6] if top_track_row else None,
    }


@router.get("/genres")
def get_top_genres(
    year: Optional[int] = Query(None, ge=MIN_YEAR, le=MAX_YEAR),
    current_user: DimUsers = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Calcula los top 10 géneros musicales del usuario contando apariciones en el historial.

    Args:
        year (int | None): Año calendario (hora de Colombia); sin él usa todo el historial.
        current_user (DimUsers): Usuario autenticado via JWT.
        db (Session): Sesión de SQLAlchemy.

    Returns:
        dict: { genres: [{genre, count, percentage}], total_plays } con hasta 10 géneros ordenados por frecuencia.
    """
    logger.info(f"Obteniendo generos para {current_user.spotify_id}")
    in_year = year_conditions(year)

    total_plays = db.query(func.count(FactListeningHistory.id)).filter(
        FactListeningHistory.user_id == current_user.user_id, *in_year
    ).scalar() or 0

    rows = db.query(DimArtists.genres).join(
        FactListeningHistory,
        FactListeningHistory.artist_id == DimArtists.artist_id
    ).filter(
        FactListeningHistory.user_id == current_user.user_id,
        *in_year,
        DimArtists.genres.isnot(None)
    ).all()

    genre_counter: Counter = Counter()
    for (genres,) in rows:
        if genres:
            for g in genres:
                if g:
                    genre_counter[g.strip()] += 1

    total_genre_plays = sum(genre_counter.values()) or 1

    genres_list = [
        {
            "genre": genre,
            "count": count,
            "percentage": round(count / total_genre_plays * 100, 1),
        }
        for genre, count in genre_counter.most_common(10)
    ]

    return {"genres": genres_list, "total_plays": total_plays}


def _period_cutoff(period: Optional[str], year: Optional[int] = None) -> Optional[datetime]:
    """Inicio del período, contado hacia atrás desde ahora o desde el cierre del año si ya terminó."""
    now = datetime.utcnow()
    end = min(now, year_bounds(year)[1]) if year else now
    if period == "day":
        return end - timedelta(days=1)
    if period == "week":
        return end - timedelta(weeks=1)
    if period == "month":
        return end - timedelta(days=30)
    return None


@router.get("/peak-hour")
def get_peak_hour(
    period: Optional[str] = Query(None, pattern="^(day|week|month)$"),
    year: Optional[int] = Query(None, ge=MIN_YEAR, le=MAX_YEAR),
    current_user: DimUsers = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    logger.info(f"Obteniendo peak-hour para {current_user.spotify_id} period={period} year={year}")

    q = db.query(
        FactListeningHistory.hour_of_day,
        func.count(FactListeningHistory.id).label("play_count")
    ).filter(
        FactListeningHistory.user_id == current_user.user_id,
        FactListeningHistory.hour_of_day.isnot(None),
        *year_conditions(year)
    )

    cutoff = _period_cutoff(period, year)
    if cutoff:
        q = q.filter(FactListeningHistory.played_at >= cutoff)

    row = q.group_by(FactListeningHistory.hour_of_day).order_by(desc("play_count")).first()

    if not row:
        return {"hour": 0, "play_count": 0, "label": "00:00 - 01:00"}

    hour = row[0]
    play_count = row[1]
    end = (hour + 1) % 24
    label = f"{hour:02d}:00 - {end:02d}:00"

    return {"hour": hour, "play_count": play_count, "label": label}


@router.get("/peak-hour/distribution")
def get_hour_distribution(
    period: Optional[str] = Query(None, pattern="^(day|week|month)$"),
    year: Optional[int] = Query(None, ge=MIN_YEAR, le=MAX_YEAR),
    current_user: DimUsers = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(
        FactListeningHistory.hour_of_day,
        func.count(FactListeningHistory.id).label("play_count")
    ).filter(
        FactListeningHistory.user_id == current_user.user_id,
        FactListeningHistory.hour_of_day.isnot(None),
        *year_conditions(year)
    )

    cutoff = _period_cutoff(period, year)
    if cutoff:
        q = q.filter(FactListeningHistory.played_at >= cutoff)

    rows = q.group_by(FactListeningHistory.hour_of_day).all()

    counts = {row[0]: row[1] for row in rows}
    hours = [
        {"hour": h, "play_count": counts.get(h, 0), "label": f"{h:02d}:00"}
        for h in range(24)
    ]
    return {"hours": hours}


@router.get("/wrapped")
def get_wrapped(
    year: Optional[int] = Query(None, ge=MIN_YEAR, le=MAX_YEAR),
    current_user: DimUsers = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Resumen estilo Wrapped del usuario: minutos, artista y canción favoritos y hora pico.

    Los minutos son una estimación: se suma la duración completa de cada canción
    reproducida. peak_hour va en UTC; el frontend lo convierte a hora local.
    Con `year` solo cuenta ese año calendario (hora de Colombia).
    """
    uid = current_user.user_id
    in_year = year_conditions(year)

    totals = db.query(
        func.count(FactListeningHistory.id),
        func.sum(DimTracks.duration_ms),
        func.min(FactListeningHistory.played_at),
        func.max(FactListeningHistory.played_at),
    ).join(
        DimTracks, FactListeningHistory.track_id == DimTracks.track_id
    ).filter(FactListeningHistory.user_id == uid, *in_year).first()
    total_plays, total_ms, first_play, last_play = totals or (0, 0, None, None)

    artist = db.query(
        FactListeningHistory.artist_id,
        DimArtists.name,
        DimArtists.image_url,
        func.count(FactListeningHistory.id).label("play_count"),
        func.sum(DimTracks.duration_ms),
    ).join(
        DimArtists, FactListeningHistory.artist_id == DimArtists.artist_id
    ).join(
        DimTracks, FactListeningHistory.track_id == DimTracks.track_id
    ).filter(FactListeningHistory.user_id == uid, *in_year).group_by(
        FactListeningHistory.artist_id, DimArtists.name, DimArtists.image_url,
    ).order_by(desc("play_count"), DimArtists.name).first()

    track = db.query(
        FactListeningHistory.track_id,
        DimTracks.name,
        DimArtists.name,
        DimTracks.album_image_url,
        func.count(FactListeningHistory.id).label("play_count"),
    ).join(
        DimTracks, FactListeningHistory.track_id == DimTracks.track_id
    ).join(
        DimArtists, FactListeningHistory.artist_id == DimArtists.artist_id
    ).filter(FactListeningHistory.user_id == uid, *in_year).group_by(
        FactListeningHistory.track_id, DimTracks.name, DimArtists.name, DimTracks.album_image_url,
    ).order_by(desc("play_count"), DimTracks.name).first()

    hour = db.query(
        FactListeningHistory.hour_of_day,
        func.count(FactListeningHistory.id).label("play_count"),
    ).filter(
        FactListeningHistory.user_id == uid,
        *in_year,
        FactListeningHistory.hour_of_day.isnot(None),
    ).group_by(FactListeningHistory.hour_of_day).order_by(
        desc("play_count"), FactListeningHistory.hour_of_day
    ).first()

    return {
        "total_plays": total_plays or 0,
        "total_minutes": round((total_ms or 0) / 60000),
        "first_play": first_play.isoformat() + "+00:00" if first_play else None,
        "last_play": last_play.isoformat() + "+00:00" if last_play else None,
        "top_artist": {
            "name": artist[1],
            "image_url": artist[2],
            "play_count": artist[3],
            "minutes": round((artist[4] or 0) / 60000),
        } if artist else None,
        "top_track": {
            "name": track[1],
            "artist_name": track[2],
            "image_url": track[3],
            "play_count": track[4],
        } if track else None,
        "peak_hour": {"hour_utc": hour[0], "play_count": hour[1]} if hour else None,
    }
