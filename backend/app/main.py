from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import (
    admin,
    auth,
    cases,
    chapters,
    documents,
    highlights,
    meta,
    notes,
    qa,
    quiz,
    search,
    study,
)
from app.core.config import settings

app = FastAPI(title=settings.app_name, version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok", "app": settings.app_name}


app.include_router(auth.router, prefix="/api")
app.include_router(chapters.router, prefix="/api")
app.include_router(documents.router, prefix="/api")
app.include_router(search.router, prefix="/api")
app.include_router(highlights.router, prefix="/api")
app.include_router(notes.router, prefix="/api")
app.include_router(study.router, prefix="/api")
app.include_router(quiz.router, prefix="/api")
app.include_router(cases.router, prefix="/api")
app.include_router(qa.router, prefix="/api")
app.include_router(meta.router, prefix="/api")
app.include_router(admin.router, prefix="/api")
