from typing import Annotated
from fastapi import APIRouter, Depends, Form, Request, status
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.config import settings as app_settings
from src.database.database import get_async_session as get_async_session
from src.schemas.auth import LoginSchema
from src.schemas.prompt import PromptCreateSchema, PromptUpdateSchema
from src.schemas.resume import ResumeCreateSchema, ResumeUpdateSchema
from src.schemas.user import UserCreateSchema
from src.services.auth import (
    AuthService,
    InvalidCredentialsError,
    UnauthorizedError,
)
from src.services.prompt import (
    InvalidPromptDataError,
    PromptNotFoundError,
    PromptService,
)
from src.services.resume import (
    InvalidResumeDataError,
    ResumeNotFoundError,
    ResumeService,
)
from src.services.user import (
    InvalidUserDataError,
    UserAlreadyExistsError,
    UserService,
)

templates = Jinja2Templates(directory="src/web/templates")

router = APIRouter(
    # prefix="/web",
    tags=["web"]
)

def get_auth_service(
    session: Annotated[AsyncSession, Depends(get_async_session)],
) -> AuthService:
    return AuthService(
        session=session,
        secret_key=app_settings.AUTH.AUTH_SECRET_KEY,
        max_age_seconds=app_settings.AUTH.COOKIE_MAX_AGE_SECONDS,
    )



def get_user_service(
    session: Annotated[AsyncSession, Depends(get_async_session)],
) -> UserService:
    return UserService(session)


def get_resume_service(
    session: Annotated[AsyncSession, Depends(get_async_session)],
) -> ResumeService:
    return ResumeService(session)


def get_prompt_service(
    session: Annotated[AsyncSession, Depends(get_async_session)],
) -> PromptService:
    return PromptService(session)


AuthServiceDep = Annotated[AuthService, Depends(get_auth_service)]
UserServiceDep = Annotated[UserService, Depends(get_user_service)]
ResumeServiceDep = Annotated[ResumeService, Depends(get_resume_service)]
PromptServiceDep = Annotated[PromptService, Depends(get_prompt_service)]


async def get_optional_user(request: Request, auth_service: AuthServiceDep):
    """Возвращает пользователя, если кука валидна, или None для гостя."""
    token = request.cookies.get(app_settings.AUTH.SESSION_COOKIE_NAME)
    try:
        return await auth_service.get_current_user(token)
    except UnauthorizedError:
        return None


def _normalize_optional_description(description: str | None) -> str | None:
    if description is None:
        return None
    cleaned = description.strip()
    return cleaned if cleaned else None


@router.get("/", name="web-index")
async def index_page(
    request: Request,
    current_user=Depends(get_optional_user),
):
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={"user": current_user},
    )


@router.get("/register", name="web-register")
async def register_page(
    request: Request,
    current_user=Depends(get_optional_user),
):
    if current_user is not None:
        return RedirectResponse(url=request.url_for("web-profile"), status_code=status.HTTP_303_SEE_OTHER)

    return templates.TemplateResponse(
        request=request,
        name="register.html",
    )


@router.post("/register", name="web-register-submit")
async def register_submit(
    request: Request,
    user_service: UserServiceDep,
    username: Annotated[str, Form()],
    password: Annotated[str, Form()],
):
    try:
        payload = UserCreateSchema(username=username, password=password)
        await user_service.create(payload)
    except ValidationError as e:
        first_err = e.errors()[0]["msg"] if e.errors() else "Некорректные данные"
        return templates.TemplateResponse(
            request=request,
            name="register.html",
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            context={
                "error": first_err,
                "username": username,
            },
        )
    except (UserAlreadyExistsError, InvalidUserDataError) as e:
        return templates.TemplateResponse(
            request=request,
            name="register.html",
            status_code=status.HTTP_400_BAD_REQUEST,
            context={
                "error": str(e),
                "username": username,
            },
        )

    return RedirectResponse(
        url=request.url_for("web-login").include_query_params(registered=1), # "/web/login?registered=1",
        status_code=status.HTTP_303_SEE_OTHER,
    )


@router.get("/login", name="web-login")
async def login_page(
    request: Request,
    current_user=Depends(get_optional_user),
):
    if current_user is not None:
        return RedirectResponse(url=request.url_for("web-profile"), status_code=status.HTTP_303_SEE_OTHER)

    registered = request.query_params.get("registered") == "1"
    return templates.TemplateResponse(
        request=request,
        name="login.html",
        context={"registered": registered},
    )


