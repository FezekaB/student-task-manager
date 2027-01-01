import sys
from pathlib import Path
from werkzeug.security import check_password_hash
import hashlib


# Tell Python where to find our backend files
BACKEND_FOLDER = Path(__file__).resolve().parents[1] / "backend"
sys.path.insert(0, str(BACKEND_FOLDER))

import database
import app as app_module
from app import app

import pytest

@pytest.fixture
def client(tmp_path, monkeypatch):
    # Give each test its own temporary database
    test_database = tmp_path / "test_tasks.db"
    monkeypatch.setattr(database, "DATABASE_PATH", test_database)

    database.initialize_database()

    app.config["TESTING"] = True

    with app.test_client() as test_client:
        yield test_client


def test_add_task(client):
    login_test_student(client)

    response = client.post(
        "/tasks",
        json={"title": "Study AWS"}
    )

    assert response.status_code == 201
    assert response.get_json()["message"] == "Task added successfully!"


def login_test_student(client):
    # Create a test student
    client.post(
        "/register",
        json={
            "name": "John",
            "email": "john@example.com",
            "password": "Password123"
        }
    )

    # Log in as that student
    client.post(
        "/login",
        json={
            "email": "john@example.com",
            "password": "Password123"
        }
    )


def test_get_tasks(client):
    login_test_student(client)
    # First, add a task
    client.post(
        "/tasks",
        json={"title": "Study Python"}
    )

    # Now, retrieve all tasks
    response = client.get("/tasks")

    # Check that the request was successful
    assert response.status_code == 200

    # Check that the task appears in the response
    tasks = response.get_json()

    assert len(tasks) == 1
    assert tasks[0]["title"] == "Study Python"


def test_add_task_without_title(client):
    login_test_student(client)
    response = client.post(
        "/tasks",
        json={"title": ""}
    )

    assert response.status_code == 400

    assert response.get_json()["error"] == "Task title is required."


def test_add_task_with_long_title(client):
    login_test_student(client)
    long_title = "A" * 101

    response = client.post(
        "/tasks",
        json={"title": long_title}
    )

    assert response.status_code == 400

    assert response.get_json()["error"] == "Task title cannot exceed 100 characters."


def test_register_student(client):
    response = client.post(
        "/register",
        json={
            "name": "John",
            "email": "john@example.com",
            "password": "Password123"
        }
    )

    assert response.status_code == 201

    assert response.get_json()["message"] == "Account created successfully!"


def test_login_successful(client):
    # First, register a student
    client.post(
        "/register",
        json={
            "name": "John",
            "email": "john@example.com",
            "password": "Password123"
        }
    )

    # Now, try to log in
    response = client.post(
        "/login",
        json={
            "email": "john@example.com",
            "password": "Password123"
        }
    )

    assert response.status_code == 200
    assert response.get_json()["message"] == "Login successful!"


def test_password_is_hashed(client):
    client.post(
        "/register",
        json={
            "name": "John",
            "email": "john@example.com",
            "password": "Password123"
        }
    )

    with database.get_db() as connection:
        user = connection.execute(
            "SELECT password_hash FROM users WHERE email = ?",
            ("john@example.com",)
        ).fetchone()

    assert user["password_hash"] != "Password123"

    assert check_password_hash(
        user["password_hash"],
        "Password123"
    )


def test_students_can_only_see_their_own_tasks(client):
    # Log John in
    login_test_student(client)

    # John creates a task
    client.post(
        "/tasks",
        json={"title": "Study AWS"}
    )

    # Create a separate browser session for Sarah
    with app.test_client() as sarah_client:
        sarah_client.post(
            "/register",
            json={
                "name": "Sarah",
                "email": "sarah@example.com",
                "password": "Password456"
            }
        )

        sarah_client.post(
            "/login",
            json={
                "email": "sarah@example.com",
                "password": "Password456"
            }
        )

        # Sarah retrieves her tasks
        response = sarah_client.get("/tasks")

        assert response.status_code == 200
        assert response.get_json() == []


