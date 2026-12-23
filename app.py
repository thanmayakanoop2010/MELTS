import json
import os
import re
import secrets
import smtplib
import urllib.request
from email.message import EmailMessage
from io import BytesIO
from uuid import uuid4
from datetime import datetime, timedelta, timezone
from pathlib import Path

from flask import Flask, Response, abort, flash, jsonify, redirect, render_template, request, send_from_directory, session, url_for
from flask_login import LoginManager, UserMixin, current_user, login_required, login_user, logout_user
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import and_, inspect, or_, text
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.utils import secure_filename
from PIL import Image, ImageOps, UnidentifiedImageError

try:  # iPhone photos (HEIC/HEIF)
    from pillow_heif import register_heif_opener
    register_heif_opener()
except ImportError:
    pass

Image.MAX_IMAGE_PIXELS = 60_000_000  # refuse absurdly large images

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
app.config["MAX_CONTENT_LENGTH"] = 40 * 1024 * 1024
# Team chat is off for now. Set MELTS_CHAT=on to bring it back (messages are kept).
app.config["CHAT_ENABLED"] = os.environ.get("MELTS_CHAT", "").lower() in {"1", "true", "yes", "on"}
# Study is hidden while it's still being built. Set MELTS_STUDY=on to show it.
app.config["STUDY_ENABLED"] = os.environ.get("MELTS_STUDY", "").lower() in {"1", "true", "yes", "on"}
# The GitHub Pages copy of the site reads public content from this app.
# Addresses of the public (GitHub Pages) copy; comma-separated in the environment.
STATIC_SITE_ORIGINS = [
    origin.strip().rstrip("/")
    for origin in os.environ.get(
        "STATIC_SITE_ORIGIN",
        "https://themeltsprogram.com,https://www.themeltsprogram.com,https://thanmayakanoop2010.github.io",
    ).split(",")
    if origin.strip()
]
STATIC_SITE_ORIGIN = STATIC_SITE_ORIGINS[0]
PUBLIC_SITE_URL = os.environ.get("PUBLIC_SITE_URL", "https://themeltsprogram.com").rstrip("/")


def allow_static_site(response):
    """Let the public copy of the site read this response (CORS)."""
    origin = request.headers.get("Origin", "").rstrip("/")
    response.headers["Access-Control-Allow-Origin"] = origin if origin in STATIC_SITE_ORIGINS else STATIC_SITE_ORIGIN
    response.headers["Vary"] = "Origin"
    return response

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
    start_time = db.Column(db.String(10), default="")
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
    # "president" (top of the Team page), "vp" (row under the president) or "member" (department pages)
    team_group = db.Column(db.String(20), default="member")
    department = db.Column(db.String(40), default="")
    display_order = db.Column(db.Integer, default=0)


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
    # "photo", "video" (an uploaded file in video_url) or "embed" (a YouTube/Vimeo/Drive player in video_url)
    media_kind = db.Column(db.String(10), nullable=False, default="photo")
    video_url = db.Column(db.String(255), default="")
    published = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class ChatMessage(db.Model):
    """A message in a team chat room (MELTS Team, MELTS Leadership or a department)."""
    __tablename__ = "chat_messages"

    id = db.Column(db.Integer, primary_key=True)
    room = db.Column(db.String(40), nullable=False, index=True)
    sender_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    message = db.Column(db.String(2000), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    sender = db.relationship("User", foreign_keys=[sender_id])


class ChatRoomRemoval(db.Model):
    """Someone the officer took out of a group chat."""
    __tablename__ = "chat_room_removals"
    __table_args__ = (db.UniqueConstraint("room", "user_id", name="uq_room_removal"),)

    id = db.Column(db.Integer, primary_key=True)
    room = db.Column(db.String(40), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)


class ChatGroup(db.Model):
    """A group chat a team member made. Its room id is "g<id>"."""
    __tablename__ = "chat_groups"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(60), nullable=False)
    created_by = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)


class ChatGroupMember(db.Model):
    __tablename__ = "chat_group_members"
    __table_args__ = (db.UniqueConstraint("group_id", "user_id", name="uq_group_member"),)

    id = db.Column(db.Integer, primary_key=True)
    group_id = db.Column(db.Integer, db.ForeignKey("chat_groups.id"), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)


class StudyClass(db.Model):
    """A teacher's class in MELTS Study. Students join it with its code."""
    __tablename__ = "study_classes"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), nullable=False)
    subject = db.Column(db.String(20), nullable=False, default="medicine")
    description = db.Column(db.Text, default="")
    join_code = db.Column(db.String(8), unique=True, nullable=False)
    teacher_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)


class StudyEnrollment(db.Model):
    __tablename__ = "study_enrollments"
    __table_args__ = (db.UniqueConstraint("class_id", "user_id", name="uq_study_enrollment"),)

    id = db.Column(db.Integer, primary_key=True)
    class_id = db.Column(db.Integer, db.ForeignKey("study_classes.id"), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    joined_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)


class StudyPost(db.Model):
    """An announcement or lesson a teacher posts to a class."""
    __tablename__ = "study_posts"

    id = db.Column(db.Integer, primary_key=True)
    class_id = db.Column(db.Integer, db.ForeignKey("study_classes.id"), nullable=False)
    author_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    title = db.Column(db.String(120), nullable=False)
    body = db.Column(db.Text, default="")
    link_url = db.Column(db.String(500), default="")
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)


class StudyQuestion(db.Model):
    """A multiple-choice practice question. class_id empty = in everyone's question bank."""
    __tablename__ = "study_questions"

    id = db.Column(db.Integer, primary_key=True)
    subject = db.Column(db.String(20), nullable=False)
    topic = db.Column(db.String(60), default="")
    prompt = db.Column(db.Text, nullable=False)
    choices_json = db.Column(db.Text, nullable=False)
    answer = db.Column(db.Integer, nullable=False)
    explanation = db.Column(db.Text, default="")
    class_id = db.Column(db.Integer, db.ForeignKey("study_classes.id"), nullable=True)
    created_by = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    starter_key = db.Column(db.String(20), unique=True, nullable=True)
    hidden = db.Column(db.Boolean, default=False, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    @property
    def choices(self):
        return json.loads(self.choices_json or "[]")


class StudyAttempt(db.Model):
    __tablename__ = "study_attempts"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    question_id = db.Column(db.Integer, db.ForeignKey("study_questions.id"), nullable=False)
    choice = db.Column(db.Integer, nullable=False)
    correct = db.Column(db.Boolean, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)


class StudySave(db.Model):
    __tablename__ = "study_saves"
    __table_args__ = (db.UniqueConstraint("user_id", "question_id", name="uq_study_save"),)

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    question_id = db.Column(db.Integer, db.ForeignKey("study_questions.id"), nullable=False)


class ContactMessage(db.Model):
    """A message sent from the website's contact form."""
    __tablename__ = "contact_messages"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(160), nullable=False)
    message = db.Column(db.Text, nullable=False)
    emailed = db.Column(db.Boolean, default=False, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)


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


class StoredFile(db.Model):
    """Uploaded photos and slideshow files, kept in the database so they survive restarts."""
    __tablename__ = "stored_files"

    id = db.Column(db.Integer, primary_key=True)
    filename = db.Column(db.String(160), nullable=False)
    content_type = db.Column(db.String(120), nullable=False)
    data = db.Column(db.LargeBinary, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)


IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".gif", ".webp"}
DOCUMENT_EXTENSIONS = {".pdf", ".ppt", ".pptx"}
VIDEO_EXTENSIONS = {".mp4", ".webm"}
FILE_TYPES = {
    ".mp4": "video/mp4",
    ".webm": "video/webm",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".gif": "image/gif",
    ".webp": "image/webp",
    ".pdf": "application/pdf",
    ".ppt": "application/vnd.ms-powerpoint",
    ".pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
}


def video_embed_url(value):
    """Turn a YouTube, Vimeo or Google Drive link into a player address, or "" if it isn't one."""
    link = safe_link(value)
    if not link:
        return ""
    patterns = [
        (r"^https?://(?:www\.|m\.)?youtube\.com/watch\?(?:.*&)?v=([\w-]{6,20})", "https://www.youtube-nocookie.com/embed/{}"),
        (r"^https?://(?:www\.)?youtube\.com/(?:shorts|embed|live)/([\w-]{6,20})", "https://www.youtube-nocookie.com/embed/{}"),
        (r"^https?://youtu\.be/([\w-]{6,20})", "https://www.youtube-nocookie.com/embed/{}"),
        (r"^https?://(?:www\.)?vimeo\.com/(\d{4,12})", "https://player.vimeo.com/video/{}"),
        (r"^https?://drive\.google\.com/file/d/([\w-]{10,80})", "https://drive.google.com/file/d/{}/preview"),
    ]
    for pattern, template in patterns:
        match = re.match(pattern, link)
        if match:
            return template.format(match.group(1))
    return ""


def store_picture(upload, max_size=1600):
    """Save a picture of any format. JPG, PNG, GIF and WebP are kept exactly as uploaded;
    anything else (iPhone HEIC, AVIF, BMP, TIFF...) is converted to JPEG.
    Returns its URL, "" when no file was chosen, or None when it isn't a picture."""
    if not upload or not upload.filename:
        return ""
    extension = os.path.splitext(secure_filename(upload.filename) or "")[1].lower()
    if extension in IMAGE_EXTENSIONS:
        return store_upload(upload, IMAGE_EXTENSIONS)
    return store_profile_photo(upload, max_size)


def store_profile_photo(upload, max_size=512):
    """Save any picture format (JPG, PNG, HEIC, WebP, AVIF, BMP, TIFF...) as a JPEG no bigger
    than max_size. Returns its URL, "" when no file was chosen, or None when it isn't a picture."""
    if not upload or not upload.filename:
        return ""
    try:
        with Image.open(upload.stream) as picture:
            picture = ImageOps.exif_transpose(picture)
            if picture.mode in ("RGBA", "LA", "P"):
                picture = picture.convert("RGBA")
                background = Image.new("RGB", picture.size, (255, 255, 255))
                background.paste(picture, mask=picture.getchannel("A"))
                picture = background
            else:
                picture = picture.convert("RGB")
            picture.thumbnail((max_size, max_size))
            output = BytesIO()
            picture.save(output, "JPEG", quality=85, optimize=True)
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError):
        return None
    name = (os.path.splitext(secure_filename(upload.filename) or "")[0] or "photo")[:100] + ".jpg"
    stored = StoredFile(filename=name, content_type="image/jpeg", data=output.getvalue())
    db.session.add(stored)
    db.session.flush()
    return f"/files/{stored.id}/{name}"


def store_upload(upload, allowed_extensions):
    """Save an uploaded file in the database.

    Returns its URL, "" when no file was chosen, or None when the file type isn't allowed.
    """
    if not upload or not upload.filename:
        return ""
    safe_name = secure_filename(upload.filename) or "file"
    extension = os.path.splitext(safe_name)[1].lower()
    if extension not in allowed_extensions or extension not in FILE_TYPES:
        return None
    stored = StoredFile(filename=safe_name[-150:], content_type=FILE_TYPES[extension], data=upload.read())
    db.session.add(stored)
    db.session.flush()
    return f"/files/{stored.id}/{stored.filename.lower()}"


