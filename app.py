import os
import secrets
import sqlite3

from flask import Flask, render_template, request, redirect, url_for, flash
from flask_wtf import CSRFProtect
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_login import (LoginManager, UserMixin, login_user, logout_user,
                         login_required)
from werkzeug.security import check_password_hash
from admin_panel import register

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY") or secrets.token_hex(32)
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
limiter = Limiter(get_remote_address, app=app, storage_uri="memory://")
csrf = CSRFProtect(app)
login_manager = LoginManager(app)
login_manager.login_view = "admin_login"

os.makedirs(app.instance_path, exist_ok=True)
DATABASE = os.path.join(app.instance_path, "youth.db")

CATEGORIES = [
    ("Education", "Schools, colleges, fees and access."),
    ("Employment & Unemployment", "Jobs, internships and fair hiring."),
    ("Career Guidance & Skill Development", "Choosing a path and building skills."),
    ("Mental Health & Well-being", "Stress, pressure and support."),
    ("Technology & Digital Safety", "Internet access, scams and harassment."),
    ("Social Issues", "Community, equality and civic concerns."),
    ("Financial Challenges", "Costs, income and financial support."),
    ("Other Youth Issues", "Anything else that matters to you."),
]
NAMES = [name for name, text in CATEGORIES]
PROVINCES = ["Punjab", "Sindh", "Khyber Pakhtunkhwa", "Balochistan",
             "Islamabad Capital Territory", "Gilgit-Baltistan", "Azad Jammu & Kashmir"]
AGES = ["15-17", "18-21", "22-25", "26-29"]


def run_query(sql, values=()):
    connection = sqlite3.connect(DATABASE)
    try:
        with connection:
            return connection.execute(sql, values).fetchall()
    finally:
        connection.close()


run_query("""CREATE TABLE IF NOT EXISTS submissions (
    id INTEGER PRIMARY KEY AUTOINCREMENT, reference_id TEXT UNIQUE NOT NULL,
    category TEXT NOT NULL, province TEXT NOT NULL, city TEXT, age_group TEXT NOT NULL,
    issue_title TEXT NOT NULL, description TEXT NOT NULL, solution TEXT,
    consent INTEGER NOT NULL, status TEXT NOT NULL DEFAULT 'pending',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)""")
run_query("""CREATE TABLE IF NOT EXISTS admin_users (
    id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)""")


class Admin(UserMixin):
    def __init__(self, admin_id, username):
        self.id = str(admin_id)
        self.username = username


@login_manager.user_loader
def load_admin(admin_id):
    rows = run_query("SELECT id, username FROM admin_users WHERE id = ?", (admin_id,))
    return Admin(*rows[0]) if rows else None


@app.route("/")
def home():
    total, provinces = run_query(
        "SELECT COUNT(*), COUNT(DISTINCT province) FROM submissions WHERE status = 'approved'")[0]
    return render_template("home.html", categories=CATEGORIES, total=total, provinces=provinces)


@app.route("/<any(about, 'how-it-works', privacy, contact):page>")
def info(page):
    return render_template("page.html", page=page)


@app.route("/submit", methods=["GET", "POST"])
@limiter.limit("10 per hour", methods=["POST"])
def submit():
    errors = []
    if request.method == "POST":
        fields = ["category", "province", "city", "age_group", "issue_title", "description", "solution"]
        data = {name: request.form.get(name, "").strip() for name in fields}
        if request.form.get("website"):  # chhupa hua field, spam bots ke liye
            errors.append("Submission blocked.")
        if data["category"] not in NAMES:
            errors.append("Choose a category.")
        if data["province"] not in PROVINCES:
            errors.append("Choose a province or region.")
        if not 2 <= len(data["city"]) <= 60:
            errors.append("Enter your city or district (2 to 60 characters).")
        if data["age_group"] not in AGES:
            errors.append("Choose an age group.")
        if not 5 <= len(data["issue_title"]) <= 120:
            errors.append("Title must be 5 to 120 characters.")
        if not 20 <= len(data["description"]) <= 3000:
            errors.append("Description must be 20 to 3000 characters.")
        if len(data["solution"]) > 1500:
            errors.append("Solution must be under 1500 characters.")
        if request.form.get("consent") != "yes":
            errors.append("Please tick the consent box.")
        if not errors and run_query(
                "SELECT 1 FROM submissions WHERE issue_title = ? AND description = ?",
                (data["issue_title"], data["description"])):
            errors.append("This concern has already been submitted.")
        if not errors:
            if data["age_group"] == "15-17":
                data["city"] = ""  # kam umar walon ka kam se kam data
            reference = "YV-" + secrets.token_hex(5).upper()
            run_query("""INSERT INTO submissions (category, province, city, age_group,
                         issue_title, description, solution, reference_id, consent)
                         VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1)""", (*data.values(), reference))
            flash(f"Thank you. Your concern was submitted. Reference ID: {reference}")
            return redirect(url_for("submit"))
    return render_template("submit.html", errors=errors, names=NAMES,
                           provinces=PROVINCES, ages=AGES)


@app.route("/admin/login", methods=["GET", "POST"])
@limiter.limit("5 per minute", methods=["POST"])
def admin_login():
    error = None
    if request.method == "POST":
        rows = run_query("SELECT id, username, password_hash FROM admin_users WHERE username = ?",
                         (request.form.get("username", "").strip(),))
        if rows and check_password_hash(rows[0][2], request.form.get("password", "")):
            login_user(Admin(rows[0][0], rows[0][1]))
            return redirect(url_for("admin"))
        error = "Wrong username or password."
    return render_template("login.html", error=error)


@app.route("/admin/logout", methods=["POST"])
@login_required
def admin_logout():
    logout_user()
    return redirect(url_for("admin_login"))


@app.errorhandler(429)
def too_many(error):
    return "Too many attempts. Please try again later.", 429


register(app, run_query, NAMES, PROVINCES, AGES)

if __name__ == "__main__":
    # debug=True sirf apne computer par development ke liye hai
    app.run(debug=True)