def test_student_cannot_modify_another_students_task(client):
    # John logs in and creates a task
    login_test_student(client)

    response = client.post(
        "/tasks",
        json={"title": "Study AWS"}
    )

    task_id = response.get_json()["id"]

    # Sarah creates her own account and logs in
    with app.test_client() as sarah_client:
        sarah_client.post(
            "/register",
            json={
                "name": "Sarah",
                "email": "sarah@example.com",
                "password": "Password456"
            }
        )

        sarah_client.post(
            "/login",
            json={
                "email": "sarah@example.com",
                "password": "Password456"
            }
        )

        # Sarah tries to delete John's task
        delete_response = sarah_client.delete(
            f"/tasks/{task_id}"
        )

        assert delete_response.status_code == 404

        # Sarah tries to edit John's task
        edit_response = sarah_client.put(
            f"/tasks/{task_id}",
            json={
                "title": "Changed task",
                "deadline": None
            }
        )

        assert edit_response.status_code == 404


def test_logout(client):
    # Log John in
    login_test_student(client)

    # Log John out
    response = client.post("/logout")

    assert response.status_code == 200
    assert response.get_json()["message"] == "Logout successful!"

    # Try accessing tasks after logging out
    tasks_response = client.get("/tasks")

    assert tasks_response.status_code == 401


def test_student_cannot_complete_another_students_task(client):
    # John logs in and creates a task
    login_test_student(client)

    response = client.post(
        "/tasks",
        json={"title": "Study AWS"}
    )

    task_id = response.get_json()["id"]

    # Sarah registers and logs in
    with app.test_client() as sarah_client:
        sarah_client.post(
            "/register",
            json={
                "name": "Sarah",
                "email": "sarah@example.com",
                "password": "Password456"
            }
        )

        sarah_client.post(
            "/login",
            json={
                "email": "sarah@example.com",
                "password": "Password456"
            }
        )

        # Sarah tries to complete John's task
        response = sarah_client.patch(
            f"/tasks/{task_id}",
            json={"completed": True}
        )

        assert response.status_code == 404


def test_register_duplicate_email(client):
    # Register John for the first time
    client.post(
        "/register",
        json={
            "name": "John",
            "email": "john@example.com",
            "password": "Password123"
        }
    )

    # Try registering with the same email again
    response = client.post(
        "/register",
        json={
            "name": "John",
            "email": "john@example.com",
            "password": "Password456"
        }
    )

    assert response.status_code == 409
    assert response.get_json()["error"] == "An account with this email already exists."


def test_register_short_password(client):
    response = client.post(
        "/register",
        json={
            "name": "Sarah",
            "email": "sarah@example.com",
            "password": "12345"
        }
    )

    assert response.status_code == 400
    assert response.get_json()["error"] == "Password must be at least 8 characters."



def test_login_wrong_password(client):
    # Register John
    client.post(
        "/register",
        json={
            "name": "John",
            "email": "john@example.com",
            "password": "Password123"
        }
    )

    # Try logging in with the wrong password
    response = client.post(
        "/login",
        json={
            "email": "john@example.com",
            "password": "WrongPassword123"
        }
    )

    assert response.status_code == 401
    assert response.get_json()["error"] == "Invalid email or password."


def test_unauthenticated_user_cannot_access_tasks(client):
    response = client.get("/tasks")

    assert response.status_code == 401
    assert response.get_json()["error"] == "Please log in first."



def test_register_name_must_be_text(client):
    response = client.post(
        "/register",
        json={
            "name": 123,
            "email": "john@example.com",
            "password": "Password123"
        }
    )

    assert response.status_code == 400
    assert response.get_json()["error"] == "Name and email must be text."



def test_register_rejects_json_list(client):
    response = client.post(
        "/register",
        json=["John", "john@example.com", "Password123"]
    )

    assert response.status_code == 400
    assert response.get_json()["error"] == "Please provide registration information."


def test_login_email_must_be_text(client):
    response = client.post(
        "/login",
        json={
            "email": 123,
            "password": "Password123"
        }
    )

    assert response.status_code == 400
    assert response.get_json()["error"] == "Email and password must be text."


