from datetime import datetime, timezone
from pathlib import Path

from fastapi import APIRouter, Depends, Form, HTTPException, Request, status
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from pydantic import EmailStr, TypeAdapter, ValidationError
from sqlalchemy.orm import Session, joinedload, selectinload

from app.config import settings
from app.database import get_db
from app.file_utils import media_url_for
from app.models import Contact, Project, ProjectTechnology, User, UserProfile

router = APIRouter(tags=["Web"])
templates = Jinja2Templates(directory=str(settings.TEMPLATES_DIR))
templates.env.globals["media_url"] = media_url_for

_email_adapter = TypeAdapter(EmailStr)


def get_portfolio_user(db: Session, username: str | None = None) -> User | None:
    query = (
        db.query(User)
        .join(UserProfile, User.id == UserProfile.user_id)
        .options(
            joinedload(User.profile).selectinload(UserProfile.experiences),
            joinedload(User.profile).selectinload(UserProfile.skills),
            joinedload(User.profile).selectinload(UserProfile.tools),
            joinedload(User.profile)
            .selectinload(UserProfile.projects)
            .selectinload(Project.project_technologies)
            .joinedload(ProjectTechnology.technology),
        )
    )
    if username:
        return query.filter(User.username == username).first()

    default_user = query.filter(User.username == settings.DEFAULT_USERNAME).first()
    if default_user:
        return default_user
    return query.order_by(User.id.asc()).first()


def _render_portfolio(request: Request, db: Session, username: str | None = None) -> HTMLResponse:
    user = get_portfolio_user(db, username)
    if not user or not user.profile:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Portfolio profile not found.",
        )

    profile = user.profile
    contact_action = f"/u/{user.username}/contact" if username else "/contact"
    cv_download_url = f"/u/{user.username}/cv" if username else "/cv"

    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={
            "user": user,
            "profile": profile,
            "experiences": profile.experiences,
            "skills": profile.skills,
            "tools": profile.tools,
            "projects": profile.projects,
            "contact_action": contact_action,
            "cv_download_url": cv_download_url,
            "contact_sent": request.query_params.get("sent") == "1",
            "contact_error": request.query_params.get("error", ""),
            "current_year": datetime.now(timezone.utc).year,
        },
    )


@router.get("/", response_class=HTMLResponse)
def portfolio_home(request: Request, db: Session = Depends(get_db)):
    return _render_portfolio(request, db, username=None)


@router.get("/u/{username}", response_class=HTMLResponse)
def portfolio_by_username(username: str, request: Request, db: Session = Depends(get_db)):
    return _render_portfolio(request, db, username=username)


def _handle_contact_submission(
    request: Request,
    db: Session,
    username: str | None,
    name: str,
    email: str,
    subject: str,
    message: str,
):
    user = get_portfolio_user(db, username)
    if not user or not user.profile:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Portfolio profile not found.")

    wants_json = "application/json" in request.headers.get("accept", "").lower()
    redirect_base = f"/u/{user.username}" if username else "/"

    cleaned_name = name.strip()
    cleaned_subject = subject.strip()
    cleaned_message = message.strip()
    cleaned_email = email.strip()

    error_msg = ""
    if not cleaned_name or not cleaned_subject or not cleaned_message:
        error_msg = "Please fill in all required fields."
    else:
        try:
            _email_adapter.validate_python(cleaned_email)
        except ValidationError:
            error_msg = "Please enter a valid email address."

    if error_msg:
        if wants_json:
            return JSONResponse({"detail": error_msg}, status_code=status.HTTP_400_BAD_REQUEST)
        return RedirectResponse(
            url=f"{redirect_base}?error={error_msg}#contact",
            status_code=status.HTTP_303_SEE_OTHER,
        )

    contact = Contact(
        user_profile_id=user.profile.id,
        name=cleaned_name[:100],
        email=cleaned_email[:254],
        subject=cleaned_subject[:200],
        message=cleaned_message,
    )
    db.add(contact)
    db.commit()
    db.refresh(contact)

    if wants_json:
        return JSONResponse(
            {"message": "Thank you! Your message has been sent.", "id": contact.id},
            status_code=status.HTTP_201_CREATED,
        )
    return RedirectResponse(url=f"{redirect_base}?sent=1#contact", status_code=status.HTTP_303_SEE_OTHER)


@router.post("/contact")
def submit_contact_default(
    request: Request,
    name: str = Form(...),
    email: str = Form(...),
    subject: str = Form(...),
    message: str = Form(...),
    db: Session = Depends(get_db),
):
    return _handle_contact_submission(request, db, None, name, email, subject, message)


@router.post("/u/{username}/contact")
def submit_contact_for_user(
    username: str,
    request: Request,
    name: str = Form(...),
    email: str = Form(...),
    subject: str = Form(...),
    message: str = Form(...),
    db: Session = Depends(get_db),
):
    return _handle_contact_submission(request, db, username, name, email, subject, message)


def _download_cv(db: Session, username: str | None) -> FileResponse:
    user = get_portfolio_user(db, username)
    if not user or not user.profile or not user.profile.cv:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="CV not available.")

    media_root = Path(settings.MEDIA_ROOT).resolve()
    cv_path = (media_root / user.profile.cv).resolve()
    try:
        cv_path.relative_to(media_root)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="CV not available.") from exc

    if not cv_path.is_file():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="CV file not found on disk.")

    download_name = f"{user.username}_CV{cv_path.suffix}"
    return FileResponse(path=cv_path, filename=download_name)


@router.get("/cv")
def download_cv_default(db: Session = Depends(get_db)):
    return _download_cv(db, None)


@router.get("/u/{username}/cv")
def download_cv_for_user(username: str, db: Session = Depends(get_db)):
    return _download_cv(db, username)
