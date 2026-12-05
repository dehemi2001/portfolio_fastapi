from datetime import datetime, timezone
from pathlib import Path
from typing import ClassVar

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    event,
    inspect,
)
from sqlalchemy.orm import Mapped, Session, mapped_column, relationship

from app.config import settings
from app.database import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _delete_media_file(relative_path: str | None) -> None:
    """Safely delete a file under settings.MEDIA_ROOT if it exists."""
    if not relative_path:
        return
    try:
        media_root = Path(settings.MEDIA_ROOT).resolve()
        candidate = (media_root / relative_path).resolve()
        # Prevent path traversal outside MEDIA_ROOT
        candidate.relative_to(media_root)
        if candidate.is_file():
            candidate.unlink(missing_ok=True)
    except (OSError, ValueError):
        pass


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    username: Mapped[str] = mapped_column(String(150), unique=True, index=True, nullable=False)
    first_name: Mapped[str] = mapped_column(String(150), default="", nullable=False)
    last_name: Mapped[str] = mapped_column(String(150), default="", nullable=False)
    email: Mapped[str] = mapped_column(String(254), default="", nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_staff: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_superuser: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    profile: Mapped["UserProfile | None"] = relationship(
        "UserProfile",
        back_populates="user",
        uselist=False,
        cascade="all, delete-orphan",
    )

    @property
    def full_name(self) -> str:
        name = f"{self.first_name} {self.last_name}".strip()
        return name or self.username

    def __repr__(self) -> str:
        return f"<User username={self.username!r}>"


class UserProfile(Base):
    __tablename__ = "user_profiles"
    FILE_FIELDS: ClassVar[tuple[str, ...]] = ("image1", "image2", "cv")

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    designation: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    about_me: Mapped[str] = mapped_column(Text, nullable=False)
    contact_description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    phone: Mapped[str] = mapped_column(String(20), default="", nullable=False)
    experience: Mapped[str] = mapped_column(String(50), nullable=False)
    location: Mapped[str] = mapped_column(String(100), nullable=False)
    github: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    linkedin: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    instagram: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    facebook: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    image1: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    image2: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    cv: Mapped[str] = mapped_column(String(255), default="", nullable=False)

    user: Mapped["User"] = relationship("User", back_populates="profile")
    experiences: Mapped[list["Experience"]] = relationship(
        "Experience",
        back_populates="user_profile",
        order_by="Experience.order",
        cascade="all, delete-orphan",
    )
    skills: Mapped[list["Skill"]] = relationship(
        "Skill",
        back_populates="user_profile",
        order_by="Skill.order",
        cascade="all, delete-orphan",
    )
    tools: Mapped[list["Tool"]] = relationship(
        "Tool",
        back_populates="user_profile",
        order_by="Tool.order",
        cascade="all, delete-orphan",
    )
    projects: Mapped[list["Project"]] = relationship(
        "Project",
        back_populates="user_profile",
        order_by="Project.order",
        cascade="all, delete-orphan",
    )
    contacts: Mapped[list["Contact"]] = relationship(
        "Contact",
        back_populates="user_profile",
        order_by="Contact.created_at.desc()",
        cascade="all, delete-orphan",
    )

    def __repr__(self) -> str:
        return f"<UserProfile id={self.id} user_id={self.user_id}>"


class Experience(Base):
    __tablename__ = "experiences"
    __table_args__ = (CheckConstraint('"order" >= 0', name="ck_experience_order_non_negative"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_profile_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("user_profiles.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    company: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    order: Mapped[int] = mapped_column(Integer, nullable=False, default=1)

    user_profile: Mapped["UserProfile"] = relationship("UserProfile", back_populates="experiences")

    def __repr__(self) -> str:
        return f"<Experience {self.name!r} at {self.company!r}>"


class Skill(Base):
    __tablename__ = "skills"
    __table_args__ = (
        CheckConstraint("percentage >= 0 AND percentage <= 100", name="ck_skill_percentage_range"),
        CheckConstraint('"order" >= 0', name="ck_skill_order_non_negative"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_profile_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("user_profiles.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    percentage: Mapped[int] = mapped_column(Integer, nullable=False)
    order: Mapped[int] = mapped_column(Integer, nullable=False, default=1)

    user_profile: Mapped["UserProfile"] = relationship("UserProfile", back_populates="skills")

    def __repr__(self) -> str:
        return f"<Skill {self.name!r} ({self.percentage}%)>"


class Tool(Base):
    __tablename__ = "tools"
    __table_args__ = (CheckConstraint('"order" >= 0', name="ck_tool_order_non_negative"),)
    FILE_FIELDS: ClassVar[tuple[str, ...]] = ("image",)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_profile_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("user_profiles.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    image: Mapped[str] = mapped_column(String(255), nullable=False)
    order: Mapped[int] = mapped_column(Integer, nullable=False, default=1)

    user_profile: Mapped["UserProfile"] = relationship("UserProfile", back_populates="tools")

    def __repr__(self) -> str:
        return f"<Tool {self.name!r}>"


class Technology(Base):
    __tablename__ = "technologies"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)

    project_technologies: Mapped[list["ProjectTechnology"]] = relationship(
        "ProjectTechnology",
        back_populates="technology",
        cascade="all, delete-orphan",
    )

    def __repr__(self) -> str:
        return f"<Technology {self.name!r}>"


class Project(Base):
    __tablename__ = "projects"
    __table_args__ = (CheckConstraint('"order" >= 0', name="ck_project_order_non_negative"),)
    FILE_FIELDS: ClassVar[tuple[str, ...]] = ("image",)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_profile_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("user_profiles.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    image: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    live_link: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    github_link: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    order: Mapped[int] = mapped_column(Integer, nullable=False, default=1)

    user_profile: Mapped["UserProfile"] = relationship("UserProfile", back_populates="projects")
    project_technologies: Mapped[list["ProjectTechnology"]] = relationship(
        "ProjectTechnology",
        back_populates="project",
        order_by="ProjectTechnology.order",
        cascade="all, delete-orphan",
    )

    @property
    def technologies(self) -> list["Technology"]:
        return [pt.technology for pt in self.project_technologies if pt.technology is not None]

    def __repr__(self) -> str:
        return f"<Project {self.name!r}>"


class ProjectTechnology(Base):
    __tablename__ = "project_technologies"
    __table_args__ = (
        UniqueConstraint("project_id", "technology_id", name="uq_project_technology"),
        CheckConstraint('"order" >= 0', name="ck_project_technology_order_non_negative"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    project_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    technology_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("technologies.id", ondelete="CASCADE"), nullable=False, index=True
    )
    order: Mapped[int] = mapped_column(Integer, nullable=False, default=1)

    project: Mapped["Project"] = relationship("Project", back_populates="project_technologies")
    technology: Mapped["Technology"] = relationship("Technology", back_populates="project_technologies")

    def __repr__(self) -> str:
        return f"<ProjectTechnology project_id={self.project_id} technology_id={self.technology_id}>"


class Contact(Base):
    __tablename__ = "contacts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_profile_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("user_profiles.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    email: Mapped[str] = mapped_column(String(254), nullable=False)
    subject: Mapped[str] = mapped_column(String(200), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    user_profile: Mapped["UserProfile"] = relationship("UserProfile", back_populates="contacts")

    def __repr__(self) -> str:
        return f"<Contact from {self.name!r} - {self.subject!r}>"


# --- SQLAlchemy Event Listeners (Equivalent to Django Signals) ---

FILE_MODELS = (UserProfile, Project, Tool)


@event.listens_for(Session, "before_flush")
def _track_file_and_technology_cleanups(session: Session, _flush_context, _instances) -> None:
    """
    Mirrors Django's pre_save/post_delete file cleanup and post_save/post_delete
    orphan Technology cleanup, executing safely with transaction boundaries.
    """
    files_to_delete: set[str] = session.info.setdefault("files_to_delete", set())

    # 1. File cleanup when file fields change on update (delete_old_file_on_update)
    for obj in session.dirty:
        if isinstance(obj, FILE_MODELS):
            state = inspect(obj)
            for field_name in obj.FILE_FIELDS:
                history = state.attrs[field_name].history
                if history.has_changes() and history.deleted:
                    old_value = history.deleted[0]
                    new_value = getattr(obj, field_name)
                    if old_value and old_value != new_value:
                        files_to_delete.add(old_value)

    # 2. File cleanup when model instances are deleted (delete_file_on_delete)
    for obj in session.deleted:
        if isinstance(obj, FILE_MODELS):
            for field_name in obj.FILE_FIELDS:
                val = getattr(obj, field_name, None)
                if val:
                    files_to_delete.add(val)

    # 3. Orphan Technology cleanup flag (cleanup_orphan_technologies)
    changed_objs = tuple(session.new) + tuple(session.dirty) + tuple(session.deleted)
    if any(isinstance(obj, (ProjectTechnology, Project)) for obj in changed_objs):
        session.info["cleanup_orphan_technologies"] = True


@event.listens_for(Session, "before_commit")
def _cleanup_orphan_technologies_before_commit(session: Session) -> None:
    """Deletes any Technology not linked to any Project right before commit."""
    # Ensure all pending Project / ProjectTechnology changes are flushed before checking orphans
    session.flush()
    if session.info.pop("cleanup_orphan_technologies", False):
        session.query(Technology).filter(~Technology.project_technologies.any()).delete(
            synchronize_session=False
        )


@event.listens_for(Session, "after_commit")
def _execute_file_deletions_after_commit(session: Session) -> None:
    """Deletes queued old/removed files only after the DB transaction commits."""
    files_to_delete: set[str] = session.info.pop("files_to_delete", set())
    for relative_path in files_to_delete:
        _delete_media_file(relative_path)


@event.listens_for(Session, "after_rollback")
def _clear_pending_cleanups_on_rollback(session: Session) -> None:
    session.info.pop("files_to_delete", None)
    session.info.pop("cleanup_orphan_technologies", None)
