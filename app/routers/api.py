from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session, selectinload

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
from app.routers.web import get_portfolio_user
from app.schemas import (
    ContactCreate,
    ContactRead,
    ExperienceCreate,
    ExperienceRead,
    ExperienceUpdate,
    PortfolioRead,
    ProjectCreate,
    ProjectRead,
    ProjectUpdate,
    SkillCreate,
    SkillRead,
    SkillUpdate,
    TechnologyRead,
    TokenResponse,
    ToolRead,
    UserProfileRead,
    UserProfileUpdate,
    UserRead,
)
from app.security import authenticate_user, create_api_token, get_current_user_api

router = APIRouter(prefix="/api", tags=["API"])


def _serialize_profile(profile: UserProfile) -> UserProfileRead:
    data = UserProfileRead.model_validate(profile)
    data.image1_url = media_url_for(profile.image1)
    data.image2_url = media_url_for(profile.image2)
    data.cv_url = media_url_for(profile.cv)
    return data


def _serialize_tool(tool: Tool) -> ToolRead:
    data = ToolRead.model_validate(tool)
    data.image_url = media_url_for(tool.image)
    return data


def _serialize_project(project: Project) -> ProjectRead:
    return ProjectRead(
        id=project.id,
        user_profile_id=project.user_profile_id,
        name=project.name,
        description=project.description,
        image=project.image,
        image_url=media_url_for(project.image),
        live_link=project.live_link,
        github_link=project.github_link,
        order=project.order,
        technologies=[TechnologyRead.model_validate(t) for t in project.technologies],
    )


def _require_owner_profile(user: User) -> UserProfile:
    if not user.profile:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User profile does not exist for this account.",
        )
    return user.profile


# --- Auth ---

