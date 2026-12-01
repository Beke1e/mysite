import hmac
import os
import re
import secrets
import sqlite3
from datetime import date, datetime
from functools import wraps
from pathlib import Path
from urllib.parse import urlparse
from uuid import uuid4

from flask import (
    Flask,
    abort,
    flash,
    g,
    redirect,
    render_template,
    request,
    send_from_directory,
    session,
    url_for,
)
from werkzeug.security import check_password_hash
from werkzeug.utils import secure_filename


app = Flask(__name__, instance_relative_config=True)
app.config.update(
    SECRET_KEY=os.environ.get("SECRET_KEY") or secrets.token_hex(32),
    MAX_CONTENT_LENGTH=8 * 1024 * 1024,
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=os.environ.get("SESSION_COOKIE_SECURE", "").lower()
    in {"1", "true", "yes"},
)

app.config["DATABASE"] = os.environ.get(
    "PORTFOLIO_DATABASE", str(Path(app.instance_path) / "portfolio.sqlite3")
)
app.config["UPLOAD_FOLDER"] = os.environ.get(
    "PORTFOLIO_UPLOAD_FOLDER", str(Path(app.instance_path) / "uploads")
)
Path(app.config["DATABASE"]).parent.mkdir(parents=True, exist_ok=True)
Path(app.config["UPLOAD_FOLDER"]).mkdir(parents=True, exist_ok=True)

PORTFOLIO_SECTIONS = {
    "experience": ("Work History", "fa-solid fa-briefcase"),
    "education": ("Academic Path", "fa-solid fa-user-graduate"),
    "courses": ("Trainings", "fa-solid fa-book-open-reader"),
    "skills": ("Capabilities", "fa-solid fa-gears"),
    "projects": ("My Projects", "fa-solid fa-diagram-project"),
    "research": ("Research Papers", "fa-solid fa-flask"),
    "events": ("Events", "fa-solid fa-calendar-days"),
}
ADMIN_SECTION_FIELDS = {
    "experience": [
        ("title", "Job title", "text", "e.g. Systems Administrator", True),
        ("description", "Organization and responsibilities", "textarea", "", False),
        ("date", "Employment period", "text", "e.g. 2020 – Present", False),
        ("location", "Location", "text", "City or remote", False),
    ],
    "education": [
        ("title", "Degree or qualification", "text", "e.g. MSc in Information Technology", True),
        ("description", "Institution and details", "textarea", "", False),
        ("date", "Graduation date", "text", "e.g. June 2024", False),
        ("location", "Location", "text", "City or country", False),
    ],
    "courses": [
        ("title", "Course or training", "text", "Course or certificate name", True),
        ("description", "Provider and details", "textarea", "", False),
        ("date", "Completion date", "text", "e.g. 2024", False),
        ("url", "Certificate link", "url", "https://", False),
    ],
    "skills": [
        ("title", "Skill", "text", "e.g. Machine Learning", True),
        ("category", "Skill group", "text", "e.g. AI & Data", False),
        ("description", "Details", "textarea", "", False),
    ],
    "projects": [
        ("title", "Project name", "text", "Project title", True),
        ("description", "Description", "textarea", "", False),
        ("category", "Technology or area", "text", "e.g. Healthcare AI", False),
        ("url", "Project link", "url", "https://", False),
        ("image", "Project image", "file", "", False),
    ],
    "research": [
        ("title", "Paper title", "text", "Publication title", True),
        ("description", "Publication details", "textarea", "Authors, journal, or summary", False),
        ("date", "Publication date", "text", "e.g. 2025", False),
        ("url", "Paper link", "url", "https://", False),
    ],
    "events": [
        ("title", "Event title", "text", "Conference, workshop, or seminar", True),
        ("description", "Description", "textarea", "", False),
        ("start_date", "From Date", "date", "", True),
        ("end_date", "To Date", "date", "", True),
        ("location", "Location", "text", "Venue or online", False),
        ("category", "Event type", "text", "Conference, workshop, seminar, forum", False),
        ("url", "Registration or event link", "url", "https://", False),
        ("image", "Event poster", "file", "", False),
    ],
}
IMAGE_EXTENSIONS = {"jpg", "jpeg", "png", "webp", "gif"}


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(app.config["DATABASE"])
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


