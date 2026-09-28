import os
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import logging
from fastapi.staticfiles import StaticFiles

from src.config import settings
from src.api.routers import (
    auth,
    bets,
    clv,
    performance,
    subscription,
    billing,
    history,
    account,
    contact,
    oauth,
    admin,
    analytics,
    seo,
    breakdowns,
    video,
    alerts,
)

app = FastAPI(
    title="Quant Betting Terminal API",
    description="Commercial API Backend for Quant Betting Product",
    version="1.0.0"
)

allowed_origins = [origin.strip() for origin in settings.CORS_ORIGINS.split(",") if origin.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

logger = logging.getLogger(__name__)


@app.exception_handler(Exception)
async def unhandled_exception_handler(request, exc):
    """
    Без этого хендлера необработанное исключение уходит мимо CORSMiddleware:
    ответ 500 приходит без Access-Control-Allow-Origin, браузер его отбрасывает,
    и fetch() падает с 'Failed to fetch' вместо честного статуса 500.
    """
    logger.exception("Unhandled error on %s %s", request.method, request.url.path)
    return JSONResponse(status_code=500, content={"detail": "Internal server error"})


app.include_router(auth.router, prefix="/api/v1")
app.include_router(bets.router, prefix="/api/v1")
app.include_router(clv.router, prefix="/api/v1")
app.include_router(performance.router, prefix="/api/v1")
app.include_router(subscription.router, prefix="/api/v1")
app.include_router(billing.router, prefix="/api/v1")
app.include_router(history.router, prefix="/api/v1")
app.include_router(account.router, prefix="/api/v1")
app.include_router(contact.router, prefix="/api/v1")
app.include_router(oauth.router, prefix="/api/v1")
app.include_router(admin.router, prefix="/api/v1")
app.include_router(analytics.router, prefix="/api/v1")
app.include_router(seo.router, prefix="/api/v1")
app.include_router(breakdowns.router, prefix="/api/v1")
app.include_router(video.router, prefix="/api/v1")
app.include_router(alerts.router, prefix="/api/v1")
# Public compatibility route for frontend pages:
# frontend fetches API_BASE + /breakdowns, while the main API namespace is /api/v1/breakdowns.
# Keep both routes to avoid 404 and preserve existing clients.
app.include_router(breakdowns.router)


# StaticFiles: раздаём ТОЛЬКО uploads/videos (готовые .mp4 + превью).
# music/ и _bg_cache/ (сток) наружу не светим. Путь совпадает с /media/videos/... в роутере.
_VIDEOS_DIR = os.path.join(os.environ.get('VIDEO_OUTPUT_DIR', 'uploads/videos'))
os.makedirs(_VIDEOS_DIR, exist_ok=True)
app.mount('/media/videos', StaticFiles(directory=_VIDEOS_DIR), name='media-videos')


@app.get("/health", tags=["System"])
def health_check():
    return {
        "status": "ok",
        "service": "quant-betting-api",
        "env": settings.APP_ENV,
    }
