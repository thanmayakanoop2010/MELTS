import json
import os
import secrets
from uuid import uuid4
from datetime import datetime, timezone
from pathlib import Path

from flask import Flask, abort, flash, jsonify, redirect, render_template, request, send_from_directory, session, url_for
from flask_login import LoginManager, UserMixin, current_user, login_required, login_user, logout_user
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import and_, inspect, or_, text
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.utils import secure_filename

APP_ROOT = Path(__file__).resolve().parent
UPLOAD_FOLDER = APP_ROOT / "uploads"
JOIN_FORM_URL = "https://docs.google.com/forms/d/e/1FAIpQLScS8SYhYVrdwISIMxM93oic9aKYSBOKH-wkj5dwxfxQL2CMOw/viewform?usp=sharing"

app = Flask(__name__)
# Set SECRET_KEY on the server. Without it a random key is made at start-up,
# which is safe but logs everyone out whenever the app restarts.
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY") or secrets.token_hex(32)
database_url = os.environ.get("DATABASE_URL", "sqlite:///melts.db")
# Render gives postgres:// or postgresql:// addresses; use the psycopg (version 3) driver.
for prefix in ("postgres://", "postgresql://"):
    if database_url.startswith(prefix):
        database_url = "postgresql+psycopg://" + database_url[len(prefix):]
        break
app.config["SQLALCHEMY_DATABASE_URI"] = database_url
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["UPLOAD_FOLDER"] = str(UPLOAD_FOLDER)
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_SECURE"] = os.environ.get("SESSION_COOKIE_SECURE", "").lower() in {"1", "true", "yes"}
app.config["MAX_CONTENT_LENGTH"] = 8 * 1024 * 1024

UPLOAD_FOLDER.mkdir(exist_ok=True)

db = SQLAlchemy(app)
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = "login"


class User(UserMixin, db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    first_name = db.Column(db.String(80), nullable=False)
    last_name = db.Column(db.String(80), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    requested_role = db.Column(db.String(50), nullable=False)
    role = db.Column(db.String(50), nullable=False, default="pending")
    department = db.Column(db.String(80), default="")
    reason = db.Column(db.Text, default="")
    approved = db.Column(db.Boolean, default=False, nullable=False)
    bio = db.Column(db.Text, default="")
    profile_image_url = db.Column(db.String(255), default="")
    avatar_theme = db.Column(db.String(30), default="coral")
    avatar_character = db.Column(db.String(30), default="star")
    avatar_mode = db.Column(db.String(20), default="character")
    avatar_skin = db.Column(db.String(30), default="peach")
    avatar_hair_style = db.Column(db.String(30), default="curls")
    avatar_hair_color = db.Column(db.String(30), default="chestnut")
    avatar_eye_color = db.Column(db.String(30), default="brown")
    avatar_nose = db.Column(db.String(30), default="soft")
    avatar_accessory = db.Column(db.String(30), default="none")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


class Post(db.Model):
    __tablename__ = "posts"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(120), nullable=False)
    content = db.Column(db.Text, nullable=False)
    category = db.Column(db.String(50), nullable=False, default="announcement")
    department = db.Column(db.String(80), default="General")
    status = db.Column(db.String(20), default="draft")
    image_url = db.Column(db.String(255), default="")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    author_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)


class Event(db.Model):
    __tablename__ = "events"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(120), nullable=False)
    description = db.Column(db.Text, nullable=False)
    date = db.Column(db.Date, nullable=False)
    location = db.Column(db.String(120), default="")
    audience = db.Column(db.String(40), default="all")
    department = db.Column(db.String(80), default="General")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    created_by = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)


class Workshop(db.Model):
    __tablename__ = "workshops"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(160), nullable=False)
    description = db.Column(db.Text, nullable=False)
    date = db.Column(db.Date, nullable=False)
    location = db.Column(db.String(160), default="")
    participants_reached = db.Column(db.Integer, nullable=False, default=0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    created_by = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)


class TeamMember(db.Model):
    __tablename__ = "team_members"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    position = db.Column(db.String(120), nullable=False)
    bio = db.Column(db.Text, nullable=False)
    image_url = db.Column(db.String(255), default="")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class FundraisingCampaign(db.Model):
    __tablename__ = "fundraising_campaigns"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(160), nullable=False)
    goal = db.Column(db.Float, nullable=False, default=0)
    raised = db.Column(db.Float, nullable=False, default=0)
    description = db.Column(db.Text, nullable=False)
    status = db.Column(db.String(30), default="active")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class SiteContent(db.Model):
    __tablename__ = "site_content"

    id = db.Column(db.Integer, primary_key=True)
    key = db.Column(db.String(80), unique=True, nullable=False)
    title = db.Column(db.String(160), default="")
    content = db.Column(db.Text, default="")
    updated_at = db.Column(db.DateTime, default=datetime.utcnow)


class DivisionPage(db.Model):
    __tablename__ = "division_pages"

    id = db.Column(db.Integer, primary_key=True)
    slug = db.Column(db.String(80), unique=True, nullable=False)
    name = db.Column(db.String(80), nullable=False)
    headline = db.Column(db.String(180), default="")
    summary = db.Column(db.Text, default="")
    description = db.Column(db.Text, default="")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class Career(db.Model):
    __tablename__ = "careers"

    id = db.Column(db.Integer, primary_key=True)
    department = db.Column(db.String(80), nullable=False)
    title = db.Column(db.String(160), nullable=False)
    description = db.Column(db.Text, nullable=False)
    subjects = db.Column(db.String(255), default="")
    skills = db.Column(db.String(255), default="")
    facts = db.Column(db.Text, default="")
    pathway = db.Column(db.Text, default="")
    published = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class Presentation(db.Model):
    __tablename__ = "presentations"

    id = db.Column(db.Integer, primary_key=True)
    department = db.Column(db.String(80), nullable=False)
    title = db.Column(db.String(160), nullable=False)
    description = db.Column(db.Text, nullable=False)
    file_url = db.Column(db.String(255), default="")
    image_url = db.Column(db.String(255), default="")
    published = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    created_by = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)


class Activity(db.Model):
    __tablename__ = "activities"

    id = db.Column(db.Integer, primary_key=True)
    department = db.Column(db.String(80), nullable=False)
    title = db.Column(db.String(160), nullable=False)
    description = db.Column(db.Text, nullable=False)
    learning_objective = db.Column(db.Text, default="")
    materials = db.Column(db.Text, default="")
    instructions = db.Column(db.Text, default="")
    image_url = db.Column(db.String(255), default="")
    published = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class GalleryImage(db.Model):
    __tablename__ = "gallery_images"

    id = db.Column(db.Integer, primary_key=True)
    department = db.Column(db.String(80), nullable=False)
    title = db.Column(db.String(160), default="")
    image_url = db.Column(db.String(255), nullable=False)
    published = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class ImpactStatistic(db.Model):
    __tablename__ = "impact_statistics"

    id = db.Column(db.Integer, primary_key=True)
    label = db.Column(db.String(80), nullable=False)
    value = db.Column(db.String(40), nullable=False)
    display_order = db.Column(db.Integer, default=0)


