from fastapi import APIRouter, Query

from app.database import db_cursor
from app.models import EconomicEventItem

router = APIRouter(prefix="/api/calendar", tags=["Kalender Ekonomi"])


@router.get("", response_model=list[EconomicEventItem])
def list_economic_events(
    country: str | None = Query(default=None, description="Filter mata uang/negara, misal USD, EUR, JPY"),
    impact: str | None = Query(default=None, description="Filter dampak: High, Medium, Low"),
    limit: int = Query(default=200, ge=1, le=300),
):
    with db_cursor() as cur:
        sql = """
            SELECT id, title, country, event_date, impact, forecast, previous, actual, notes
            FROM economic_events
            WHERE 1=1
        """
        params: list[object] = []

        if country and country.upper() != "ALL":
            sql += " AND UPPER(country) = ?"
            params.append(country.upper().strip())

        if impact and impact.lower() != "all":
            sql += " AND LOWER(impact) = ?"
            params.append(impact.lower().strip())

        sql += " ORDER BY event_date ASC LIMIT ?"
        params.append(limit)

        cur.execute(sql, tuple(params))
        return [dict(r) for r in cur.fetchall()]
