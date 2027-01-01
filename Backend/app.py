from werkzeug.security import generate_password_hash, check_password_hash
import sqlite3
from flask import Flask, jsonify, request, session
from flask_cors import CORS
from functools import wraps
import os
import re
import secrets
import hashlib
from datetime import date, datetime, timedelta, timezone

from database import get_db, initialize_database

app = Flask(__name__)

app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY")

app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_SECURE"] = os.environ.get("FLASK_ENV") == "production"

CORS(
    app,
    origins=["http://127.0.0.1:5500"],
    supports_credentials=True
)

def login_required(route_function):
    @wraps(route_function)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            return jsonify({"error": "Please log in first."}), 401

        return route_function(*args, **kwargs)

    return wrapper

# Initialize the database
initialize_database()


# Home route
@app.route("/", methods=["GET"])
def home():
    return jsonify({
        "message": "Student Task Manager API is running!"
    })

@app.route("/register", methods=["POST"])
def register():

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({"error": "Please provide registration information."}), 400

    if not data:
        return jsonify({
            "error": "Please provide registration information."
        }), 400

    name = data.get("name", "")
    email = data.get("email", "")
    password = data.get("password", "")

    if not isinstance(name, str) or not isinstance(email, str):
        return jsonify({"error": "Name and email must be text."}), 400

    name = name.strip()
    email = email.strip().lower()

    if not name:
        return jsonify({
            "error": "Name is required."
        }), 400
    
    email_pattern = r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$"

    if not re.match(email_pattern, email):
        return jsonify({
            "error": "Please provide a valid email address."
        }), 400

    if not isinstance(password, str) or len(password) < 8:
        return jsonify({
            "error": "Password must be at least 8 characters."
        }), 400

    password_hash = generate_password_hash(password)

    try:
        with get_db() as connection:
            connection.execute(
                """
                INSERT INTO users (name, email, password_hash)
                VALUES (?, ?, ?)
                """,
                (name, email, password_hash)
            )

            connection.commit()

    except sqlite3.IntegrityError:
        return jsonify({
            "error": "An account with this email already exists."
        }), 409

    return jsonify({
        "message": "Account created successfully!"
    }), 201


@app.route("/login", methods=["POST"])
def login():

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({"error": "Please provide login information."}), 400

    if not data:
        return jsonify({
            "error": "Please provide login information."
        }), 400

    email = data.get("email", "")
    password = data.get("password", "")

    if not isinstance(email, str) or not isinstance(password, str):
        return jsonify({"error": "Email and password must be text."}), 400

    email = email.strip().lower()

    if not email or not password:
        return jsonify({
            "error": "Email and password are required."
        }), 400

    with get_db() as connection:
        user = connection.execute(
            "SELECT * FROM users WHERE email = ?",
            (email,)
        ).fetchone()

    if user is None or not check_password_hash(
        user["password_hash"], password
    ):
        return jsonify({
            "error": "Invalid email or password."
        }), 401

    session["user_id"] = user["id"]

    return jsonify({
        "message": "Login successful!",
        "user": {
            "id": user["id"],
            "name": user["name"],
            "email": user["email"]
        }
    }), 200


@app.route("/me", methods=["GET"])
@login_required
def current_user():
    with get_db() as connection:
        user = connection.execute(
            "SELECT id, name, email FROM users WHERE id = ?",
            (session["user_id"],)
        ).fetchone()

    if user is None:
        session.clear()
        return jsonify({"error": "Please log in first."}), 401

    return jsonify({"user": dict(user)}), 200


@app.route("/logout", methods=["POST"])
@login_required
def logout():
    session.clear()

    return jsonify({
        "message": "Logout successful!"
    }), 200


