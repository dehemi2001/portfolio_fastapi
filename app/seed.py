import argparse
from pathlib import Path

from sqlalchemy.orm import Session

from app.config import BASE_DIR, settings
from app.database import Base, SessionLocal, engine
from app.file_utils import copy_local_file_to_media, ensure_media_dirs, sync_project_technologies
from app.models import Experience, Project, Skill, Tool, User, UserProfile
from app.security import hash_password

SEED_ASSETS_DIR = BASE_DIR / "seed_assets"
LEGACY_IMAGES_DIR = BASE_DIR / "images"

SEED_USER = {
    "first_name": "Dehemi",
    "last_name": "Patabendige",
}

SEED_PROFILE = {
    "designation": "Software Engineer",
    "description": (
        "I build exceptional digital experiences that are fast, accessible, and visually appealing. "
        "Let's create something amazing together."
    ),
    "about_me": (
        "As a passionate full-stack software engineer with a primary focus on the back end, I specialize "
        "in building robust and scalable applications using Python/FastAPI. I am currently a B.Tech "
        "student in Software and Intelligent Systems at the University of Vocational Technology."
    ),
    "contact_description": (
        "I'm currently available for freelance work. If you have a project you'd like to discuss, "
        "or just want to say hi, feel free to get in touch."
    ),
    "phone": "+94774075447",
    "experience": "5+ Years",
    "location": "Negombo, Sri Lanka",
    "github": "https://github.com/dehemi2001",
    "linkedin": "https://www.linkedin.com/in/dehemi/",
    "instagram": "https://www.instagram.com/dehemipatabendige/",
    "facebook": "https://www.facebook.com/dehemipatabendige/",
    "image1_file": "dehemi1.jpg",
    "image2_file": "dehemi2.jpg",
    "cv_file": "cv.pdf",
}

SEED_EXPERIENCES: list[tuple[int, str, str, str]] = [
    (
        1,
        "Bachelor of Technology (Hons) in Software and Intelligent Systems",
        "University of Vocational Technology Sri Lanka",
        (
            "Database Systems and Programming · Operating Systems · Web Technology and Applications · "
            "Python Programming · Software Architectures and Design · Software Deployment and Evolution · "
            "Software Testing and Reliability · Database Implementation · Mobile Application Development · "
            "Entrepreneurship Development and Management · Cloud Computing · UI & UX Engineering · "
            "Full Stack Development · Research Methodology · Fundamentals and Applications of AI · "
            "Business Intelligence · Work Based / Industrial Training/ Business Incubation · "
            "Final Year Project Phase I · Professional Practices in IT · Digital Marketing · "
            "Enterprise Systems · Information Systems Security and Practices · "
            "Enterprise Application Development · Software Project Management · Intelligent Systems · "
            "Software Engineering for Dependable Systems · Artificial Cognitive Systems · "
            "Final Year Project Phase II · Financial & Human Resource Management · Psychology for IT · "
            "Soft Skills and Personal Development · Meditation & Stress Management · "
            "Energy Management in IT Environment · Gamification Practices · "
            "Data Classification and Machine Learning · Embedded System Programming · "
            "Agile Practices & Frameworks · Deep Learning Applications · Project Management · "
            "IT Governance · Emerging Technologies · DevOps and SysOps · "
            "Game Development and Programming · Robotic Process Automation (RPA) · Research Project II"
        ),
    ),
    (
        2,
        "Higher National Diploma in Software Development with Data Science (NVQ L6)",
        "Lalith Athulathmudali Vocational Training Center Sri Lanka",
        (
            "IoT development · Project Management · Relational and NoSQL databases · "
            "Information security concepts and ethics · Manage secured mobile App development · "
            "Green IT concept · Problem solving and decision making · "
            "DevOps and site reliability engineering (SRE) · Software development final project · "
            "Artificial Intelligence (AI) · Business continuity planning and disaster recovery · "
            "Generate analytical reports using data science tools · Teamwork and leadership · "
            "Creation and maintenance of learning culture"
        ),
    ),
    (
        3,
        "National Diploma in Information Communication Technology (NVQ L5)",
        "Lalith Athulathmudali Vocational Training Center Sri Lanka",
        (
            "Database Systems I · Database Systems II · Graphic Design · Software Programming · "
            "Software Testing · System Analysis and Design · Web Programming · Local Area Networks (LAN) · "
            "Workplace Information Management · Workplace Communication Management · "
            "Planning and Scheduling work at workplace"
        ),
    ),
    (
        4,
        "National Certificate In Computer Applications Assistant (NVQ L3)",
        "Sri Lanka Foundation Institute",
        (
            "Use the computer and manage files within standard operating systems · "
            "Perform Word Processing · Prepare Spreadsheets · Prepare presentation recourses · "
            "Manage databases · Perform Internet and Electronic mail operations · Career Skills"
        ),
    ),
]

