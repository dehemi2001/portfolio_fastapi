from urllib.parse import quote_plus

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile, status
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session, selectinload

from app.config import settings
from app.database import get_db
from app.file_utils import (
    CV_EXTENSIONS,
    IMAGE_EXTENSIONS,
    TOOL_ICON_EXTENSIONS,
    media_url_for,
    save_upload_file,
    sync_project_technologies,
)
from app.models import (
    Contact,
    Experience,
    Project,
    ProjectTechnology,
    Skill,
    Technology,
    Tool,
    User,
    UserProfile,
)
from app.security import (
    authenticate_user,
    create_session_token,
    get_session_user,
    hash_password,
)

router = APIRouter(prefix="/admin", tags=["Admin"])
templates = Jinja2Templates(directory=str(settings.TEMPLATES_DIR))
templates.env.globals["media_url"] = media_url_for


def _redirect_with_msg(path: str, msg: str = "", error: str = "") -> RedirectResponse:
    params = []
    if msg:
        params.append(f"msg={quote_plus(msg)}")
    if error:
        params.append(f"error={quote_plus(error)}")
    query = f"?{'&'.join(params)}" if params else ""
    return RedirectResponse(url=f"{path}{query}", status_code=status.HTTP_303_SEE_OTHER)


def _require_admin(request: Request, db: Session) -> User | RedirectResponse:
    user = get_session_user(request, db)
    if not user or not user.profile:
        return RedirectResponse(url="/admin/login", status_code=status.HTTP_303_SEE_OTHER)
    return user


# --- Auth ---

@router.get("/login", response_class=HTMLResponse)
def admin_login_page(request: Request, db: Session = Depends(get_db)):
    if get_session_user(request, db):
        return RedirectResponse(url="/admin", status_code=status.HTTP_303_SEE_OTHER)
    return templates.TemplateResponse(
        request=request,
        name="admin/login.html",
        context={"error": request.query_params.get("error", "")},
    )


@router.post("/login")
def admin_login_submit(
    request: Request,
    username: str = Form(...),
    password: str = Form(...),
    db: Session = Depends(get_db),
):
    user = authenticate_user(db, username.strip(), password)
    if not user or not user.profile:
        return templates.TemplateResponse(
            request=request,
            name="admin/login.html",
            context={"error": "Invalid username or password."},
            status_code=status.HTTP_401_UNAUTHORIZED,
        )

    response = RedirectResponse(url="/admin", status_code=status.HTTP_303_SEE_OTHER)
    response.set_cookie(
        key=settings.SESSION_COOKIE_NAME,
        value=create_session_token(user.id),
        max_age=settings.SESSION_MAX_AGE,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
    )
    return response


@router.post("/logout")
def admin_logout():
    response = RedirectResponse(url="/admin/login", status_code=status.HTTP_303_SEE_OTHER)
    response.delete_cookie(settings.SESSION_COOKIE_NAME)
    return response


# --- Dashboard ---

@router.get("", response_class=HTMLResponse)
@router.get("/", response_class=HTMLResponse)
def admin_dashboard(request: Request, db: Session = Depends(get_db)):
    auth = _require_admin(request, db)
    if isinstance(auth, RedirectResponse):
        return auth

    profile = auth.profile
    stats = {
        "experiences": db.query(Experience).filter(Experience.user_profile_id == profile.id).count(),
        "skills": db.query(Skill).filter(Skill.user_profile_id == profile.id).count(),
        "tools": db.query(Tool).filter(Tool.user_profile_id == profile.id).count(),
        "projects": db.query(Project).filter(Project.user_profile_id == profile.id).count(),
        "technologies": db.query(Technology).count(),
        "contacts": db.query(Contact).filter(Contact.user_profile_id == profile.id).count(),
    }
    recent_contacts = (
        db.query(Contact)
        .filter(Contact.user_profile_id == profile.id)
        .order_by(Contact.created_at.desc())
        .limit(5)
        .all()
    )

    return templates.TemplateResponse(
        request=request,
        name="admin/dashboard.html",
        context={
            "active_nav": "dashboard",
            "user": auth,
            "profile": profile,
            "stats": stats,
            "recent_contacts": recent_contacts,
            "msg": request.query_params.get("msg", ""),
            "error": request.query_params.get("error", ""),
        },
    )


