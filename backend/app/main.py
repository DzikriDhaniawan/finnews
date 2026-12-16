import asyncio
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.config import settings
from app.database import init_db
from app.routers import analytics, calendar, chat, news
from app.services.daily_briefing import generate_daily_briefing
from app.services.ingestion import (
    get_last_sync_state,
    seed_sample_data_if_empty,
    sync_live_data,
)

scheduler = AsyncIOScheduler()


async def scheduled_sync_and_briefing() -> None:
    await sync_live_data()
    generate_daily_briefing(force_refresh=True)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # 1. Inisialisasi SQLite & tabel FTS5
    init_db()
    # 2. Pastikan selalu ada data awal agar aplikasi langsung bisa dipakai lokal
    seed_sample_data_if_empty()
    # 3. Pastikan ringkasan harian hari ini sudah tersedia otomatis
    generate_daily_briefing(force_refresh=False)

    # 4. Jadwalkan sinkronisasi berita & ringkasan harian otomatis
    scheduler.add_job(
        scheduled_sync_and_briefing,
        "interval",
        minutes=settings.auto_sync_interval_minutes,
        id="auto_sync_news",
        replace_existing=True,
    )
    scheduler.add_job(
        generate_daily_briefing,
        "cron",
        hour=settings.daily_briefing_hour,
        minute=settings.daily_briefing_minute,
        kwargs={"force_refresh": True},
        id="daily_briefing_job",
        replace_existing=True,
    )
    scheduler.start()

    # 5. Langsung tarik data live di background saat server baru menyala (non-blocking)
    startup_sync_task: asyncio.Task | None = None
    if settings.sync_on_startup:
        startup_sync_task = asyncio.create_task(scheduled_sync_and_briefing())

    yield

    if startup_sync_task and not startup_sync_task.done():
        startup_sync_task.cancel()
    scheduler.shutdown(wait=False)


app = FastAPI(
    title=settings.app_name,
    version="0.2.0",
    description=(
        "Backend FastAPI ringan untuk Sistem Pure RAG Berita Keuangan, Forex & Kalender Ekonomi "
        "(100% lokal tanpa dependensi LLM eksternal)."
    ),
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        origin.strip()
        for origin in settings.frontend_origin.split(",")
        if origin.strip()
    ]
    + [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
    ],
    allow_origin_regex=r"https://.*\.(vercel\.app|onrender\.com)",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(chat.router)
app.include_router(news.router)
app.include_router(calendar.router)
app.include_router(analytics.router)


@app.get("/api/health", tags=["System"])
def health_check():
    jobs = [
        {
            "id": job.id,
            "next_run_time": job.next_run_time.isoformat() if job.next_run_time else None,
        }
        for job in scheduler.get_jobs()
    ]
    return {
        "status": "ok",
        "app_name": settings.app_name,
        "llm_provider": "pure-rag",
        "llm_connected": True,
        "engine_mode": "Pure RAG (Lokal, Tanpa LLM)",
        "auto_sync_interval_minutes": settings.auto_sync_interval_minutes,
        "last_sync": get_last_sync_state(),
        "scheduler_jobs": jobs,
        "server_time": datetime.now(timezone.utc).isoformat(),
    }


def _resolve_static_dir() -> Path | None:
    """Mencari folder build React (untuk deployment Docker / Hugging Face Spaces)."""
    backend_dir = Path(__file__).resolve().parent.parent
    candidates = [
        backend_dir / "static",
        backend_dir.parent / "frontend" / "dist",
    ]
    for candidate in candidates:
        if (candidate / "index.html").is_file():
            return candidate
    return None


STATIC_DIR = _resolve_static_dir()
if STATIC_DIR is not None:
    assets_dir = STATIC_DIR / "assets"
    if assets_dir.is_dir():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    def serve_spa(full_path: str):
        if full_path.startswith("api/") or full_path in {"api", "docs", "redoc", "openapi.json"}:
            raise HTTPException(status_code=404, detail="Not Found")
        target_file = STATIC_DIR / full_path
        if full_path and target_file.is_file():
            return FileResponse(str(target_file))
        return FileResponse(str(STATIC_DIR / "index.html"))
