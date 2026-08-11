import uuid

from fastapi.testclient import TestClient

from app.db.session import get_db
from app.main import app


def _client(db_session) -> TestClient:
    app.dependency_overrides[get_db] = lambda: db_session
    return TestClient(app)


def test_signup_then_login_succeeds(db_session):
    client = _client(db_session)
    try:
        email = f"{uuid.uuid4()}@example.com"
        signup = client.post("/auth/signup", json={"email": email, "password": "correcthorsebattery"})
        assert signup.status_code == 201
        assert "access_token" in signup.json()

        login = client.post("/auth/login", data={"username": email, "password": "correcthorsebattery"})
        assert login.status_code == 200
        assert "access_token" in login.json()
    finally:
        app.dependency_overrides.clear()


def test_signup_with_duplicate_email_returns_409(db_session):
    client = _client(db_session)
    try:
        email = f"{uuid.uuid4()}@example.com"
        client.post("/auth/signup", json={"email": email, "password": "correcthorsebattery"})
        second = client.post("/auth/signup", json={"email": email, "password": "anotherpassword"})
        assert second.status_code == 409
    finally:
        app.dependency_overrides.clear()


def test_login_with_wrong_password_returns_401(db_session):
    client = _client(db_session)
    try:
        email = f"{uuid.uuid4()}@example.com"
        client.post("/auth/signup", json={"email": email, "password": "correcthorsebattery"})
        login = client.post("/auth/login", data={"username": email, "password": "wrongpassword"})
        assert login.status_code == 401
    finally:
        app.dependency_overrides.clear()


def test_login_with_unknown_email_returns_401(db_session):
    client = _client(db_session)
    try:
        response = client.post(
            "/auth/login", data={"username": "nobody@example.com", "password": "whatever123"}
        )
        assert response.status_code == 401
    finally:
        app.dependency_overrides.clear()


def test_signup_rejects_short_password(db_session):
    client = _client(db_session)
    try:
        response = client.post(
            "/auth/signup", json={"email": f"{uuid.uuid4()}@example.com", "password": "short"}
        )
        assert response.status_code == 422
    finally:
        app.dependency_overrides.clear()
