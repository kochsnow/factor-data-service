from fastapi import FastAPI

from app.config import settings
from app.routers.ohlcv import router as ohlcv_router
from app.routers.ohlcv_v2 import router as ohlcv_v2_router
from app.routers.ticker import router as ticker_router
from app.routers.orderbook import router as orderbook_router
from app.routers.derivatives import router as derivatives_router


app = FastAPI(title=settings.APP_NAME, version="0.2.0")


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "service": settings.APP_NAME}


app.include_router(ohlcv_router, prefix=f"{settings.API_PREFIX}/data/collect", tags=["ohlcv"])
app.include_router(
    ohlcv_v2_router,
    prefix=f"{settings.API_V2_PREFIX}/data/collect",
    tags=["ohlcv-v2"],
)
app.include_router(ticker_router, prefix=f"{settings.API_PREFIX}/data/collect", tags=["ticker"])
app.include_router(orderbook_router, prefix=f"{settings.API_PREFIX}/data/collect", tags=["orderbook"])
app.include_router(derivatives_router, prefix=f"{settings.API_PREFIX}/data/collect", tags=["derivatives"])
