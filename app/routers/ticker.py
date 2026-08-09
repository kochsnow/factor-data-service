from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.config import build_ticker_collector, settings


router = APIRouter()


class CollectTickerRequest(BaseModel):
    symbol: str = Field(..., examples=["BTC/USDT"])
    exchange: str = Field(default=settings.DEFAULT_EXCHANGE)


class CollectTickerResponse(BaseModel):
    ok: bool
    symbol: str
    exchange: str


@router.post("/ticker", response_model=CollectTickerResponse)
def collect_ticker(req: CollectTickerRequest) -> CollectTickerResponse:
    try:
        collector = build_ticker_collector(req.exchange)
        ok = bool(collector.collect_and_store_ticker(req.symbol))
        return CollectTickerResponse(
            ok=ok,
            symbol=req.symbol,
            exchange=req.exchange,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))