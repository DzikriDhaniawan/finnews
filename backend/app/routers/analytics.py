from fastapi import APIRouter, Query

from app.models import DailyBriefingOut, MarketAnalyticsOut
from app.services.analyzer import get_market_analytics
from app.services.daily_briefing import (
    generate_daily_briefing,
    get_latest_daily_briefing,
    list_briefing_history,
)

router = APIRouter(prefix="/api", tags=["Analisis & Ringkasan Harian"])


@router.get("/analytics/overview", response_model=MarketAnalyticsOut)
def market_analytics_overview(
    currency: str | None = Query(default=None, description="Opsional: filter mata uang tertentu"),
):
    curr = None if not currency or currency.upper() == "ALL" else currency.upper()
    return get_market_analytics(currency=curr)


@router.get("/briefing/daily", response_model=DailyBriefingOut)
def get_today_briefing():
    return get_latest_daily_briefing()


@router.post("/briefing/generate", response_model=DailyBriefingOut)
def regenerate_today_briefing():
    return generate_daily_briefing(force_refresh=True)


@router.get("/briefing/history", response_model=list[DailyBriefingOut])
def get_briefing_history(limit: int = Query(default=7, ge=1, le=30)):
    return list_briefing_history(limit=limit)