SEED_SKILLS: list[tuple[int, str, int]] = [
    (1, "Python", 90),
    (2, "FastAPI", 90),
    (3, "PostgreSQL", 90),
    (4, "MongoDB", 70),
    (5, "HTML", 80),
    (6, "CSS", 40),
    (7, "JavaScript", 60),
    (8, "React", 60),
    (9, "React Native", 60),
    (10, "GitHub", 90),
    (11, "Jenkins", 50),
    (12, "Docker", 50),
    (13, "Kubernetes", 40),
    (14, "Oracle Cloud", 40),
    (15, "IoT", 50),
]

SEED_TOOLS: list[tuple[int, str, str]] = [
    (1, "Python", "python.svg"),
    (2, "FastAPI", "fastapi.png"),
    (3, "PostgreSQL", "postgre.png"),
    (4, "Redis", "redis.svg"),
    (5, "HTML", "html.png"),
    (6, "CSS", "css.png"),
    (7, "JavaScript", "javascript.svg"),
    (8, "React Native", "reactnative.svg"),
    (9, "GitHub", "github.svg"),
    (10, "Jenkins", "jenkins.svg"),
    (11, "Docker", "docker.svg"),
    (12, "Kubernetes", "kubernetes.svg"),
    (13, "Oracle Cloud", "oracle.svg"),
    (14, "Arduino", "arduino.svg"),
    (15, "VS Code", "vs_code.svg"),
    (16, "Gemini", "gemini.svg"),
]

