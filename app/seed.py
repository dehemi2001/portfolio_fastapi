from pathlib import Path
from sqlalchemy.orm import Session

from app.config import BASE_DIR, settings
from app.database import Base, SessionLocal, engine
from app.file_utils import copy_local_file_to_media, ensure_media_dirs, sync_project_technologies
from app.models import Experience, Project, Skill, Tool, User, UserProfile
from app.security import hash_password

LEGACY_IMAGES_DIR = BASE_DIR / "images"


def _copy_if_exists(filename: str, subdir: str) -> str:
    src = LEGACY_IMAGES_DIR / filename
    if src.is_file():
        return copy_local_file_to_media(src, subdir)
    return ""


def seed_if_empty(db: Session) -> bool:
    """
    Populates the database with initial portfolio data from the original static site
    if no users exist yet. Returns True if seeding ran, False otherwise.
    """
    if db.query(User).first() is not None:
        return False

    ensure_media_dirs()

    user = User(
        username=settings.ADMIN_USERNAME,
        first_name="Dehemi",
        last_name="Patabendige",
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
        designation="Software Engineer",
        description=(
            "I build exceptional digital experiences that are fast, accessible, and visually appealing. "
            "Let's create something amazing together."
        ),
        about_me=(
            "As a passionate full-stack software engineer with a primary focus on the back end, I specialize "
            "in building robust and scalable applications using Python/Django. I am currently a B.Tech "
            "student in Software and Intelligent Systems at the University of Vocational Technology."
        ),
        contact_description=(
            "I'm currently available for freelance work. If you have a project you'd like to discuss, "
            "or just want to say hi, feel free to get in touch."
        ),
        phone="+94774075447",
        experience="5+ Years",
        location="Negombo, Sri Lanka",
        github="",
        linkedin="",
        instagram="",
        facebook="",
        image1=_copy_if_exists("dehemi1.jpg", "profile_images"),
        image2=_copy_if_exists("dehemi2.jpg", "profile_images"),
        cv="",
    )
    db.add(profile)
    db.flush()

    experiences = [
        (
            "Bachelor of Technology in Software and Intelligent Systems (NVQ L7)",
            "University of Vocational Technology",
            "Lead a team of developers to build responsive web applications using React and Next.js. Improved performance by 40% through code optimization.",
        ),
        (
            "Higher National Diploma in Software Development with Data Science (NVQ L6)",
            "Lalith Athulathmudali Vocational Training Center",
            "Developed full-stack applications with Node.js, Express, and MongoDB. Implemented RESTful APIs and integrated third-party services.",
        ),
        (
            "National Diploma in Information Communication Technology (NVQ L5)",
            "Lalith Athulathmudali Vocational Training Center",
            "Built responsive websites using HTML, CSS, and JavaScript. Collaborated with designers to implement UI/UX improvements.",
        ),
        (
            "National Certificate In Computer Applications Assistant (NVQ L3)",
            "Sri Lanka Foundation Institute",
            "Developed full-stack applications with Node.js, Express, and MongoDB. Implemented RESTful APIs and integrated third-party services.",
        ),
    ]
    for idx, (name, company, description) in enumerate(experiences, start=1):
        db.add(
            Experience(
                user_profile_id=profile.id,
                name=name,
                company=company,
                description=description,
                order=idx,
            )
        )

    skills = [
        ("Python", 90),
        ("Django", 90),
        ("PostgreSQL", 90),
        ("MongoDB", 70),
        ("HTML", 80),
        ("CSS", 40),
        ("JavaScript", 60),
        ("React", 60),
        ("React Native", 60),
        ("GitHub", 90),
        ("Jenkins", 50),
        ("Docker", 50),
        ("Kubernetes", 40),
        ("Oracle Cloud", 40),
        ("IoT", 50),
    ]
    for idx, (name, percentage) in enumerate(skills, start=1):
        db.add(Skill(user_profile_id=profile.id, name=name, percentage=percentage, order=idx))

    tools = [
        ("Python", "python.svg"),
        ("Django", "django.svg"),
        ("PostgreSQL", "postgre.png"),
        ("Redis", "redis.svg"),
        ("HTML", "html.png"),
        ("CSS", "css.png"),
        ("JavaScript", "javascript.svg"),
        ("React Native", "reactnative.svg"),
        ("GitHub", "github.svg"),
        ("Jenkins", "jenkins.svg"),
        ("Docker", "docker.svg"),
        ("Kubernetes", "kubernetes.svg"),
        ("Oracle Cloud", "oracle.svg"),
        ("Arduino", "arduino.svg"),
        ("VS Code", "vs_code.svg"),
        ("Gemini", "gemini.svg"),
    ]
    for idx, (name, filename) in enumerate(tools, start=1):
        copied = _copy_if_exists(filename, "tool_icons")
        if copied:
            db.add(Tool(user_profile_id=profile.id, name=name, image=copied, order=idx))

    projects = [
        (
            "Portfolio Website",
            "A responsive portfolio website built with modern design principles.",
            "project1.png",
            ["Python", "Django", "Postgresql", "HTML", "CSS", "JavaScript", "Tailwind CSS", "Font Awesome"],
        ),
        (
            "E-commerce Platform",
            "A full-featured e-commerce platform with an Admin dashboard.",
            "project2.png",
            ["PHP", "MySQL", "HTML", "CSS", "JavaScript", "Bootstrap"],
        ),
        (
            "Study Buddy",
            "A fully featured study room.",
            "project3.png",
            ["Python", "Django", "Postgresql", "HTML", "CSS", "JavaScript"],
        ),
        (
            "Weather Application",
            "Real-time weather forecasting app with location detection.",
            "project4.png",
            ["Python", "Django", "Postgresql", "HTML", "CSS", "JavaScript"],
        ),
    ]
    for idx, (name, description, image_file, tech_names) in enumerate(projects, start=1):
        project = Project(
            user_profile_id=profile.id,
            name=name,
            description=description,
            image=_copy_if_exists(image_file, "project_images"),
            live_link="",
            github_link="",
            order=idx,
        )
        db.add(project)
        db.flush()
        sync_project_technologies(db, project, tech_names)

    db.commit()
    return True


if __name__ == "__main__":
    Base.metadata.create_all(bind=engine)
    session = SessionLocal()
    try:
        seeded = seed_if_empty(session)
        if seeded:
            print(f"Seeded portfolio database for user '{settings.ADMIN_USERNAME}'.")
        else:
            print("Database already contains users; skipping seed.")
    finally:
        session.close()