@router.post("/login", name="web-login-submit")
async def login_submit(
    request: Request,
    auth_service: AuthServiceDep,
    username: Annotated[str, Form()],
    password: Annotated[str, Form()],
):
    try:
        token, _user = await auth_service.login(
            LoginSchema(username=username, password=password)
        )
    except InvalidCredentialsError as e:
        return templates.TemplateResponse(
            request=request,
            name="login.html",
            status_code=status.HTTP_401_UNAUTHORIZED,
            context={
                "error": str(e),
                "username": username,
            },
        )

    response = RedirectResponse(url=request.url_for("web-profile"), status_code=status.HTTP_303_SEE_OTHER)
    response.set_cookie(
        key=app_settings.AUTH.SESSION_COOKIE_NAME,
        value=token,
        max_age=app_settings.AUTH.COOKIE_MAX_AGE_SECONDS,
        httponly=True,
        samesite="lax",
        secure=False,
        path="/",
    )
    return response


@router.post("/logout", name="web-logout")
async def logout_submit(request: Request, auth_service: AuthServiceDep):
    token = request.cookies.get(app_settings.AUTH.SESSION_COOKIE_NAME)
    _ = (token, auth_service)

    response = RedirectResponse(url=request.url_for("web-login"), status_code=status.HTTP_303_SEE_OTHER)
    response.delete_cookie(
        key=app_settings.AUTH.SESSION_COOKIE_NAME,
        httponly=True,
        samesite="lax",
        secure=False,
        path="/",
    )
    return response


@router.get("/profile", name="web-profile")
async def profile_page(
    request: Request,
    current_user=Depends(get_optional_user),
):
    if current_user is None:
        return RedirectResponse(url=request.url_for("web-login"), status_code=status.HTTP_303_SEE_OTHER)

    return templates.TemplateResponse(
        request=request,
        name="profile.html",
        context={"user": current_user},
    )


@router.get("/dashboard", name="web-dashboard")
async def dashboard_page(
    request: Request,
    current_user=Depends(get_optional_user),
):
    if current_user is None:
        return RedirectResponse(url=request.url_for("web-login"), status_code=status.HTTP_303_SEE_OTHER)

    return templates.TemplateResponse(
        request=request,
        name="dashboard.html",
        context={"user": current_user},
    )


# --- Резюме ---


@router.get("/resumes", name="web-resumes")
async def resumes_page(
    request: Request,
    resume_service: ResumeServiceDep,
    current_user=Depends(get_optional_user),
):
    if current_user is None:
        return RedirectResponse(url=request.url_for("web-login"), status_code=status.HTTP_303_SEE_OTHER)

    resumes = await resume_service.get_by_user_id(user_id=current_user.id)
    return templates.TemplateResponse(
        request=request,
        name="resumes.html",
        context={"user": current_user, "resumes": resumes},
    )


@router.get("/resumes/new", name="web-resume-create")
async def resume_create_page(
    request: Request,
    current_user=Depends(get_optional_user),
):
    if current_user is None:
        return RedirectResponse(url=request.url_for("web-login"), status_code=status.HTTP_303_SEE_OTHER)

    return templates.TemplateResponse(
        request=request,
        name="resume_form.html",
        context={
            "user": current_user,
            "resume_id": None,
            "form_action": request.url_for("web-resume-create-submit"),
            "title": "",
            "description": "",
            "content": "",
        },
    )


@router.post("/resumes/new", name="web-resume-create-submit")
async def resume_create_submit(
    request: Request,
    resume_service: ResumeServiceDep,
    title: Annotated[str, Form()],
    content: Annotated[str, Form()],
    description: Annotated[str | None, Form()] = None,
    current_user=Depends(get_optional_user),
):
    if current_user is None:
        return RedirectResponse(url=request.url_for("web-login"), status_code=status.HTTP_303_SEE_OTHER)

    normalized_desc = _normalize_optional_description(description)
    try:
        payload = ResumeCreateSchema(
            title=title,
            description=normalized_desc,
            content=content,
        )
        await resume_service.create(user_id=current_user.id, data=payload)
    except ValidationError as e:
        first_err = e.errors()[0]["msg"] if e.errors() else "Некорректные данные резюме"
        return templates.TemplateResponse(
            request=request,
            name="resume_form.html",
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            context={
                "user": current_user,
                "resume_id": None,
                "form_action": request.url_for("web-resume-create-submit"),
                "error": first_err,
                "title": title,
                "description": description or "",
                "content": content,
            },
        )
    except InvalidResumeDataError as e:
        return templates.TemplateResponse(
            request=request,
            name="resume_form.html",
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            context={
                "user": current_user,
                "resume_id": None,
                "form_action": request.url_for("web-resume-create-submit"),
                "error": str(e),
                "title": title,
                "description": description or "",
                "content": content,
            },
        )

    return RedirectResponse(url=request.url_for("web-resumes"), status_code=status.HTTP_303_SEE_OTHER)