SEED_PROJECTS: list[dict[str, object]] = [
    {
        "order": 1,
        "name": "Portfolio Website",
        "description": "A responsive portfolio website built with modern design principles.",
        "image_file": "project1.png",
        "live_link": "https://dehemi.dynv6.net/",
        "github_link": "https://github.com/dehemi2001/portfolio_django.git",
        "technologies": [
            "Python",
            "FastAPI",
            "Postgresql",
            "HTML",
            "CSS",
            "JavaScript",
            "Tailwind CSS",
            "Font Awesome",
        ],
    },
    {
        "order": 2,
        "name": "E-commerce Platform (Django)",
        "description": "A 100% dynamic, full-featured e-commerce platform with product variations.",
        "image_file": "ecommerce_django.png",
        "live_link": "https://solidcomputers.dynv6.net/",
        "github_link": "https://github.com/dehemi2001/ecommerce_django.git",
        "technologies": [
            "Python",
            "Django",
            "PostgreSQL",
            "HTML",
            "CSS",
            "JavaScript",
            "Tailwind CSS",
            "Font Awesome",
        ],
    },
    {
        "order": 3,
        "name": "E-commerce Platform (PHP)",
        "description": "A full-featured e-commerce platform with an Admin dashboard.",
        "image_file": "project2.png",
        "live_link": "https://solidcomputers.wuaze.com/",
        "github_link": "https://github.com/dehemi2001/ecommerce_project_php.git",
        "technologies": [
            "PHP",
            "MySQL",
            "HTML",
            "CSS",
            "JavaScript",
            "Bootstrap",
            "Font Awesome",
        ],
    },
    {
        "order": 3,
        "name": "Study Buddy",
        "description": "A fully featured study room.",
        "image_file": "project3.png",
        "live_link": "https://studybuddy.dynv6.net/",
        "github_link": "https://github.com/dehemi2001/studybud_django.git",
        "technologies": [
            "Python",
            "Django",
            "Postgresql",
            "HTML",
            "CSS",
            "JavaScript",
        ],
    },
    {
        "order": 4,
        "name": "Weather Application",
        "description": "Real-time weather forecasting app with location detection.",
        "image_file": "project4.png",
        "live_link": "https://weatherapp.dynv6.net/",
        "github_link": "https://github.com/dehemi2001/weather_app_django.git",
        "technologies": [
            "Python",
            "Django",
            "Postgresql",
            "HTML",
            "CSS",
            "JavaScript",
        ],
    },
    {
        "order": 5,
        "name": "Real-Time Chat Application",
        "description": "A real-time chat application created using WebSockets.",
        "image_file": "realtime_chat.png",
        "live_link": "https://realtimechat.dynv6.net/",
        "github_link": "https://github.com/dehemi2001/realtime_chat_django.git",
        "technologies": [
            "Python",
            "Django",
            "Django-Channels",
            "PostgreSQL",
            "Redis",
            "HTML",
            "HTMX",
            "TailwindCSS",
        ],
    },
]


def _copy_if_exists(filename: str, subdir: str, *, overwrite: bool = False) -> str:
    if not filename:
        return ""
    for base_dir in (SEED_ASSETS_DIR, LEGACY_IMAGES_DIR):
        src = base_dir / filename
        if src.is_file():
            return copy_local_file_to_media(src, subdir, overwrite=overwrite)
    return ""


def _apply_profile_fields(profile: UserProfile, *, overwrite_media: bool = False) -> None:
    profile.designation = SEED_PROFILE["designation"]
    profile.description = SEED_PROFILE["description"]
    profile.about_me = SEED_PROFILE["about_me"]
    profile.contact_description = SEED_PROFILE["contact_description"]
    profile.phone = SEED_PROFILE["phone"]
    profile.experience = SEED_PROFILE["experience"]
    profile.location = SEED_PROFILE["location"]
    profile.github = SEED_PROFILE["github"]
    profile.linkedin = SEED_PROFILE["linkedin"]
    profile.instagram = SEED_PROFILE["instagram"]
    profile.facebook = SEED_PROFILE["facebook"]
    profile.image1 = _copy_if_exists(SEED_PROFILE["image1_file"], "profile_images", overwrite=overwrite_media)
    profile.image2 = _copy_if_exists(SEED_PROFILE["image2_file"], "profile_images", overwrite=overwrite_media)
    profile.cv = _copy_if_exists(SEED_PROFILE["cv_file"], "cvs", overwrite=overwrite_media)


def _populate_profile_children(db: Session, profile: UserProfile, *, overwrite_media: bool = False) -> None:
    for order, name, company, description in SEED_EXPERIENCES:
        db.add(
            Experience(
                user_profile_id=profile.id,
                name=name,
                company=company,
                description=description,
                order=order,
            )
        )

    for order, name, percentage in SEED_SKILLS:
        db.add(Skill(user_profile_id=profile.id, name=name, percentage=percentage, order=order))

    for order, name, filename in SEED_TOOLS:
        copied = _copy_if_exists(filename, "tool_icons", overwrite=overwrite_media)
        if copied:
            db.add(Tool(user_profile_id=profile.id, name=name, image=copied, order=order))

    for item in SEED_PROJECTS:
        project = Project(
            user_profile_id=profile.id,
            name=str(item["name"]),
            description=str(item["description"]),
            image=_copy_if_exists(str(item["image_file"]), "project_images", overwrite=overwrite_media),
            live_link=str(item["live_link"]),
            github_link=str(item["github_link"]),
            order=int(item["order"]),
        )
        db.add(project)
        db.flush()
        sync_project_technologies(db, project, list(item["technologies"]))


