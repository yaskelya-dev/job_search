from pathlib import Path
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from src.core.config import settings
from src.api.v1.router import router as api_v1_router
from src.web.router import router as web_router, templates


app = FastAPI(
    docs_url=None if not settings.DEBUG else "/docs",
    redoc_url=None if not settings.DEBUG else "/redoc",
    openapi_url=None if not settings.DEBUG else "/openapi.json",
)

BASE_DIR = Path(__file__).resolve().parent  # поправьте путь, если main.py лежит глубже
STATIC_DIR = BASE_DIR / "web/static"    # или Path("apps/job_search/src/web/static") / Path("src/web/static")

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

@app.exception_handler(404)
async def custom_404_handler(request: Request, exc: HTTPException):
    if request.url.path.startswith("/api"):
        return JSONResponse(status_code=404, content={"detail": "Not Found"})

    return templates.TemplateResponse(
        request=request,
        name="404.html",
        status_code=404,
    )

app.include_router(api_v1_router)
app.include_router(web_router)