@router.get("/resumes/{resume_id}/edit", name="web-resume-edit")
async def resume_edit_page(
    request: Request,
    resume_id: int,
    resume_service: ResumeServiceDep,
    current_user=Depends(get_optional_user),
):
    if current_user is None:
        return RedirectResponse(url=request.url_for("web-login"), status_code=status.HTTP_303_SEE_OTHER)

    try:
        resume = await resume_service.get_by_id(resume_id)
    except ResumeNotFoundError:
        return templates.TemplateResponse(
            request=request,
            name="404.html",
            status_code=status.HTTP_404_NOT_FOUND,
            context={"user": current_user},
        )

    if resume.user_id != current_user.id:
        return templates.TemplateResponse(
            request=request,
            name="404.html",
            status_code=status.HTTP_404_NOT_FOUND,
            context={"user": current_user},
        )

    return templates.TemplateResponse(
        request=request,
        name="resume_form.html",
        context={
            "user": current_user,
            "resume_id": resume.id,
            "form_action": request.url_for("web-resume-edit-submit", resume_id=resume.id),
            "title": resume.title,
            "description": resume.description or "",
            "content": resume.content,
        },
    )


@router.post("/resumes/{resume_id}/edit", name="web-resume-edit-submit")
async def resume_edit_submit(
    request: Request,
    resume_id: int,
    resume_service: ResumeServiceDep,
    title: Annotated[str, Form()],
    content: Annotated[str, Form()],
    description: Annotated[str | None, Form()] = None,
    current_user=Depends(get_optional_user),
):
    if current_user is None:
        return RedirectResponse(url=request.url_for("web-login"), status_code=status.HTTP_303_SEE_OTHER)

    try:
        existing = await resume_service.get_by_id(resume_id)
    except ResumeNotFoundError:
        return templates.TemplateResponse(
            request=request,
            name="404.html",
            status_code=status.HTTP_404_NOT_FOUND,
            context={"user": current_user},
        )

    if existing.user_id != current_user.id:
        return templates.TemplateResponse(
            request=request,
            name="404.html",
            status_code=status.HTTP_404_NOT_FOUND,
            context={"user": current_user},
        )

    normalized_desc = _normalize_optional_description(description)
    try:
        payload = ResumeUpdateSchema(
            title=title,
            description=normalized_desc,
            content=content,
        )
        await resume_service.update(resume_id, payload)
    except ValidationError as e:
        first_err = e.errors()[0]["msg"] if e.errors() else "Некорректные данные резюме"
        return templates.TemplateResponse(
            request=request,
            name="resume_form.html",
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            context={
                "user": current_user,
                "resume_id": resume_id,
                "form_action": request.url_for("web-resume-edit-submit", resume_id=resume_id),
                "error": first_err,
                "title": title,
                "description": description or "",
                "content": content,
            },
        )
    except InvalidResumeDataError as e:
        return templates.TemplateResponse(
            request=request,
            name="resume_form.html",
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            context={
                "user": current_user,
                "resume_id": resume_id,
                "form_action": request.url_for("web-resume-edit-submit", resume_id=resume_id),
                "error": str(e),
                "title": title,
                "description": description or "",
                "content": content,
            },
        )

    return RedirectResponse(url=request.url_for("web-resumes"), status_code=status.HTTP_303_SEE_OTHER)