def seed_if_empty(db: Session) -> bool:
    """
    Populates the database with initial portfolio data if no users exist yet.
    Returns True if seeding ran, False otherwise.
    """
    if db.query(User).first() is not None:
        return False

    ensure_media_dirs()

    user = User(
        username=settings.ADMIN_USERNAME,
        first_name=SEED_USER["first_name"],
        last_name=SEED_USER["last_name"],
        email=settings.ADMIN_EMAIL,
        password_hash=hash_password(settings.ADMIN_PASSWORD),
        is_active=True,
        is_staff=True,
        is_superuser=True,
    )
    db.add(user)
    db.flush()

    profile = UserProfile(
        user_id=user.id,
        designation="",
        description="",
        about_me="",
        experience="",
        location="",
    )
    _apply_profile_fields(profile, overwrite_media=False)
    db.add(profile)
    db.flush()

    _populate_profile_children(db, profile, overwrite_media=False)

    db.commit()
    return True


def sync_seed_data(db: Session) -> str:
    """
    Applies the current seed data to the database.
    - If no users exist yet, performs a fresh seed and returns 'seeded'.
    - If the admin user already exists, updates profile/experiences/skills/tools/projects
      and copies updated media assets while preserving the existing password hash and
      any submitted Contact messages, then returns 'updated'.
    """
    user = db.query(User).filter(User.username == settings.ADMIN_USERNAME).first()
    if user is None:
        user = db.query(User).order_by(User.id.asc()).first()

    if user is None:
        seed_if_empty(db)
        return "seeded"

    ensure_media_dirs()

    user.first_name = SEED_USER["first_name"]
    user.last_name = SEED_USER["last_name"]
    user.email = settings.ADMIN_EMAIL

    profile = user.profile
    if profile is not None:
        # Delete existing child records (except contacts) and commit first so the
        # post-commit media cleanup listener deletes stale files before new seed
        # assets are copied into MEDIA_ROOT.
        for exp in list(profile.experiences):
            db.delete(exp)
        for skill in list(profile.skills):
            db.delete(skill)
        for tool in list(profile.tools):
            db.delete(tool)
        for project in list(profile.projects):
            db.delete(project)
        db.commit()
        db.refresh(profile)
    else:
        profile = UserProfile(
            user_id=user.id,
            designation="",
            description="",
            about_me="",
            experience="",
            location="",
        )
        db.add(profile)
        db.flush()

    _apply_profile_fields(profile, overwrite_media=True)
    db.flush()

    _populate_profile_children(db, profile, overwrite_media=True)

    db.commit()
    return "updated"


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed or sync the portfolio database.")
    parser.add_argument(
        "--sync",
        action="store_true",
        help=(
            "Update an existing database with the latest seed data and media assets "
            "(preserves existing admin password and contact messages)."
        ),
    )
    args = parser.parse_args()

    Base.metadata.create_all(bind=engine)
    session = SessionLocal()
    try:
        if args.sync:
            result = sync_seed_data(session)
            if result == "seeded":
                print(f"Seeded portfolio database for user '{settings.ADMIN_USERNAME}'.")
            else:
                print(f"Synced portfolio database and media assets for user '{settings.ADMIN_USERNAME}'.")
        else:
            seeded = seed_if_empty(session)
            if seeded:
                print(f"Seeded portfolio database for user '{settings.ADMIN_USERNAME}'.")
            else:
                print("Database already contains users; skipping seed. Pass --sync to update existing data.")
    finally:
        session.close()


if __name__ == "__main__":
    main()