class DirectMessage(db.Model):
    __tablename__ = "direct_messages"

    id = db.Column(db.Integer, primary_key=True)
    sender_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    recipient_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    message = db.Column(db.String(2000), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    sender = db.relationship("User", foreign_keys=[sender_id])
    recipient = db.relationship("User", foreign_keys=[recipient_id])


class MemberFollow(db.Model):
    __tablename__ = "member_follows"
    __table_args__ = (db.UniqueConstraint("follower_id", "followed_id", name="uq_member_follow"),)

    id = db.Column(db.Integer, primary_key=True)
    follower_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    followed_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)


class Partnership(db.Model):
    __tablename__ = "partnerships"

    id = db.Column(db.Integer, primary_key=True)
    organization = db.Column(db.String(160), nullable=False)
    category = db.Column(db.String(80), default="Community partner")
    description = db.Column(db.Text, nullable=False)
    website = db.Column(db.String(255), default="")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class FavoriteCareer(db.Model):
    """A career a logged-in user hearted. career_key is "division-slug:Career title"."""
    __tablename__ = "favorite_careers"
    __table_args__ = (db.UniqueConstraint("user_id", "career_key", name="uq_favorite_user_career"),)

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    career_key = db.Column(db.String(220), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)


class QuizResult(db.Model):
    """One finished career quiz, saved for a logged-in user."""
    __tablename__ = "quiz_results"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    level = db.Column(db.String(20), nullable=False)
    top_division = db.Column(db.String(40), nullable=False)
    second_division = db.Column(db.String(40), default="")
    scores_json = db.Column(db.Text, default="{}")
    careers_json = db.Column(db.Text, default="[]")
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    @property
    def scores(self):
        try:
            return json.loads(self.scores_json or "{}")
        except ValueError:
            return {}

    @property
    def careers(self):
        try:
            return json.loads(self.careers_json or "[]")
        except ValueError:
            return []


DIVISION_SLUGS = ("medicine", "engineering", "law", "technology", "science")
DIVISION_NAMES = ("Medicine", "Engineering", "Law", "Technology", "Science")
QUIZ_LEVELS = {"elementary": "Elementary", "middle": "Middle school", "high": "High school"}


ROLE_LABELS = {
    "officer": "MELTS Officer",
    "department_member": "Department Member",
    "social_media_manager": "Social Media Manager",
    "student": "Student",
    "parent": "Parent",
    "pending": "Pending",
}

PUBLIC_PAGES = {
    "home": "/",
    "about": "/about",
    "divisions": "/divisions",
    "workshops": "/workshops",
    "partnerships": "/partnerships",
    "team": "/team",
    "news": "/news",
    "funding": "/funding",
    "events": "/events",
    "contact": "/contact",
}


def role_required(*allowed_roles):
    def decorator(view_func):
        def wrapped(*args, **kwargs):
            if not current_user.is_authenticated:
                flash("Please log in to access this page.", "error")
                return redirect(url_for("login"))
            if current_user.role not in allowed_roles and current_user.role != "officer":
                abort(403)
            return view_func(*args, **kwargs)
        wrapped.__name__ = view_func.__name__
        return wrapped
    return decorator


@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))


@app.context_processor
def inject_globals():
    return {
        "role_labels": ROLE_LABELS,
        "is_officer": current_user.is_authenticated and current_user.role == "officer",
        "can_use_member_space": current_user.is_authenticated and (
            current_user.role == "officer"
            or (current_user.approved and current_user.role in {"department_member", "social_media_manager"})
        ),
        "current_year": datetime.now(timezone.utc).year,
        "melts_account": account_config(),
    }


def account_config():
    """Login state handed to static/melts-account.js on every page."""
    logged_in = current_user.is_authenticated
    favorites = []
    if logged_in:
        favorites = [
            row.career_key
            for row in FavoriteCareer.query.filter_by(user_id=current_user.id).order_by(FavoriteCareer.created_at.asc())
        ]
    return {
        "mode": "server",
        "loggedIn": logged_in,
        "name": current_user.first_name if logged_in else "",
        "favorites": favorites,
        "loginUrl": url_for("login"),
        "registerUrl": url_for("register"),
        "dashboardUrl": url_for("dashboard"),
        "api": {"favorites": url_for("api_favorites"), "quiz": url_for("api_quiz_results")},
    }


def safe_next(target):
    """Only follow ?next= links that stay on this site."""
    if target and target.startswith("/") and not target.startswith("//") and "\\" not in target:
        return target
    return None


def api_login_required():
    if not current_user.is_authenticated:
        return jsonify({"error": "login-required"}), 401
    if not request.is_json:
        return jsonify({"error": "json-required"}), 400
    return None


@app.route("/")
def home():
    published_posts = Post.query.filter_by(status="published").order_by(Post.created_at.desc()).limit(3).all()
    upcoming_events = Event.query.order_by(Event.date.asc()).limit(4).all()
    divisions = DivisionPage.query.order_by(DivisionPage.id.asc()).all()
    return render_template("home.html", posts=published_posts, upcoming_events=upcoming_events, divisions=divisions)


@app.route("/about")
def about():
    content = SiteContent.query.filter_by(key="about").first()
    return render_template("about.html", content=content)


@app.route("/divisions")
def divisions():
    divisions = DivisionPage.query.order_by(DivisionPage.id.asc()).all()
    content = SiteContent.query.filter_by(key="divisions").first()
    return render_template("divisions.html", divisions=divisions, content=content)


@app.route("/division/<slug>")
def division_detail(slug):
    division = DivisionPage.query.filter_by(slug=slug.lower()).first_or_404()
    posts = Post.query.filter_by(department=division.name, status="published").order_by(Post.created_at.desc()).all()
    careers = Career.query.filter_by(department=division.name, published=True).order_by(Career.title.asc()).all()
    presentations = Presentation.query.filter_by(department=division.name, published=True).order_by(Presentation.created_at.desc()).all()
    activities = Activity.query.filter_by(department=division.name, published=True).order_by(Activity.created_at.desc()).all()
    gallery = GalleryImage.query.filter_by(department=division.name, published=True).order_by(GalleryImage.created_at.desc()).all()
    return render_template(
        "division_detail.html",
        division=division,
        posts=posts,
        careers=careers,
        presentations=presentations,
        activities=activities,
        gallery=gallery,
    )


@app.route("/career/<int:career_id>")
def career_detail(career_id):
    career = db.session.get(Career, career_id)
    if not career or not career.published:
        abort(404)
    division = DivisionPage.query.filter(db.func.lower(DivisionPage.name) == career.department.lower()).first()
    return render_template("career_detail.html", career=career, division=division)


