from fastapi import APIRouter
from src.api.v1.endpoints.users import router as users_router
from src.api.v1.endpoints.prompts import router as prompts_router
from src.api.v1.endpoints.resumes import router as resumes_router
from src.api.v1.endpoints.auth import router as auth_router


router = APIRouter(prefix="/v1")
router.include_router(users_router)
router.include_router(prompts_router)
router.include_router(resumes_router)
router.include_router(auth_router)