# --- Profile ---

@router.get("/profile", response_class=HTMLResponse)
def admin_profile_page(request: Request, db: Session = Depends(get_db)):
    auth = _require_admin(request, db)
    if isinstance(auth, RedirectResponse):
        return auth

    return templates.TemplateResponse(
        request=request,
        name="admin/profile.html",
        context={
            "active_nav": "profile",
            "user": auth,
            "profile": auth.profile,
            "msg": request.query_params.get("msg", ""),
            "error": request.query_params.get("error", ""),
        },
    )


@router.post("/profile")
def admin_profile_update(
    request: Request,
    first_name: str = Form(""),
    last_name: str = Form(""),
    email: str = Form(""),
    new_password: str = Form(""),
    designation: str = Form(...),
    description: str = Form(...),
    about_me: str = Form(...),
    contact_description: str = Form(""),
    phone: str = Form(""),
    experience: str = Form(...),
    location: str = Form(...),
    github: str = Form(""),
    linkedin: str = Form(""),
    instagram: str = Form(""),
    facebook: str = Form(""),
    image1: UploadFile | None = File(default=None),
    image2: UploadFile | None = File(default=None),
    cv: UploadFile | None = File(default=None),
    db: Session = Depends(get_db),
):
    auth = _require_admin(request, db)
    if isinstance(auth, RedirectResponse):
        return auth

    profile = auth.profile
    auth.first_name = first_name.strip()
    auth.last_name = last_name.strip()
    auth.email = email.strip()
    if new_password.strip():
        auth.password_hash = hash_password(new_password.strip())

    profile.designation = designation.strip()
    profile.description = description.strip()
    profile.about_me = about_me.strip()
    profile.contact_description = contact_description.strip()
    profile.phone = phone.strip()
    profile.experience = experience.strip()
    profile.location = location.strip()
    profile.github = github.strip()
    profile.linkedin = linkedin.strip()
    profile.instagram = instagram.strip()
    profile.facebook = facebook.strip()

    try:
        if image1 and image1.filename:
            profile.image1 = save_upload_file(image1, "profile_images", IMAGE_EXTENSIONS)
        if image2 and image2.filename:
            profile.image2 = save_upload_file(image2, "profile_images", IMAGE_EXTENSIONS)
        if cv and cv.filename:
            profile.cv = save_upload_file(cv, "cvs", CV_EXTENSIONS)
    except HTTPException as exc:
        db.rollback()
        return _redirect_with_msg("/admin/profile", error=str(exc.detail))

    db.commit()
    return _redirect_with_msg("/admin/profile", msg="Profile updated successfully.")


# --- Experiences ---

@router.get("/experiences", response_class=HTMLResponse)
def admin_experiences_page(request: Request, db: Session = Depends(get_db)):
    auth = _require_admin(request, db)
    if isinstance(auth, RedirectResponse):
        return auth

    items = (
        db.query(Experience)
        .filter(Experience.user_profile_id == auth.profile.id)
        .order_by(Experience.order.asc())
        .all()
    )
    return templates.TemplateResponse(
        request=request,
        name="admin/experiences.html",
        context={
            "active_nav": "experiences",
            "user": auth,
            "experiences": items,
            "next_order": (items[-1].order + 1) if items else 1,
            "msg": request.query_params.get("msg", ""),
            "error": request.query_params.get("error", ""),
        },
    )


@router.post("/experiences")
def admin_experiences_create(
    request: Request,
    name: str = Form(...),
    company: str = Form(...),
    description: str = Form(""),
    order: int = Form(1),
    db: Session = Depends(get_db),
):
    auth = _require_admin(request, db)
    if isinstance(auth, RedirectResponse):
        return auth

    if order < 0:
        return _redirect_with_msg("/admin/experiences", error="Order must be 0 or greater.")

    db.add(
        Experience(
            user_profile_id=auth.profile.id,
            name=name.strip(),
            company=company.strip(),
            description=description.strip(),
            order=order,
        )
    )
    db.commit()
    return _redirect_with_msg("/admin/experiences", msg="Experience added.")


