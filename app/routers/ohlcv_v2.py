"""Versioned OHLCV collection endpoint with an auditable receipt."""

import logging
from datetime import datetime
from typing import Literal, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.config import build_ohlcv_collector, settings

logger = logging.getLogger(__name__)
router = APIRouter()


class CollectOHLCVV2Request(BaseModel):
    symbol: str = Field(pattern=r"^[A-Z0-9]+/[A-Z0-9]+$")
    timeframe: Literal["1m", "5m", "15m", "1h", "4h", "1d"] = Field(
        default=settings.DEFAULT_TIMEFRAME
    )
    days_back: int = Field(default=settings.DEFAULT_DAYS_BACK, ge=1, le=365)
    exchange: str = Field(
        default=settings.DEFAULT_EXCHANGE, pattern=r"^[a-z0-9_-]+$"
    )

    @field_validator("symbol", mode="before")
    @classmethod
    def normalize_symbol(cls, value: object) -> object:
        return value.strip().upper() if isinstance(value, str) else value

    @field_validator("timeframe", "exchange", mode="before")
    @classmethod
    def normalize_lowercase(cls, value: object) -> object:
        return value.strip().lower() if isinstance(value, str) else value


class CollectOHLCVV2Response(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    collection_id: str
    ok: bool
    accepted: bool
    symbol: str
    timeframe: str
    exchange: str
    requested_days_back: int
    rows_fetched: int = Field(ge=0)
    rows_written: int = Field(ge=0)
    duplicate_keys: int = Field(ge=0)
    first_event_time: Optional[datetime]
    last_event_time: Optional[datetime]
    fresh: bool
    freshness_lag_seconds: Optional[int] = Field(default=None, ge=0)
    freshness_threshold_seconds: int = Field(ge=1)
    duration_ms: int = Field(ge=0)


@router.post("/ohlcv", response_model=CollectOHLCVV2Response)
def collect_ohlcv_v2(req: CollectOHLCVV2Request) -> CollectOHLCVV2Response:
    try:
        collector = build_ohlcv_collector(req.exchange)
        receipt = collector.collect_and_store_ohlcv_with_receipt(
            req.symbol, req.timeframe, days_back=req.days_back
        )
        return CollectOHLCVV2Response.model_validate(receipt)
    except Exception as exc:
        logger.error("OHLCV v2 collection failed (%s)", type(exc).__name__)
        raise HTTPException(
            status_code=502, detail="OHLCV collection failed"
        ) from exc
