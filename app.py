
import os
import sqlite3
import hmac

from flask import (
    Flask,
    render_template,
    request,
    redirect,
    url_for,
    flash,
    get_flashed_messages,
    session
)

app = Flask(__name__)

# Security settings
app.secret_key = os.environ.get(
    "SECRET_KEY",
    "development-secret-key-change-this"
)

ADMIN_PASSWORD = os.environ.get(
    "ADMIN_PASSWORD",
    "ChangeMe123!"
)

# Database configuration
BASE_DIR = os.path.abspath(os.path.dirname(__file__))
DATABASE = os.path.join(BASE_DIR, "bus_pass.db")


# Connect to database
def get_db_connection():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


# Create database tables
def init_db():
    conn = get_db_connection()

    conn.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            fullName TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            role TEXT DEFAULT 'user'
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS bus_passes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            pass_type TEXT NOT NULL,
            start_date TEXT NOT NULL,
            end_date TEXT NOT NULL,
            status TEXT DEFAULT 'Pending',
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS applications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT NOT NULL,
            phone TEXT NOT NULL,
            route TEXT NOT NULL,
            duration TEXT NOT NULL,
            status TEXT DEFAULT 'Pending',
            submitted_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)

    conn.commit()
    conn.close()


# Home page
@app.route("/")
def home():
    messages = get_flashed_messages(with_categories=True)

    success_message = None
    error_message = None

    for category, message in messages:
        if category == "success":
            success_message = message
        elif category == "error":
            error_message = message

    return render_template(
        "index.html",
        success_message=success_message,
        error_message=error_message
    )


# Apply for bus pass
@app.route("/apply", methods=["POST"])
def apply():
    name = request.form.get("name", "").strip()
    email = request.form.get("email", "").strip()
    phone = request.form.get("phone", "").strip()
    route = request.form.get("route", "").strip()
    duration = request.form.get("duration", "").strip()

    if not all([name, email, phone, route, duration]):
        flash("Please complete all fields.", "error")
        return redirect(url_for("home"))

    if "@" not in email or "." not in email.split("@")[-1]:
        flash("Please enter a valid email address.", "error")
        return redirect(url_for("home"))

    if duration not in ["Daily", "Weekly", "Monthly"]:
        flash("Please select a valid pass duration.", "error")
        return redirect(url_for("home"))

    conn = get_db_connection()

    try:
        conn.execute("""
            INSERT INTO applications
            (name, email, phone, route, duration)
            VALUES (?, ?, ?, ?, ?)
        """, (name, email, phone, route, duration))

        conn.commit()

    except sqlite3.Error:
        conn.rollback()
        flash("Something went wrong. Please try again.", "error")

    else:
        flash(
            "Your bus pass application was submitted successfully!",
            "success"
        )

    finally:
        conn.close()

    return redirect(url_for("home"))


# Admin dashboard and login page
@app.route("/admin")
def admin():
    messages = get_flashed_messages(with_categories=True)

    if not session.get("is_admin"):
        return render_template(
            "admin.html",
            logged_in=False,
            applications=[],
            messages=messages
        )

    conn = get_db_connection()

    applications = conn.execute("""
        SELECT * FROM applications
        ORDER BY submitted_at DESC
    """).fetchall()

    conn.close()

    return render_template(
        "admin.html",
        logged_in=True,
        applications=applications,
        messages=messages
    )


# Admin login
@app.route("/admin/login", methods=["POST"])
def admin_login():
    password = request.form.get("password", "")

    if hmac.compare_digest(password, ADMIN_PASSWORD):
        session["is_admin"] = True
        flash("Admin login successful.", "success")
    else:
        flash("Incorrect admin password. Please try again.", "error")

    return redirect(url_for("admin"))


# Approve or reject an application
@app.route("/admin/update/<int:application_id>", methods=["POST"])
def update_application(application_id):
    if not session.get("is_admin"):
        flash("Please log in as admin first.", "error")
        return redirect(url_for("admin"))

    new_status = request.form.get("status", "")

    if new_status not in ["Approved", "Rejected"]:
        flash("Invalid application status.", "error")
        return redirect(url_for("admin"))

    conn = get_db_connection()

    result = conn.execute("""
        UPDATE applications
        SET status = ?
        WHERE id = ?
    """, (new_status, application_id))

    conn.commit()
    conn.close()

    if result.rowcount > 0:
        flash(
            f"Application {new_status.lower()} successfully.",
            "success"
        )
    else:
        flash("Application not found.", "error")

    return redirect(url_for("admin"))


# Admin logout
@app.route("/admin/logout")
def admin_logout():
    session.pop("is_admin", None)
    flash("You have logged out of the admin dashboard.", "success")
    return redirect(url_for("admin"))


# Initialize database when the application starts
init_db()


if __name__ == "__main__":
    app.run(debug=True)
