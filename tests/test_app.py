from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from app.config import settings
from app.database import Base, create_db_engine, get_db
from app.main import app
from app.models import Contact, Technology, User
from app.seed import seed_if_empty, sync_seed_data


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_file = tmp_path / "test_portfolio.db"
    media_dir = tmp_path / "media"
    media_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(settings, "MEDIA_ROOT", media_dir)

    test_engine = create_db_engine(f"sqlite:///{db_file.as_posix()}")
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)
    Base.metadata.create_all(bind=test_engine)

    # Seed test DB
    db = TestingSessionLocal()
    try:
        seed_if_empty(db)
    finally:
        db.close()

    def override_get_db():
        session = TestingSessionLocal()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client, TestingSessionLocal, media_dir
    app.dependency_overrides.clear()
    test_engine.dispose()


def _get_auth_headers(client: TestClient) -> dict[str, str]:
    resp = client.post(
        "/api/auth/token",
        data={"username": settings.ADMIN_USERNAME, "password": settings.ADMIN_PASSWORD},
    )
    assert resp.status_code == 200
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_public_portfolio_pages_render_seeded_content(client):
    test_client, _, _ = client

    res = test_client.get("/")
    assert res.status_code == 200
    assert "Dehemi" in res.text
    assert "Software Engineer" in res.text
    assert "University of Vocational Technology" in res.text
    assert "Portfolio Website" in res.text
    assert "Tailwind CSS" in res.text

    res_user = test_client.get(f"/u/{settings.ADMIN_USERNAME}")
    assert res_user.status_code == 200
    assert "Dehemi Patabendige" in res_user.text

    res_missing = test_client.get("/u/nonexistent_user")
    assert res_missing.status_code == 404


def test_public_api_portfolio_and_contact(client):
    test_client, _, _ = client

    res = test_client.get("/api/portfolio")
    assert res.status_code == 200
    data = res.json()
    assert data["user"]["username"] == settings.ADMIN_USERNAME
    assert data["profile"]["github"] == "https://github.com/dehemi2001"
    assert data["profile"]["cv"] == "cvs/cv.pdf"
    assert len(data["experiences"]) == 4
    assert len(data["skills"]) == 15
    assert len(data["tools"]) == 16
    assert len(data["projects"]) == 6
    # Verify ordered technologies preserved
    first_project_techs = [t["name"] for t in data["projects"][0]["technologies"]]
    assert first_project_techs[:4] == ["Python", "FastAPI", "Postgresql", "HTML"]

    # Submit contact via REST API
    c_res = test_client.post(
        "/api/contact",
        json={
            "name": "Alice",
            "email": "alice@example.com",
            "subject": "Hiring Inquiry",
            "message": "Interested in working together!",
        },
    )
    assert c_res.status_code == 201
    assert c_res.json()["name"] == "Alice"

    # Submit contact via web AJAX form
    web_res = test_client.post(
        "/contact",
        data={
            "name": "Bob",
            "email": "bob@example.com",
            "subject": "Hello",
            "message": "Great portfolio!",
        },
        headers={"Accept": "application/json"},
    )
    assert web_res.status_code == 201


def test_skill_validation_and_crud(client):
    test_client, _, _ = client
    headers = _get_auth_headers(test_client)

    # Invalid percentage (>100) rejected
    bad = test_client.post(
        "/api/skills",
        json={"name": "FastAPI", "percentage": 150, "order": 16},
        headers=headers,
    )
    assert bad.status_code == 422

    # Create valid skill
    created = test_client.post(
        "/api/skills",
        json={"name": "FastAPI", "percentage": 95, "order": 16},
        headers=headers,
    )
    assert created.status_code == 201
    skill_id = created.json()["id"]

    # Update skill
    updated = test_client.put(
        f"/api/skills/{skill_id}",
        json={"percentage": 98},
        headers=headers,
    )
    assert updated.status_code == 200
    assert updated.json()["percentage"] == 98

    # Delete skill
    deleted = test_client.delete(f"/api/skills/{skill_id}", headers=headers)
    assert deleted.status_code == 204