@app.route("/impact")
def impact():
    statistics = ImpactStatistic.query.order_by(ImpactStatistic.display_order.asc(), ImpactStatistic.id.asc()).all()
    workshop_count = Workshop.query.count()
    participants_reached = db.session.query(db.func.coalesce(db.func.sum(Workshop.participants_reached), 0)).scalar()
    return render_template(
        "impact.html",
        statistics=statistics,
        workshop_count=workshop_count,
        participants_reached=participants_reached,
    )


@app.route("/join")
def join():
    return render_template("join.html")


@app.route("/workshops")
def workshops():
    content = SiteContent.query.filter_by(key="workshops").first()
    workshop_list = Workshop.query.order_by(Workshop.date.desc()).all()
    participants_reached = db.session.query(db.func.coalesce(db.func.sum(Workshop.participants_reached), 0)).scalar()
    return render_template(
        "workshops.html",
        content=content,
        workshops=workshop_list,
        participants_reached=participants_reached,
    )


@app.route("/workshops/manage", methods=["GET", "POST"])
@login_required
@role_required("officer")
def manage_workshops():
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        description = request.form.get("description", "").strip()
        date_value = request.form.get("date", "")
        location = request.form.get("location", "").strip()
        try:
            participants_reached = max(0, int(request.form.get("participants_reached", "0")))
            workshop_date = datetime.strptime(date_value, "%Y-%m-%d").date()
        except (TypeError, ValueError):
            flash("Enter a valid date and participant count.", "error")
            return redirect(url_for("manage_workshops"))
        if not title or not description:
            flash("Workshop title and description are required.", "error")
            return redirect(url_for("manage_workshops"))

        db.session.add(Workshop(
            title=title,
            description=description,
            date=workshop_date,
            location=location,
            participants_reached=participants_reached,
            created_by=current_user.id,
        ))
        db.session.commit()
        flash("Workshop added.", "success")
        return redirect(url_for("workshops"))
    return render_template("manage_workshops.html")


@app.route("/workshop/<int:workshop_id>/delete", methods=["POST"])
@login_required
@role_required("officer")
def delete_workshop(workshop_id):
    workshop = db.session.get(Workshop, workshop_id)
    if workshop:
        db.session.delete(workshop)
        db.session.commit()
        flash("Workshop removed.", "success")
    else:
        flash("Workshop not found.", "error")
    return redirect(url_for("workshops"))


@app.route("/career-quiz")
def career_quiz():
    return render_template("career_quiz.html")


@app.route("/my-list")
def my_list():
    return render_template("my_list.html")


@app.route("/api/favorites", methods=["POST"])
def api_favorites():
    problem = api_login_required()
    if problem:
        return problem
    data = request.get_json(silent=True) or {}
    key = str(data.get("career", "")).strip()
    slug, _, title = key.partition(":")
    if slug not in DIVISION_SLUGS or not title or len(key) > 220:
        return jsonify({"error": "bad-career"}), 400
    existing = FavoriteCareer.query.filter_by(user_id=current_user.id, career_key=key).first()
    if data.get("saved") and not existing:
        db.session.add(FavoriteCareer(user_id=current_user.id, career_key=key))
    elif not data.get("saved") and existing:
        db.session.delete(existing)
    db.session.commit()
    count = FavoriteCareer.query.filter_by(user_id=current_user.id).count()
    return jsonify({"saved": bool(data.get("saved")), "count": count})


@app.route("/api/quiz-results", methods=["POST"])
def api_quiz_results():
    problem = api_login_required()
    if problem:
        return problem
    data = request.get_json(silent=True) or {}
    level = str(data.get("level", ""))
    top = str(data.get("top", ""))
    second = str(data.get("second", ""))
    if level not in QUIZ_LEVELS or top not in DIVISION_NAMES or (second and second not in DIVISION_NAMES):
        return jsonify({"error": "bad-result"}), 400
    raw_scores = data.get("scores") if isinstance(data.get("scores"), dict) else {}
    scores = {name: int(raw_scores.get(name, 0)) for name in DIVISION_NAMES if isinstance(raw_scores.get(name, 0), (int, float))}
    raw_careers = data.get("careers") if isinstance(data.get("careers"), list) else []
    careers = [str(item)[:120] for item in raw_careers[:8]]
    result = QuizResult(
        user_id=current_user.id,
        level=level,
        top_division=top,
        second_division=second,
        scores_json=json.dumps(scores),
        careers_json=json.dumps(careers),
    )
    db.session.add(result)
    db.session.commit()
    return jsonify({"saved": True, "id": result.id})


@app.route("/partnerships")
def partnerships():
    content = SiteContent.query.filter_by(key="partnerships").first()
    metrics = {}
    for key in ["partnerships_schools_reached", "partnerships_programs_reached"]:
        item = SiteContent.query.filter_by(key=key).first()
        try:
            metrics[key] = max(0, int(item.content)) if item else 0
        except (TypeError, ValueError):
            metrics[key] = 0
    partner_list = Partnership.query.order_by(Partnership.created_at.desc()).all()
    return render_template("partnerships.html", content=content, metrics=metrics, partnerships=partner_list)


@app.route("/partnerships/manage", methods=["GET", "POST"])
@login_required
@role_required("officer")
def manage_partnerships():
    if request.method == "POST":
        action = request.form.get("action", "add")
        if action == "metrics":
            for key, field, title in [
                ("partnerships_schools_reached", "schools_reached", "Schools reached"),
                ("partnerships_programs_reached", "programs_reached", "Programs reached"),
            ]:
                try:
                    value = max(0, int(request.form.get(field, "0")))
                except (TypeError, ValueError):
                    flash("Impact totals must be whole numbers.", "error")
                    return redirect(url_for("manage_partnerships"))
                item = SiteContent.query.filter_by(key=key).first()
                if item is None:
                    item = SiteContent(key=key, title=title, content=str(value))
                    db.session.add(item)
                else:
                    item.content = str(value)
                    item.updated_at = datetime.utcnow()
            db.session.commit()
            flash("Partnership impact totals updated.", "success")
        else:
            organization = request.form.get("organization", "").strip()
            category = request.form.get("category", "Community partner").strip()
            description = request.form.get("description", "").strip()
            website = request.form.get("website", "").strip()
            if not organization or not description:
                flash("Organization and description are required.", "error")
                return redirect(url_for("manage_partnerships"))
            if website and not website.startswith(("https://", "http://")):
                flash("Partner links must begin with http:// or https://.", "error")
                return redirect(url_for("manage_partnerships"))
            db.session.add(Partnership(organization=organization, category=category, description=description, website=website))
            db.session.commit()
            flash("Partnership added.", "success")
        return redirect(url_for("manage_partnerships"))

    metric_values = {}
    for key, field in [("partnerships_schools_reached", "schools_reached"), ("partnerships_programs_reached", "programs_reached")]:
        item = SiteContent.query.filter_by(key=key).first()
        try:
            metric_values[field] = max(0, int(item.content)) if item else 0
        except (TypeError, ValueError):
            metric_values[field] = 0
    partner_list = Partnership.query.order_by(Partnership.created_at.desc()).all()
    return render_template("manage_partnerships.html", metrics=metric_values, partnerships=partner_list)


