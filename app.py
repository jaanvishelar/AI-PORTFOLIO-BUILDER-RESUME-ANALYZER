import os
import io
import zipfile
import shutil
from datetime import datetime
from flask import Flask, render_template, request, redirect, url_for, flash, send_file, abort
from werkzeug.utils import secure_filename
from werkzeug.security import generate_password_hash, check_password_hash
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, login_user, logout_user, login_required, current_user, UserMixin

from utils import extract_text_from_pdf, extract_skills_and_keywords

# --- Config ---
BASE_DIR = os.path.abspath(os.path.dirname(__file__))
UPLOAD_FOLDER = os.path.join(BASE_DIR, "uploads")
GENERATED_FOLDER = os.path.join(BASE_DIR, "generated")
ALLOWED_EXTENSIONS = {"pdf"}

os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(GENERATED_FOLDER, exist_ok=True)

app = Flask(__name__)
from datetime import datetime

@app.context_processor
def inject_datetime():
    return {'datetime': datetime}
app.config["SECRET_KEY"] = "replace-with-a-secure-random-string"
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///" + os.path.join(BASE_DIR, "database.db")
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER

db = SQLAlchemy(app)
login_manager = LoginManager(app)
login_manager.login_view = "login"

# --- Models ---
class User(db.Model, UserMixin):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    fullname = db.Column(db.String(200), nullable=False)
    email = db.Column(db.String(200), unique=True, nullable=False)
    password_hash = db.Column(db.String(200), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    portfolio = db.relationship("Portfolio", backref="owner", uselist=False)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

class Portfolio(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    about = db.Column(db.Text, default="")
    skills = db.Column(db.Text, default="")  # comma-separated
    keywords = db.Column(db.Text, default="")
    projects = db.Column(db.Text, default="")  # simple JSON-ish string or plain text
    last_updated = db.Column(db.DateTime, default=datetime.utcnow)
    profile_image = db.Column(db.String(300), default="")  # path to uploaded or placeholder

# --- Flask-Login loader ---
@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# --- Helpers ---
def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS

# --- Routes ---
@app.route("/")
def index():
    return render_template("index.html", datetime=datetime)

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username").strip()
        fullname = request.form.get("fullname").strip()
        email = request.form.get("email").strip()
        password = request.form.get("password")

        if not username or not fullname or not email or not password:
            flash("Please fill all fields", "danger")
            return redirect(url_for("register"))

        if User.query.filter((User.username == username) | (User.email == email)).first():
            flash("Username or email already exists", "danger")
            return redirect(url_for("register"))

        user = User(username=username, fullname=fullname, email=email)
        user.set_password(password)
        db.session.add(user)
        db.session.commit()

        # Create empty portfolio
        portfolio = Portfolio(user_id=user.id, about=f"Hi, I'm {fullname}. I'm building my portfolio.")
        db.session.add(portfolio)
        db.session.commit()

        flash("Account created. Please login.", "success")
        return redirect(url_for("login"))

    return render_template("register.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username").strip()
        password = request.form.get("password")
        user = User.query.filter_by(username=username).first()
        if user and user.check_password(password):
            login_user(user)
            flash("Logged in successfully.", "success")
            return redirect(url_for("dashboard"))
        flash("Invalid credentials.", "danger")
    return render_template("login.html")

@app.route("/logout")
@login_required
def logout():
    logout_user()
    flash("Logged out.", "info")
    return redirect(url_for("index"))

@app.route("/dashboard")
@login_required
def dashboard():
    return render_template("dashboard.html", user=current_user, portfolio=current_user.portfolio)

@app.route("/upload_resume", methods=["POST"])
@login_required
def upload_resume():
    if "resume" not in request.files:
        flash("No file part", "danger")
        return redirect(url_for("dashboard"))
    file = request.files["resume"]
    if file.filename == "":
        flash("No selected file", "danger")
        return redirect(url_for("dashboard"))
    if file and allowed_file(file.filename):
        filename = secure_filename(f"{current_user.username}_resume_{int(datetime.utcnow().timestamp())}.pdf")
        path = os.path.join(app.config["UPLOAD_FOLDER"], filename)
        file.save(path)

        # Extract text
        text = extract_text_from_pdf(path)
        skills, keywords = extract_skills_and_keywords(text)

        # Save to portfolio
        p = current_user.portfolio
        p.skills = ",".join(skills)
        p.keywords = ",".join(keywords)
        p.last_updated = datetime.utcnow()
        db.session.commit()

        return render_template("upload_result.html", skills=skills, keywords=keywords, text_preview=text[:400])
    else:
        flash("Only PDF allowed", "danger")
        return redirect(url_for("dashboard"))

@app.route("/edit_portfolio", methods=["GET", "POST"])
@login_required
def edit_portfolio():
    p = current_user.portfolio
    if request.method == "POST":
        about = request.form.get("about", "")
        projects = request.form.get("projects", "")
        skills = request.form.get("skills", "")
        # optional profile image
        file = request.files.get("profile_image")
        if file and file.filename != "":
            ext = os.path.splitext(file.filename)[1]
            img_name = secure_filename(f"{current_user.username}_profile{ext}")
            img_path = os.path.join("static", "assets", img_name)
            file.save(os.path.join(BASE_DIR, img_path))
            p.profile_image = img_path

        p.about = about
        p.projects = projects
        p.skills = skills
        p.last_updated = datetime.utcnow()
        db.session.commit()
        flash("Portfolio updated", "success")
        return redirect(url_for("dashboard"))
    return render_template("edit_portfolio.html", portfolio=p)

@app.route("/portfolio/<username>")
def view_portfolio(username):
    user = User.query.filter_by(username=username).first()
    if not user or not user.portfolio:
        abort(404)
    return render_template("portfolio_template.html", user=user, p=user.portfolio)

@app.route("/download_portfolio/<username>")
@login_required
def download_portfolio(username):
    # Only allow owner to download their own portfolio
    if current_user.username != username:
        flash("You can only download your own portfolio", "danger")
        return redirect(url_for("dashboard"))

    user = User.query.filter_by(username=username).first()
    if not user or not user.portfolio:
        flash("Portfolio not found", "danger")
        return redirect(url_for("dashboard"))

    # Create a temp folder with HTML and assets
    temp_dir = os.path.join(GENERATED_FOLDER, f"{username}_{int(datetime.utcnow().timestamp())}")
    os.makedirs(temp_dir, exist_ok=True)

    # create an HTML file from template rendering
    html = render_template("portfolio_template.html", user=user, p=user.portfolio)
    html_path = os.path.join(temp_dir, f"{username}_portfolio.html")
    with open(html_path, "w", encoding="utf-8") as f:
        f.write(html)

    # copy assets
    assets_src = os.path.join(BASE_DIR, "static", "assets")
    assets_dst = os.path.join(temp_dir, "assets")
    if os.path.exists(assets_src):
        shutil.copytree(assets_src, assets_dst, dirs_exist_ok=True)

    # create zip
    zip_io = io.BytesIO()
    with zipfile.ZipFile(zip_io, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        # add html
        zf.write(html_path, arcname=f"{username}_portfolio.html")
        # add assets
        if os.path.exists(assets_dst):
            for folder, _, files in os.walk(assets_dst):
                for fname in files:
                    full = os.path.join(folder, fname)
                    arc = os.path.relpath(full, temp_dir)
                    zf.write(full, arcname=arc)
    zip_io.seek(0)

    # cleanup generated folder
    shutil.rmtree(temp_dir, ignore_errors=True)

    return send_file(zip_io, mimetype="application/zip", as_attachment=True, download_name=f"{username}_portfolio.zip")

# --- Create DB if not exists ---
with app.app_context():
    db.create_all()

if __name__ == "__main__":
    app.run(debug=True)
