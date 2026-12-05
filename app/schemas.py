from datetime import datetime
from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    first_name: str
    last_name: str
    email: str
    full_name: str


class UserProfileUpdate(BaseModel):
    first_name: str | None = Field(default=None, max_length=150)
    last_name: str | None = Field(default=None, max_length=150)
    email: EmailStr | None = None
    designation: str | None = Field(default=None, max_length=100)
    description: str | None = None
    about_me: str | None = None
    contact_description: str | None = None
    phone: str | None = Field(default=None, max_length=20)
    experience: str | None = Field(default=None, max_length=50)
    location: str | None = Field(default=None, max_length=100)
    github: str | None = Field(default=None, max_length=200)
    linkedin: str | None = Field(default=None, max_length=200)
    instagram: str | None = Field(default=None, max_length=200)
    facebook: str | None = Field(default=None, max_length=200)


class UserProfileRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    designation: str
    description: str
    about_me: str
    contact_description: str
    phone: str
    experience: str
    location: str
    github: str
    linkedin: str
    instagram: str
    facebook: str
    image1: str
    image2: str
    cv: str
    image1_url: str = ""
    image2_url: str = ""
    cv_url: str = ""


class ExperienceBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    company: str = Field(..., min_length=1, max_length=200)
    description: str = ""
    order: int = Field(default=1, ge=0)


class ExperienceCreate(ExperienceBase):
    pass


class ExperienceUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    company: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = None
    order: int | None = Field(default=None, ge=0)


class ExperienceRead(ExperienceBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_profile_id: int


class SkillBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    percentage: int = Field(..., ge=0, le=100)
    order: int = Field(default=1, ge=0)


class SkillCreate(SkillBase):
    pass


class SkillUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    percentage: int | None = Field(default=None, ge=0, le=100)
    order: int | None = Field(default=None, ge=0)


class SkillRead(SkillBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_profile_id: int


class ToolRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_profile_id: int
    name: str
    image: str
    image_url: str = ""
    order: int


class TechnologyRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str


class ProjectCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    description: str = Field(..., min_length=1)
    live_link: str = Field(default="", max_length=200)
    github_link: str = Field(default="", max_length=200)
    order: int = Field(default=1, ge=0)
    technologies: list[str] = Field(default_factory=list)


class ProjectUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, min_length=1)
    live_link: str | None = Field(default=None, max_length=200)
    github_link: str | None = Field(default=None, max_length=200)
    order: int | None = Field(default=None, ge=0)
    technologies: list[str] | None = None


class ProjectRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_profile_id: int
    name: str
    description: str
    image: str
    image_url: str = ""
    live_link: str
    github_link: str
    order: int
    technologies: list[TechnologyRead] = Field(default_factory=list)


class ContactCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    email: EmailStr
    subject: str = Field(..., min_length=1, max_length=200)
    message: str = Field(..., min_length=1)

    @field_validator("name", "subject", "message")
    @classmethod
    def strip_required(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field cannot be empty.")
        return cleaned


class ContactRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_profile_id: int
    name: str
    email: str
    subject: str
    message: str
    created_at: datetime


class PortfolioRead(BaseModel):
    user: UserRead
    profile: UserProfileRead
    experiences: list[ExperienceRead]
    skills: list[SkillRead]
    tools: list[ToolRead]
    projects: list[ProjectRead]
