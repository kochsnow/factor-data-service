from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.config import build_orderbook_collector, settings


router = APIRouter()


class CollectOrderbookRequest(BaseModel):
    symbol: str = Field(..., examples=["BTC/USDT"])
    limit: int = Field(default=20, ge=1, le=1000)
    exchange: str = Field(default=settings.DEFAULT_EXCHANGE)


class CollectOrderbookResponse(BaseModel):
    ok: bool
    symbol: str
    limit: int
    exchange: str


@router.post("/orderbook", response_model=CollectOrderbookResponse)
def collect_orderbook(req: CollectOrderbookRequest) -> CollectOrderbookResponse:
    try:
        collector = build_orderbook_collector(req.exchange)
        ok = bool(collector.collect_and_store_orderbook(req.symbol, req.limit))
        return CollectOrderbookResponse(
            ok=ok,
            symbol=req.symbol,
            limit=req.limit,
            exchange=req.exchange,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))