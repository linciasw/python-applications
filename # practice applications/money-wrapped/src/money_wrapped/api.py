"""Money Wrapped web API (FastAPI) + the static front end.

Run locally:
    uvicorn money_wrapped.api:app --reload
then open http://127.0.0.1:8000

Design rules:
  * Stateless. Nothing is written to disk or a database. Each request carries
    everything it needs (the roast and share-card endpoints receive the
    insights back from the browser instead of the server remembering them).
  * Uploads are read into memory, analysed, and dropped when the request ends.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import JSONResponse, PlainTextResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from money_wrapped import charts
from money_wrapped.ai import ai_available
from money_wrapped.categorize import coverage
from money_wrapped.insights import Insights, detect_payday
from money_wrapped.pipeline import Analysis, analyze_file
from money_wrapped.roast import TONES, make_roast
from money_wrapped.sample_data import generate_csv
from money_wrapped.share_card import THEMES, render_share_card
from money_wrapped.slides import build_slides

MAX_UPLOAD_BYTES = 5 * 1024 * 1024  # 5 MB is years of transactions
STATIC_DIR = Path(__file__).parent / "static"

app = FastAPI(title="Money Wrapped", version="0.2.0",
              description="Spotify Wrapped for your bank statement. Nothing is stored.")


@app.middleware("http")
async def privacy_headers(request: Request, call_next):
    response = await call_next(request)
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"  # browsers/proxies must not keep results
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _figure(fig) -> dict | None:
    return None if fig is None else json.loads(fig.to_json())


def _burn_rate(a: Analysis) -> dict | None:
    df, ins = a.df, a.insights
    with_balance = df.dropna(subset=["balance"])
    if with_balance.empty:
        return None
    last = with_balance.iloc[-1]
    days_left = 30 - min(int(last["date"].day), 30)
    return {"last_balance": round(float(last["balance"]), 2),
            "avg_daily_spend": ins.avg_daily_spend,
            "days_left": days_left,
            "projected": round(float(last["balance"]) - ins.avg_daily_spend * days_left, 2)}


def build_response(a: Analysis, is_sample: bool) -> dict:
    df, ins = a.df, a.insights
    _, paydays = detect_payday(df)
    return {
        "sample": is_sample,
        "bank": a.parse.bank,
        "parse_errors": [e.model_dump() for e in a.parse.errors[:50]],
        "ai_available": ai_available(),
        "insights": ins.model_dump(mode="json"),
        "slides": [s.model_dump() for s in build_slides(ins, seed=ins.period_start.toordinal())],
        "coverage": coverage(a.transactions),
        "burn_rate": _burn_rate(a),
        "charts": {
            "sankey": _figure(charts.money_flow_sankey(df)),
            "categories": _figure(charts.category_bars(ins)),
            "drift": _figure(charts.category_drift(df)),
            "heatmap": _figure(charts.calendar_heatmap(df)),
            "weekday": _figure(charts.weekday_bars(df)),
            "payday": _figure(charts.payday_curve(df, paydays)),
            "monthly": _figure(charts.monthly_in_out(df)),
            "balance": _figure(charts.balance_line(df)),
        },
        "transactions": [{
            "date": t.date.isoformat(), "merchant": t.merchant, "category": t.category.value,
            "amount": float(t.amount), "direction": t.direction.value,
            "description": t.description, "method": t.method,
        } for t in a.transactions],
    }


def _analyze(data: bytes | str, use_ai: bool, is_sample: bool) -> dict:
    try:
        analysis = analyze_file(data, use_ai=use_ai)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    return build_response(analysis, is_sample)


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@app.get("/api/health")
def health() -> dict:
    return {"ok": True, "ai_available": ai_available()}


@app.post("/api/analyze")
async def analyze(file: UploadFile = File(...), use_ai: bool = Form(False)) -> JSONResponse:
    data = await file.read(MAX_UPLOAD_BYTES + 1)
    await file.close()
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="That file is over 5 MB. Try a shorter "
                                                    "date range.")
    if not data.strip():
        raise HTTPException(status_code=422, detail="That file is empty.")
    if b"\x00" in data[:2048]:
        raise HTTPException(status_code=422, detail="That doesn't look like a CSV file. "
                                                    "PDF statements aren't supported yet.")
    result = _analyze(data, use_ai=use_ai, is_sample=False)
    del data  # be explicit: the statement goes away with this request
    return JSONResponse(result)


@app.post("/api/sample")
def sample(profile: Literal["weekend", "saver", "subscriber"] = "weekend") -> JSONResponse:
    return JSONResponse(_analyze(generate_csv(profile=profile), use_ai=False, is_sample=True))


class RoastRequest(BaseModel):
    insights: Insights
    tone: Literal["gentle", "honest", "savage"] = "honest"
    use_ai: bool = False


@app.post("/api/roast")
def roast(req: RoastRequest) -> dict:
    text, compliment, source = make_roast(req.insights, req.tone, use_ai=req.use_ai)
    return {"roast": text, "compliment": compliment, "source": source, "tones": list(TONES)}


class ShareCardRequest(BaseModel):
    insights: Insights
    theme: str = "carnival"


@app.post("/api/share-card", response_class=Response)
def share_card(req: ShareCardRequest) -> Response:
    theme = req.theme if req.theme in THEMES else "carnival"
    png = render_share_card(req.insights, theme=theme)
    return Response(content=png, media_type="image/png",
                    headers={"Content-Disposition": 'inline; filename="money-wrapped.png"'})


@app.get("/vendor/plotly.min.js", include_in_schema=False)
def plotly_js() -> PlainTextResponse:
    """Serve Plotly.js from the installed Python package, so pages never call a CDN."""
    from plotly.offline import get_plotlyjs
    return PlainTextResponse(get_plotlyjs(), media_type="application/javascript",
                             headers={"Cache-Control": "public, max-age=604800"})


@app.get("/api/themes")
def themes() -> dict:
    return {"themes": list(THEMES)}


# The front end. Mounted last so /api/* routes win.
app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="static")