@router.post("/experiences/{item_id}/update")
def admin_experiences_update(
    item_id: int,
    request: Request,
    name: str = Form(...),
    company: str = Form(...),
    description: str = Form(""),
    order: int = Form(1),
    db: Session = Depends(get_db),
):
    auth = _require_admin(request, db)
    if isinstance(auth, RedirectResponse):
        return auth

    item = (
        db.query(Experience)
        .filter(Experience.id == item_id, Experience.user_profile_id == auth.profile.id)
        .first()
    )
    if not item:
        return _redirect_with_msg("/admin/experiences", error="Experience not found.")
    if order < 0:
        return _redirect_with_msg("/admin/experiences", error="Order must be 0 or greater.")

    item.name = name.strip()
    item.company = company.strip()
    item.description = description.strip()
    item.order = order
    db.commit()
    return _redirect_with_msg("/admin/experiences", msg="Experience updated.")


@router.post("/experiences/{item_id}/delete")
def admin_experiences_delete(item_id: int, request: Request, db: Session = Depends(get_db)):
    auth = _require_admin(request, db)
    if isinstance(auth, RedirectResponse):
        return auth

    item = (
        db.query(Experience)
        .filter(Experience.id == item_id, Experience.user_profile_id == auth.profile.id)
        .first()
    )
    if item:
        db.delete(item)
        db.commit()
    return _redirect_with_msg("/admin/experiences", msg="Experience deleted.")


# --- Skills ---

@router.get("/skills", response_class=HTMLResponse)
def admin_skills_page(request: Request, db: Session = Depends(get_db)):
    auth = _require_admin(request, db)
    if isinstance(auth, RedirectResponse):
        return auth

    items = (
        db.query(Skill)
        .filter(Skill.user_profile_id == auth.profile.id)
        .order_by(Skill.order.asc())
        .all()
    )
    return templates.TemplateResponse(
        request=request,
        name="admin/skills.html",
        context={
            "active_nav": "skills",
            "user": auth,
            "skills": items,
            "next_order": (items[-1].order + 1) if items else 1,
            "msg": request.query_params.get("msg", ""),
            "error": request.query_params.get("error", ""),
        },
    )


@router.post("/skills")
def admin_skills_create(
    request: Request,
    name: str = Form(...),
    percentage: int = Form(...),
    order: int = Form(1),
    db: Session = Depends(get_db),
):
    auth = _require_admin(request, db)
    if isinstance(auth, RedirectResponse):
        return auth

    if not (0 <= percentage <= 100) or order < 0:
        return _redirect_with_msg(
            "/admin/skills", error="Percentage must be 0–100 and order must be >= 0."
        )

    db.add(
        Skill(
            user_profile_id=auth.profile.id,
            name=name.strip(),
            percentage=percentage,
            order=order,
        )
    )
    db.commit()
    return _redirect_with_msg("/admin/skills", msg="Skill added.")


@router.post("/skills/{item_id}/update")
def admin_skills_update(
    item_id: int,
    request: Request,
    name: str = Form(...),
    percentage: int = Form(...),
    order: int = Form(1),
    db: Session = Depends(get_db),
):
    auth = _require_admin(request, db)
    if isinstance(auth, RedirectResponse):
        return auth

    item = (
        db.query(Skill)
        .filter(Skill.id == item_id, Skill.user_profile_id == auth.profile.id)
        .first()
    )
    if not item:
        return _redirect_with_msg("/admin/skills", error="Skill not found.")
    if not (0 <= percentage <= 100) or order < 0:
        return _redirect_with_msg(
            "/admin/skills", error="Percentage must be 0–100 and order must be >= 0."
        )

    item.name = name.strip()
    item.percentage = percentage
    item.order = order
    db.commit()
    return _redirect_with_msg("/admin/skills", msg="Skill updated.")


@router.post("/skills/{item_id}/delete")
def admin_skills_delete(item_id: int, request: Request, db: Session = Depends(get_db)):
    auth = _require_admin(request, db)
    if isinstance(auth, RedirectResponse):
        return auth

    item = (
        db.query(Skill)
        .filter(Skill.id == item_id, Skill.user_profile_id == auth.profile.id)
        .first()
    )
    if item:
        db.delete(item)
        db.commit()
    return _redirect_with_msg("/admin/skills", msg="Skill deleted.")


# --- Tools ---

