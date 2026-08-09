from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.config import build_derivatives_collector, settings


router = APIRouter()


class CollectDerivativesRequest(BaseModel):
    symbol: str = Field(..., examples=["BTC/USDT"])
    exchange: str = Field(default=settings.DEFAULT_EXCHANGE)


class CollectDerivativesResponse(BaseModel):
    ok: bool
    symbol: str
    exchange: str


@router.post("/derivatives", response_model=CollectDerivativesResponse)
def collect_derivatives(req: CollectDerivativesRequest) -> CollectDerivativesResponse:
    try:
        collector = build_derivatives_collector(req.exchange)
        ok = bool(collector.collect_and_store_derivatives(req.symbol))
        return CollectDerivativesResponse(
            ok=ok,
            symbol=req.symbol,
            exchange=req.exchange,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))