def delete_stored_file(url):
    """Remove a database file when the thing using it is deleted."""
    match = re.match(r"^/files/(\d+)/", url or "")
    if match:
        stored = db.session.get(StoredFile, int(match.group(1)))
        if stored:
            db.session.delete(stored)


def safe_link(value):
    """Allow only normal web links (like a Google Slides share link)."""
    value = (value or "").strip()
    return value if re.match(r"^https?://[^\s<>\"']+$", value) and len(value) <= 255 else ""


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
    "executive_member": "Executive",
    "outreach_member": "Outreach",
    "department_member": "Department",
    "teacher": "Teacher",
    "social_media_manager": "Social Media Manager",
    "student": "Student",
    "parent": "Parent",
    "pending": "Pending",
}

# Officer: everything. Executive: My List, chat, and photos, videos, slideshows and
# activities for every department. Outreach and Department: My List and chat.
# Students: My List only.
CHAT_ROLES = {"officer", "executive_member", "outreach_member", "department_member"}
TEAM_ROLES = ("executive_member", "outreach_member", "department_member", "teacher")
EDITOR_ROLES = {"officer", "executive_member"}


def role_title(user):
    """The role shown beside someone's name, e.g. "Executive" or "Medicine Department"."""
    if user.role == "department_member" and department_slug(user):
        return f"{user.department.strip().title()} Department"
    return ROLE_LABELS.get(user.role, user.role.replace("_", " ").title())


def department_slug(user):
    """The division slug a team member belongs to, or "" when it isn't one of the five."""
    value = (getattr(user, "department", "") or "").strip().lower()
    return value if value in DIVISION_SLUGS else ""


def chat_enabled():
    """The team chat is switched off unless MELTS_CHAT is set (e.g. MELTS_CHAT=on)."""
    return bool(app.config.get("CHAT_ENABLED"))


def can_chat(user):
    if not chat_enabled():
        return False
    if not user or not user.is_authenticated or user.role not in CHAT_ROLES:
        return False
    return user.role == "officer" or user.approved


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
                return redirect(url_for("login", next=request.path))
            if current_user.role not in allowed_roles and current_user.role != "officer":
                abort(403)
            return view_func(*args, **kwargs)
        wrapped.__name__ = view_func.__name__
        return wrapped
    return decorator


@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))


# Render pages that have a copy on the public site. Search engines are pointed at the
# public copy; every other page here (login, chat, dashboards, admin) is marked noindex.
PUBLIC_COPIES = {
    "home": "",
    "about": "about.html",
    "divisions": "explore.html",
    "team_page": "team.html",
    "impact": "impact.html",
    "events": "events.html",
    "career_quiz": "quiz.html",
    "contact": "contact.html",
}


def seo_canonical():
    if request.endpoint == "division_detail" and request.view_args:
        return f"{PUBLIC_SITE_URL}/division.html?slug={request.view_args.get('slug', '')}"
    if request.endpoint in PUBLIC_COPIES:
        return f"{PUBLIC_SITE_URL}/{PUBLIC_COPIES[request.endpoint]}"
    return ""


@app.route("/robots.txt")
def robots_txt():
    lines = [
        "# The public MELTS website is " + PUBLIC_SITE_URL,
        "User-agent: *",
        "Disallow: /admin",
        "Disallow: /api/",
        "Disallow: /chat",
        "Disallow: /study/",
        "Disallow: /dashboard",
        "Disallow: /profile",
        "Disallow: /members",
        "Disallow: /department",
        "Disallow: /team/manage",
        "",
        f"Sitemap: {PUBLIC_SITE_URL}/sitemap.xml",
    ]
    return Response("\n".join(lines) + "\n", mimetype="text/plain")


