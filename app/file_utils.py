import re
import shutil
import uuid
from pathlib import Path

from fastapi import HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app.config import settings
from app.models import Project, ProjectTechnology, Technology

IMAGE_EXTENSIONS: set[str] = {"png", "jpg", "jpeg", "webp", "gif"}
TOOL_ICON_EXTENSIONS: set[str] = {"svg", "png", "jpg", "jpeg"}
CV_EXTENSIONS: set[str] = {"pdf", "doc", "docx"}

_SAFE_NAME_RE = re.compile(r"[^a-zA-Z0-9_-]+")


def ensure_media_dirs() -> None:
    for subdir in ("profile_images", "tool_icons", "project_images", "cvs"):
        (Path(settings.MEDIA_ROOT) / subdir).mkdir(parents=True, exist_ok=True)


def media_url_for(relative_path: str | None) -> str:
    if not relative_path:
        return ""
    cleaned = relative_path.lstrip("/")
    return f"{settings.MEDIA_URL.rstrip('/')}/{cleaned}"


def save_upload_file(
    upload: UploadFile,
    subdir: str,
    allowed_extensions: set[str],
    max_bytes: int = 10 * 1024 * 1024,
) -> str:
    """
    Validates extension and saves an UploadFile under MEDIA_ROOT/<subdir>.
    Returns the POSIX relative path stored in the database (e.g. 'tool_icons/python_abc12345.svg').
    """
    original_name = (upload.filename or "").strip()
    if not original_name:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file must have a filename.",
        )

    suffix = Path(original_name).suffix.lower().lstrip(".")
    if suffix not in allowed_extensions:
        allowed_list = ", ".join(sorted(allowed_extensions))
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file extension '.{suffix}'. Allowed extensions: {allowed_list}.",
        )

    stem = _SAFE_NAME_RE.sub("_", Path(original_name).stem).strip("_")[:60] or "file"
    filename = f"{stem}_{uuid.uuid4().hex[:8]}.{suffix}"

    target_dir = Path(settings.MEDIA_ROOT) / subdir
    target_dir.mkdir(parents=True, exist_ok=True)
    target_path = target_dir / filename

    total = 0
    try:
        upload.file.seek(0)
        with target_path.open("wb") as out_file:
            while chunk := upload.file.read(1024 * 64):
                total += len(chunk)
                if total > max_bytes:
                    out_file.close()
                    target_path.unlink(missing_ok=True)
                    raise HTTPException(
                        status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                        detail=f"File exceeds maximum allowed size of {max_bytes // (1024 * 1024)} MB.",
                    )
                out_file.write(chunk)
    except HTTPException:
        raise
    except OSError as exc:
        target_path.unlink(missing_ok=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to save uploaded file: {exc}",
        ) from exc

    return f"{subdir.strip('/')}/{filename}"


def copy_local_file_to_media(
    source: Path,
    subdir: str,
    target_name: str | None = None,
    *,
    overwrite: bool = False,
) -> str:
    """Helper used by seeding to copy existing assets into MEDIA_ROOT/<subdir>."""
    target_dir = Path(settings.MEDIA_ROOT) / subdir
    target_dir.mkdir(parents=True, exist_ok=True)
    dest_name = target_name or source.name
    dest_path = target_dir / dest_name
    if overwrite or not dest_path.exists():
        shutil.copy2(source, dest_path)
    return f"{subdir.strip('/')}/{dest_name}"


def sync_project_technologies(db: Session, project: Project, tech_names: list[str]) -> None:
    """
    Replaces a project's ordered Technology links cleanly, creating new Technology
    records as needed. Orphan technologies are automatically pruned before commit.
    """
    ordered_unique: list[str] = []
    seen_lower: set[str] = set()
    for raw in tech_names:
        cleaned = raw.strip()
        if not cleaned:
            continue
        key = cleaned.lower()
        if key not in seen_lower:
            seen_lower.add(key)
            ordered_unique.append(cleaned)

    # Remove existing join rows first so unique_together (project_id, technology_id) is clean
    for existing in list(project.project_technologies):
        db.delete(existing)
    db.flush()

    for idx, tech_name in enumerate(ordered_unique, start=1):
        tech = db.query(Technology).filter(Technology.name == tech_name).first()
        if tech is None:
            tech = Technology(name=tech_name)
            db.add(tech)
            db.flush()
        db.add(ProjectTechnology(project_id=project.id, technology_id=tech.id, order=idx))
