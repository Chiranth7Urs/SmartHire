import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


class Config:
    """Base configuration for SmartHire."""

    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-smarthire-secret-key-change-in-production")

    # Database configuration (SQLite default; supports MySQL via DATABASE_URL)
    SQLALCHEMY_DATABASE_URI = os.environ.get("DATABASE_URL", "sqlite:///smarthire.db")
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {
        "pool_pre_ping": True,
    }

    # Upload configuration (5 MB default max payload)
    MAX_CONTENT_LENGTH = int(os.environ.get("MAX_CONTENT_LENGTH", 5 * 1024 * 1024))
    RESUME_UPLOAD_FOLDER = str(BASE_DIR / "instance" / "uploads" / "resumes")
    LOGO_UPLOAD_FOLDER = str(BASE_DIR / "app" / "static" / "uploads" / "logos")
    ALLOWED_RESUME_EXTENSIONS = {"pdf"}
    ALLOWED_LOGO_EXTENSIONS = {"png", "jpg", "jpeg", "webp"}

    # Session & CSRF security
    WTF_CSRF_ENABLED = True
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    REMEMBER_COOKIE_HTTPONLY = True

    # Initial admin seed settings (override in .env)
    ADMIN_EMAIL = os.environ.get("ADMIN_EMAIL", "admin@smarthire.demo")
    ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "ChangeMeAdmin!2026")
    ADMIN_NAME = os.environ.get("ADMIN_NAME", "SmartHire Administrator")


class DevelopmentConfig(Config):
    """Development configuration."""

    DEBUG = True


class TestingConfig(Config):
    """Testing configuration using isolated in-memory or temporary SQLite."""

    TESTING = True
    WTF_CSRF_ENABLED = True
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    SERVER_NAME = "localhost"


class ProductionConfig(Config):
    """Production configuration."""

    DEBUG = False
    SESSION_COOKIE_SECURE = True
    REMEMBER_COOKIE_SECURE = True


config_by_name = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "production": ProductionConfig,
    "default": DevelopmentConfig,
}