@router.post("/resumes/{resume_id}/delete", name="web-resume-delete")
async def resume_delete_submit(
    request: Request,
    resume_id: int,
    resume_service: ResumeServiceDep,
    current_user=Depends(get_optional_user),
):
    if current_user is None:
        return RedirectResponse(url=request.url_for("web-login"), status_code=status.HTTP_303_SEE_OTHER)

    try:
        existing = await resume_service.get_by_id(resume_id)
        if existing.user_id != current_user.id:
            return templates.TemplateResponse(
                request=request,
                name="404.html",
                status_code=status.HTTP_404_NOT_FOUND,
                context={"user": current_user},
            )
        await resume_service.delete(resume_id)
    except ResumeNotFoundError:
        return templates.TemplateResponse(
            request=request,
            name="404.html",
            status_code=status.HTTP_404_NOT_FOUND,
            context={"user": current_user},
        )

    return RedirectResponse(url=request.url_for("web-resumes"), status_code=status.HTTP_303_SEE_OTHER)


# --- Промпты ---


@router.get("/prompts", name="web-prompts")
async def prompts_page(
    request: Request,
    prompt_service: PromptServiceDep,
    current_user=Depends(get_optional_user),
):
    if current_user is None:
        return RedirectResponse(url=request.url_for("web-login"), status_code=status.HTTP_303_SEE_OTHER)

    prompts = await prompt_service.get_by_user_id(user_id=current_user.id)
    return templates.TemplateResponse(
        request=request,
        name="prompts.html",
        context={"user": current_user, "prompts": prompts},
    )


@router.get("/prompts/new", name="web-prompt-create")
async def prompt_create_page(
    request: Request,
    current_user=Depends(get_optional_user),
):
    if current_user is None:
        return RedirectResponse(url=request.url_for("web-login"), status_code=status.HTTP_303_SEE_OTHER)

    return templates.TemplateResponse(
        request=request,
        name="prompt_form.html",
        context={
            "user": current_user,
            "prompt_id": None,
            "form_action": request.url_for("web-prompt-create-submit"),
            "title": "",
            "description": "",
            "content": "",
        },
    )


@router.post("/prompts/new", name="web-prompt-create-submit")
async def prompt_create_submit(
    request: Request,
    prompt_service: PromptServiceDep,
    title: Annotated[str, Form()],
    content: Annotated[str, Form()],
    description: Annotated[str | None, Form()] = None,
    current_user=Depends(get_optional_user),
):
    if current_user is None:
        return RedirectResponse(url=request.url_for("web-login"), status_code=status.HTTP_303_SEE_OTHER)

    normalized_desc = _normalize_optional_description(description)
    try:
        payload = PromptCreateSchema(
            title=title,
            description=normalized_desc,
            content=content,
        )
        await prompt_service.create(user_id=current_user.id, data=payload)
    except ValidationError as e:
        first_err = e.errors()[0]["msg"] if e.errors() else "Некорректные данные промпта"
        return templates.TemplateResponse(
            request=request,
            name="prompt_form.html",
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            context={
                "user": current_user,
                "prompt_id": None,
                "form_action": request.url_for("web-prompt-create-submit"),
                "error": first_err,
                "title": title,
                "description": description or "",
                "content": content,
            },
        )
    except InvalidPromptDataError as e:
        return templates.TemplateResponse(
            request=request,
            name="prompt_form.html",
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            context={
                "user": current_user,
                "prompt_id": None,
                "form_action": request.url_for("web-prompt-create-submit"),
                "error": str(e),
                "title": title,
                "description": description or "",
                "content": content,
            },
        )

    return RedirectResponse(url=request.url_for("web-prompts"), status_code=status.HTTP_303_SEE_OTHER)


@router.get("/prompts/{prompt_id}/edit", name="web-prompt-edit")
async def prompt_edit_page(
    request: Request,
    prompt_id: int,
    prompt_service: PromptServiceDep,
    current_user=Depends(get_optional_user),
):
    if current_user is None:
        return RedirectResponse(url=request.url_for("web-login"), status_code=status.HTTP_303_SEE_OTHER)

    try:
        prompt = await prompt_service.get_by_id(prompt_id)
    except PromptNotFoundError:
        return templates.TemplateResponse(
            request=request,
            name="404.html",
            status_code=status.HTTP_404_NOT_FOUND,
            context={"user": current_user},
        )

    if prompt.user_id != current_user.id:
        return templates.TemplateResponse(
            request=request,
            name="404.html",
            status_code=status.HTTP_404_NOT_FOUND,
            context={"user": current_user},
        )

    return templates.TemplateResponse(
        request=request,
        name="prompt_form.html",
        context={
            "user": current_user,
            "prompt_id": prompt.id,
            "form_action": request.url_for("web-prompt-edit-submit", prompt_id=prompt.id),
            "title": prompt.title,
            "description": prompt.description or "",
            "content": prompt.content,
        },
    )