def test_login_rejects_json_list(client):
    response = client.post(
        "/login",
        json=["john@example.com", "Password123"]
    )

    assert response.status_code == 400
    assert response.get_json()["error"] == "Please provide login information."


def test_login_password_must_be_text(client):
    response = client.post(
        "/login",
        json={
            "email": "john@example.com",
            "password": 12345678
        }
    )

    assert response.status_code == 400
    assert response.get_json()["error"] == "Email and password must be text."


def test_get_current_user(client):
    login_test_student(client)

    response = client.get("/me")

    assert response.status_code == 200
    assert response.json["user"]["name"] == "John"
    assert response.json["user"]["email"] == "john@example.com"


def test_forgot_password_creates_hashed_token(client, monkeypatch):

    # Register a test student
    client.post(
        "/register",
        json={
            "name": "John",
            "email": "john@example.com",
            "password": "Password123"
        }
    )

    # Use a predictable token for testing
    monkeypatch.setattr(
        app_module.secrets,
        "token_urlsafe",
        lambda length: "test-reset-token"
    )

    # Request a password reset
    response = client.post(
        "/forgot-password",
        json={"email": "john@example.com"}
    )

    assert response.status_code == 200

    # Calculate the expected token hash
    expected_hash = hashlib.sha256(
        "test-reset-token".encode("utf-8")
    ).hexdigest()

    # Check what was stored in the database
    with database.get_db() as connection:
        reset_record = connection.execute(
            """
            SELECT token_hash, used_at
            FROM password_reset_tokens
            """
        ).fetchone()

    assert reset_record is not None
    assert reset_record["token_hash"] == expected_hash
    assert reset_record["token_hash"] != "test-reset-token"
    assert reset_record["used_at"] is None


def test_forgot_password_unknown_email(client):

    response = client.post(
        "/forgot-password",
        json={"email": "unknown@example.com"}
    )

    assert response.status_code == 200

    assert response.get_json()["message"] == (
        "If an account exists with that email, a reset link will be sent."
    )

def test_new_reset_request_invalidates_previous_token(client, monkeypatch):

    # Register John
    client.post(
        "/register",
        json={
            "name": "John",
            "email": "john@example.com",
            "password": "Password123"
        }
    )

    # Generate the first reset token
    monkeypatch.setattr(
        app_module.secrets,
        "token_urlsafe",
        lambda length: "first-reset-token"
    )

    client.post(
        "/forgot-password",
        json={"email": "john@example.com"}
    )

    # Generate a second reset token
    monkeypatch.setattr(
        app_module.secrets,
        "token_urlsafe",
        lambda length: "second-reset-token"
    )

    client.post(
        "/forgot-password",
        json={"email": "john@example.com"}
    )

    # Check both tokens in the database
    with database.get_db() as connection:
        records = connection.execute(
            """
            SELECT token_hash, used_at
            FROM password_reset_tokens
            ORDER BY id
            """
        ).fetchall()

    assert len(records) == 2

    # The first token should be invalidated
    assert records[0]["used_at"] is not None

    # The second token should still be valid
    assert records[1]["used_at"] is None

def test_reset_password_successful(client, monkeypatch):

    # Register John
    client.post(
        "/register",
        json={
            "name": "John",
            "email": "john@example.com",
            "password": "Password123"
        }
    )

    # Generate a predictable reset token
    monkeypatch.setattr(
        app_module.secrets,
        "token_urlsafe",
        lambda length: "valid-reset-token"
    )

    # Request password reset
    client.post(
        "/forgot-password",
        json={"email": "john@example.com"}
    )

    # Reset the password
    response = client.post(
        "/reset-password",
        json={
            "token": "valid-reset-token",
            "new_password": "NewPassword456"
        }
    )

    assert response.status_code == 200

    # Check that the new password works
    login_response = client.post(
        "/login",
        json={
            "email": "john@example.com",
            "password": "NewPassword456"
        }
    )

    assert login_response.status_code == 200

    # Check that the old password no longer works
    old_password_response = client.post(
        "/login",
        json={
            "email": "john@example.com",
            "password": "Password123"
        }
    )

    assert old_password_response.status_code == 401