@app.route("/forgot-password", methods=["POST"])
def forgot_password():

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({
            "message": "If an account exists with that email, a reset link will be sent."
        }), 200

    email = data.get("email", "")

    if not isinstance(email, str):
        return jsonify({
            "message": "If an account exists with that email, a reset link will be sent."
        }), 200

    email = email.strip().lower()

    # Give the same response regardless of whether the account exists
    response = {
        "message": "If an account exists with that email, a reset link will be sent."
    }

    if not email:
        return jsonify(response), 200

    with get_db() as connection:
        user = connection.execute(
            "SELECT id FROM users WHERE email = ?",
            (email,)
        ).fetchone()

        if user is None:
            return jsonify(response), 200

        # Generate a secure random token
        reset_token = secrets.token_urlsafe(32)

        # Invalidate previous reset requests for this user
        connection.execute(
            
            """
            UPDATE password_reset_tokens
            SET used_at = ?
            WHERE user_id = ? AND used_at IS NULL
            """,
            
            (datetime.now(timezone.utc).isoformat(), user["id"])
        )

        # Hash the token before storing it
        token_hash = hashlib.sha256(
            reset_token.encode("utf-8")
        ).hexdigest()

        # Set the reset link to expire after 15 minutes
        expires_at = (
            datetime.now(timezone.utc) + timedelta(minutes=15)
        ).isoformat()

        # Save the hashed token in the database
        connection.execute(
            """
            INSERT INTO password_reset_tokens
            (user_id, token_hash, expires_at)
            VALUES (?, ?, ?)
            """,
            (user["id"], token_hash, expires_at)
        )

        connection.commit()

    return jsonify(response), 200


@app.route("/reset-password", methods=["POST"])
def reset_password():

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({"error": "Invalid reset request."}), 400

    token = data.get("token", "")
    new_password = data.get("new_password", "")

    if not isinstance(token, str) or not isinstance(new_password, str):
        return jsonify({"error": "Invalid reset request."}), 400

    if not token or len(new_password) < 8:
        return jsonify({
            "error": "A valid token and password of at least 8 characters are required."
        }), 400

    # Hash the token so we can find its database record
    token_hash = hashlib.sha256(
        token.encode("utf-8")
    ).hexdigest()

    with get_db() as connection:

        reset_record = connection.execute(
            """
            SELECT id, user_id, expires_at, used_at
            FROM password_reset_tokens
            WHERE token_hash = ?
            """,
            (token_hash,)
        ).fetchone()

        if reset_record is None or reset_record["used_at"] is not None:
            return jsonify({
                "error": "This reset link is invalid or has already been used."
            }), 400

        # Check whether the reset link has expired
        expiry_time = datetime.fromisoformat(reset_record["expires_at"])

        if datetime.now(timezone.utc) >= expiry_time:
            return jsonify({
                "error": "This reset link has expired. Please request another."
            }), 400

        # Hash the new password
        new_password_hash = generate_password_hash(new_password)

        # Update the student's password
        connection.execute(
            """
            UPDATE users
            SET password_hash = ?
            WHERE id = ?
            """,
            (new_password_hash, reset_record["user_id"])
        )

        # Mark all reset tokens for this user as used
        used_time = datetime.now(timezone.utc).isoformat()

        connection.execute(
            """
            UPDATE password_reset_tokens
            SET used_at = ?
            WHERE user_id = ? AND used_at IS NULL
            """,
            (used_time, reset_record["user_id"])
        )

        connection.commit()

    return jsonify({
        "message": "Your password has been reset successfully. Please log in."
    }), 200


# Get tasks with optional filtering and searching
@app.route("/tasks", methods=["GET"])
@login_required
def get_tasks():

    status = request.args.get("status")
    search = request.args.get("search", "").strip()

    query = "SELECT * FROM tasks WHERE user_id = ?"
    parameters = [session["user_id"]]

    # Filter by task status
    if status == "pending":
        query += " AND completed = 0"

    elif status == "completed":
        query += " AND completed = 1"

    elif status is not None:
        return jsonify({
            "error": "Invalid status. Use pending or completed."
        }), 400

    # Search by task title
    if search:
        query += " AND title LIKE ?"
        parameters.append(f"%{search}%")

    # Automatically close the database connection
    with get_db() as connection:

        tasks = connection.execute(
            query,
            parameters
        ).fetchall()

        return jsonify([dict(task) for task in tasks])