@router.post("/prompts/{prompt_id}/edit", name="web-prompt-edit-submit")
async def prompt_edit_submit(
    request: Request,
    prompt_id: int,
    prompt_service: PromptServiceDep,
    title: Annotated[str, Form()],
    content: Annotated[str, Form()],
    description: Annotated[str | None, Form()] = None,
    current_user=Depends(get_optional_user),
):
    if current_user is None:
        return RedirectResponse(url=request.url_for("web-login"), status_code=status.HTTP_303_SEE_OTHER)

    try:
        existing = await prompt_service.get_by_id(prompt_id)
    except PromptNotFoundError:
        return templates.TemplateResponse(
            request=request,
            name="404.html",
            status_code=status.HTTP_404_NOT_FOUND,
            context={"user": current_user},
        )

    if existing.user_id != current_user.id:
        return templates.TemplateResponse(
            request=request,
            name="404.html",
            status_code=status.HTTP_404_NOT_FOUND,
            context={"user": current_user},
        )

    normalized_desc = _normalize_optional_description(description)
    try:
        payload = PromptUpdateSchema(
            title=title,
            description=normalized_desc,
            content=content,
        )
        await prompt_service.update(prompt_id, payload)
    except ValidationError as e:
        first_err = e.errors()[0]["msg"] if e.errors() else "Некорректные данные промпта"
        return templates.TemplateResponse(
            request=request,
            name="prompt_form.html",
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            context={
                "user": current_user,
                "prompt_id": prompt_id,
                "form_action": request.url_for("web-prompt-edit-submit", prompt_id=prompt_id),
                "error": first_err,
                "title": title,
                "description": description or "",
                "content": content,
            },
        )
    except InvalidPromptDataError as e:
        return templates.TemplateResponse(
            request=request,
            name="prompt_form.html",
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            context={
                "user": current_user,
                "prompt_id": prompt_id,
                "form_action": request.url_for("web-prompt-edit-submit", prompt_id=prompt_id),
                "error": str(e),
                "title": title,
                "description": description or "",
                "content": content,
            },
        )

    return RedirectResponse(url=request.url_for("web-prompts"), status_code=status.HTTP_303_SEE_OTHER)


@router.post("/prompts/{prompt_id}/delete", name="web-prompt-delete")
async def prompt_delete_submit(
    request: Request,
    prompt_id: int,
    prompt_service: PromptServiceDep,
    current_user=Depends(get_optional_user),
):
    if current_user is None:
        return RedirectResponse(url=request.url_for("web-login"), status_code=status.HTTP_303_SEE_OTHER)

    try:
        existing = await prompt_service.get_by_id(prompt_id)
        if existing.user_id != current_user.id:
            return templates.TemplateResponse(
                request=request,
                name="404.html",
                status_code=status.HTTP_404_NOT_FOUND,
                context={"user": current_user},
            )
        await prompt_service.delete(prompt_id)
    except PromptNotFoundError:
        return templates.TemplateResponse(
            request=request,
            name="404.html",
            status_code=status.HTTP_404_NOT_FOUND,
            context={"user": current_user},
        )

    return RedirectResponse(url=request.url_for("web-prompts"), status_code=status.HTTP_303_SEE_OTHER)

@router.get("/generator", name="web-generator")
async def generator_page(
    request: Request,
    resume_service: ResumeServiceDep,
    prompt_service: PromptServiceDep,
    current_user=Depends(get_optional_user),
):
    if current_user is None:
        return RedirectResponse(url=request.url_for("web-login"), status_code=status.HTTP_303_SEE_OTHER)

    resumes = await resume_service.get_by_user_id(user_id=current_user.id)
    prompts = await prompt_service.get_by_user_id(user_id=current_user.id)

    return templates.TemplateResponse(
        request=request,
        name="generator.html",
        context={
            "user": current_user,
            "resumes": resumes,
            "prompts": prompts,
            "resumes_json": [r.model_dump() for r in resumes],
            "prompts_json": [p.model_dump() for p in prompts],
        },
    )