@router.post("/auth/token", response_model=TokenResponse)
def login_for_access_token(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db),
):
    user = authenticate_user(db, form_data.username, form_data.password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return TokenResponse(access_token=create_api_token(user.id))


# --- Public Portfolio Endpoints ---

@router.get("/portfolio", response_model=PortfolioRead)
def read_default_portfolio(
    username: str | None = Query(default=None),
    db: Session = Depends(get_db),
):
    user = get_portfolio_user(db, username)
    if not user or not user.profile:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Portfolio not found.")
    profile = user.profile
    return PortfolioRead(
        user=UserRead.model_validate(user),
        profile=_serialize_profile(profile),
        experiences=[ExperienceRead.model_validate(e) for e in profile.experiences],
        skills=[SkillRead.model_validate(s) for s in profile.skills],
        tools=[_serialize_tool(t) for t in profile.tools],
        projects=[_serialize_project(p) for p in profile.projects],
    )


@router.get("/portfolio/{username}", response_model=PortfolioRead)
def read_portfolio_by_username(username: str, db: Session = Depends(get_db)):
    return read_default_portfolio(username=username, db=db)


@router.post("/contact", response_model=ContactRead, status_code=status.HTTP_201_CREATED)
def create_contact_message(
    payload: ContactCreate,
    username: str | None = Query(default=None),
    db: Session = Depends(get_db),
):
    user = get_portfolio_user(db, username)
    if not user or not user.profile:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Portfolio not found.")

    contact = Contact(
        user_profile_id=user.profile.id,
        name=payload.name,
        email=str(payload.email),
        subject=payload.subject,
        message=payload.message,
    )
    db.add(contact)
    db.commit()
    db.refresh(contact)
    return contact


@router.get("/technologies", response_model=list[TechnologyRead])
def list_technologies(db: Session = Depends(get_db)):
    return db.query(Technology).order_by(Technology.name.asc()).all()


# --- Authenticated Profile Endpoints ---

@router.get("/profile", response_model=UserProfileRead)
def get_my_profile(current_user: User = Depends(get_current_user_api)):
    return _serialize_profile(_require_owner_profile(current_user))


@router.put("/profile", response_model=UserProfileRead)
def update_my_profile(
    payload: UserProfileUpdate,
    current_user: User = Depends(get_current_user_api),
    db: Session = Depends(get_db),
):
    profile = _require_owner_profile(current_user)
    updates = payload.model_dump(exclude_unset=True)

    for user_field in ("first_name", "last_name", "email"):
        if user_field in updates and updates[user_field] is not None:
            setattr(current_user, user_field, str(updates.pop(user_field)))
        else:
            updates.pop(user_field, None)

    for field, value in updates.items():
        if value is not None:
            setattr(profile, field, value)

    db.commit()
    db.refresh(profile)
    return _serialize_profile(profile)


@router.post("/profile/files", response_model=UserProfileRead)
def upload_profile_files(
    image1: UploadFile | None = File(default=None),
    image2: UploadFile | None = File(default=None),
    cv: UploadFile | None = File(default=None),
    current_user: User = Depends(get_current_user_api),
    db: Session = Depends(get_db),
):
    profile = _require_owner_profile(current_user)
    if image1 and image1.filename:
        profile.image1 = save_upload_file(image1, "profile_images", IMAGE_EXTENSIONS)
    if image2 and image2.filename:
        profile.image2 = save_upload_file(image2, "profile_images", IMAGE_EXTENSIONS)
    if cv and cv.filename:
        profile.cv = save_upload_file(cv, "cvs", CV_EXTENSIONS)

    db.commit()
    db.refresh(profile)
    return _serialize_profile(profile)


# --- Experiences CRUD ---

@router.get("/experiences", response_model=list[ExperienceRead])
def list_experiences(current_user: User = Depends(get_current_user_api)):
    profile = _require_owner_profile(current_user)
    return profile.experiences


@router.post("/experiences", response_model=ExperienceRead, status_code=status.HTTP_201_CREATED)
def create_experience(
    payload: ExperienceCreate,
    current_user: User = Depends(get_current_user_api),
    db: Session = Depends(get_db),
):
    profile = _require_owner_profile(current_user)
    exp = Experience(user_profile_id=profile.id, **payload.model_dump())
    db.add(exp)
    db.commit()
    db.refresh(exp)
    return exp


@router.put("/experiences/{experience_id}", response_model=ExperienceRead)
def update_experience(
    experience_id: int,
    payload: ExperienceUpdate,
    current_user: User = Depends(get_current_user_api),
    db: Session = Depends(get_db),
):
    profile = _require_owner_profile(current_user)
    exp = (
        db.query(Experience)
        .filter(Experience.id == experience_id, Experience.user_profile_id == profile.id)
        .first()
    )
    if not exp:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Experience not found.")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(exp, field, value)
    db.commit()
    db.refresh(exp)
    return exp


@router.delete("/experiences/{experience_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_experience(
    experience_id: int,
    current_user: User = Depends(get_current_user_api),
    db: Session = Depends(get_db),
):
    profile = _require_owner_profile(current_user)
    exp = (
        db.query(Experience)
        .filter(Experience.id == experience_id, Experience.user_profile_id == profile.id)
        .first()
    )
    if not exp:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Experience not found.")
    db.delete(exp)
    db.commit()


# --- Skills CRUD ---

@router.get("/skills", response_model=list[SkillRead])
def list_skills(current_user: User = Depends(get_current_user_api)):
    profile = _require_owner_profile(current_user)
    return profile.skills


@router.post("/skills", response_model=SkillRead, status_code=status.HTTP_201_CREATED)
def create_skill(
    payload: SkillCreate,
    current_user: User = Depends(get_current_user_api),
    db: Session = Depends(get_db),
):
    profile = _require_owner_profile(current_user)
    skill = Skill(user_profile_id=profile.id, **payload.model_dump())
    db.add(skill)
    db.commit()
    db.refresh(skill)
    return skill


@router.put("/skills/{skill_id}", response_model=SkillRead)
def update_skill(
    skill_id: int,
    payload: SkillUpdate,
    current_user: User = Depends(get_current_user_api),
    db: Session = Depends(get_db),
):
    profile = _require_owner_profile(current_user)
    skill = (
        db.query(Skill)
        .filter(Skill.id == skill_id, Skill.user_profile_id == profile.id)
        .first()
    )
    if not skill:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Skill not found.")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(skill, field, value)
    db.commit()
    db.refresh(skill)
    return skill


@router.delete("/skills/{skill_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_skill(
    skill_id: int,
    current_user: User = Depends(get_current_user_api),
    db: Session = Depends(get_db),
):
    profile = _require_owner_profile(current_user)
    skill = (
        db.query(Skill)
        .filter(Skill.id == skill_id, Skill.user_profile_id == profile.id)
        .first()
    )
    if not skill:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Skill not found.")
    db.delete(skill)
    db.commit()


# --- Tools CRUD ---

@router.get("/tools", response_model=list[ToolRead])
def list_tools(current_user: User = Depends(get_current_user_api)):
    profile = _require_owner_profile(current_user)
    return [_serialize_tool(t) for t in profile.tools]


@router.post("/tools", response_model=ToolRead, status_code=status.HTTP_201_CREATED)
def create_tool(
    name: str = Form(..., min_length=1, max_length=100),
    order: int = Form(default=1, ge=0),
    image: UploadFile = File(...),
    current_user: User = Depends(get_current_user_api),
    db: Session = Depends(get_db),
):
    profile = _require_owner_profile(current_user)
    saved_path = save_upload_file(image, "tool_icons", TOOL_ICON_EXTENSIONS)
    tool = Tool(user_profile_id=profile.id, name=name.strip(), order=order, image=saved_path)
    db.add(tool)
    db.commit()
    db.refresh(tool)
    return _serialize_tool(tool)


@router.put("/tools/{tool_id}", response_model=ToolRead)
def update_tool(
    tool_id: int,
    name: str | None = Form(default=None, min_length=1, max_length=100),
    order: int | None = Form(default=None, ge=0),
    image: UploadFile | None = File(default=None),
    current_user: User = Depends(get_current_user_api),
    db: Session = Depends(get_db),
):
    profile = _require_owner_profile(current_user)
    tool = (
        db.query(Tool)
        .filter(Tool.id == tool_id, Tool.user_profile_id == profile.id)
        .first()
    )
    if not tool:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tool not found.")
    if name is not None:
        tool.name = name.strip()
    if order is not None:
        tool.order = order
    if image and image.filename:
        tool.image = save_upload_file(image, "tool_icons", TOOL_ICON_EXTENSIONS)
    db.commit()
    db.refresh(tool)
    return _serialize_tool(tool)


@router.delete("/tools/{tool_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_tool(
    tool_id: int,
    current_user: User = Depends(get_current_user_api),
    db: Session = Depends(get_db),
):
    profile = _require_owner_profile(current_user)
    tool = (
        db.query(Tool)
        .filter(Tool.id == tool_id, Tool.user_profile_id == profile.id)
        .first()
    )
    if not tool:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tool not found.")
    db.delete(tool)
    db.commit()


# --- Projects CRUD ---

def _load_project(db: Session, project_id: int, profile_id: int) -> Project | None:
    return (
        db.query(Project)
        .options(
            selectinload(Project.project_technologies).joinedload(ProjectTechnology.technology)
        )
        .filter(Project.id == project_id, Project.user_profile_id == profile_id)
        .first()
    )


@router.get("/projects", response_model=list[ProjectRead])
def list_projects(
    current_user: User = Depends(get_current_user_api),
    db: Session = Depends(get_db),
):
    profile = _require_owner_profile(current_user)
    projects = (
        db.query(Project)
        .options(
            selectinload(Project.project_technologies).joinedload(ProjectTechnology.technology)
        )
        .filter(Project.user_profile_id == profile.id)
        .order_by(Project.order.asc())
        .all()
    )
    return [_serialize_project(p) for p in projects]


@router.post("/projects", response_model=ProjectRead, status_code=status.HTTP_201_CREATED)
def create_project(
    payload: ProjectCreate,
    current_user: User = Depends(get_current_user_api),
    db: Session = Depends(get_db),
):
    profile = _require_owner_profile(current_user)
    project = Project(
        user_profile_id=profile.id,
        name=payload.name,
        description=payload.description,
        live_link=payload.live_link,
        github_link=payload.github_link,
        order=payload.order,
    )
    db.add(project)
    db.flush()
    sync_project_technologies(db, project, payload.technologies)
    db.commit()
    loaded = _load_project(db, project.id, profile.id)
    return _serialize_project(loaded)


@router.put("/projects/{project_id}", response_model=ProjectRead)
def update_project(
    project_id: int,
    payload: ProjectUpdate,
    current_user: User = Depends(get_current_user_api),
    db: Session = Depends(get_db),
):
    profile = _require_owner_profile(current_user)
    project = _load_project(db, project_id, profile.id)
    if not project:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found.")

    data = payload.model_dump(exclude_unset=True)
    technologies = data.pop("technologies", None)
    for field, value in data.items():
        setattr(project, field, value)
    if technologies is not None:
        sync_project_technologies(db, project, technologies)

    db.commit()
    loaded = _load_project(db, project.id, profile.id)
    return _serialize_project(loaded)


@router.post("/projects/{project_id}/image", response_model=ProjectRead)
def upload_project_image(
    project_id: int,
    image: UploadFile = File(...),
    current_user: User = Depends(get_current_user_api),
    db: Session = Depends(get_db),
):
    profile = _require_owner_profile(current_user)
    project = _load_project(db, project_id, profile.id)
    if not project:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found.")

    project.image = save_upload_file(image, "project_images", IMAGE_EXTENSIONS)
    db.commit()
    loaded = _load_project(db, project.id, profile.id)
    return _serialize_project(loaded)


@router.delete("/projects/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_project(
    project_id: int,
    current_user: User = Depends(get_current_user_api),
    db: Session = Depends(get_db),
):
    profile = _require_owner_profile(current_user)
    project = _load_project(db, project_id, profile.id)
    if not project:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found.")
    db.delete(project)
    db.commit()


# --- Contacts (Owner Inbox) ---

@router.get("/contacts", response_model=list[ContactRead])
def list_contacts(current_user: User = Depends(get_current_user_api)):
    profile = _require_owner_profile(current_user)
    return profile.contacts


@router.delete("/contacts/{contact_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_contact(
    contact_id: int,
    current_user: User = Depends(get_current_user_api),
    db: Session = Depends(get_db),
):
    profile = _require_owner_profile(current_user)
    contact = (
        db.query(Contact)
        .filter(Contact.id == contact_id, Contact.user_profile_id == profile.id)
        .first()
    )
    if not contact:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Contact message not found.")
    db.delete(contact)
    db.commit()