@router.get("/tools", response_class=HTMLResponse)
def admin_tools_page(request: Request, db: Session = Depends(get_db)):
    auth = _require_admin(request, db)
    if isinstance(auth, RedirectResponse):
        return auth

    items = (
        db.query(Tool)
        .filter(Tool.user_profile_id == auth.profile.id)
        .order_by(Tool.order.asc())
        .all()
    )
    return templates.TemplateResponse(
        request=request,
        name="admin/tools.html",
        context={
            "active_nav": "tools",
            "user": auth,
            "tools": items,
            "next_order": (items[-1].order + 1) if items else 1,
            "msg": request.query_params.get("msg", ""),
            "error": request.query_params.get("error", ""),
        },
    )


@router.post("/tools")
def admin_tools_create(
    request: Request,
    name: str = Form(...),
    order: int = Form(1),
    image: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    auth = _require_admin(request, db)
    if isinstance(auth, RedirectResponse):
        return auth

    if order < 0:
        return _redirect_with_msg("/admin/tools", error="Order must be 0 or greater.")

    try:
        saved_path = save_upload_file(image, "tool_icons", TOOL_ICON_EXTENSIONS)
    except HTTPException as exc:
        return _redirect_with_msg("/admin/tools", error=str(exc.detail))

    db.add(Tool(user_profile_id=auth.profile.id, name=name.strip(), order=order, image=saved_path))
    db.commit()
    return _redirect_with_msg("/admin/tools", msg="Tool added.")


@router.post("/tools/{item_id}/update")
def admin_tools_update(
    item_id: int,
    request: Request,
    name: str = Form(...),
    order: int = Form(1),
    image: UploadFile | None = File(default=None),
    db: Session = Depends(get_db),
):
    auth = _require_admin(request, db)
    if isinstance(auth, RedirectResponse):
        return auth

    item = (
        db.query(Tool)
        .filter(Tool.id == item_id, Tool.user_profile_id == auth.profile.id)
        .first()
    )
    if not item:
        return _redirect_with_msg("/admin/tools", error="Tool not found.")
    if order < 0:
        return _redirect_with_msg("/admin/tools", error="Order must be 0 or greater.")

    item.name = name.strip()
    item.order = order
    if image and image.filename:
        try:
            item.image = save_upload_file(image, "tool_icons", TOOL_ICON_EXTENSIONS)
        except HTTPException as exc:
            db.rollback()
            return _redirect_with_msg("/admin/tools", error=str(exc.detail))
    db.commit()
    return _redirect_with_msg("/admin/tools", msg="Tool updated.")


@router.post("/tools/{item_id}/delete")
def admin_tools_delete(item_id: int, request: Request, db: Session = Depends(get_db)):
    auth = _require_admin(request, db)
    if isinstance(auth, RedirectResponse):
        return auth

    item = (
        db.query(Tool)
        .filter(Tool.id == item_id, Tool.user_profile_id == auth.profile.id)
        .first()
    )
    if item:
        db.delete(item)
        db.commit()
    return _redirect_with_msg("/admin/tools", msg="Tool deleted.")


# --- Projects ---

@router.get("/projects", response_class=HTMLResponse)
def admin_projects_page(request: Request, db: Session = Depends(get_db)):
    auth = _require_admin(request, db)
    if isinstance(auth, RedirectResponse):
        return auth

    projects = (
        db.query(Project)
        .options(
            selectinload(Project.project_technologies).joinedload(ProjectTechnology.technology)
        )
        .filter(Project.user_profile_id == auth.profile.id)
        .order_by(Project.order.asc())
        .all()
    )
    all_technologies = db.query(Technology).order_by(Technology.name.asc()).all()
    return templates.TemplateResponse(
        request=request,
        name="admin/projects.html",
        context={
            "active_nav": "projects",
            "user": auth,
            "projects": projects,
            "technologies": all_technologies,
            "next_order": (projects[-1].order + 1) if projects else 1,
            "msg": request.query_params.get("msg", ""),
            "error": request.query_params.get("error", ""),
        },
    )


@router.post("/projects")
def admin_projects_create(
    request: Request,
    name: str = Form(...),
    description: str = Form(...),
    live_link: str = Form(""),
    github_link: str = Form(""),
    technologies: str = Form(""),
    order: int = Form(1),
    image: UploadFile | None = File(default=None),
    db: Session = Depends(get_db),
):
    auth = _require_admin(request, db)
    if isinstance(auth, RedirectResponse):
        return auth

    if order < 0:
        return _redirect_with_msg("/admin/projects", error="Order must be 0 or greater.")

    saved_image = ""
    if image and image.filename:
        try:
            saved_image = save_upload_file(image, "project_images", IMAGE_EXTENSIONS)
        except HTTPException as exc:
            return _redirect_with_msg("/admin/projects", error=str(exc.detail))

    project = Project(
        user_profile_id=auth.profile.id,
        name=name.strip(),
        description=description.strip(),
        live_link=live_link.strip(),
        github_link=github_link.strip(),
        order=order,
        image=saved_image,
    )
    db.add(project)
    db.flush()
    tech_list = [t.strip() for t in technologies.split(",") if t.strip()]
    sync_project_technologies(db, project, tech_list)
    db.commit()
    return _redirect_with_msg("/admin/projects", msg="Project added.")


@router.post("/projects/{item_id}/update")
def admin_projects_update(
    item_id: int,
    request: Request,
    name: str = Form(...),
    description: str = Form(...),
    live_link: str = Form(""),
    github_link: str = Form(""),
    technologies: str = Form(""),
    order: int = Form(1),
    image: UploadFile | None = File(default=None),
    db: Session = Depends(get_db),
):
    auth = _require_admin(request, db)
    if isinstance(auth, RedirectResponse):
        return auth

    project = (
        db.query(Project)
        .options(
            selectinload(Project.project_technologies).joinedload(ProjectTechnology.technology)
        )
        .filter(Project.id == item_id, Project.user_profile_id == auth.profile.id)
        .first()
    )
    if not project:
        return _redirect_with_msg("/admin/projects", error="Project not found.")
    if order < 0:
        return _redirect_with_msg("/admin/projects", error="Order must be 0 or greater.")

    project.name = name.strip()
    project.description = description.strip()
    project.live_link = live_link.strip()
    project.github_link = github_link.strip()
    project.order = order

    if image and image.filename:
        try:
            project.image = save_upload_file(image, "project_images", IMAGE_EXTENSIONS)
        except HTTPException as exc:
            db.rollback()
            return _redirect_with_msg("/admin/projects", error=str(exc.detail))

    tech_list = [t.strip() for t in technologies.split(",") if t.strip()]
    sync_project_technologies(db, project, tech_list)
    db.commit()
    return _redirect_with_msg("/admin/projects", msg="Project updated.")


@router.post("/projects/{item_id}/delete")
def admin_projects_delete(item_id: int, request: Request, db: Session = Depends(get_db)):
    auth = _require_admin(request, db)
    if isinstance(auth, RedirectResponse):
        return auth

    project = (
        db.query(Project)
        .options(selectinload(Project.project_technologies))
        .filter(Project.id == item_id, Project.user_profile_id == auth.profile.id)
        .first()
    )
    if project:
        db.delete(project)
        db.commit()
    return _redirect_with_msg("/admin/projects", msg="Project deleted.")


# --- Contacts ---

@router.get("/contacts", response_class=HTMLResponse)
def admin_contacts_page(request: Request, db: Session = Depends(get_db)):
    auth = _require_admin(request, db)
    if isinstance(auth, RedirectResponse):
        return auth

    contacts = (
        db.query(Contact)
        .filter(Contact.user_profile_id == auth.profile.id)
        .order_by(Contact.created_at.desc())
        .all()
    )
    return templates.TemplateResponse(
        request=request,
        name="admin/contacts.html",
        context={
            "active_nav": "contacts",
            "user": auth,
            "contacts": contacts,
            "msg": request.query_params.get("msg", ""),
            "error": request.query_params.get("error", ""),
        },
    )


@router.post("/contacts/{item_id}/delete")
def admin_contacts_delete(item_id: int, request: Request, db: Session = Depends(get_db)):
    auth = _require_admin(request, db)
    if isinstance(auth, RedirectResponse):
        return auth

    contact = (
        db.query(Contact)
        .filter(Contact.id == item_id, Contact.user_profile_id == auth.profile.id)
        .first()
    )
    if contact:
        db.delete(contact)
        db.commit()
    return _redirect_with_msg("/admin/contacts", msg="Message deleted.")