def test_tool_file_validation_and_file_cleanup_signals(client):
    test_client, _, media_dir = client
    headers = _get_auth_headers(test_client)

    # Disallowed extension rejected (mirrors FileExtensionValidator(['svg', 'png', 'jpg', 'jpeg']))
    bad = test_client.post(
        "/api/tools",
        data={"name": "BadTool", "order": "20"},
        files={"image": ("malware.exe", b"not-an-icon", "application/octet-stream")},
        headers=headers,
    )
    assert bad.status_code == 400

    # Upload valid SVG icon
    created = test_client.post(
        "/api/tools",
        data={"name": "FastAPI", "order": "20"},
        files={"image": ("fastapi.svg", b"<svg></svg>", "image/svg+xml")},
        headers=headers,
    )
    assert created.status_code == 201
    tool = created.json()
    first_file = media_dir / tool["image"]
    assert first_file.is_file()

    # Replace icon -> old file must be deleted on update!
    updated = test_client.put(
        f"/api/tools/{tool['id']}",
        data={"name": "FastAPI Updated", "order": "21"},
        files={"image": ("fastapi_v2.png", b"\x89PNG\r\n\x1a\n", "image/png")},
        headers=headers,
    )
    assert updated.status_code == 200
    second_file = media_dir / updated.json()["image"]
    assert second_file.is_file()
    assert not first_file.exists(), "Old file should have been deleted when replaced"

    # Delete tool -> associated file must be deleted!
    deleted = test_client.delete(f"/api/tools/{tool['id']}", headers=headers)
    assert deleted.status_code == 204
    assert not second_file.exists(), "Tool icon file should have been deleted when tool was deleted"


def test_orphan_technology_cleanup_and_project_image_cleanup(client):
    test_client, SessionFactory, media_dir = client
    headers = _get_auth_headers(test_client)

    # Create a project with both a shared technology ("Python") and a unique one ("UniqueOrphanTech")
    res = test_client.post(
        "/api/projects",
        json={
            "name": "FastAPI Showcase",
            "description": "Migrated from Django.",
            "live_link": "https://example.com",
            "github_link": "https://github.com/example/repo",
            "order": 10,
            "technologies": ["UniqueOrphanTech", "Python", "AnotherUniqueTech"],
        },
        headers=headers,
    )
    assert res.status_code == 201
    project = res.json()
    assert [t["name"] for t in project["technologies"]] == [
        "UniqueOrphanTech",
        "Python",
        "AnotherUniqueTech",
    ]

    # Upload project image
    img_res = test_client.post(
        f"/api/projects/{project['id']}/image",
        files={"image": ("cover.png", b"\x89PNG\r\n\x1a\n", "image/png")},
        headers=headers,
    )
    assert img_res.status_code == 200
    project_image_path = media_dir / img_res.json()["image"]
    assert project_image_path.is_file()

    # Update technologies to drop "UniqueOrphanTech" -> it must be auto-cleaned!
    upd = test_client.put(
        f"/api/projects/{project['id']}",
        json={"technologies": ["Python", "AnotherUniqueTech"]},
        headers=headers,
    )
    assert upd.status_code == 200

    with SessionFactory() as db:
        names = {t.name for t in db.query(Technology).all()}
        assert "UniqueOrphanTech" not in names
        assert "AnotherUniqueTech" in names
        assert "Python" in names

    # Delete the project -> "AnotherUniqueTech" must be auto-cleaned, "Python" kept, image file deleted!
    del_res = test_client.delete(f"/api/projects/{project['id']}", headers=headers)
    assert del_res.status_code == 204
    assert not project_image_path.exists()

    with SessionFactory() as db:
        names = {t.name for t in db.query(Technology).all()}
        assert "AnotherUniqueTech" not in names
        assert "Python" in names


def test_admin_dashboard_auth_and_cv_upload(client):
    test_client, _, media_dir = client

    # Unauthenticated redirect
    unauth = test_client.get("/admin", follow_redirects=False)
    assert unauth.status_code == 303
    assert unauth.headers["location"] == "/admin/login"

    # Login
    login = test_client.post(
        "/admin/login",
        data={"username": settings.ADMIN_USERNAME, "password": settings.ADMIN_PASSWORD},
        follow_redirects=False,
    )
    assert login.status_code == 303
    assert login.headers["location"] == "/admin"

    # Visit all admin pages
    for path in (
        "/admin",
        "/admin/profile",
        "/admin/experiences",
        "/admin/skills",
        "/admin/tools",
        "/admin/projects",
        "/admin/contacts",
    ):
        page = test_client.get(path)
        assert page.status_code == 200, f"Failed on {path}"

    # Upload CV via admin profile form and download via /cv
    cv_upload = test_client.post(
        "/admin/profile",
        data={
            "first_name": "Dehemi",
            "last_name": "Patabendige",
            "email": "dp.dehemisuvipul@gmail.com",
            "new_password": "",
            "designation": "Senior Software Engineer",
            "description": "Hero text",
            "about_me": "About text",
            "contact_description": "Contact text",
            "phone": "+94774075447",
            "experience": "5+ Years",
            "location": "Negombo, Sri Lanka",
            "github": "https://github.com/dehemi",
            "linkedin": "",
            "instagram": "",
            "facebook": "",
        },
        files={"cv": ("resume.pdf", b"%PDF-1.4 fake cv content", "application/pdf")},
        follow_redirects=False,
    )
    assert cv_upload.status_code == 303

    cv_resp = test_client.get("/cv")
    assert cv_resp.status_code == 200
    assert cv_resp.content.startswith(b"%PDF-1.4")

    # Verify updated designation & GitHub link show up on live portfolio
    home = test_client.get("/")
    assert "Senior Software Engineer" in home.text
    assert "https://github.com/dehemi" in home.text
    assert "Download CV" in home.text