@app.teardown_appcontext
def close_db(_error=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def parse_iso_date(value):
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value or ""):
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        return None


def format_event_date_range(start_value, end_value=""):
    start = parse_iso_date(start_value)
    end = parse_iso_date(end_value) or start
    if not start:
        return ""
    if start == end:
        return f"{start.strftime('%B')} {start.day}, {start.year}"
    if start.year == end.year and start.month == end.month:
        return f"{start.strftime('%B')} {start.day}–{end.day}, {start.year}"
    if start.year == end.year:
        return (
            f"{start.strftime('%B')} {start.day}–"
            f"{end.strftime('%B')} {end.day}, {start.year}"
        )
    return (
        f"{start.strftime('%B')} {start.day}, {start.year}–"
        f"{end.strftime('%B')} {end.day}, {end.year}"
    )


def initialize_database():
    with app.app_context():
        db = get_db()
        db.executescript(
            """
            CREATE TABLE IF NOT EXISTS items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                section TEXT NOT NULL,
                title TEXT NOT NULL,
                description TEXT NOT NULL DEFAULT '',
                date TEXT NOT NULL DEFAULT '',
                location TEXT NOT NULL DEFAULT '',
                category TEXT NOT NULL DEFAULT '',
                url TEXT NOT NULL DEFAULT '',
                image TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS items_section_date ON items(section, date);
            CREATE TABLE IF NOT EXISTS social_links (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                url TEXT NOT NULL,
                icon TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );
            """
        )
        item_columns = {
            column["name"] for column in db.execute("PRAGMA table_info(items)")
        }
        if "start_date" not in item_columns:
            db.execute(
                "ALTER TABLE items ADD COLUMN start_date TEXT NOT NULL DEFAULT ''"
            )
        if "end_date" not in item_columns:
            db.execute(
                "ALTER TABLE items ADD COLUMN end_date TEXT NOT NULL DEFAULT ''"
            )
        legacy_events = db.execute(
            """
            SELECT id, date FROM items
            WHERE section = 'events' AND date != '' AND start_date = ''
            """
        ).fetchall()
        for event in legacy_events:
            legacy_date = parse_iso_date(event["date"])
            if legacy_date:
                iso_date = legacy_date.isoformat()
                db.execute(
                    """
                    UPDATE items SET date = '', start_date = ?, end_date = ?
                    WHERE id = ?
                    """,
                    (iso_date, iso_date, event["id"]),
                )
        seed_marker = db.execute(
            "INSERT OR IGNORE INTO settings (key, value) VALUES ('initial_content_seeded', '1')"
        )
        if seed_marker.rowcount:
            seed_defaults(db)
        legacy_social_icons = {
            "fas fa-globe": "fa-solid fa-globe",
            "fab fa-linkedin": "fa-brands fa-linkedin-in",
            "fab fa-facebook": "fa-brands fa-facebook-f",
            "fab fa-instagram": "fa-brands fa-instagram",
            "fab fa-orcid": "fa-brands fa-orcid",
            "fas fa-graduation-cap": "fa-solid fa-graduation-cap",
            "fab fa-researchgate": "fa-brands fa-researchgate",
        }
        db.executemany(
            "UPDATE social_links SET icon = ? WHERE icon = ?",
            [(modern, legacy) for legacy, modern in legacy_social_icons.items()],
        )
        db.commit()
        sync_profile_content(db)


