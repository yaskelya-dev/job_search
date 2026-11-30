from fastapi import FastAPI

from src.core.config import settings
from src.api.router import router as api_v1_router


app = FastAPI(
    docs_url=None if not settings.DEBUG else "/docs",
    redoc_url=None if not settings.DEBUG else "/redoc",
    openapi_url=None if not settings.DEBUG else "/openapi.json",
)

app.include_router(api_v1_router)