@app.context_processor
def inject_globals():
    canonical = seo_canonical() if request else ""
    return {
        "seo_canonical": canonical,
        "role_labels": ROLE_LABELS,
        "is_officer": current_user.is_authenticated and current_user.role == "officer",
        "can_use_member_space": can_chat(current_user),
        "chat_enabled": chat_enabled(),
        "study_enabled": bool(app.config.get("STUDY_ENABLED")),
        "can_edit_departments": current_user.is_authenticated and current_user.role in EDITOR_ROLES
            and (current_user.role == "officer" or current_user.approved),
        "role_title": role_title,
        "approvals_waiting": awaiting_approval().count() if current_user.is_authenticated and current_user.role == "officer" else 0,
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
    upcoming_events = [event for event in Event.query.order_by(Event.date.asc()).all() if can_see_event(event, current_user)][:4]
    divisions = DivisionPage.query.order_by(DivisionPage.id.asc()).all()
    return render_template("home.html", posts=published_posts, upcoming_events=upcoming_events, divisions=divisions)


@app.route("/about")
def about():
    content = SiteContent.query.filter_by(key="about").first()
    return render_template("about.html", content=content, founder=founder_story())


DEFAULT_FOUNDER_TITLE = "How MELTS Started"
DEFAULT_FOUNDER_PHOTO = "/static/founder.jpg"
DEFAULT_FOUNDER_STORY = (
    "I started MELTS because I remember feeling like I was constantly falling behind in school, not academically, "
    "but in knowing what I wanted to do with my future. It seemed like everyone around me already had a plan, knew "
    "what career they wanted to pursue, and had opportunities that helped them explore those interests. Meanwhile, "
    "my own exposure to different career paths was limited, and for a long time, I believed engineering was my only "
    "realistic option. I didn’t know how many possibilities existed beyond what I saw in my classes or heard "
    "about at school.\n\n"
    "I eventually realized that I wasn’t the only student experiencing this uncertainty. Many younger students, "
    "especially those without access to expensive extracurricular programs or career exploration opportunities, "
    "might never discover interests they didn’t even know they had.\n\n"
    "I created MELTS (Medicine, Engineering, Law, Technology, and Science) to change that. I wanted to build the kind "
    "of program I wish I had growing up, one that introduces students to different fields early, encourages "
    "curiosity, and shows them that they don’t have to have their entire future figured out to start exploring it."
)


def founder_settings():
    row = SiteContent.query.filter_by(key="founder_story").first()
    try:
        saved = json.loads(row.content) if row and row.content else {}
    except ValueError:
        saved = {}
    return row, {"title": (row.title if row else "") or "", "story": saved.get("story", ""),
                 "sign": saved.get("sign", ""), "photo": saved.get("photo", "")}


def founder_story():
    """The About page's founder section. Anything the officer hasn't set falls back to
    the story above, the founder photo in static/, and the president's name from Our Team."""
    _, saved = founder_settings()
    president = TeamMember.query.filter_by(team_group="president").order_by(
        TeamMember.display_order.asc(), TeamMember.created_at.asc()).first()
    name = president.name if president else ""
    default_sign = (f"{name}, {president.position}" if president and president.position else name) or "The founder of MELTS"
    story = saved["story"] or DEFAULT_FOUNDER_STORY
    return {
        "title": saved["title"] or DEFAULT_FOUNDER_TITLE,
        "paragraphs": [part.strip() for part in re.split(r"\n\s*\n", story) if part.strip()],
        "sign": saved["sign"] or default_sign,
        "photo": saved["photo"] or DEFAULT_FOUNDER_PHOTO,
        "name": name,
        "initial": (name[:1] or "M").upper(),
    }


@app.route("/admin/about-story", methods=["GET", "POST"])
@login_required
@role_required("officer")
def edit_founder_story():
    row, saved = founder_settings()
    if request.method == "POST":
        photo = store_picture(request.files.get("photo"), max_size=1000)
        if photo is None:
            db.session.rollback()
            flash("That file isn't a picture we can open. Try a photo from your phone or computer.", "error")
            return redirect(url_for("edit_founder_story"))
        if photo or request.form.get("remove_photo") == "1":
            delete_stored_file(saved["photo"])
            saved["photo"] = photo or ""
        story = (request.form.get("story") or "").strip()[:8000]
        sign = one_line(request.form.get("sign"), 160)
        title = one_line(request.form.get("title"), 160)
        payload = json.dumps({"story": "" if story == DEFAULT_FOUNDER_STORY else story, "sign": sign, "photo": saved["photo"]})
        if not row:
            db.session.add(SiteContent(key="founder_story", title=title, content=payload))
        else:
            row.title, row.content, row.updated_at = title, payload, datetime.utcnow()
        db.session.commit()
        flash("Your About story was saved!", "success")
        return redirect(url_for("about") + "#founder-story-title")
    story = founder_story()
    return render_template("founder_story_edit.html", saved=saved, story=story,
                           story_text="\n\n".join(story["paragraphs"]), default_title=DEFAULT_FOUNDER_TITLE)


@app.route("/divisions")
def divisions():
    divisions = DivisionPage.query.order_by(DivisionPage.id.asc()).all()
    content = SiteContent.query.filter_by(key="divisions").first()
    return render_template("divisions.html", divisions=divisions, content=content, monthly_theme=monthly_theme())


@app.route("/division/<slug>")
def division_detail(slug):
    division = DivisionPage.query.filter_by(slug=slug.lower()).first_or_404()
    posts = Post.query.filter_by(department=division.name, status="published").order_by(Post.created_at.desc()).all()
    careers = Career.query.filter_by(department=division.name, published=True).order_by(Career.created_at.desc()).all()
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
    """Impact and Workshops, together on one page."""
    content = SiteContent.query.filter_by(key="workshops").first()
    workshop_count, participants_reached = workshop_numbers()
    return render_template(
        "impact.html",
        statistics=impact_cards(),
        content=content,
        workshops=Workshop.query.order_by(Workshop.date.desc()).all(),
        workshop_count=workshop_count,
        participants_reached=participants_reached,
    )


@app.route("/join")
def join():
    return render_template("join.html")


@app.route("/workshops")
def workshops():
    return redirect(url_for("impact") + "#workshops", 301)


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
        return redirect(url_for("impact") + "#workshops")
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
    return redirect(url_for("impact") + "#workshops")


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
    ordered = TeamMember.query.order_by(TeamMember.display_order.asc(), TeamMember.created_at.asc())
    presidents = [m for m in ordered if m.team_group == "president"]
    vps = [m for m in ordered if m.team_group == "vp"]
    others = [m for m in ordered if m.team_group not in {"president", "vp"} and not m.department]
    counts = {name: TeamMember.query.filter_by(team_group="member", department=name).count() for name in DIVISION_NAMES}
    return render_template("team.html", presidents=presidents, vps=vps, others=others,
                           division_names=DIVISION_NAMES, member_counts=counts)


@app.route("/team/<department>")
def team_department(department):
    name = next((n for n in DIVISION_NAMES if n.lower() == department.lower()), None)
    if not name:
        abort(404)
    members = TeamMember.query.filter_by(team_group="member", department=name).order_by(
        TeamMember.display_order.asc(), TeamMember.created_at.asc()).all()
    leads = TeamMember.query.filter_by(team_group="vp", department=name).all()
    return render_template("team_department.html", department=name, members=members, leads=leads,
                           division_names=DIVISION_NAMES)


@app.route("/news")
def news():
    return redirect(url_for("events") + "#news", 301)


@app.route("/funding")
def funding():
    campaigns = FundraisingCampaign.query.order_by(FundraisingCampaign.created_at.desc()).all()
    total_raised = db.session.query(db.func.coalesce(db.func.sum(FundraisingCampaign.raised), 0)).scalar()
    return render_template("funding.html", campaigns=campaigns, total_raised=total_raised)


@app.template_filter("nice_time")
def nice_time(value):
    """'14:30' -> '2:30 PM'."""
    try:
        hour, minute = (int(part) for part in str(value).split(":"))
    except ValueError:
        return value or ""
    return f"{(hour + 11) % 12 + 1}:{minute:02d} {'AM' if hour < 12 else 'PM'}"


# Who an event is for. Stored in Event.audience as "all", "officer" (only the officer),
# or short codes joined by commas, e.g. "exec,outreach".
EVENT_AUDIENCE_CODES = {
    "student": ("student", "Students"),
    "exec": ("executive_member", "Executive"),
    "outreach": ("outreach_member", "Outreach"),
    "dept": ("department_member", "Department"),
}
LEGACY_EVENT_AUDIENCES = {"department": "dept", "parent": "", "officer": ""}


def event_audience_codes(event):
    """None when everyone can see it; otherwise the set of audience codes (empty = officer only)."""
    value = (event.audience or "all").strip().lower()
    if value in {"", "all"}:
        return None
    codes = set()
    for part in value.split(","):
        part = LEGACY_EVENT_AUDIENCES.get(part.strip(), part.strip())
        if part in EVENT_AUDIENCE_CODES:
            codes.add(part)
    return codes


def can_see_event(event, user):
    codes = event_audience_codes(event)
    if codes is None:
        return True
    if not user or not user.is_authenticated:
        return False
    if user.role == "officer":
        return True
    return user.approved and user.role in {EVENT_AUDIENCE_CODES[code][0] for code in codes}


def event_audience_label(event):
    codes = event_audience_codes(event)
    if codes is None:
        return ""
    if not codes:
        return "Only officers"
    return "Only " + ", ".join(EVENT_AUDIENCE_CODES[code][1] for code in EVENT_AUDIENCE_CODES if code in codes)


def event_card(event):
    return {
        "id": event.id,
        "title": event.title,
        "description": event.description,
        "date": event.date.isoformat(),
        "time": event.start_time or "",
        "location": event.location or "",
        "audience": event_audience_label(event),
    }


@app.route("/events")
def events():
    """Events and News, together: a calendar of events plus the latest news posts."""
    event_list = [event for event in Event.query.order_by(Event.date.asc(), Event.start_time.asc()).all()
                  if can_see_event(event, current_user)]
    today = datetime.utcnow().date()
    return render_template(
        "events.html",
        events=event_list,
        upcoming=[event for event in event_list if event.date >= today],
        past=[event for event in reversed(event_list) if event.date < today][:6],
        calendar_events=[event_card(event) for event in event_list],
        posts=Post.query.filter_by(status="published").order_by(Post.created_at.desc()).all(),
        can_post_news=current_user.is_authenticated and current_user.role in {"officer", "social_media_manager"},
        audience_label=event_audience_label,
    )


CONTACT_EMAIL = os.environ.get("CONTACT_EMAIL", "melts.program@gmail.com")
EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def one_line(value, limit):
    return " ".join(str(value or "").split())[:limit]


def send_contact_email(message):
    """Email a contact-form message to the MELTS inbox. Returns True when it was sent.

    Set RESEND_API_KEY (works on Render's free plan), or SMTP_HOST, SMTP_USER and
    SMTP_PASSWORD (for example a Gmail app password). With neither, the message is
    still saved for the officer inbox.
    """
    subject = f"MELTS website message from {message.name}"
    body = f"From: {message.name} <{message.email}>\n\n{message.message}\n\nReply to this email to answer them."
    try:
        if os.environ.get("RESEND_API_KEY"):
            payload = json.dumps({
                "from": os.environ.get("CONTACT_FROM_EMAIL", "MELTS Website <onboarding@resend.dev>"),
                "to": [CONTACT_EMAIL],
                "reply_to": message.email,
                "subject": subject,
                "text": body,
            }).encode("utf-8")
            request_out = urllib.request.Request(
                "https://api.resend.com/emails",
                data=payload,
                headers={
                    "Authorization": f"Bearer {os.environ['RESEND_API_KEY']}",
                    "Content-Type": "application/json",
                    "User-Agent": "melts-website",
                },
                method="POST",
            )
            with urllib.request.urlopen(request_out, timeout=10) as response:
                return 200 <= response.status < 300
        if os.environ.get("SMTP_HOST") and os.environ.get("SMTP_USER"):
            email = EmailMessage()
            email["Subject"] = subject
            email["From"] = os.environ["SMTP_USER"]
            email["To"] = CONTACT_EMAIL
            email["Reply-To"] = message.email
            email.set_content(body)
            with smtplib.SMTP(os.environ["SMTP_HOST"], int(os.environ.get("SMTP_PORT", "587")), timeout=10) as server:
                server.starttls()
                server.login(os.environ["SMTP_USER"], os.environ.get("SMTP_PASSWORD", ""))
                server.send_message(email)
            return True
    except Exception as error:  # A failed email must never lose the message.
        app.logger.warning("Contact email was not sent: %s", error)
    return False


def contact_return_url(value, sent):
    """Send people from the GitHub Pages copy back to it; everyone else to /contact."""
    value = str(value or "")
    if any(value.startswith(origin + "/") for origin in STATIC_SITE_ORIGINS) and len(value) < 300:
        base = value.split("#")[0].split("?")[0]
        return base + ("?sent=1" if sent else "?sent=0") + "#contact-form"
    return url_for("contact", sent=1 if sent else None) + "#contact-form"


@app.route("/contact", methods=["GET", "POST"])
def contact():
    if request.method == "POST":
        return_to = request.form.get("return_to")
        if request.form.get("website"):  # Hidden field only robots fill in.
            return redirect(contact_return_url(return_to, True))
        name = one_line(request.form.get("name"), 120)
        email = one_line(request.form.get("email"), 160).lower()
        text_body = str(request.form.get("message", "")).strip()[:3000]
        if not name or not EMAIL_PATTERN.match(email) or not text_body:
            flash("Please add your name, a real email address and a message.", "error")
            return redirect(contact_return_url(return_to, False))
        recent = ContactMessage.query.filter(
            ContactMessage.email == email,
            ContactMessage.created_at >= datetime.utcnow() - timedelta(hours=1),
        ).count()
        if recent >= 5:
            flash("Thanks! We already have your messages and will reply soon.", "success")
            return redirect(contact_return_url(return_to, True))
        message = ContactMessage(name=name, email=email, message=text_body)
        db.session.add(message)
        db.session.commit()
        message.emailed = send_contact_email(message)
        db.session.commit()
        flash("Thanks for writing to MELTS! We'll reply to your email soon.", "success")
        return redirect(contact_return_url(return_to, True))
    return render_template("contact.html", sent=request.args.get("sent") == "1")


@app.route("/admin/messages")
@login_required
@role_required("officer")
def contact_inbox():
    messages = ContactMessage.query.order_by(ContactMessage.created_at.desc()).all()
    return render_template("contact_inbox.html", messages=messages, email_ready=bool(
        os.environ.get("RESEND_API_KEY") or (os.environ.get("SMTP_HOST") and os.environ.get("SMTP_USER"))
    ))


@app.route("/admin/messages/<int:message_id>/delete", methods=["POST"])
@login_required
@role_required("officer")
def delete_contact_message(message_id):
    message = db.session.get(ContactMessage, message_id)
    if not message:
        abort(404)
    db.session.delete(message)
    db.session.commit()
    flash("Message deleted.", "success")
    return redirect(url_for("contact_inbox"))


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
        if requested_role not in {"student", *TEAM_ROLES}:
            requested_role = "student"
        if requested_role == "department_member" and department.lower() not in DIVISION_SLUGS:
            flash("Choose which department you're in.", "error")
            return redirect(url_for("register", next=safe_next(request.form.get("next"))))
        department = department.title() if department.lower() in DIVISION_SLUGS else ""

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
        # Everyone starts as a student so they can use My List right away. Anyone who
        # asked for a team or parent account stays in the officer's approval queue.
        user.role = "student"
        user.approved = True
        user.set_password(password)
        db.session.add(user)
        db.session.commit()
        login_user(user)
        if requested_role == "student":
            flash(f"Welcome to MELTS, {user.first_name}! You can now save careers and quiz results.", "success")
        else:
            flash(
                f"Welcome to MELTS, {user.first_name}! You have a student account for now. "
                f"An officer will review your request to be {with_article(ROLE_LABELS[requested_role])}.",
                "success",
            )
        return redirect(safe_next(request.form.get("next")) or url_for("dashboard"))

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

    if current_user.role == "executive_member":
        return redirect(url_for("manage_universe_content"))

    if current_user.role in {"outreach_member", "department_member"}:
        return redirect(url_for("member_chat") if chat_enabled() else url_for("my_list"))

    if current_user.role == "teacher":
        return redirect(url_for("study_home") if app.config.get("STUDY_ENABLED") else url_for("my_list"))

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


def with_article(label):
    return ("an " if label[:1].lower() in "aeiou" else "a ") + label


def awaiting_approval():
    """Accounts waiting for an officer: students who asked for another account type
    (plus any older accounts that were left unapproved)."""
    return User.query.filter(
        User.role != "officer",
        or_(
            User.approved.is_(False),
            and_(User.role == "student", User.requested_role.in_(TEAM_ROLES)),
        ),
    ).order_by(User.created_at.desc())


@app.route("/admin")
@login_required
@role_required("officer")
def admin_dashboard():
    pending_users = awaiting_approval().all()
    published_posts = Post.query.filter_by(status="published").order_by(Post.created_at.desc()).limit(5).all()
    campaigns = FundraisingCampaign.query.order_by(FundraisingCampaign.created_at.desc()).limit(5).all()
    events_list = Event.query.order_by(Event.date.asc()).limit(5).all()
    return render_template(
        "admin.html",
        pending_users=pending_users,
        inbox_count=ContactMessage.query.count(),
        published_posts=published_posts,
        campaigns=campaigns,
        events_list=events_list,
    )


@app.route("/admin/content", methods=["GET", "POST"])
@login_required
@role_required("executive_member")
def manage_universe_content():
    is_officer = current_user.role == "officer"
    if request.method == "POST":
        category = request.form.get("category", "")
        if category in {"impact", "career"} and not is_officer:
            abort(403)
        department = request.form.get("department", "Medicine").strip()
        title = request.form.get("title", "").strip()
        description = request.form.get("description", "").strip()
        published = request.form.get("published") == "on"

        if not title:
            flash("A title is required.", "error")
            return redirect(url_for("manage_universe_content"))

        def save_upload(field_name, allowed_extensions):
            if allowed_extensions is IMAGE_EXTENSIONS:
                url = store_picture(request.files.get(field_name))
                if url is None:
                    flash("That file isn't a picture we can open. Try a photo from your phone or computer.", "error")
                return url
            url = store_upload(request.files.get(field_name), allowed_extensions)
            if url is None:
                flash(f"That file type isn't allowed for {field_name}. Use {', '.join(sorted(allowed_extensions))}.", "error")
            return url

        if category == "presentation":
            file_url = save_upload("file", DOCUMENT_EXTENSIONS | {".jpg", ".jpeg", ".png"})
            image_url = save_upload("image", IMAGE_EXTENSIONS)
            if file_url is None or image_url is None:
                db.session.rollback()
                return redirect(url_for("manage_universe_content"))
            link_url = safe_link(request.form.get("link_url"))
            if request.form.get("link_url", "").strip() and not link_url:
                db.session.rollback()
                flash("The slideshow link must start with http:// or https://.", "error")
                return redirect(url_for("manage_universe_content"))
            file_url = file_url or link_url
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
            image_url = save_upload("image", IMAGE_EXTENSIONS)
            if image_url is None:
                db.session.rollback()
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
            image_url = save_upload("image", IMAGE_EXTENSIONS)
            if not image_url:
                db.session.rollback()
                if image_url == "":
                    flash("Choose an image for the gallery.", "error")
                return redirect(url_for("manage_universe_content"))
            db.session.add(GalleryImage(
                department=department,
                title=title,
                image_url=image_url,
                published=published,
            ))
        elif category == "video":
            video_file = save_upload("video", VIDEO_EXTENSIONS)
            if video_file is None:
                db.session.rollback()
                return redirect(url_for("manage_universe_content"))
            embed = video_embed_url(request.form.get("video_link"))
            if not video_file and not embed:
                db.session.rollback()
                flash("Upload an MP4 or WebM video, or paste a YouTube, Vimeo or Google Drive link.", "error")
                return redirect(url_for("manage_universe_content"))
            db.session.add(GalleryImage(
                department=department,
                title=title,
                image_url="",
                media_kind="video" if video_file else "embed",
                video_url=video_file or embed,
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
                label=title[:80],
                value=(description or "")[:40],
                display_order=parse_order(request.form.get("display_order")),
            ))
        else:
            flash("Choose a valid content category.", "error")
            return redirect(url_for("manage_universe_content"))

        db.session.commit()
        flash("Saved! Here's how it looks on the site.", "success")
        if category == "impact":
            return redirect(url_for("impact"))
        tab = {"presentation": "presentations", "activity": "activities", "gallery": "photos", "video": "photos", "career": "careers"}[category]
        division = DivisionPage.query.filter(db.func.lower(DivisionPage.name) == department.lower()).first()
        if division:
            return redirect(url_for("division_detail", slug=division.slug) + "#" + tab)
        return redirect(url_for("manage_universe_content"))

    divisions = DivisionPage.query.order_by(DivisionPage.name.asc()).all()
    presentations = Presentation.query.order_by(Presentation.created_at.desc()).all()
    activities = Activity.query.order_by(Activity.created_at.desc()).all()
    gallery = GalleryImage.query.order_by(GalleryImage.created_at.desc()).all()
    careers = Career.query.order_by(Career.title.asc()).all()
    impact_stats = impact_cards()
    return render_template(
        "manage_universe_content.html",
        divisions=divisions,
        presentations=presentations,
        activities=activities,
        gallery=gallery,
        careers=careers,
        impact_stats=impact_stats,
        is_officer=is_officer,
        workshop_number=SiteContent.query.filter_by(key="workshop_count").first(),
        students_number=SiteContent.query.filter_by(key="students_impacted").first(),
    )


@app.route("/admin/approvals", methods=["GET", "POST"])
@login_required
@role_required("officer")
def manage_approvals():
    if request.method == "GET":
        pending_users = awaiting_approval().all()
        waiting_ids = {user.id for user in pending_users}
        team_users = [
            user for user in User.query.filter(User.approved.is_(True), User.role != "officer")
            .order_by(User.role.asc(), User.first_name.asc()).all()
            if user.id not in waiting_ids
        ]
        return render_template("approvals.html", pending_users=pending_users, team_users=team_users, division_names=DIVISION_NAMES)
    user_id = request.form.get("user_id")
    approve = request.form.get("approve")
    role = request.form.get("role", "student")
    department = request.form.get("department", "")

    if not user_id:
        flash("No user selected.", "error")
        return redirect(url_for("manage_approvals"))

    user = db.session.get(User, int(user_id))
    if not user:
        flash("User not found.", "error")
        return redirect(url_for("manage_approvals"))

    if approve == "approve":
        if role not in {"student", *TEAM_ROLES}:
            flash("Only the main MELTS officer account can have officer access.", "error")
            return redirect(url_for("manage_approvals"))
        if role == "department_member" and department.strip().lower() not in DIVISION_SLUGS:
            flash("Choose which department this member belongs to.", "error")
            return redirect(url_for("manage_approvals"))
        if user.role == "officer":
            flash("The main officer account can't be changed here.", "error")
            return redirect(url_for("manage_approvals"))
        user.role = role
        if department.strip().lower() in DIVISION_SLUGS:
            user.department = department.strip().title()
        user.requested_role = role
        user.approved = True
        flash(f"{user.first_name} {user.last_name} was approved as {ROLE_LABELS.get(role, role)}.", "success")
    else:
        if user.role == "officer":
            flash("The main officer account can't be changed here.", "error")
            return redirect(url_for("manage_approvals"))
        # Turning down a request leaves them with their student account.
        user.role = "student"
        user.requested_role = "student"
        user.approved = True
        flash(f"{user.first_name} {user.last_name}'s request was declined. They keep their student account.", "warning")

    db.session.commit()
    return redirect(url_for("manage_approvals"))


@app.route("/department/<department>")
@login_required
def department_dashboard(department):
    if current_user.role != "officer":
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

        image_url = store_picture(image)
        if image_url is None:
            flash("That file isn't a picture we can open. Try a photo from your phone or computer.", "error")
            return redirect(url_for("create_post", department=department, return_to=return_to))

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
            return redirect(url_for("events") + "#news")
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
@app.route("/events/<int:event_id>/edit", methods=["GET", "POST"])
@login_required
@role_required("officer")
def manage_events(event_id=None):
    """Add an event, or edit one (title, description, date, time, place, who sees it)."""
    event = db.session.get(Event, event_id) if event_id else None
    if event_id and not event:
        abort(404)
    if request.method == "POST":
        back = url_for("manage_events", event_id=event.id) if event else url_for("manage_events")
        title = one_line(request.form.get("title"), 120)
        description = request.form.get("description", "").strip()[:5000]
        location = one_line(request.form.get("location"), 120)
        start_time = request.form.get("start_time", "").strip()
        if not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", start_time):
            start_time = ""
        if request.form.get("visibility") == "roles":
            picked = [code for code in EVENT_AUDIENCE_CODES if code in request.form.getlist("roles")]
            audience = ",".join(picked) or "officer"
        else:
            audience = "all"
        department = one_line(request.form.get("department"), 80) or "General"
        try:
            date = datetime.strptime(request.form.get("date", ""), "%Y-%m-%d").date()
        except ValueError:
            date = None
        if not title or not description or not date:
            flash("Event title, date, and description are required.", "error")
            return redirect(back)

        if not event:
            event = Event(created_by=current_user.id)
            db.session.add(event)
            message = "Event added to the calendar!"
        else:
            message = "Event updated!"
        event.title, event.description, event.date = title, description, date
        event.location, event.audience, event.department, event.start_time = location, audience, department, start_time
        db.session.commit()
        flash(message, "success")
        return redirect(url_for("events", month=event.date.strftime("%Y-%m")))

    preset = request.args.get("date", "")
    return render_template(
        "manage_events.html",
        event=event,
        event_roles=event_audience_codes(event) if event else None,
        preset_date=event.date.isoformat() if event else (preset if re.fullmatch(r"\d{4}-\d{2}-\d{2}", preset) else ""),
        audiences=[(code, label) for code, (_, label) in EVENT_AUDIENCE_CODES.items()],
    )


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
    return save_team_member(None)


@app.route("/team/<int:member_id>/edit", methods=["GET", "POST"])
@login_required
@role_required("officer")
def edit_team_member(member_id):
    member = db.session.get(TeamMember, member_id)
    if not member:
        abort(404)
    return save_team_member(member)


def save_team_member(member):
    """Add a new team member (member is None) or update an existing one."""
    if request.method == "POST":
        name = request.form.get("name", "").strip()[:120]
        position = request.form.get("position", "").strip()[:120]
        bio = request.form.get("bio", "").strip()[:600]
        group = request.form.get("team_group", "member")
        group = group if group in {"president", "vp", "member"} else "member"
        department = request.form.get("department", "")
        department = department if department in DIVISION_NAMES else ""
        back = url_for("edit_team_member", member_id=member.id) if member else url_for("manage_team")

        if not name or not position:
            flash("Name and position are required.", "error")
            return redirect(back)
        if group == "member" and not department:
            flash("Pick a department for a department member.", "error")
            return redirect(back)

        image_url = store_picture(request.files.get("image"), 1000)
        if image_url is None:
            db.session.rollback()
            flash("That file isn't a picture we can open. Try a photo from your phone or computer.", "error")
            return redirect(back)

        if member is None:
            member = TeamMember(name=name, position=position, bio=bio, image_url=image_url or "")
            db.session.add(member)
        else:
            member.name, member.position, member.bio = name, position, bio
            if image_url:
                delete_stored_file(member.image_url)
                member.image_url = image_url
            elif request.form.get("remove_image") == "on":
                delete_stored_file(member.image_url)
                member.image_url = ""
        member.team_group = group
        member.department = department
        member.display_order = parse_order(request.form.get("display_order"))
        db.session.commit()
        flash(f"Saved {name}.", "success")
        if group == "member":
            return redirect(url_for("team_department", department=department.lower()))
        return redirect(url_for("team_page"))

    return render_template("manage_team.html", member=member, division_names=DIVISION_NAMES)


@app.route("/team/<int:member_id>/delete", methods=["POST"])
@login_required
@role_required("officer")
def delete_team_member(member_id):
    member = db.session.get(TeamMember, member_id)
    if not member:
        flash("Team member not found.", "error")
        return redirect(url_for("team_page"))
    delete_stored_file(member.image_url)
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
        return redirect(url_for("events") + "#news")
    db.session.delete(post)
    db.session.commit()
    flash("Post deleted.", "success")
    return redirect(url_for("events") + "#news")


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
    # The profile page was only needed for the team chat's face photos; it's hidden while chat is off.
    if not chat_enabled():
        return redirect(url_for("dashboard"))
    needs_photo = chat_enabled() and current_user.role in CHAT_ROLES
    if request.method == "POST":
        first_name = one_line(request.form.get("first_name"), 80)
        last_name = one_line(request.form.get("last_name"), 80)
        if not first_name or not last_name:
            flash("Please fill in your first and last name.", "error")
            return redirect(url_for("profile"))
        image_url = store_profile_photo(request.files.get("profile_image"))
        if image_url is None:
            db.session.rollback()
            flash("That file isn't a picture we can open. Try a photo from your phone or computer.", "error")
            return redirect(url_for("profile"))
        remove = request.form.get("remove_photo") == "1" and not needs_photo
        if needs_photo and not image_url and not current_user.profile_image_url:
            db.session.rollback()
            flash("A photo of your face is required for team accounts.", "error")
            return redirect(url_for("profile"))
        current_user.first_name = first_name
        current_user.last_name = last_name
        if image_url:
            delete_stored_file(current_user.profile_image_url)
            current_user.profile_image_url = image_url
            current_user.avatar_mode = "photo"
        elif remove:
            delete_stored_file(current_user.profile_image_url)
            current_user.profile_image_url = ""
            current_user.avatar_mode = "character"
        db.session.commit()
        flash("Your profile was saved!", "success")
        if needs_photo and request.form.get("then") == "chat":
            return redirect(url_for("member_chat"))
        return redirect(url_for("profile"))
    return render_template("profile.html", user=current_user, needs_photo=needs_photo)


def require_approved_member():
    if not can_chat(current_user):
        abort(403)


def chat_members():
    """Everyone who can use the team chat."""
    return User.query.filter(
        User.role.in_(CHAT_ROLES),
        or_(User.approved.is_(True), User.role == "officer"),
    ).order_by(User.first_name.asc(), User.last_name.asc()).all()


def get_chat_member(member_id):
    member = db.session.get(User, member_id)
    if not member or member.id == current_user.id or not can_chat_target(member):
        abort(404)
    return member


def can_chat_target(user):
    return user.role in CHAT_ROLES and (user.role == "officer" or user.approved)


def removed_rooms(user_id):
    return {row.room for row in ChatRoomRemoval.query.filter_by(user_id=user_id).all()}


def chat_rooms_for(user):
    """The group rooms this person can open, in sidebar order."""
    rooms = default_rooms_for(user)
    if user.role != "officer":
        removed = removed_rooms(user.id)
        rooms = [room for room in rooms if room["id"] not in removed]
    return rooms + custom_rooms_for(user)


def custom_room(group):
    return {"id": f"g{group.id}", "name": group.name, "topic": "A group chat made by the team",
            "custom": True, "owner": group.created_by}


def custom_rooms_for(user):
    """Groups people made. The officer sees all of them; everyone else only the ones they're in."""
    query = ChatGroup.query
    if user.role != "officer":
        query = query.join(ChatGroupMember, ChatGroupMember.group_id == ChatGroup.id).filter(ChatGroupMember.user_id == user.id)
    return [custom_room(group) for group in query.order_by(ChatGroup.created_at.asc()).all()]


def custom_group(room_id):
    if not re.fullmatch(r"g\d{1,9}", room_id or ""):
        return None
    return db.session.get(ChatGroup, int(room_id[1:]))


def can_manage_room(room):
    return current_user.role == "officer" or (room.get("custom") and room.get("owner") == current_user.id)


def default_rooms_for(user):
    """Rooms someone gets from their account type, before any removals."""
    # Only the officer sees every group; everyone else sees the groups they belong to.
    rooms = [{"id": "everyone", "name": "MELTS Team", "topic": "Everyone on the MELTS team"}]
    officer = user.role == "officer"
    if officer or user.role == "executive_member":
        rooms.append({"id": "leadership", "name": "MELTS Leadership", "topic": "The officer and executives"})
    if officer or user.role == "outreach_member":
        rooms.append({"id": "outreach", "name": "Outreach", "topic": "The outreach team"})
    slugs = DIVISION_SLUGS if officer else [slug for slug in [department_slug(user)] if slug and user.role == "department_member"]
    for slug in slugs:
        name = DIVISION_NAMES[DIVISION_SLUGS.index(slug)]
        rooms.append({"id": slug, "name": name, "topic": f"The {name} department", "department": slug})
    return rooms


def room_members(room_id, members):
    group = custom_group(room_id)
    if group:
        ids = {row.user_id for row in ChatGroupMember.query.filter_by(group_id=group.id).all()}
        return [m for m in members if m.id in ids]
    removed = {row.user_id for row in ChatRoomRemoval.query.filter_by(room=room_id).all()}
    return [m for m in default_room_members(room_id, members) if m.id not in removed or m.role == "officer"]


def removed_room_members(room_id, members):
    if custom_group(room_id):
        return []
    removed = {row.user_id for row in ChatRoomRemoval.query.filter_by(room=room_id).all()}
    return [m for m in default_room_members(room_id, members) if m.id in removed and m.role != "officer"]


def default_room_members(room_id, members):
    if room_id == "everyone":
        return members
    if room_id == "leadership":
        return [m for m in members if m.role in EDITOR_ROLES]
    if room_id == "outreach":
        return [m for m in members if m.role in {"officer", "outreach_member"}]
    return [m for m in members if m.role == "officer" or (m.role == "department_member" and department_slug(m) == room_id)]


def get_chat_room(room_id):
    for room in chat_rooms_for(current_user):
        if room["id"] == room_id:
            return room
    abort(404)


def chat_person(user):
    return {
        "id": user.id,
        "name": f"{user.first_name} {user.last_name}".strip(),
        "role": role_title(user),
        "photo": user.profile_image_url or "",
        "color": user.avatar_theme or "coral",
    }


@app.before_request
def hide_study_when_off():
    if not app.config.get("STUDY_ENABLED") and (request.path == "/study" or request.path.startswith("/study/")):
        abort(404)


@app.before_request
def hide_chat_when_off():
    if not chat_enabled() and (request.path == "/chat" or request.path.startswith("/chat/")):
        abort(404)


@app.route("/chat")
@login_required
def member_chat():
    require_approved_member()
    if not current_user.profile_image_url:
        flash("Add a photo of your face first. Everyone in the team chat has one, so people know who they're talking to.", "error")
        return redirect(url_for("profile"))
    members = chat_members()
    rooms = chat_rooms_for(current_user)
    for room in rooms:
        room["members"] = [member.id for member in room_members(room["id"], members)]
        room["canManage"] = bool(can_manage_room(room))
        if current_user.role == "officer":
            room["removed"] = [member.id for member in removed_room_members(room["id"], members)]
    people = [chat_person(member) for member in members]
    selected_member_id = request.args.get("member", type=int)
    if selected_member_id:
        get_chat_member(selected_member_id)
    return render_template(
        "chat.html",
        chat_data={
            "me": current_user.id,
            "canManage": current_user.role == "officer",
            "rooms": rooms,
            "people": people,
            "start": {"dm": selected_member_id} if selected_member_id else {"room": request.args.get("room", "everyone")},
        },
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


@app.route("/chat/room/<room_id>/members/<int:member_id>", methods=["POST"])
@login_required
def change_room_member(room_id, member_id):
    """The officer removes someone from a group chat, or adds them back.
    Whoever made a custom group can also remove people from it."""
    require_approved_member()
    if not request.is_json:
        return {"error": "Send JSON."}, 400
    room = get_chat_room(room_id)
    if not can_manage_room(room):
        abort(403)
    group = custom_group(room_id)
    if group:
        action = (request.get_json(silent=True) or {}).get("action")
        membership = ChatGroupMember.query.filter_by(group_id=group.id, user_id=member_id).first()
        if action != "remove" or not membership or member_id == group.created_by:
            abort(404)
        db.session.delete(membership)
        db.session.commit()
        return {"ok": True, "removed": True}
    member = db.session.get(User, member_id)
    if not member or member.role == "officer" or room_id not in {r["id"] for r in default_rooms_for(member)}:
        abort(404)
    action = (request.get_json(silent=True) or {}).get("action")
    existing = ChatRoomRemoval.query.filter_by(room=room_id, user_id=member.id).first()
    if action == "remove" and not existing:
        db.session.add(ChatRoomRemoval(room=room_id, user_id=member.id))
    elif action == "add" and existing:
        db.session.delete(existing)
    elif action not in {"remove", "add"}:
        return {"error": "Unknown action."}, 400
    db.session.commit()
    return {"ok": True, "removed": action == "remove"}


def group_member_ids(raw_ids):
    """Team members picked in a create/add form (only people who can use chat)."""
    ids = set()
    for value in raw_ids if isinstance(raw_ids, list) else []:
        try:
            ids.add(int(value))
        except (TypeError, ValueError):
            continue
    if not ids:
        return set()
    return {user.id for user in User.query.filter(User.id.in_(ids)).all() if can_chat_target(user)}


@app.route("/chat/groups", methods=["POST"])
@login_required
def create_chat_group():
    require_approved_member()
    if not request.is_json:
        return {"error": "Send JSON."}, 400
    payload = request.get_json(silent=True) or {}
    name = one_line(payload.get("name"), 60)
    if not name:
        return {"error": "Give your group a name."}, 400
    member_ids = group_member_ids(payload.get("members")) - {current_user.id}
    if not member_ids:
        return {"error": "Pick at least one person to add."}, 400
    if ChatGroup.query.filter_by(created_by=current_user.id).count() >= 30:
        return {"error": "You've made a lot of groups already. Delete one you don't use first."}, 400
    group = ChatGroup(name=name, created_by=current_user.id)
    db.session.add(group)
    db.session.flush()
    for user_id in member_ids | {current_user.id}:
        db.session.add(ChatGroupMember(group_id=group.id, user_id=user_id))
    db.session.commit()
    return {"room": f"g{group.id}"}, 201


@app.route("/chat/groups/<room_id>/members", methods=["POST"])
@login_required
def add_chat_group_members(room_id):
    require_approved_member()
    room = get_chat_room(room_id)
    group = custom_group(room_id)
    if not group or not can_manage_room(room) or not request.is_json:
        abort(403)
    existing = {row.user_id for row in ChatGroupMember.query.filter_by(group_id=group.id).all()}
    added = group_member_ids((request.get_json(silent=True) or {}).get("members")) - existing
    for user_id in added:
        db.session.add(ChatGroupMember(group_id=group.id, user_id=user_id))
    db.session.commit()
    return {"added": sorted(added)}


@app.route("/chat/groups/<room_id>/leave", methods=["POST"])
@login_required
def leave_chat_group(room_id):
    require_approved_member()
    group = custom_group(room_id)
    membership = group and ChatGroupMember.query.filter_by(group_id=group.id, user_id=current_user.id).first()
    if not membership:
        abort(404)
    db.session.delete(membership)
    db.session.commit()
    if not ChatGroupMember.query.filter_by(group_id=group.id).count():
        delete_group(group)
    return {"ok": True}


@app.route("/chat/groups/<room_id>/delete", methods=["POST"])
@login_required
def delete_chat_group(room_id):
    require_approved_member()
    room = get_chat_room(room_id)
    group = custom_group(room_id)
    if not group or not can_manage_room(room):
        abort(403)
    delete_group(group)
    return {"ok": True}


def delete_group(group):
    room_id = f"g{group.id}"
    ChatMessage.query.filter_by(room=room_id).delete()
    ChatGroupMember.query.filter_by(group_id=group.id).delete()
    db.session.delete(group)
    db.session.commit()


@app.route("/chat/<int:member_id>")
@login_required
def direct_chat(member_id):
    require_approved_member()
    get_chat_member(member_id)
    return redirect(url_for("member_chat", member=member_id))


def read_chat_post():
    """Returns (text, error_response)."""
    if not request.is_json:
        return None, ({"error": "Send messages as JSON."}, 400)
    payload = request.get_json(silent=True) or {}
    message_text = str(payload.get("message", "")).strip()
    if not message_text:
        return None, ({"error": "Write a message before sending."}, 400)
    if len(message_text) > 2000:
        return None, ({"error": "Messages must be 2000 characters or fewer."}, 400)
    return message_text, None


def after_id_arg():
    try:
        return max(0, int(request.args.get("after", 0)))
    except (TypeError, ValueError):
        return 0


@app.route("/chat/<int:member_id>/messages", methods=["GET", "POST"])
@login_required
def direct_messages(member_id):
    require_approved_member()
    member = get_chat_member(member_id)
    if request.method == "POST":
        message_text, error = read_chat_post()
        if error:
            return error
        message = DirectMessage(sender_id=current_user.id, recipient_id=member.id, message=message_text)
        db.session.add(message)
        db.session.commit()
        return {"message": serialize_chat_message(message)}, 201

    conversation = DirectMessage.query.filter(
        or_(
            and_(DirectMessage.sender_id == current_user.id, DirectMessage.recipient_id == member.id),
            and_(DirectMessage.sender_id == member.id, DirectMessage.recipient_id == current_user.id),
        )
    )
    return {"messages": latest_messages(conversation, DirectMessage)}


@app.route("/chat/room/<room_id>/messages", methods=["GET", "POST"])
@login_required
def room_messages(room_id):
    require_approved_member()
    room = get_chat_room(room_id)
    if request.method == "POST":
        message_text, error = read_chat_post()
        if error:
            return error
        message = ChatMessage(room=room["id"], sender_id=current_user.id, message=message_text)
        db.session.add(message)
        db.session.commit()
        return {"message": serialize_chat_message(message)}, 201
    return {"messages": latest_messages(ChatMessage.query.filter_by(room=room["id"]), ChatMessage)}


def latest_messages(query, model):
    """New messages after ?after=, or the latest 100 on first load, oldest first."""
    after_id = after_id_arg()
    if after_id:
        rows = query.filter(model.id > after_id).order_by(model.id.asc()).limit(200).all()
    else:
        rows = list(reversed(query.order_by(model.id.desc()).limit(100).all()))
    return [serialize_chat_message(row) for row in rows]


def serialize_chat_message(message):
    return {
        "id": message.id,
        "message": message.message,
        "sender_id": message.sender_id,
        "sender": f"{message.sender.first_name} {message.sender.last_name}".strip(),
        "created_at": message.created_at.replace(tzinfo=timezone.utc).isoformat(),
    }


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


def parse_order(value):
    try:
        return max(-999, min(999, int(value or 0)))
    except (TypeError, ValueError):
        return 0


def site_number(key, counted):
    """An officer-set number from the content manager, or the counted value when none is set."""
    row = SiteContent.query.filter_by(key=key).first()
    value = (row.content or "").strip() if row else ""
    return value or counted


AUTO_IMPACT = {"workshops conducted": 0, "students reached": 1}


def impact_cards():
    """Impact cards in order. "Workshops conducted" and "Students reached" count
    automatically from the workshops (or the officer's numbers)."""
    numbers = workshop_numbers()
    cards = []
    for stat in ImpactStatistic.query.order_by(ImpactStatistic.display_order.asc(), ImpactStatistic.id.asc()):
        position = AUTO_IMPACT.get(stat.label.strip().lower())
        cards.append({
            "id": stat.id,
            "label": stat.label,
            "value": str(numbers[position]) if position is not None else stat.value,
            "display_order": stat.display_order,
            "auto": position is not None,
        })
    return cards


def workshop_numbers():
    counted_workshops = Workshop.query.count()
    counted_students = db.session.query(db.func.coalesce(db.func.sum(Workshop.participants_reached), 0)).scalar()
    return site_number("workshop_count", counted_workshops), site_number("students_impacted", counted_students)


@app.route("/admin/site-numbers", methods=["POST"])
@login_required
@role_required("officer")
def edit_site_numbers():
    for key, field in (("workshop_count", "workshop_count"), ("students_impacted", "students_impacted")):
        value = request.form.get(field, "").strip()[:20]
        row = SiteContent.query.filter_by(key=key).first()
        if not row:
            row = SiteContent(key=key, title=key.replace("_", " ").title(), content="")
            db.session.add(row)
        row.content = value
    db.session.commit()
    flash("Numbers saved! Here's the Impact page.", "success")
    return redirect(url_for("impact"))


def monthly_theme():
    row = SiteContent.query.filter_by(key="monthly_theme").first()
    return (row.content or "").strip() if row else ""


@app.route("/admin/monthly-theme", methods=["GET", "POST"])
@login_required
@role_required("officer")
def edit_monthly_theme():
    if request.method == "POST":
        theme = request.form.get("monthly_theme", "").strip()[:160]
        row = SiteContent.query.filter_by(key="monthly_theme").first()
        if not row:
            db.session.add(SiteContent(key="monthly_theme", title="Monthly theme", content=theme))
        else:
            row.content = theme
            row.updated_at = datetime.utcnow()
        db.session.commit()
        flash("Monthly theme saved!" if theme else "Monthly theme cleared. Explore now says Coming soon.", "success")
        return redirect(url_for("divisions"))
    return render_template("monthly_theme.html", theme=monthly_theme())


CONTENT_KINDS = {
    "presentation": Presentation,
    "activity": Activity,
    "gallery": GalleryImage,
    "career": Career,
    "impact": ImpactStatistic,
}


@app.route("/admin/content/<kind>/<int:item_id>/delete", methods=["POST"])
@login_required
@role_required("executive_member")
def delete_content(kind, item_id):
    if kind in {"impact", "career"} and current_user.role != "officer":
        abort(403)
    model = CONTENT_KINDS.get(kind)
    item = db.session.get(model, item_id) if model else None
    if not item:
        abort(404)
    for field in ("image_url", "file_url", "video_url"):
        delete_stored_file(getattr(item, field, ""))
    db.session.delete(item)
    db.session.commit()
    flash("Deleted.", "success")
    return redirect(url_for("manage_universe_content") + "#manage-" + kind)


@app.route("/admin/impact/<int:stat_id>/edit", methods=["POST"])
@login_required
@role_required("officer")
def edit_impact_stat(stat_id):
    stat = db.session.get(ImpactStatistic, stat_id)
    if not stat:
        abort(404)
    label = request.form.get("label", "").strip()[:80]
    value = request.form.get("value", "").strip()[:40]
    if not label or not value:
        flash("An impact number needs both a label and a value.", "error")
        return redirect(url_for("manage_universe_content") + "#manage-impact")
    stat.label = label
    stat.value = value
    stat.display_order = parse_order(request.form.get("display_order"))
    db.session.commit()
    flash(f"Updated \"{label}\".", "success")
    return redirect(url_for("impact"))


@app.route("/files/<int:file_id>/<path:name>")
def stored_file(file_id, name):
    stored = db.session.get(StoredFile, file_id)
    if not stored:
        abort(404)
    inline = stored.content_type.startswith(("image/", "video/")) or stored.content_type == "application/pdf"
    response = Response(stored.data, mimetype=stored.content_type)
    if stored.content_type.startswith("video/"):
        # Lets browsers (Safari especially) seek through videos.
        response.make_conditional(request, accept_ranges=True, complete_length=len(stored.data))
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
    response.headers["Content-Disposition"] = f'{"inline" if inline else "attachment"}; filename="{stored.filename}"'
    allow_static_site(response)
    return response


def absolute_url(url):
    if url and url.startswith("/"):
        return request.url_root.rstrip("/") + url
    return url or ""


def team_feed():
    def card(member):
        return {
            "name": member.name,
            "position": member.position,
            "statement": member.bio or "",
            "imageUrl": absolute_url(member.image_url),
            "department": member.department or "",
        }
    ordered = TeamMember.query.order_by(TeamMember.display_order.asc(), TeamMember.created_at.asc()).all()
    return {
        "presidents": [card(m) for m in ordered if m.team_group == "president"],
        "vps": [card(m) for m in ordered if m.team_group == "vp"],
        "departments": {
            name.lower(): [card(m) for m in ordered if m.team_group == "member" and m.department == name]
            for name in DIVISION_NAMES
        },
    }


@app.route("/api/site-info")
def api_site_info():
    """Public content for the GitHub Pages copy: theme, impact numbers, workshops and division media."""
    workshops = Workshop.query.order_by(Workshop.date.desc()).all()
    data = {
        "monthlyTheme": monthly_theme(),
        "impact": [{"label": card["label"], "value": card["value"]} for card in impact_cards()],
        "workshopCount": workshop_numbers()[0],
        "participantsReached": workshop_numbers()[1],
        "workshops": [
            {
                "title": item.title,
                "description": item.description,
                "date": item.date.isoformat() if item.date else "",
                "location": item.location or "",
                "participants": item.participants_reached or 0,
            }
            for item in workshops[:30]
        ],
        "divisions": {},
        "team": team_feed(),
        "events": [event_card(event) for event in Event.query.order_by(Event.date.asc(), Event.start_time.asc()).all()
                   if event_audience_codes(event) is None],
        "news": [
            {"title": post.title, "content": post.content, "category": post.category,
             "imageUrl": absolute_url(post.image_url), "date": post.created_at.date().isoformat() if post.created_at else ""}
            for post in Post.query.filter_by(status="published").order_by(Post.created_at.desc()).limit(12)
        ],
        "founder": {**{k: v for k, v in founder_story().items() if k in {"title", "paragraphs", "sign"}},
                    "imageUrl": absolute_url(founder_story()["photo"])},
    }
    for name in DIVISION_NAMES:
        data["divisions"][name.lower()] = {
            "presentations": [
                {"title": p.title, "description": p.description, "fileUrl": absolute_url(p.file_url), "imageUrl": absolute_url(p.image_url)}
                for p in Presentation.query.filter_by(department=name, published=True).order_by(Presentation.created_at.desc())
            ],
            "activities": [
                {
                    "title": a.title, "description": a.description, "imageUrl": absolute_url(a.image_url),
                    "goal": a.learning_objective or "", "materials": a.materials or "", "steps": a.instructions or "",
                }
                for a in Activity.query.filter_by(department=name, published=True).order_by(Activity.created_at.desc())
            ],
            "photos": [
                {
                    "title": g.title or "",
                    "kind": g.media_kind or "photo",
                    "imageUrl": absolute_url(g.image_url),
                    "videoUrl": absolute_url(g.video_url) if g.media_kind == "video" else (g.video_url or ""),
                }
                for g in GalleryImage.query.filter_by(department=name, published=True).order_by(GalleryImage.created_at.desc())
            ],
        }
    response = jsonify(data)
    allow_static_site(response)
    response.headers["Cache-Control"] = "public, max-age=60"
    return response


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


# ---------------------------------------------------------------------------
# MELTS Study: practice questions for every career field and the SAT, plus
# teachers' classes. Students join a class with its code. Only the class's
# teacher (and the officer, if needed) can see who is in it.
# ---------------------------------------------------------------------------
from study_questions import QUESTIONS as STARTER_QUESTIONS, SUBJECTS as STUDY_SUBJECT_ROWS

STUDY_SUBJECTS = {
    slug: {"slug": slug, "name": name, "group": group, "icon": icon, "color": color}
    for slug, name, group, icon, color in STUDY_SUBJECT_ROWS
}
CAREER_SUBJECTS = [slug for slug, row in STUDY_SUBJECTS.items() if row["group"] == "careers"]
SAT_SUBJECTS = [slug for slug, row in STUDY_SUBJECTS.items() if row["group"] == "sat"]
JOIN_CODE_LETTERS = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def seed_study_questions():
    have = {row[0] for row in db.session.query(StudyQuestion.starter_key).filter(StudyQuestion.starter_key.isnot(None))}
    for item in STARTER_QUESTIONS:
        if item["key"] in have:
            continue
        db.session.add(StudyQuestion(
            subject=item["subject"], topic=item["topic"], prompt=item["prompt"],
            choices_json=json.dumps(item["choices"]), answer=item["answer"],
            explanation=item["explanation"], starter_key=item["key"],
        ))


def is_teacher(user):
    return user.is_authenticated and user.role == "teacher" and user.approved


def can_teach(user):
    return user.is_authenticated and (user.role == "officer" or is_teacher(user))


def class_role(study_class, user):
    """'teacher', 'officer', 'student' or None for this person in this class."""
    if not user.is_authenticated:
        return None
    if study_class.teacher_id == user.id:
        return "teacher"
    if user.role == "officer":
        return "officer"
    if StudyEnrollment.query.filter_by(class_id=study_class.id, user_id=user.id).first():
        return "student"
    return None


def get_study_class(class_id, staff=False):
    study_class = db.session.get(StudyClass, class_id)
    role = class_role(study_class, current_user) if study_class else None
    # 404 (not 403) so nobody can find out which classes exist.
    if not role or (staff and role == "student"):
        abort(404)
    return study_class, role


def my_class_ids(user):
    taught = [row.id for row in StudyClass.query.filter_by(teacher_id=user.id)]
    joined = [row.class_id for row in StudyEnrollment.query.filter_by(user_id=user.id)]
    return set(taught) | set(joined)


def visible_questions(user):
    query = StudyQuestion.query.filter(StudyQuestion.hidden.is_(False))
    if user.role == "officer":
        return query
    ids = my_class_ids(user)
    if not ids:
        return query.filter(StudyQuestion.class_id.is_(None))
    return query.filter(or_(StudyQuestion.class_id.is_(None), StudyQuestion.class_id.in_(ids)))


def new_join_code():
    while True:
        code = "".join(secrets.choice(JOIN_CODE_LETTERS) for _ in range(6))
        if not StudyClass.query.filter_by(join_code=code).first():
            return code


def latest_results(user_id, question_ids=None):
    """{question_id: was the latest try right?} plus (tries, right tries)."""
    query = StudyAttempt.query.filter_by(user_id=user_id)
    if question_ids is not None:
        if not question_ids:
            return {}, 0, 0
        query = query.filter(StudyAttempt.question_id.in_(question_ids))
    latest, tries, right = {}, 0, 0
    for attempt in query.order_by(StudyAttempt.created_at.asc(), StudyAttempt.id.asc()):
        latest[attempt.question_id] = attempt.correct
        tries += 1
        right += 1 if attempt.correct else 0
    return latest, tries, right


def percent(part, whole):
    return round(100 * part / whole) if whole else None


def study_stats(user):
    latest, tries, right = latest_results(user.id)
    return {
        "attempted": len(latest),
        "accuracy": percent(right, tries),
        "saved": StudySave.query.filter_by(user_id=user.id).count(),
        "errors": sum(1 for ok in latest.values() if not ok),
        "latest": latest,
    }


def class_card(study_class, role=None):
    subject = STUDY_SUBJECTS.get(study_class.subject, STUDY_SUBJECTS["medicine"])
    teacher = db.session.get(User, study_class.teacher_id)
    return {
        "row": study_class,
        "subject": subject,
        "teacher": f"{teacher.first_name} {teacher.last_name}" if teacher else "Teacher",
        "students": StudyEnrollment.query.filter_by(class_id=study_class.id).count(),
        "questions": StudyQuestion.query.filter_by(class_id=study_class.id, hidden=False).count(),
        "role": role,
    }


def problem_of_the_day():
    rows = StudyQuestion.query.filter(StudyQuestion.hidden.is_(False), StudyQuestion.class_id.is_(None)).order_by(StudyQuestion.id.asc()).all()
    return rows[datetime.utcnow().date().toordinal() % len(rows)] if rows else None


@app.route("/study")
def study_home():
    if not current_user.is_authenticated:
        return render_template("study_home.html", guest=True, subjects=STUDY_SUBJECTS)
    stats = study_stats(current_user)
    counts = dict(
        visible_questions(current_user).filter(StudyQuestion.class_id.is_(None))
        .with_entities(StudyQuestion.subject, db.func.count(StudyQuestion.id)).group_by(StudyQuestion.subject).all()
    )
    subject_of = dict(StudyQuestion.query.filter(StudyQuestion.id.in_(list(stats["latest"]) or [-1]))
                      .with_entities(StudyQuestion.id, StudyQuestion.subject).all())
    journey = []
    for slug, subject in STUDY_SUBJECTS.items():
        done = [qid for qid in stats["latest"] if subject_of.get(qid) == slug]
        right = sum(1 for qid in done if stats["latest"][qid])
        journey.append({**subject, "done": len(done), "right": right, "total": counts.get(slug, 0),
                        "percent": percent(right, len(done))})

    taught = [class_card(row, "teacher") for row in StudyClass.query.filter_by(teacher_id=current_user.id).order_by(StudyClass.created_at.desc())]
    joined_ids = [row.class_id for row in StudyEnrollment.query.filter_by(user_id=current_user.id).order_by(StudyEnrollment.joined_at.desc())]
    joined = [class_card(row, "student") for row in StudyClass.query.filter(StudyClass.id.in_(joined_ids or [-1])).all()]
    all_classes = []
    if current_user.role == "officer":
        all_classes = [class_card(row, "officer") for row in StudyClass.query.order_by(StudyClass.created_at.desc())]
    my_questions = []
    if can_teach(current_user):
        my_questions = StudyQuestion.query.filter_by(created_by=current_user.id, class_id=None, hidden=False).order_by(StudyQuestion.created_at.desc()).all()
    return render_template(
        "study_home.html", guest=False, stats=stats, counts=counts, journey=journey,
        subjects=STUDY_SUBJECTS, career_subjects=CAREER_SUBJECTS, sat_subjects=SAT_SUBJECTS,
        career_total=sum(counts.get(slug, 0) for slug in CAREER_SUBJECTS),
        sat_total=sum(counts.get(slug, 0) for slug in SAT_SUBJECTS),
        potd=problem_of_the_day(), taught=taught, joined=joined, all_classes=all_classes,
        can_teach=can_teach(current_user), my_questions=my_questions,
        teacher_waiting=current_user.role == "student" and current_user.requested_role == "teacher",
    )


@app.route("/study/practice")
@login_required
def study_practice():
    subject = request.args.get("subject", "")
    mode = request.args.get("mode", "all")
    class_id = request.args.get("class", type=int)
    question_id = request.args.get("question", type=int)
    query = visible_questions(current_user)
    title, back = "All practice questions", url_for("study_home")
    if class_id:
        study_class, _ = get_study_class(class_id)
        query = query.filter(StudyQuestion.class_id == study_class.id)
        title, back = study_class.name, url_for("study_class", class_id=study_class.id)
    elif subject == "careers":
        query = query.filter(StudyQuestion.subject.in_(CAREER_SUBJECTS), StudyQuestion.class_id.is_(None))
        title = "All careers mix"
    elif subject == "sat":
        query = query.filter(StudyQuestion.subject.in_(SAT_SUBJECTS), StudyQuestion.class_id.is_(None))
        title = "SAT mix"
    elif subject in STUDY_SUBJECTS:
        query = query.filter(StudyQuestion.subject == subject, StudyQuestion.class_id.is_(None))
        title = STUDY_SUBJECTS[subject]["name"]
    if question_id:
        query = query.filter(StudyQuestion.id == question_id)
        title = "Problem of the Day"
    saved_ids = {row.question_id for row in StudySave.query.filter_by(user_id=current_user.id)}
    if mode == "saved":
        query = query.filter(StudyQuestion.id.in_(saved_ids or {-1}))
        title = "Saved questions" if title == "All practice questions" else f"{title}: saved"
    elif mode == "errors":
        latest, _, _ = latest_results(current_user.id)
        wrong = {qid for qid, ok in latest.items() if not ok}
        query = query.filter(StudyQuestion.id.in_(wrong or {-1}))
        title = "Fix my mistakes" if title == "All practice questions" else f"{title}: mistakes"
    questions = [{
        "id": row.id,
        "subject": STUDY_SUBJECTS.get(row.subject, {}).get("name", row.subject),
        "color": STUDY_SUBJECTS.get(row.subject, {}).get("color", "#c4b0ff"),
        "topic": row.topic,
        "prompt": row.prompt,
        "choices": row.choices,
        "saved": row.id in saved_ids,
    } for row in query.order_by(StudyQuestion.id.asc()).all()]
    return render_template("study_practice.html", title=title, back=back, questions=questions, mode=mode)


@app.route("/study/answer", methods=["POST"])
@login_required
def study_answer():
    data = request.get_json(silent=True) or {}
    try:
        question_id, choice = int(data.get("question_id")), int(data.get("choice"))
    except (TypeError, ValueError):
        return {"error": "Pick an answer first."}, 400
    question = visible_questions(current_user).filter(StudyQuestion.id == question_id).first()
    if not question:
        return {"error": "That question isn't available."}, 404
    if not 0 <= choice < len(question.choices):
        return {"error": "Pick one of the answers."}, 400
    correct = choice == question.answer
    db.session.add(StudyAttempt(user_id=current_user.id, question_id=question.id, choice=choice, correct=correct))
    db.session.commit()
    return {"correct": correct, "answer": question.answer, "explanation": question.explanation}


@app.route("/study/save/<int:question_id>", methods=["POST"])
@login_required
def study_save(question_id):
    question = visible_questions(current_user).filter(StudyQuestion.id == question_id).first()
    if not question:
        return {"error": "That question isn't available."}, 404
    existing = StudySave.query.filter_by(user_id=current_user.id, question_id=question.id).first()
    if existing:
        db.session.delete(existing)
    else:
        db.session.add(StudySave(user_id=current_user.id, question_id=question.id))
    db.session.commit()
    return {"saved": not existing}


@app.route("/study/join", methods=["POST"])
@login_required
def study_join():
    code = re.sub(r"[^A-Z0-9]", "", request.form.get("code", "").upper())
    study_class = StudyClass.query.filter_by(join_code=code).first() if code else None
    if not study_class:
        flash("We couldn't find a class with that code. Check it with your teacher.", "error")
        return redirect(url_for("study_home"))
    if study_class.teacher_id == current_user.id:
        flash("That's your own class.", "warning")
    elif not StudyEnrollment.query.filter_by(class_id=study_class.id, user_id=current_user.id).first():
        db.session.add(StudyEnrollment(class_id=study_class.id, user_id=current_user.id))
        db.session.commit()
        flash(f"You joined {study_class.name}!", "success")
    return redirect(url_for("study_class", class_id=study_class.id))


@app.route("/study/classes", methods=["POST"])
@login_required
def study_create_class():
    if not can_teach(current_user):
        abort(403)
    name = one_line(request.form.get("name"), 80)
    subject = request.form.get("subject", "")
    if not name or subject not in STUDY_SUBJECTS:
        flash("Give your class a name and pick a subject.", "error")
        return redirect(url_for("study_home"))
    study_class = StudyClass(name=name, subject=subject, teacher_id=current_user.id, join_code=new_join_code(),
                             description=(request.form.get("description") or "").strip()[:1000])
    db.session.add(study_class)
    db.session.commit()
    flash(f"Your class is ready! Students join it with the code {study_class.join_code}.", "success")
    return redirect(url_for("study_class", class_id=study_class.id))


@app.route("/study/class/<int:class_id>")
@login_required
def study_class(class_id):
    study_class, role = get_study_class(class_id)
    staff = role in {"teacher", "officer"}
    posts = StudyPost.query.filter_by(class_id=study_class.id).order_by(StudyPost.created_at.desc()).all()
    questions = StudyQuestion.query.filter_by(class_id=study_class.id, hidden=False).order_by(StudyQuestion.created_at.asc()).all()
    question_ids = [row.id for row in questions]
    roster, progress = [], None
    if staff:
        for enrollment in StudyEnrollment.query.filter_by(class_id=study_class.id).order_by(StudyEnrollment.joined_at.asc()):
            student = db.session.get(User, enrollment.user_id)
            if not student:
                continue
            latest, tries, right = latest_results(student.id, question_ids)
            roster.append({"user": student, "joined": enrollment.joined_at, "done": len(latest),
                           "accuracy": percent(right, tries)})
    else:
        latest, tries, right = latest_results(current_user.id, question_ids)
        progress = {"done": len(latest), "accuracy": percent(right, tries)}
    return render_template(
        "study_class.html", card=class_card(study_class, role), study_class=study_class, role=role, staff=staff,
        posts=posts, questions=questions, roster=roster, progress=progress, subjects=STUDY_SUBJECTS,
        authors={user.id: user for user in User.query.filter(User.id.in_({post.author_id for post in posts} or {-1}))},
    )


@app.route("/study/class/<int:class_id>/posts", methods=["POST"])
@login_required
def study_add_post(class_id):
    study_class, _ = get_study_class(class_id, staff=True)
    title = one_line(request.form.get("title"), 120)
    link = (request.form.get("link_url") or "").strip()[:500]
    if link and not re.match(r"^https?://", link):
        link = "https://" + link
    if not title:
        flash("Give your post a title.", "error")
    else:
        db.session.add(StudyPost(class_id=study_class.id, author_id=current_user.id, title=title,
                                 body=(request.form.get("body") or "").strip()[:5000], link_url=link))
        db.session.commit()
        flash("Posted to your class.", "success")
    return redirect(url_for("study_class", class_id=study_class.id))


@app.route("/study/class/<int:class_id>/posts/<int:post_id>/delete", methods=["POST"])
@login_required
def study_delete_post(class_id, post_id):
    study_class, _ = get_study_class(class_id, staff=True)
    post = StudyPost.query.filter_by(id=post_id, class_id=study_class.id).first_or_404()
    db.session.delete(post)
    db.session.commit()
    flash("Post deleted.", "success")
    return redirect(url_for("study_class", class_id=study_class.id))


@app.route("/study/class/<int:class_id>/students/<int:user_id>/remove", methods=["POST"])
@login_required
def study_remove_student(class_id, user_id):
    study_class, _ = get_study_class(class_id, staff=True)
    enrollment = StudyEnrollment.query.filter_by(class_id=study_class.id, user_id=user_id).first_or_404()
    db.session.delete(enrollment)
    db.session.commit()
    flash("Student removed from the class.", "success")
    return redirect(url_for("study_class", class_id=study_class.id, tab="people"))


@app.route("/study/class/<int:class_id>/code", methods=["POST"])
@login_required
def study_new_code(class_id):
    study_class, _ = get_study_class(class_id, staff=True)
    study_class.join_code = new_join_code()
    db.session.commit()
    flash(f"New class code: {study_class.join_code}. The old code no longer works.", "success")
    return redirect(url_for("study_class", class_id=study_class.id, tab="settings"))


def delete_study_question(question):
    if question.starter_key:
        question.hidden = True  # starter questions are hidden, so they don't come back on restart
        return
    StudyAttempt.query.filter_by(question_id=question.id).delete()
    StudySave.query.filter_by(question_id=question.id).delete()
    db.session.delete(question)


@app.route("/study/class/<int:class_id>/delete", methods=["POST"])
@login_required
def study_delete_class(class_id):
    study_class, _ = get_study_class(class_id, staff=True)
    for question in StudyQuestion.query.filter_by(class_id=study_class.id).all():
        delete_study_question(question)
    StudyPost.query.filter_by(class_id=study_class.id).delete()
    StudyEnrollment.query.filter_by(class_id=study_class.id).delete()
    name = study_class.name
    db.session.delete(study_class)
    db.session.commit()
    flash(f"{name} was deleted.", "success")
    return redirect(url_for("study_home"))


@app.route("/study/class/<int:class_id>/leave", methods=["POST"])
@login_required
def study_leave_class(class_id):
    study_class, role = get_study_class(class_id)
    enrollment = StudyEnrollment.query.filter_by(class_id=study_class.id, user_id=current_user.id).first()
    if enrollment:
        db.session.delete(enrollment)
        db.session.commit()
        flash(f"You left {study_class.name}.", "success")
    return redirect(url_for("study_home"))


@app.route("/study/questions", methods=["POST"])
@login_required
def study_add_question():
    if not can_teach(current_user):
        abort(403)
    class_id = request.form.get("class_id", type=int)
    back = url_for("study_home")
    if class_id:
        study_class, _ = get_study_class(class_id, staff=True)
        back = url_for("study_class", class_id=study_class.id, tab="practice")
    subject = request.form.get("subject", "")
    prompt = (request.form.get("prompt") or "").strip()[:2000]
    raw = [(request.form.get(f"choice_{index}") or "").strip()[:300] for index in range(4)]
    answer_raw = request.form.get("answer", type=int)
    choices, answer = [], None
    for index, text_value in enumerate(raw):
        if text_value:
            if index == answer_raw:
                answer = len(choices)
            choices.append(text_value)
    if subject not in STUDY_SUBJECTS or not prompt or len(choices) < 2 or answer is None:
        flash("Write the question, at least two answers, and mark which answer is right.", "error")
        return redirect(back)
    db.session.add(StudyQuestion(
        subject=subject, topic=one_line(request.form.get("topic"), 60), prompt=prompt,
        choices_json=json.dumps(choices), answer=answer,
        explanation=(request.form.get("explanation") or "").strip()[:2000],
        class_id=class_id or None, created_by=current_user.id,
    ))
    db.session.commit()
    flash("Question added!", "success")
    return redirect(back)


@app.route("/study/questions/<int:question_id>/delete", methods=["POST"])
@login_required
def study_delete_question(question_id):
    question = db.session.get(StudyQuestion, question_id)
    if not question:
        abort(404)
    allowed = current_user.role == "officer" or question.created_by == current_user.id
    if question.class_id:
        study_class = db.session.get(StudyClass, question.class_id)
        allowed = allowed or (study_class and study_class.teacher_id == current_user.id)
    if not allowed:
        abort(403)
    back = url_for("study_class", class_id=question.class_id, tab="practice") if question.class_id else url_for("study_home")
    delete_study_question(question)
    db.session.commit()
    flash("Question deleted.", "success")
    return redirect(back)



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
    gallery_columns = {column["name"] for column in inspect(db.engine).get_columns("gallery_images")}
    with db.engine.begin() as connection:
        for column_name, column_definition in {
            "media_kind": "VARCHAR(10) DEFAULT 'photo' NOT NULL",
            "video_url": "VARCHAR(255) DEFAULT ''",
        }.items():
            if column_name not in gallery_columns:
                connection.execute(text(f"ALTER TABLE gallery_images ADD COLUMN {column_name} {column_definition}"))
    event_columns = {column["name"] for column in inspect(db.engine).get_columns("events")}
    if "start_time" not in event_columns:
        with db.engine.begin() as connection:
            connection.execute(text("ALTER TABLE events ADD COLUMN start_time VARCHAR(10) DEFAULT ''"))
    team_columns = {column["name"] for column in inspect(db.engine).get_columns("team_members")}
    team_column_definitions = {
        "team_group": "VARCHAR(20) DEFAULT 'member'",
        "department": "VARCHAR(40) DEFAULT ''",
        "display_order": "INTEGER DEFAULT 0",
    }
    with db.engine.begin() as connection:
        for column_name, column_definition in team_column_definitions.items():
            if column_name not in team_columns:
                connection.execute(text(f"ALTER TABLE team_members ADD COLUMN {column_name} {column_definition}"))
    with db.engine.begin() as connection:
        for column_name, column_definition in user_column_definitions.items():
            if column_name not in user_columns:
                connection.execute(text(f"ALTER TABLE users ADD COLUMN {column_name} {column_definition}"))
    seed_admin_user()
    seed_site_sections()
    seed_divisions()
    seed_careers_and_impact()
    seed_study_questions()
    db.session.commit()


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
