# backend/app/api/symbols_routes.py
from __future__ import annotations

from fastapi import APIRouter, Query

from ..data.symbols_loader import search, summary
from ..data.symbols_schema import SearchQuery

router = APIRouter(prefix="/api/symbols", tags=["symbols"])


@router.get("/summary")
def get_summary():
    """สรุปจำนวน symbol แยกตามตลาด"""
    return summary()


@router.get("/search")
def search_symbols(
    q: str | None = Query(None, description="ค้นหา code หรือชื่อ"),
    market: str | None = Query(None, description="TH/US/JP/HK/KR/CN/UK/DE/FR/IN/FX/COMMODITY/CRYPTO"),
    type: str | None = Query(None, description="stock/index/forex/commodity/crypto"),
    sector: str | None = None,
    limit: int = Query(50, le=500),
    offset: int = 0,
):
    """ค้นหา symbol ทุกตลาด"""
    query = SearchQuery(
        q=q, market=market, type=type, sector=sector,
        limit=limit, offset=offset,
    )
    return search(query)


@router.get("/markets")
def list_markets():
    """รายชื่อตลาดทั้งหมด"""
    s = summary()
    return {"markets": list(s["markets"].keys()), "detail": s["markets"]}