from __future__ import annotations

import utils.net
import utils.clients
import utils.http_session
import utils.transport
import utils.session
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from Backend.app.config import FRONTEND
from Backend.app.db import health as db_health
from Backend.app.ml.score import score_lead
from Backend.app.rag.ask import ask

app = FastAPI(title="MGC Sales Assistant")


class AskIn(BaseModel):
    question: str = Field(..., min_length=1)


class LeadIn(BaseModel):
    lead_source: str
    city: str
    budget_pkr: float
    unit_type: str
    overseas_pakistani: bool = False
    contact_count: int = 0
    lead_created_date: str


@app.get("/")
def index():
    path = FRONTEND / "index.html"
    if not path.exists():
        raise HTTPException(404, "Frontend/index.html missing")
    return FileResponse(path)


@app.get("/api/health")
def api_health():
    return db_health()


@app.post("/api/ask")
def api_ask(body: AskIn):
    return ask(body.question)


@app.post("/api/score")
def api_score(body: LeadIn):
    return {"score": score_lead(body.model_dump())}


app.mount("/static", StaticFiles(directory=str(FRONTEND)), name="static")