@app.route("/partnership/<int:partnership_id>/delete", methods=["POST"])
@login_required
@role_required("officer")
def delete_partnership(partnership_id):
    partnership = db.session.get(Partnership, partnership_id)
    if partnership:
        db.session.delete(partnership)
        db.session.commit()
        flash("Partnership removed.", "success")
    else:
        flash("Partnership not found.", "error")
    return redirect(url_for("manage_partnerships"))


@app.route("/team")
def team_page():
    team_members = TeamMember.query.order_by(TeamMember.created_at.asc()).all()
    return render_template("team.html", team_members=team_members)


@app.route("/news")
def news():
    posts = Post.query.filter_by(status="published").order_by(Post.created_at.desc()).all()
    return render_template("news.html", posts=posts)


@app.route("/funding")
def funding():
    campaigns = FundraisingCampaign.query.order_by(FundraisingCampaign.created_at.desc()).all()
    total_raised = db.session.query(db.func.coalesce(db.func.sum(FundraisingCampaign.raised), 0)).scalar()
    return render_template("funding.html", campaigns=campaigns, total_raised=total_raised)


@app.route("/events")
def events():
    event_list = Event.query.order_by(Event.date.asc()).all()
    return render_template("events.html", events=event_list)


@app.route("/contact")
def contact():
    return render_template("contact.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        first_name = request.form.get("first_name", "").strip()
        last_name = request.form.get("last_name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        requested_role = request.form.get("requested_role", "student").strip().lower()
        department = request.form.get("department", "").strip()
        reason = request.form.get("reason", "").strip()
        # Nobody can sign up as an officer: the only officer comes from the server settings.
        if requested_role not in ROLE_LABELS or requested_role in {"pending", "officer"}:
            requested_role = "student"

        if not first_name or not last_name or not email or not password:
            flash("Please complete all required fields.", "error")
            return redirect(url_for("register"))

        if User.query.filter_by(email=email).first():
            flash("An account with that email already exists.", "error")
            return redirect(url_for("register"))

        user = User(
            first_name=first_name,
            last_name=last_name,
            email=email,
            requested_role=requested_role,
            role="pending",
            department=department,
            reason=reason,
            approved=False,
        )
        if requested_role == "student":
            # Students can start saving careers right away; other roles still need an officer.
            user.role = "student"
            user.approved = True
        user.set_password(password)
        db.session.add(user)
        db.session.commit()
        if user.approved:
            login_user(user)
            flash(f"Welcome to MELTS, {user.first_name}! You can now save careers and quiz results.", "success")
            return redirect(safe_next(request.form.get("next")) or url_for("dashboard"))
        flash("Your application has been submitted and is pending approval.", "success")
        return redirect(url_for("login"))

    return render_template("register.html", next=safe_next(request.args.get("next")) or "")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = User.query.filter_by(email=email).first()

        if not user or not user.check_password(password):
            flash("Invalid email or password.", "error")
            return redirect(url_for("login", next=safe_next(request.form.get("next"))))

        if not user.approved:
            flash("Your account is still pending officer approval.", "error")
            return redirect(url_for("login"))

        login_user(user)
        flash("Welcome back, MELTS member.", "success")
        return redirect(safe_next(request.form.get("next")) or url_for("dashboard"))

    return render_template("login.html", next=safe_next(request.args.get("next")) or "")


@app.route("/logout")
@login_required
def logout():
    logout_user()
    flash("You have been logged out.", "success")
    return redirect(url_for("home"))


@app.route("/dashboard")
@login_required
def dashboard():
    if current_user.role == "officer":
        return redirect(url_for("admin_dashboard"))

    if current_user.role == "department_member":
        return redirect(url_for("department_dashboard", department=current_user.department or "Medicine"))

    if current_user.role == "social_media_manager":
        return redirect(url_for("content_dashboard"))

    if current_user.role == "student":
        favorites = FavoriteCareer.query.filter_by(user_id=current_user.id).order_by(FavoriteCareer.created_at.desc()).all()
        saved_careers = []
        for favorite in favorites:
            slug, _, title = favorite.career_key.partition(":")
            saved_careers.append({"slug": slug, "division": slug.title(), "title": title})
        quiz_results = QuizResult.query.filter_by(user_id=current_user.id).order_by(QuizResult.created_at.desc()).limit(5).all()
        return render_template(
            "student_dashboard.html",
            user=current_user,
            saved_careers=saved_careers,
            quiz_results=quiz_results,
            quiz_levels=QUIZ_LEVELS,
        )

    if current_user.role == "parent":
        return render_template("parent_dashboard.html", user=current_user)

    flash("Your access is still being configured.", "error")
    return redirect(url_for("home"))


@app.route("/admin")
@login_required
@role_required("officer")
def admin_dashboard():
    pending_users = User.query.filter_by(approved=False).order_by(User.created_at.desc()).all()
    published_posts = Post.query.filter_by(status="published").order_by(Post.created_at.desc()).limit(5).all()
    campaigns = FundraisingCampaign.query.order_by(FundraisingCampaign.created_at.desc()).limit(5).all()
    events_list = Event.query.order_by(Event.date.asc()).limit(5).all()
    return render_template(
        "admin.html",
        pending_users=pending_users,
        published_posts=published_posts,
        campaigns=campaigns,
        events_list=events_list,
    )


@app.route("/admin/content", methods=["GET", "POST"])
@login_required
@role_required("officer")
def manage_universe_content():
    if request.method == "POST":
        category = request.form.get("category", "")
        department = request.form.get("department", "Medicine").strip()
        title = request.form.get("title", "").strip()
        description = request.form.get("description", "").strip()
        published = request.form.get("published") == "on"

        if not title:
            flash("A title is required.", "error")
            return redirect(url_for("manage_universe_content"))

        def save_upload(field_name, allowed_extensions):
            upload = request.files.get(field_name)
            if not upload or not upload.filename:
                return ""
            extension = os.path.splitext(secure_filename(upload.filename))[1].lower()
            if extension not in allowed_extensions:
                flash(f"Unsupported file type for {field_name}.", "error")
                return None
            filename = f"{uuid4().hex}{extension}"
            upload.save(os.path.join(app.config["UPLOAD_FOLDER"], filename))
            return f"/uploads/{filename}"

        if category == "presentation":
            file_url = save_upload("file", {".pdf", ".ppt", ".pptx", ".jpg", ".jpeg", ".png"})
            image_url = save_upload("image", {".jpg", ".jpeg", ".png", ".gif", ".webp"})
            if file_url is None or image_url is None:
                return redirect(url_for("manage_universe_content"))
            db.session.add(Presentation(
                department=department,
                title=title,
                description=description,
                file_url=file_url,
                image_url=image_url,
                published=published,
                created_by=current_user.id,
            ))
        elif category == "activity":
            image_url = save_upload("image", {".jpg", ".jpeg", ".png", ".gif", ".webp"})
            if image_url is None:
                return redirect(url_for("manage_universe_content"))
            db.session.add(Activity(
                department=department,
                title=title,
                description=description,
                learning_objective=request.form.get("learning_objective", "").strip(),
                materials=request.form.get("materials", "").strip(),
                instructions=request.form.get("instructions", "").strip(),
                image_url=image_url,
                published=published,
            ))
        elif category == "gallery":
            image_url = save_upload("image", {".jpg", ".jpeg", ".png", ".gif", ".webp"})
            if not image_url:
                flash("Choose an image for the gallery.", "error")
                return redirect(url_for("manage_universe_content"))
            db.session.add(GalleryImage(
                department=department,
                title=title,
                image_url=image_url,
                published=published,
            ))
        elif category == "career":
            db.session.add(Career(
                department=department,
                title=title,
                description=description,
                subjects=request.form.get("subjects", "").strip(),
                skills=request.form.get("skills", "").strip(),
                facts=request.form.get("facts", "").strip(),
                pathway=request.form.get("pathway", "").strip(),
                published=published,
            ))
        elif category == "impact":
            db.session.add(ImpactStatistic(
                label=title,
                value=description,
                display_order=int(request.form.get("display_order", "0") or 0),
            ))
        else:
            flash("Choose a valid content category.", "error")
            return redirect(url_for("manage_universe_content"))

        db.session.commit()
        flash("Content was saved successfully.", "success")
        return redirect(url_for("manage_universe_content"))

    divisions = DivisionPage.query.order_by(DivisionPage.name.asc()).all()
    presentations = Presentation.query.order_by(Presentation.created_at.desc()).all()
    activities = Activity.query.order_by(Activity.created_at.desc()).all()
    gallery = GalleryImage.query.order_by(GalleryImage.created_at.desc()).all()
    careers = Career.query.order_by(Career.title.asc()).all()
    impact_stats = ImpactStatistic.query.order_by(ImpactStatistic.display_order.asc()).all()
    return render_template(
        "manage_universe_content.html",
        divisions=divisions,
        presentations=presentations,
        activities=activities,
        gallery=gallery,
        careers=careers,
        impact_stats=impact_stats,
    )


@app.route("/admin/approvals", methods=["POST"])
@login_required
@role_required("officer")
def manage_approvals():
    user_id = request.form.get("user_id")
    approve = request.form.get("approve")
    role = request.form.get("role", "student")
    department = request.form.get("department", "")

    if not user_id:
        flash("No user selected.", "error")
        return redirect(url_for("admin_dashboard"))

    user = db.session.get(User, int(user_id))
    if not user:
        flash("User not found.", "error")
        return redirect(url_for("admin_dashboard"))

    if approve == "approve":
        if role not in ROLE_LABELS or role in {"officer", "pending"}:
            flash("Only the main MELTS officer account can have officer access.", "error")
            return redirect(url_for("admin_dashboard"))
        if user.role == "officer":
            flash("The main officer account can't be changed here.", "error")
            return redirect(url_for("admin_dashboard"))
        user.role = role
        user.department = department or user.department
        user.approved = True
        flash(f"{user.first_name} {user.last_name} was approved as {ROLE_LABELS.get(role, role)}.", "success")
    else:
        if user.role == "officer":
            flash("The main officer account can't be changed here.", "error")
            return redirect(url_for("admin_dashboard"))
        user.role = "pending"
        user.approved = False
        flash(f"{user.first_name} {user.last_name} was rejected and remains pending.", "warning")

    db.session.commit()
    return redirect(url_for("admin_dashboard"))


@app.route("/department/<department>")
@login_required
def department_dashboard(department):
    if current_user.role not in {"officer", "department_member"}:
        abort(403)
    if current_user.role == "department_member" and current_user.department.lower() != department.lower():
        abort(403)

    department_posts = Post.query.filter_by(department=department.title()).order_by(Post.created_at.desc()).all()
    department_events = Event.query.filter_by(department=department.title()).order_by(Event.date.asc()).all()
    return render_template(
        "department_dashboard.html",
        department=department.title(),
        posts=department_posts,
        events=department_events,
    )


@app.route("/content")
@login_required
def content_dashboard():
    if current_user.role not in {"officer", "social_media_manager"}:
        abort(403)
    posts = Post.query.order_by(Post.created_at.desc()).all()
    return render_template("content_dashboard.html", posts=posts)


@app.route("/post/create", methods=["GET", "POST"])
@login_required
def create_post():
    allowed_roles = {"officer", "social_media_manager"}
    if current_user.role not in allowed_roles:
        abort(403)

    if request.method == "POST":
        title = request.form.get("title", "").strip()
        content = request.form.get("content", "").strip()
        category = request.form.get("category", "announcement")
        department = request.form.get("department", "General").strip()
        status = request.form.get("status", "draft")
        image = request.files.get("image")
        return_to = request.form.get("return_to", "content")

        if not title or not content:
            flash("Title and content are required.", "error")
            return redirect(url_for("create_post", department=department, return_to=return_to))

        image_url = ""
        if image and image.filename:
            extension = os.path.splitext(secure_filename(image.filename))[1].lower()
            if extension not in {".jpg", ".jpeg", ".png", ".gif", ".webp"}:
                flash("Upload a JPG, PNG, GIF, or WebP image.", "error")
                return redirect(url_for("create_post", department=department, return_to=return_to))
            filename = f"{uuid4().hex}{extension}"
            image_path = os.path.join(app.config["UPLOAD_FOLDER"], filename)
            image.save(image_path)
            image_url = f"/uploads/{filename}"

        post = Post(
            title=title,
            content=content,
            category=category,
            department=department,
            status=status,
            image_url=image_url,
            author_id=current_user.id,
        )
        db.session.add(post)
        db.session.commit()
        flash("Your post has been saved.", "success")
        if return_to == "news":
            return redirect(url_for("news"))
        if return_to.startswith("division:"):
            slug = return_to.split(":", 1)[1]
            division = DivisionPage.query.filter_by(slug=slug).first()
            if division:
                return redirect(url_for("division_detail", slug=division.slug))
        return redirect(url_for("content_dashboard"))

    department = request.args.get("department", "General").strip()
    division = DivisionPage.query.filter(db.func.lower(DivisionPage.name) == department.lower()).first()
    if division:
        department = division.name
    else:
        department = "General"
    return_to = request.args.get("return_to", "content")
    if return_to != "news" and not (return_to.startswith("division:") and DivisionPage.query.filter_by(slug=return_to.split(":", 1)[1]).first()):
        return_to = "content"
    divisions = DivisionPage.query.order_by(DivisionPage.name.asc()).all()
    return render_template("create_post.html", department=department, divisions=divisions, return_to=return_to)


@app.route("/events/manage", methods=["GET", "POST"])
@login_required
@role_required("officer")
def manage_events():
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        description = request.form.get("description", "").strip()
        date = request.form.get("date", "")
        location = request.form.get("location", "").strip()
        audience = request.form.get("audience", "all")
        department = request.form.get("department", "General").strip()

        if not title or not description or not date:
            flash("Event title, date, and description are required.", "error")
            return redirect(url_for("manage_events"))

        event = Event(
            title=title,
            description=description,
            date=datetime.strptime(date, "%Y-%m-%d").date(),
            location=location,
            audience=audience,
            department=department,
            created_by=current_user.id,
        )
        db.session.add(event)
        db.session.commit()
        flash("Event created successfully.", "success")
        return redirect(url_for("events"))

    return render_template("manage_events.html")


@app.route("/funding/manage", methods=["GET", "POST"])
@login_required
@role_required("officer")
def manage_funding():
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        goal = float(request.form.get("goal", 0) or 0)
        raised = float(request.form.get("raised", 0) or 0)
        description = request.form.get("description", "").strip()
        status = request.form.get("status", "active")

        if not title or not description:
            flash("Title and description are required.", "error")
            return redirect(url_for("manage_funding"))

        campaign = FundraisingCampaign(
            title=title,
            goal=goal,
            raised=raised,
            description=description,
            status=status,
        )
        db.session.add(campaign)
        db.session.commit()
        flash("Fundraising campaign saved.", "success")
        return redirect(url_for("funding"))

    return render_template("manage_funding.html")


@app.route("/team/manage", methods=["GET", "POST"])
@login_required
@role_required("officer")
def manage_team():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        position = request.form.get("position", "").strip()
        bio = request.form.get("bio", "").strip()
        image = request.files.get("image")

        if not name or not position or not bio:
            flash("Name, position, and bio are required.", "error")
            return redirect(url_for("manage_team"))

        image_url = ""
        if image and image.filename:
            filename = secure_filename(image.filename)
            image_path = os.path.join(app.config["UPLOAD_FOLDER"], filename)
            image.save(image_path)
            image_url = f"/uploads/{filename}"

        member = TeamMember(name=name, position=position, bio=bio, image_url=image_url)
        db.session.add(member)
        db.session.commit()
        flash("Team member added successfully.", "success")
        return redirect(url_for("team_page"))

    return render_template("manage_team.html")


@app.route("/team/<int:member_id>/delete", methods=["POST"])
@login_required
@role_required("officer")
def delete_team_member(member_id):
    member = db.session.get(TeamMember, member_id)
    if not member:
        flash("Team member not found.", "error")
        return redirect(url_for("team_page"))
    db.session.delete(member)
    db.session.commit()
    flash("Team member removed.", "success")
    return redirect(url_for("team_page"))


@app.route("/post/<int:post_id>/delete", methods=["POST"])
@login_required
@role_required("officer")
def delete_post(post_id):
    post = db.session.get(Post, post_id)
    if not post:
        flash("Post not found.", "error")
        return redirect(url_for("news"))
    db.session.delete(post)
    db.session.commit()
    flash("Post deleted.", "success")
    return redirect(url_for("news"))


@app.route("/event/<int:event_id>/delete", methods=["POST"])
@login_required
@role_required("officer")
def delete_event(event_id):
    event = db.session.get(Event, event_id)
    if not event:
        flash("Event not found.", "error")
        return redirect(url_for("events"))
    db.session.delete(event)
    db.session.commit()
    flash("Event deleted.", "success")
    return redirect(url_for("events"))


@app.route("/campaign/<int:campaign_id>/delete", methods=["POST"])
@login_required
@role_required("officer")
def delete_campaign(campaign_id):
    campaign = db.session.get(FundraisingCampaign, campaign_id)
    if not campaign:
        flash("Campaign not found.", "error")
        return redirect(url_for("funding"))
    db.session.delete(campaign)
    db.session.commit()
    flash("Campaign removed.", "success")
    return redirect(url_for("funding"))


@app.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    if request.method == "POST":
        current_user.first_name = request.form.get("first_name", current_user.first_name).strip()
        current_user.last_name = request.form.get("last_name", current_user.last_name).strip()
        current_user.department = request.form.get("department", current_user.department).strip()
        current_user.bio = request.form.get("bio", "").strip()[:500]
        avatar_themes = {"coral", "mint", "sky", "sunshine", "lilac"}
        avatar_characters = {"star", "sun", "leaf", "moon", "heart"}
        submitted_theme = request.form.get("avatar_theme", "coral")
        submitted_character = request.form.get("avatar_character", "star")
        current_user.avatar_theme = submitted_theme if submitted_theme in avatar_themes else "coral"
        current_user.avatar_character = submitted_character if submitted_character in avatar_characters else "star"
        avatar_options = {
            "avatar_mode": {"character", "photo"},
            "avatar_skin": {"porcelain", "peach", "tan", "brown", "deep"},
            "avatar_hair_style": {"curls", "waves", "long", "straight", "braids", "locs", "ponytail", "bun", "pixie", "half-up", "bob", "afro", "swoop", "none"},
            "avatar_hair_color": {"black", "chestnut", "honey", "auburn", "pink"},
            "avatar_eye_color": {"brown", "blue", "green", "hazel", "gray"},
            "avatar_nose": {"soft", "button", "round"},
            "avatar_accessory": {"none", "glasses", "bow", "crown", "flower", "star"},
        }
        for field, choices in avatar_options.items():
            submitted_value = request.form.get(field, getattr(current_user, field))
            setattr(current_user, field, submitted_value if submitted_value in choices else next(iter(choices)))

        image = request.files.get("profile_image")
        if image and image.filename:
            extension = os.path.splitext(secure_filename(image.filename))[1].lower()
            if extension not in {".jpg", ".jpeg", ".png", ".gif", ".webp"}:
                flash("Choose a JPG, PNG, GIF, or WebP profile picture.", "error")
                return redirect(url_for("profile"))
            filename = f"profile-{current_user.id}-{uuid4().hex}{extension}"
            image.save(os.path.join(app.config["UPLOAD_FOLDER"], filename))
            current_user.profile_image_url = f"/uploads/{filename}"
        db.session.commit()
        flash("Your profile was updated.", "success")
        return redirect(url_for("profile"))
    return render_template("profile.html", user=current_user)


def require_approved_member():
    if current_user.role not in {"officer", "department_member", "social_media_manager"}:
        abort(403)
    if current_user.role != "officer" and not current_user.approved:
        abort(403)


def get_chat_member(member_id):
    member = db.session.get(User, member_id)
    if not member or (not member.approved and member.role != "officer") or member.id == current_user.id:
        abort(404)
    return member


@app.route("/chat")
@login_required
def member_chat():
    require_approved_member()
    members = User.query.filter(
        User.id != current_user.id,
        or_(User.approved.is_(True), User.role == "officer"),
    ).order_by(User.first_name.asc(), User.last_name.asc()).all()
    followed_ids = {
        follow.followed_id
        for follow in MemberFollow.query.filter_by(follower_id=current_user.id).all()
    }
    selected_member_id = request.args.get("member", type=int)
    if selected_member_id:
        get_chat_member(selected_member_id)
    return render_template(
        "member_directory.html",
        members=members,
        followed_ids=followed_ids,
        selected_member_id=selected_member_id,
    )


@app.route("/members/<int:member_id>")
@login_required
def member_profile(member_id):
    require_approved_member()
    member = get_chat_member(member_id)
    is_following = MemberFollow.query.filter_by(follower_id=current_user.id, followed_id=member.id).first() is not None
    followers_count = MemberFollow.query.filter_by(followed_id=member.id).count()
    following_count = MemberFollow.query.filter_by(follower_id=member.id).count()
    return render_template(
        "member_profile.html",
        member=member,
        is_following=is_following,
        followers_count=followers_count,
        following_count=following_count,
    )


@app.route("/members/<int:member_id>/follow", methods=["POST"])
@login_required
def toggle_member_follow(member_id):
    require_approved_member()
    member = get_chat_member(member_id)
    follow = MemberFollow.query.filter_by(follower_id=current_user.id, followed_id=member.id).first()
    if follow:
        db.session.delete(follow)
        flash(f"You unfollowed {member.first_name}.", "success")
    else:
        db.session.add(MemberFollow(follower_id=current_user.id, followed_id=member.id))
        flash(f"You are now following {member.first_name}.", "success")
    db.session.commit()
    return redirect(request.referrer or url_for("member_profile", member_id=member.id))


@app.route("/chat/<int:member_id>")
@login_required
def direct_chat(member_id):
    require_approved_member()
    member = get_chat_member(member_id)
    return render_template("direct_chat.html", member=member)


@app.route("/chat/<int:member_id>/messages", methods=["GET", "POST"])
@login_required
def direct_messages(member_id):
    require_approved_member()
    member = get_chat_member(member_id)
    conversation = DirectMessage.query.filter(
        or_(
            and_(DirectMessage.sender_id == current_user.id, DirectMessage.recipient_id == member.id),
            and_(DirectMessage.sender_id == member.id, DirectMessage.recipient_id == current_user.id),
        )
    )

    if request.method == "POST":
        payload = request.get_json(silent=True) or request.form
        message_text = str(payload.get("message", "")).strip()
        if not message_text:
            return {"error": "Write a message before sending."}, 400
        if len(message_text) > 2000:
            return {"error": "Messages must be 2000 characters or fewer."}, 400
        message = DirectMessage(sender_id=current_user.id, recipient_id=member.id, message=message_text)
        db.session.add(message)
        db.session.commit()
        return {"message": serialize_direct_message(message)}, 201

    try:
        after_id = max(0, int(request.args.get("after", 0)))
    except (TypeError, ValueError):
        after_id = 0
    messages = conversation.filter(DirectMessage.id > after_id).order_by(DirectMessage.id.asc()).limit(100).all()
    return {"messages": [serialize_direct_message(message) for message in messages]}


def serialize_direct_message(message):
    return {
        "id": message.id,
        "message": message.message,
        "sender": f"{message.sender.first_name} {message.sender.last_name}".strip(),
        "sender_id": message.sender_id,
        "profile_image_url": message.sender.profile_image_url or "",
        "avatar_theme": message.sender.avatar_theme or "coral",
        "avatar_character": message.sender.avatar_character or "star",
        "created_at": message.created_at.strftime("%b %d, %I:%M %p"),
    }


@app.route("/admin/content-editor", methods=["GET", "POST"])
@login_required
@role_required("officer")
def content_editor():
    if request.method == "POST":
        for key in ["about", "divisions", "workshops", "partnerships"]:
            content = SiteContent.query.filter_by(key=key).first()
            title = request.form.get(f"{key}_title", "")
            body = request.form.get(f"{key}_content", "")
            if not content:
                content = SiteContent(key=key, title=title, content=body)
                db.session.add(content)
            else:
                content.title = title
                content.content = body
                content.updated_at = datetime.utcnow()
        db.session.commit()
        flash("Website content was updated.", "success")
        return redirect(url_for("content_editor"))

    sections = {item.key: item for item in SiteContent.query.all()}
    return render_template("admin_content_editor.html", sections=sections)


@app.route("/admin/division/<slug>/edit", methods=["GET", "POST"])
@login_required
@role_required("officer")
def edit_division(slug):
    division = DivisionPage.query.filter_by(slug=slug.lower()).first_or_404()
    if request.method == "POST":
        division.name = request.form.get("name", division.name).strip()
        division.headline = request.form.get("headline", division.headline).strip()
        division.summary = request.form.get("summary", division.summary).strip()
        division.description = request.form.get("description", division.description).strip()
        division.slug = (request.form.get("slug", division.slug).strip() or slug).lower()
        db.session.commit()
        flash("Division page updated.", "success")
        return redirect(url_for("division_detail", slug=division.slug))
    return render_template("division_edit.html", division=division)


@app.route("/uploads/<path:filename>")
def uploaded_files(filename):
    return send_from_directory(app.config["UPLOAD_FOLDER"], filename)


@app.route("/unauthorized")
def unauthorized():
    return render_template("unauthorized.html"), 403


@app.errorhandler(403)
def forbidden(error):
    return render_template("unauthorized.html"), 403


@app.errorhandler(404)
def not_found(error):
    return render_template("not_found.html"), 404


def seed_admin_user():
    # The first officer account comes only from server settings, never from the code.
    officer_email = os.environ.get("MELTS_OFFICER_EMAIL", "").strip().lower()
    officer_password = os.environ.get("MELTS_OFFICER_PASSWORD", "")
    if not officer_email or not officer_password:
        return

    existing = User.query.filter_by(email=officer_email).first()
    if existing:
        existing.set_password(officer_password)
        existing.role = "officer"
        existing.approved = True
        existing.requested_role = "officer"
        db.session.commit()
        return

    admin = User(
        first_name="MELTS",
        last_name="President",
        email=officer_email,
        requested_role="officer",
        role="officer",
        department="Administration",
        reason="Default presidential administrator with full platform access.",
        approved=True,
    )
    admin.set_password(officer_password)
    db.session.add(admin)
    db.session.commit()


def seed_site_sections():
    default_sections = {
        "about": {
            "title": "About MELTS",
            "content": "MELTS is a student-for-students initiative built to empower young people to learn across Medicine, Engineering, Law, Technology, and Science. Our goal is to teach other people by making complex ideas feel accessible, practical, and exciting. We believe curiosity is the strongest foundation for leadership, education, and real-world problem solving."
        },
        "divisions": {
            "title": "Our Divisions",
            "content": "MELTS brings together five disciplines so learners can see how these fields connect in the real world. Each division is designed to help students grow with confidence, creativity, and purpose."
        },
        "workshops": {
            "title": "Workshops & Outreach",
            "content": "Our workshops are hands-on, student-centered experiences that blend learning with community action. We create spaces where students can explore ideas, ask questions, and build real skills together."
        },
        "partnerships": {
            "title": "Partnerships",
            "content": "MELTS partners with schools, organizations, and community leaders to expand access to interdisciplinary learning. Together, we create opportunities that help young people grow, lead, and contribute."
        }
    }
    for key, data in default_sections.items():
        section = SiteContent.query.filter_by(key=key).first()
        if section is None:
            db.session.add(SiteContent(key=key, title=data['title'], content=data['content']))


def seed_divisions():
    seed_data = [
        ("medicine", "Medicine", "Health starts with understanding people.", "MELTS Medicine helps students explore care, problem solving, health systems, and the human story behind science."),
        ("engineering", "Engineering", "Build smarter solutions for the real world.", "MELTS Engineering encourages students to design, test, iterate, and innovate through hands-on learning."),
        ("law", "Law", "Equity, rights, and civic leadership matter.", "MELTS Law introduces students to ethics, justice, policy, and how legal systems shape community life."),
        ("technology", "Technology", "Explore the tools shaping tomorrow.", "MELTS Technology blends coding, digital literacy, AI, and creativity to help students think critically in a digital world."),
        ("science", "Science", "Ask bold questions and test ideas.", "MELTS Science supports discovery, experimentation, and exploration with a focus on evidence and curiosity."),
    ]
    for slug, name, headline, description in seed_data:
        if not DivisionPage.query.filter_by(slug=slug).first():
            db.session.add(DivisionPage(slug=slug, name=name, headline=headline, summary=description, description=description))


def seed_careers_and_impact():
    career_seed = {
        "Medicine": [
            ("Cardiologist", "A cardiologist studies and cares for the heart and blood vessels.", "Biology, chemistry", "Listening, observation, teamwork", "The heart beats about 100,000 times each day.", "High school science, college, medical school"),
            ("Neurologist", "A neurologist studies the brain, spinal cord, and nervous system.", "Biology, anatomy", "Problem solving, patience", "Your brain uses many cells to send fast signals.", "High school science, college, medical school"),
        ],
        "Engineering": [
            ("Biomedical Engineer", "A biomedical engineer designs tools that improve healthcare.", "Physics, biology, math", "Design, testing, creativity", "Artificial limbs and heart monitors often begin with engineering.", "High school STEM, college engineering"),
            ("Civil Engineer", "A civil engineer plans bridges, roads, and safe public spaces.", "Math, physics", "Planning, communication", "Civil engineers help communities build resilient places.", "High school STEM, college engineering"),
        ],
        "Law": [
            ("Attorney", "An attorney advises people and represents them in legal matters.", "History, English, civics", "Research, speaking, reasoning", "Lawyers use evidence and clear arguments.", "High school civics, college, law school"),
            ("Forensic Specialist", "A forensic specialist examines evidence and explains findings.", "Science, math", "Observation, accuracy", "Small details can help answer important questions.", "High school science, college forensics"),
        ],
        "Technology": [
            ("Software Developer", "A software developer creates applications and digital tools.", "Computer science, math", "Coding, debugging, teamwork", "A single app can contain thousands of small instructions.", "High school coding, college or technical training"),
            ("Cybersecurity Analyst", "A cybersecurity analyst protects computers and information.", "Computer science, math", "Critical thinking, ethics", "Strong passwords are one layer of digital safety.", "High school STEM, college or cybersecurity certification"),
        ],
        "Science": [
            ("Microbiologist", "A microbiologist studies tiny organisms.", "Biology, chemistry", "Observation, careful testing", "Many microbes are helpful to people and ecosystems.", "High school science, college science"),
            ("Environmental Scientist", "An environmental scientist studies how nature and people interact.", "Earth science, biology", "Research, data analysis", "Small changes in ecosystems can affect many species.", "High school science, college environmental science"),
        ],
    }
    for department, careers in career_seed.items():
        for title, description, subjects, skills, facts, pathway in careers:
            if not Career.query.filter_by(department=department, title=title).first():
                db.session.add(Career(
                    department=department,
                    title=title,
                    description=description,
                    subjects=subjects,
                    skills=skills,
                    facts=facts,
                    pathway=pathway,
                ))
    impact_seed = [
        ("Students reached", "Opening soon"),
        ("Workshops conducted", "Growing"),
        ("Activities developed", "Creating"),
        ("Volunteers involved", "Welcome"),
        ("Community partnerships", "Building"),
    ]
    if ImpactStatistic.query.count() == 0:
        for index, (label, value) in enumerate(impact_seed):
            db.session.add(ImpactStatistic(label=label, value=value, display_order=index))


with app.app_context():
    db.create_all()
    user_columns = {column["name"] for column in inspect(db.engine).get_columns("users")}
    user_column_definitions = {
        "bio": "TEXT DEFAULT ''",
        "profile_image_url": "VARCHAR(255) DEFAULT ''",
        "avatar_theme": "VARCHAR(30) DEFAULT 'coral'",
        "avatar_character": "VARCHAR(30) DEFAULT 'star'",
        "avatar_mode": "VARCHAR(20) DEFAULT 'character'",
        "avatar_skin": "VARCHAR(30) DEFAULT 'peach'",
        "avatar_hair_style": "VARCHAR(30) DEFAULT 'curls'",
        "avatar_hair_color": "VARCHAR(30) DEFAULT 'chestnut'",
        "avatar_eye_color": "VARCHAR(30) DEFAULT 'brown'",
        "avatar_nose": "VARCHAR(30) DEFAULT 'soft'",
        "avatar_accessory": "VARCHAR(30) DEFAULT 'none'",
    }
    with db.engine.begin() as connection:
        for column_name, column_definition in user_column_definitions.items():
            if column_name not in user_columns:
                connection.execute(text(f"ALTER TABLE users ADD COLUMN {column_name} {column_definition}"))
    seed_admin_user()
    seed_site_sections()
    seed_divisions()
    seed_careers_and_impact()
    db.session.commit()


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