def seed_defaults(db):
    entries = {
        "experience": [
            (
                "Senior System Administrator",
                "University of Gondar",
                "October 2025 – Present",
            ),
            (
                "Registration Officer (Refugees)",
                "Refugees and Returnees Service (RRS–UNHCR), Aftit Site, Ethiopia",
                "Sept 2025 – July 2025",
            ),
            (
                "Machine Learning Engineer (Remote)",
                "BrainBite, Netherlands",
                "June 2025 – September 2025",
            ),
            (
                "Web Development & Database Administration Assessor",
                "Gondar Cluster TVET Colleges",
                "June 2019 – Present",
            ),
            (
                "Machine Learning Researcher & Developer",
                "University of Gondar",
                "June 2020 – Present",
            ),
            (
                "Library Services & Documentation Officer",
                "University of Gondar",
                "May 2020 – October 2025",
            ),
            (
                "Junior System Administrator",
                "University of Gondar",
                "December 2017 – May 2020",
            ),
        ],
        "education": [
            ("BSc in Information Technology", "University of Gondar", "July 2017"),
            ("MSc in Information Technology", "University of Gondar", "December 2022"),
        ],
        "courses": [
            ("CISCO/CCNA Networking Certification", "", "2018"),
            ("Hardware and Software Maintenance Training", "", "2017"),
            ("Library Science Certification from NALA", "", "2023"),
            ("Database Administration Certifications", "", "2017"),
            ("Oracle PeopleSoft Certification", "", "May 2018"),
            ("Huawei Academy AI Full Course", "", "May 2022"),
            ("Udacity Nanodegree Programs: Android Developer, Data Analysis, Generative AI", "", "2024–2025"),
            ("Web Dev & DB Admin Certification – MOLS, Ethiopia", "", "Oct 2024"),
            ("Cybersecurity, Python & JavaScript – Cisco Academy", "", "Jan–Feb 2025"),
        ],
        "skills": [
            ("Programming", "JavaScript, Java, Python", ""),
            ("AI, Machine Learning & Deep Learning", "", ""),
            ("Hardware & Software Maintenance", "", ""),
            ("Database & Networking Administration", "", ""),
            ("Server & OS Management", "", ""),
            ("Android Application Development", "", ""),
        ],
        "projects": [
            (
                "Online Exam Management System",
                "A web-based platform for exam creation, scheduling, student assessment, and result management.",
                "https://github.com/Beke1e",
            ),
            (
                "Medication Adherence Prediction AI App",
                "An AI-powered system for monitoring medication adherence using predictive analytics and machine learning.",
                "https://github.com/Beke1e",
            ),
            (
                "Diabetes Mellitus Outcome Prediction System",
                "A hybrid MLP-Attention deep learning model for predicting diabetes treatment outcomes.",
                "https://github.com/Beke1e",
            ),
            (
                "Cervical Cancer Screening Analytics App",
                "Machine learning models for treatment outcome prediction and clinical decision support.",
                "https://github.com/Beke1e",
            ),
            (
                "Colposcopy Image Classification App",
                "Deep learning-based classification of precancerous cervical lesions from colposcopy images.",
                "https://github.com/Beke1e",
            ),
        ],
        "research": [
            (
                "Classification of Lumbar Spondylosis from MR Images Using the CNN Ensemble Method",
                "",
                "https://www.researchgate.net/publication/369678251_Classification_of_lumbar_spondylosis_from_MRI_images_using_CNN_ensemble_method",
            ),
            (
                "Machine Learning Approaches for Classifying and Predicting Fertility Rates in Ethiopia",
                "",
                "https://www.nature.com/articles/s41598-025-85695-8",
            ),
            (
                "Machine Learning-Based Classification and Monitoring of Medication Adherence in Patients with Type 2 Diabetes in Ethiopia",
                "",
                "https://www.frontiersin.org/journals/endocrinology/articles/10.3389/fendo.2025.1486350/full",
            ),
            (
                "A Machine Learning Approach for Predicting and Real-Time Monitoring of Human Migration",
                "",
                "https://www.globalmeetx.com/journals/jfrd/articles/JFRD-26-7675-55_1777012519.pdf",
            ),
            (
                "Automated Classification of Malignant Lymphoma Subtypes Using Autoencoder-Enhanced Convolutional Neural Networks",
                "",
                "https://www.confmeets.com/journals/jaid/articles/JAID-26-5898-14.pdf",
            ),
            (
                "Classification of Precancerous Cervical Lesions Using a Squeeze Convolutional Neural Network from Colonoscopy Images",
                "",
                "https://www.globalmeetx.com/journals/jfrd/articles/JFRD-26-9211-55.pdf",
            ),
        ],
    }
    now = datetime.utcnow().isoformat(timespec="seconds")
    for section, rows in entries.items():
        if section in {"research", "projects"}:
            seed_rows = [
                (section, title, description, "", link, now)
                for title, description, link in rows
            ]
        else:
            seed_rows = [
                (section, title, description, date_text, "", now)
                for title, description, date_text in rows
            ]
        db.executemany(
            """
            INSERT INTO items (section, title, description, date, url, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            seed_rows,
        )

    links = [
        ("Website", "https://be1e.pythonanywhere.com/", "fa-solid fa-globe"),
        (
            "LinkedIn",
            "https://et.linkedin.com/in/bekele-enyew-9b44a4108",
            "fa-brands fa-linkedin-in",
        ),
        ("Facebook", "https://facebook.com/bekele.mulat", "fa-brands fa-facebook-f"),
        ("Instagram", "https://instagram.com/bekele_mulat", "fa-brands fa-instagram"),
        ("ORCID", "https://orcid.org/0009-0004-0192-2573", "fa-brands fa-orcid"),
        (
            "Google Scholar",
            "https://scholar.google.com/citations?user=JBT7WFUAAAAJ&hl=en",
            "fa-solid fa-graduation-cap",
        ),
        (
            "ResearchGate",
            "https://www.researchgate.net/profile/Bekele-Enyew-2?ev=hdr_xprf",
            "fa-brands fa-researchgate",
        ),
    ]
    db.executemany(
        "INSERT INTO social_links (name, url, icon) VALUES (?, ?, ?)", links
    )


def sync_profile_content(db):
    project_marker = db.execute(
        "SELECT value FROM settings WHERE key = 'professional_projects_v1_seeded'"
    ).fetchone()
    if not project_marker:
        now = datetime.utcnow().isoformat(timespec="seconds")
        project_entries = [
            (
                "Online Exam Management System",
                "A web-based platform for exam creation, scheduling, student assessment, and result management.",
                "https://github.com/Beke1e",
            ),
            (
                "Medication Adherence Prediction AI App",
                "An AI-powered system for monitoring medication adherence using predictive analytics and machine learning.",
                "https://github.com/Beke1e",
            ),
            (
                "Diabetes Mellitus Outcome Prediction System",
                "A hybrid MLP-Attention deep learning model for predicting diabetes treatment outcomes.",
                "https://github.com/Beke1e",
            ),
            (
                "Cervical Cancer Screening Analytics App",
                "Machine learning models for treatment outcome prediction and clinical decision support.",
                "https://github.com/Beke1e",
            ),
            (
                "Colposcopy Image Classification App",
                "Deep learning-based classification of precancerous cervical lesions from colposcopy images.",
                "https://github.com/Beke1e",
            ),
        ]
        db.execute("DELETE FROM items WHERE section = 'projects'")
        db.executemany(
            """
            INSERT INTO items (section, title, description, date, url, created_at)
            VALUES ('projects', ?, ?, '', ?, ?)
            """,
            [(title, description, url, now) for title, description, url in project_entries],
        )
        db.execute(
            "INSERT OR REPLACE INTO settings (key, value) VALUES ('professional_projects_v1_seeded', '1')"
        )
        db.commit()

    migrated = db.execute(
        "SELECT value FROM settings WHERE key = 'professional_profile_v2_seeded'"
    ).fetchone()
    if migrated:
        return

    now = datetime.utcnow().isoformat(timespec="seconds")

    experience_entries = [
        ("Senior System Administrator", "University of Gondar", "October 2025 – Present"),
        ("Registration Officer (Refugees)", "Refugees and Returnees Service (RRS–UNHCR), Aftit Site, Ethiopia", "Sept 2025 – July 2025"),
        ("Machine Learning Engineer (Remote)", "BrainBite, Netherlands", "June 2025 – September 2025"),
        ("Web Development & Database Administration Assessor", "Gondar Cluster TVET Colleges", "June 2019 – Present"),
        ("Machine Learning Researcher & Developer", "University of Gondar", "June 2020 – Present"),
        ("Library Services & Documentation Officer", "University of Gondar", "May 2020 – October 2025"),
        ("Junior System Administrator", "University of Gondar", "December 2017 – May 2020"),
    ]
    research_entries = [
        ("Classification of Lumbar Spondylosis from MR Images Using the CNN Ensemble Method", "https://www.researchgate.net/publication/369678251_Classification_of_lumbar_spondylosis_from_MRI_images_using_CNN_ensemble_method"),
        ("Machine Learning Approaches for Classifying and Predicting Fertility Rates in Ethiopia", "https://www.nature.com/articles/s41598-025-85695-8"),
        ("Machine Learning-Based Classification and Monitoring of Medication Adherence in Patients with Type 2 Diabetes in Ethiopia", "https://www.frontiersin.org/journals/endocrinology/articles/10.3389/fendo.2025.1486350/full"),
        ("A Machine Learning Approach for Predicting and Real-Time Monitoring of Human Migration", "https://www.globalmeetx.com/journals/jfrd/articles/JFRD-26-7675-55_1777012519.pdf"),
        ("Automated Classification of Malignant Lymphoma Subtypes Using Autoencoder-Enhanced Convolutional Neural Networks", "https://www.confmeets.com/journals/jaid/articles/JAID-26-5898-14.pdf"),
        ("Classification of Precancerous Cervical Lesions Using a Squeeze Convolutional Neural Network from Colonoscopy Images", "https://www.globalmeetx.com/journals/jfrd/articles/JFRD-26-9211-55.pdf"),
    ]

    db.execute("DELETE FROM items WHERE section = 'experience'")
    db.execute("DELETE FROM items WHERE section = 'research'")
    db.executemany(
        """
        INSERT INTO items (section, title, description, date, url, created_at)
        VALUES ('experience', ?, ?, ?, '', ?)
        """,
        [(title, description, date_text, now) for title, description, date_text in experience_entries],
    )
    db.executemany(
        """
        INSERT INTO items (section, title, description, date, url, created_at)
        VALUES ('research', ?, '', '', ?, ?)
        """,
        [(title, url, now) for title, url in research_entries],
    )
    db.execute(
        "INSERT OR REPLACE INTO settings (key, value) VALUES ('professional_profile_v2_seeded', '1')"
    )
    db.commit()


initialize_database()


def csrf_token():
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_urlsafe(32)
    return session["csrf_token"]


app.jinja_env.globals["csrf_token"] = csrf_token
app.jinja_env.globals["portfolio_sections"] = PORTFOLIO_SECTIONS
app.jinja_env.filters["event_date_range"] = format_event_date_range


@app.context_processor
def inject_current_year():
    return {"current_year": date.today().year}


@app.before_request
def protect_post_requests():
    if request.method == "POST":
        supplied = request.form.get("csrf_token", "")
        expected = session.get("csrf_token", "")
        if not expected or not hmac.compare_digest(supplied, expected):
            abort(400, description="The form expired. Reload the page and try again.")


def admin_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("is_admin"):
            return redirect(url_for("admin_login", next=request.path))
        return view(*args, **kwargs)

    return wrapped


def valid_http_url(value, required=False):
    value = value.strip()
    if not value:
        return not required
    parsed = urlparse(value)
    return parsed.scheme in {"http", "https"} and bool(parsed.netloc)


def valid_event_date(value):
    return parse_iso_date(value) is not None


def item_form_values():
    return {
        key: request.form.get(key, "").strip()
        for key in (
            "section",
            "title",
            "description",
            "date",
            "start_date",
            "end_date",
            "location",
            "category",
            "url",
        )
    }


def remove_upload(filename):
    if filename:
        path = Path(app.config["UPLOAD_FOLDER"]) / filename
        if path.is_file():
            path.unlink()


def save_upload(upload, allowed_extensions):
    original_name = secure_filename(upload.filename or "")
    if not original_name or "." not in original_name:
        raise ValueError("Choose a file with a valid filename.")
    extension = original_name.rsplit(".", 1)[1].lower()
    if extension not in allowed_extensions:
        raise ValueError("That file type is not allowed.")
    if extension == "pdf":
        if not upload.stream.read(5).startswith(b"%PDF-"):
            raise ValueError("The uploaded file is not a valid PDF.")
    else:
        image_header = upload.stream.read(12)
        signatures = {
            "jpg": image_header.startswith(b"\xff\xd8\xff"),
            "jpeg": image_header.startswith(b"\xff\xd8\xff"),
            "png": image_header.startswith(b"\x89PNG\r\n\x1a\n"),
            "gif": image_header.startswith((b"GIF87a", b"GIF89a")),
            "webp": image_header.startswith(b"RIFF") and image_header[8:12] == b"WEBP",
        }
        if not signatures.get(extension):
            raise ValueError("The uploaded file is not a valid supported image.")
        if upload.mimetype not in {"image/jpeg", "image/png", "image/webp", "image/gif"}:
            raise ValueError("Upload a JPG, PNG, WebP, or GIF image.")
    upload.stream.seek(0)
    stored_name = f"{uuid4().hex}.{extension}"
    upload.save(Path(app.config["UPLOAD_FOLDER"]) / stored_name)
    return stored_name, original_name


@app.context_processor
def inject_social_links():
    return {"social_links": get_db().execute("SELECT * FROM social_links ORDER BY name").fetchall()}


@app.after_request
def add_security_headers(response):
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    return response


def render_section(section):
    label, icon = PORTFOLIO_SECTIONS[section]
    entries = get_db().execute(
        "SELECT * FROM items WHERE section = ? ORDER BY id DESC", (section,)
    ).fetchall()
    return render_template(
        "section.html", section=section, label=label, icon=icon, entries=entries
    )


@app.route("/")
@app.route("/home")
def home():
    return render_template(
        "home.html",
        cv_available=get_db().execute(
            "SELECT value FROM settings WHERE key = 'cv_filename'"
        ).fetchone()
        is not None,
    )


@app.route("/experience")
def experience():
    return render_section("experience")


@app.route("/education")
def education():
    return render_section("education")


@app.route("/courses")
def courses():
    return render_section("courses")


@app.route("/skills")
def skills():
    return render_section("skills")


@app.route("/projects")
def projects():
    return render_section("projects")


@app.route("/research")
def research():
    return render_section("research")


@app.route("/events")
def events():
    entries = get_db().execute(
        "SELECT * FROM items WHERE section = 'events' ORDER BY date"
    ).fetchall()
    today = date.today()
    upcoming = []
    past = []
    for entry in entries:
        event_end = parse_iso_date(entry["end_date"]) or parse_iso_date(entry["date"])
        if event_end and event_end >= today:
            upcoming.append(entry)
        else:
            past.append(entry)
    return render_template(
        "events.html",
        upcoming=upcoming,
        past=past,
    )


@app.route("/awards")
def awards():
    return render_template("awards.html")


@app.route("/contact")
def contact():
    return render_template("contact.html")


@app.route("/social")
def social():
    return render_template("social.html")


@app.route("/cv")
def cv_view():
    setting = get_db().execute(
        "SELECT value FROM settings WHERE key = 'cv_filename'"
    ).fetchone()
    if not setting:
        return render_template("cv.html")
    return send_from_directory(
        app.config["UPLOAD_FOLDER"], setting["value"], mimetype="application/pdf"
    )


@app.route("/cv/download")
def cv_download():
    setting = get_db().execute(
        "SELECT value FROM settings WHERE key = 'cv_filename'"
    ).fetchone()
    original = get_db().execute(
        "SELECT value FROM settings WHERE key = 'cv_original_name'"
    ).fetchone()
    if not setting:
        abort(404, description="A CV has not been uploaded yet.")
    return send_from_directory(
        app.config["UPLOAD_FOLDER"],
        setting["value"],
        as_attachment=True,
        download_name=original["value"] if original else "resume.pdf",
        mimetype="application/pdf",
    )


@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    if session.get("is_admin"):
        return redirect(url_for("admin_dashboard"))
    if request.method == "POST":
        username = os.environ.get("ADMIN_USERNAME", "")
        password = os.environ.get("ADMIN_PASSWORD", "")
        password_hash = os.environ.get("ADMIN_PASSWORD_HASH", "")
        if not username or not (password or password_hash):
            flash("Admin login is not configured on the server.", "error")
        elif hmac.compare_digest(request.form.get("username", ""), username) and (
            check_password_hash(password_hash, request.form.get("password", ""))
            if password_hash
            else hmac.compare_digest(request.form.get("password", ""), password)
        ):
            session.clear()
            session["is_admin"] = True
            session["csrf_token"] = secrets.token_urlsafe(32)
            return redirect(url_for("admin_dashboard"))
        else:
            flash("Invalid username or password.", "error")
    return render_template("admin_login.html")


@app.post("/admin/logout")
@admin_required
def admin_logout():
    session.clear()
    flash("You have been signed out.", "success")
    return redirect(url_for("admin_login"))


@app.route("/admin")
@admin_required
def admin_dashboard():
    db = get_db()
    counts = {
        section: db.execute("SELECT COUNT(*) FROM items WHERE section = ?", (section,)).fetchone()[0]
        for section in PORTFOLIO_SECTIONS
    }
    cv = db.execute(
        "SELECT value FROM settings WHERE key = 'cv_original_name'"
    ).fetchone()
    return render_template("admin.html", counts=counts, cv=cv)


@app.route("/admin/manage/<section>", methods=["GET", "POST"])
@admin_required
def admin_manage(section):
    if section not in PORTFOLIO_SECTIONS:
        abort(404)
    db = get_db()
    if request.method == "POST":
        action = request.form.get("action")
        if action == "delete":
            entry_id = request.form.get("id", type=int)
            entry = db.execute(
                "SELECT image FROM items WHERE id = ? AND section = ?",
                (entry_id, section),
            ).fetchone()
            if entry:
                db.execute("DELETE FROM items WHERE id = ? AND section = ?", (entry_id, section))
                db.commit()
                remove_upload(entry["image"])
                flash("Entry deleted.", "success")
            return redirect(url_for("admin_manage", section=section))

        if action not in {"create", "update"}:
            abort(400)
        existing = None
        if action == "update":
            entry_id = request.form.get("id", type=int)
            existing = db.execute(
                "SELECT image FROM items WHERE id = ? AND section = ?",
                (entry_id, section),
            ).fetchone()
            if not existing:
                abort(404)

        values = item_form_values()
        values["section"] = section
        if not values["title"] or len(values["title"]) > 200:
            flash("A title is required (maximum 200 characters).", "error")
        elif any(
            len(values[field]) > limit
            for field, limit in (
                ("description", 10000),
                ("date", 80),
                ("location", 200),
                ("category", 100),
                ("url", 2000),
            )
        ):
            flash("One or more fields exceed the allowed length.", "error")
        elif section == "events" and (
            not valid_event_date(values["start_date"])
            or not valid_event_date(values["end_date"])
        ):
            flash("Enter valid start and end dates for the event.", "error")
        elif section == "events" and values["end_date"] < values["start_date"]:
            flash("The event end date cannot be earlier than its start date.", "error")
        elif not valid_http_url(values["url"]):
            flash("Links must start with http:// or https://.", "error")
        else:
            image_name = ""
            upload = request.files.get("image")
            try:
                if upload and upload.filename:
                    image_name, _ = save_upload(upload, IMAGE_EXTENSIONS)
            except ValueError as error:
                flash(str(error), "error")
                return redirect(url_for("admin_manage", section=section))

            if action == "update":
                entry_id = request.form.get("id", type=int)
                if not image_name:
                    image_name = existing["image"]
                db.execute(
                    """
                    UPDATE items
                    SET title = ?, description = ?, date = ?, start_date = ?,
                        end_date = ?, location = ?, category = ?, url = ?, image = ?
                    WHERE id = ? AND section = ?
                    """,
                    (
                        values["title"],
                        values["description"],
                        "" if section == "events" else values["date"],
                        values["start_date"] if section == "events" else "",
                        values["end_date"] if section == "events" else "",
                        values["location"],
                        values["category"],
                        values["url"],
                        image_name,
                        entry_id,
                        section,
                    ),
                )
                db.commit()
                if image_name != existing["image"]:
                    remove_upload(existing["image"])
                flash("Entry updated.", "success")
            elif action == "create":
                db.execute(
                    """
                    INSERT INTO items
                    (section, title, description, date, start_date, end_date, location,
                     category, url, image, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        section,
                        values["title"],
                        values["description"],
                        "" if section == "events" else values["date"],
                        values["start_date"] if section == "events" else "",
                        values["end_date"] if section == "events" else "",
                        values["location"],
                        values["category"],
                        values["url"],
                        image_name,
                        datetime.utcnow().isoformat(timespec="seconds"),
                    ),
                )
                db.commit()
                flash("Entry added.", "success")
            else:
                abort(400)
            return redirect(url_for("admin_manage", section=section))

    edit_id = request.args.get("edit", type=int)
    edit_entry = None
    if edit_id:
        edit_entry = db.execute(
            "SELECT * FROM items WHERE id = ? AND section = ?", (edit_id, section)
        ).fetchone()
        if not edit_entry:
            abort(404)
    entries = db.execute(
        "SELECT * FROM items WHERE section = ? ORDER BY id DESC", (section,)
    ).fetchall()
    label, _icon = PORTFOLIO_SECTIONS[section]
    return render_template(
        "admin_manage.html",
        section=section,
        label=label,
        form_fields=ADMIN_SECTION_FIELDS[section],
        entries=entries,
        edit_entry=edit_entry,
    )