def test_alembic_upgrade_downgrade_roundtrip(tmp_path: Path):
    from alembic import command
    from alembic.config import Config
    from sqlalchemy import inspect as sa_inspect

    from app.config import BASE_DIR

    db_file = tmp_path / "alembic_roundtrip.db"
    db_url = f"sqlite:///{db_file.as_posix()}"

    alembic_cfg = Config(str(BASE_DIR / "alembic.ini"))
    alembic_cfg.set_main_option("sqlalchemy.url", db_url)

    # Upgrade to head on fresh DB
    command.upgrade(alembic_cfg, "head")
    eng = create_db_engine(db_url)
    tables = set(sa_inspect(eng).get_table_names())
    expected = {
        "users",
        "user_profiles",
        "experiences",
        "skills",
        "tools",
        "technologies",
        "projects",
        "project_technologies",
        "contacts",
        "alembic_version",
    }
    assert expected.issubset(tables)
    eng.dispose()

    # Downgrade to base and verify application tables are dropped
    command.downgrade(alembic_cfg, "base")
    eng = create_db_engine(db_url)
    remaining = set(sa_inspect(eng).get_table_names()) - {"alembic_version"}
    assert remaining == set()
    eng.dispose()

    # Re-upgrade to head
    command.upgrade(alembic_cfg, "head")
    eng = create_db_engine(db_url)
    assert expected.issubset(set(sa_inspect(eng).get_table_names()))
    eng.dispose()


def test_settings_dev_sqlite_and_prod_postgres():
    from app.config import Settings

    dev = Settings(_env_file=None, ENVIRONMENT="development")
    assert dev.DATABASE_URL.startswith("sqlite:///")
    assert dev.cookie_secure is False

    prod = Settings(
        _env_file=None,
        ENVIRONMENT="production",
        DB_HOST="127.0.0.1",
        DB_PORT=5432,
        DB_NAME="portfolio_fastapi",
        DB_USER="master",
        DB_PASSWORD="Password@123",
    )
    assert prod.DATABASE_URL == "postgresql+psycopg://master:Password%40123@127.0.0.1:5432/portfolio_fastapi"
    assert prod.cookie_secure is True


def test_sync_seed_data_updates_existing_db_and_preserves_password_and_contacts(client):
    test_client, SessionFactory, media_dir = client

    with SessionFactory() as db:
        user = db.query(User).filter(User.username == settings.ADMIN_USERNAME).first()
        assert user is not None
        original_hash = user.password_hash

        # Simulate stale production data + a real visitor contact message
        user.profile.github = ""
        user.profile.about_me = "Old bio"
        db.add(
            Contact(
                user_profile_id=user.profile.id,
                name="Production Visitor",
                email="visitor@example.com",
                subject="Hello",
                message="Keep me!",
            )
        )
        db.commit()

        # Run sync twice to ensure both update and idempotency work without deleting active media
        assert sync_seed_data(db) == "updated"
        assert sync_seed_data(db) == "updated"

        db.expire_all()
        refreshed_user = db.query(User).filter(User.username == settings.ADMIN_USERNAME).first()
        assert refreshed_user is not None
        assert refreshed_user.password_hash == original_hash

        profile = refreshed_user.profile
        assert profile is not None
        assert profile.github == "https://github.com/dehemi2001"
        assert "Python/FastAPI" in profile.about_me
        assert len(profile.contacts) == 1
        assert profile.contacts[0].name == "Production Visitor"
        assert len(profile.experiences) == 4
        assert len(profile.skills) == 15
        assert len(profile.tools) == 16
        assert len(profile.projects) == 6

        # Every media file referenced by the synced database must exist on disk
        for rel in (profile.image1, profile.image2, profile.cv):
            assert rel and (media_dir / rel).is_file(), f"Missing profile media: {rel}"
        for tool in profile.tools:
            assert tool.image and (media_dir / tool.image).is_file(), f"Missing tool media: {tool.image}"
        for project in profile.projects:
            assert project.image and (media_dir / project.image).is_file(), f"Missing project media: {project.image}"

    # Verify CV download endpoint serves the seeded PDF
    cv_resp = test_client.get("/cv")
    assert cv_resp.status_code == 200
    assert cv_resp.content.startswith(b"%PDF")