# Add a new task
@app.route("/tasks", methods=["POST"])
@login_required
def add_task():

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({"error": "Please provide valid task information."}), 400

    title = data.get("title", "")

    if not isinstance(title, str) or not title.strip():
        return jsonify({
            "error": "Task title is required."
        }), 400

    title = title.strip()

    if len(title) > 100:
        return jsonify({
            "error": "Task title cannot exceed 100 characters."
        }), 400

    deadline = data.get("deadline")

    if deadline:
        try:
            deadline_date = date.fromisoformat(deadline)

            if deadline_date < date.today():
                return jsonify({
                    "error": "Deadline cannot be in the past."
                }), 400

        except (ValueError, TypeError):
            return jsonify({
                "error": "Please enter a valid deadline."
            }), 400

    with get_db() as connection:

        cursor = connection.execute(
            "INSERT INTO tasks (title, deadline, user_id) VALUES (?, ?, ?)",
            (title, deadline, session["user_id"])
        )

        connection.commit()

        task_id = cursor.lastrowid

    return jsonify({
        "message": "Task added successfully!",
        "id": task_id
    }), 201



# Complete or undo a task
@app.route("/tasks/<int:task_id>", methods=["PATCH"])
@login_required
def update_task(task_id):

    data = request.get_json(silent=True)

    if not isinstance(data, dict) or "completed" not in data:
        return jsonify({
            "error": "Completion status is required."
        }), 400

    completed = data["completed"]

    if not isinstance(completed, bool):
        return jsonify({
            "error": "Completion status must be true or false."
        }), 400

    with get_db() as connection:

        cursor = connection.execute(
            "UPDATE tasks SET completed = ? WHERE id = ? AND user_id = ?",
            (int(completed), task_id, session["user_id"])
        )

        connection.commit()

        if cursor.rowcount == 0:
            return jsonify({
                "error": "Task not found."
            }), 404

    return jsonify({
        "message": "Task updated successfully!"
    }), 200


# Edit an existing task
@app.route("/tasks/<int:task_id>", methods=["PUT"])
@login_required
def edit_task(task_id):

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({"error": "Please provide task information."}), 400

    title = data.get("title")

    if not isinstance(title, str) or not title.strip():
        return jsonify({
            "error": "Task title is required."
        }), 400

    title = title.strip()

    if len(title) > 100:
        return jsonify({
            "error": "Task title cannot exceed 100 characters."
        }), 400

    deadline = data.get("deadline")

    if deadline:
        try:
            deadline_date = date.fromisoformat(deadline)

            if deadline_date < date.today():
                return jsonify({
                    "error": "Deadline cannot be in the past."
                }), 400

        except (ValueError, TypeError):
            return jsonify({
                "error": "Please enter a valid deadline."
            }), 400

    with get_db() as connection:

        cursor = connection.execute(
            "UPDATE tasks SET title = ?, deadline = ? WHERE id = ? AND user_id = ?",
            (title, deadline, task_id, session["user_id"])
        )

        connection.commit()

        if cursor.rowcount == 0:
            return jsonify({
                "error": "Task not found."
            }), 404

    return jsonify({
        "message": "Task updated successfully!"
    }), 200


# Delete a task
@app.route("/tasks/<int:task_id>", methods=["DELETE"])
@login_required
def delete_task(task_id):

    with get_db() as connection:

        cursor = connection.execute(
            "DELETE FROM tasks WHERE id = ? AND user_id = ?",
            (task_id, session["user_id"])
        )

        connection.commit()

        if cursor.rowcount == 0:
            return jsonify({
                "error": "Task not found."
            }), 404

    return jsonify({
        "message": "Task deleted successfully!"
    }), 200


# Run the application
if __name__ == "__main__":
    app.run(debug=True)