@app.route("/admin/social", methods=["GET", "POST"])
@admin_required
def admin_social():
    db = get_db()
    if request.method == "POST":
        action = request.form.get("action")
        if action == "delete":
            db.execute("DELETE FROM social_links WHERE id = ?", (request.form.get("id", type=int),))
            db.commit()
            flash("Social link deleted.", "success")
            return redirect(url_for("admin_social"))
        name = request.form.get("name", "").strip()
        link = request.form.get("url", "").strip()
        icon = request.form.get("icon", "").strip()
        if not name or len(name) > 80 or not valid_http_url(link, required=True) or not re.fullmatch(
            r"[a-zA-Z0-9 -]{1,60}", icon
        ):
            flash("Provide a name, a valid http(s) URL, and an icon class.", "error")
        elif action == "update":
            db.execute(
                "UPDATE social_links SET name = ?, url = ?, icon = ? WHERE id = ?",
                (name, link, icon, request.form.get("id", type=int)),
            )
            db.commit()
            flash("Social link updated.", "success")
            return redirect(url_for("admin_social"))
        elif action == "create":
            db.execute(
                "INSERT INTO social_links (name, url, icon) VALUES (?, ?, ?)",
                (name, link, icon),
            )
            db.commit()
            flash("Social link added.", "success")
            return redirect(url_for("admin_social"))
        else:
            abort(400)
    edit_id = request.args.get("edit", type=int)
    edit_link = None
    if edit_id:
        edit_link = db.execute(
            "SELECT * FROM social_links WHERE id = ?", (edit_id,)
        ).fetchone()
        if not edit_link:
            abort(404)
    links = db.execute("SELECT * FROM social_links ORDER BY name").fetchall()
    return render_template("admin_social.html", links=links, edit_link=edit_link)


