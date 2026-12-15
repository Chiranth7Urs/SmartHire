import re
import pytest
from app import create_app
from app.extensions import db
from app.services.seed import seed_database


@pytest.fixture()
def app(tmp_path):
    test_app = create_app("testing")
    test_app.config.update(
        SQLALCHEMY_DATABASE_URI=f"sqlite:///{tmp_path / 'test_smarthire.db'}",
        RESUME_UPLOAD_FOLDER=str(tmp_path / "resumes"),
        LOGO_UPLOAD_FOLDER=str(tmp_path / "logos"),
        ADMIN_EMAIL="admin@smarthire.demo",
        ADMIN_PASSWORD="TestAdminPassword!2026",
        ADMIN_NAME="Test Admin",
    )

    with test_app.app_context():
        db.create_all()
        seed_database()
        yield test_app
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    return app.test_client()


def extract_csrf_token(html_bytes: bytes) -> str:
    html = html_bytes.decode("utf-8", errors="ignore")
    match = re.search(r'name="csrf_token"[^>]*value="([^"]+)"', html)
    if match:
        return match.group(1)
    meta = re.search(r'name="csrf-token"\s+content="([^"]+)"', html)
    return meta.group(1) if meta else ""


def login_web(client, email: str, password: str):
    resp = client.get("/login")
    token = extract_csrf_token(resp.data)
    return client.post(
        "/login",
        data={"email": email, "password": password, "csrf_token": token},
        follow_redirects=True,
    )
