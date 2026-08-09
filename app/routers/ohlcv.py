from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.config import build_ohlcv_collector, settings


router = APIRouter()


class CollectOHLCVRequest(BaseModel):
    symbol: str = Field(..., examples=["BTC/USDT"])
    timeframe: str = Field(default=settings.DEFAULT_TIMEFRAME)
    days_back: int = Field(default=settings.DEFAULT_DAYS_BACK, ge=1, le=365)
    exchange: str = Field(default=settings.DEFAULT_EXCHANGE)


class CollectOHLCVResponse(BaseModel):
    ok: bool
    symbol: str
    timeframe: str
    days_back: int
    exchange: str


@router.post("/ohlcv", response_model=CollectOHLCVResponse)
def collect_ohlcv(req: CollectOHLCVRequest) -> CollectOHLCVResponse:
    try:
        collector = build_ohlcv_collector(req.exchange)
        ok = bool(collector.collect_and_store_ohlcv(req.symbol, req.timeframe, days_back=req.days_back))
        return CollectOHLCVResponse(
            ok=ok,
            symbol=req.symbol,
            timeframe=req.timeframe,
            days_back=req.days_back,
            exchange=req.exchange,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