@app.route("/admin/cv", methods=["GET", "POST"])
@admin_required
def admin_cv():
    db = get_db()
    if request.method == "POST":
        upload = request.files.get("cv")
        if not upload or not upload.filename:
            flash("Choose a PDF file to upload.", "error")
        else:
            try:
                stored_name, original_name = save_upload(upload, {"pdf"})
            except ValueError as error:
                flash(str(error), "error")
            else:
                previous = db.execute(
                    "SELECT value FROM settings WHERE key = 'cv_filename'"
                ).fetchone()
                db.execute(
                    "INSERT OR REPLACE INTO settings (key, value) VALUES ('cv_filename', ?)",
                    (stored_name,),
                )
                db.execute(
                    "INSERT OR REPLACE INTO settings (key, value) VALUES ('cv_original_name', ?)",
                    (original_name,),
                )
                db.commit()
                if previous:
                    remove_upload(previous["value"])
                flash("CV uploaded and published.", "success")
                return redirect(url_for("admin_cv"))
    current = db.execute(
        "SELECT value FROM settings WHERE key = 'cv_original_name'"
    ).fetchone()
    return render_template("admin_cv.html", current=current)


@app.route("/uploads/<path:filename>")
def uploaded_file(filename):
    if Path(filename).suffix.lower().lstrip(".") not in IMAGE_EXTENSIONS:
        abort(404)
    return send_from_directory(app.config["UPLOAD_FOLDER"], filename)


if __name__ == "__main__":
    app.run(debug=os.environ.get("FLASK_DEBUG") == "1")
