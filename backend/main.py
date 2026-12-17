"""Main FastAPI application entry point."""

from __future__ import annotations

import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.database import SessionLocal
from backend.routers import academics, admin_security, auth, certificates, chatbot, ml_and_risk
from backend.seed import init_and_seed_db
from src.academic_ml import ensure_academic_models_ready


@asynccontextmanager
async def lifespan(app: FastAPI):
    with SessionLocal() as db:
        init_and_seed_db(db)
    ensure_academic_models_ready()
    yield


app = FastAPI(
    title="AI-Powered Student Performance Prediction & Academic Analytics API",
    description="REST API for Student Performance ML Prediction, Academic Analytics, Certificate Management, Smart Academic Assistant Chatbot, and Fraud/Anomaly Login Monitoring.",
    version="2.0.0",
    lifespan=lifespan,
)

_extra_origins = [o.strip() for o in os.environ.get("CORS_ORIGINS", "").split(",") if o.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        *_extra_origins,
    ],
    allow_origin_regex=r"https://.*\.onrender\.com",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(academics.router)
app.include_router(ml_and_risk.router)
app.include_router(certificates.router)
app.include_router(chatbot.router)
app.include_router(admin_security.router)


@app.get("/api/health", tags=["Health"])
def health_check():
    return {"status": "ok", "service": "Smart Academic Analytics & ML API"}
