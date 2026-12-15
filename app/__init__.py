"""SmartHire Flask Application Factory."""

from pathlib import Path
from flask import Flask, jsonify, redirect, render_template, request, url_for
from flask_wtf.csrf import CSRFError

from config import config_by_name
from app.extensions import csrf, db, login_manager, migrate


def create_app(config_name: str = "default") -> Flask:
    app = Flask(__name__, instance_relative_config=True)
    cfg = config_by_name.get(config_name, config_by_name["default"])
    app.config.from_object(cfg)

    # Ensure instance and upload directories exist
    Path(app.instance_path).mkdir(parents=True, exist_ok=True)
    Path(app.config["RESUME_UPLOAD_FOLDER"]).mkdir(parents=True, exist_ok=True)
    Path(app.config["LOGO_UPLOAD_FOLDER"]).mkdir(parents=True, exist_ok=True)

    # Initialize extensions
    db.init_app(app)
    login_manager.init_app(app)
    csrf.init_app(app)
    migrate.init_app(app, db)

    # Register models for SQLAlchemy / Alembic discovery
    from app import models  # noqa: F401

    # Register blueprints
    from app.routes.public import public_bp
    from app.routes.auth import auth_bp
    from app.routes.student import student_bp
    from app.routes.recruiter import recruiter_bp
    from app.routes.admin import admin_bp
    from app.routes.api import api_bp

    app.register_blueprint(public_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(student_bp)
    app.register_blueprint(recruiter_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(api_bp)

    # Unauthorized handler: JSON for API routes, redirect for web routes
    @login_manager.unauthorized_handler
    def handle_unauthorized():
        if request.path.startswith("/api/"):
            return jsonify({"success": False, "error": "Authentication required."}), 401
        return redirect(url_for("auth.login", next=request.full_path.rstrip("?")))

    # Error handlers
    @app.errorhandler(403)
    def forbidden_error(_error):
        if request.path.startswith("/api/"):
            return jsonify({"success": False, "error": "Forbidden: insufficient permissions."}), 403
        return render_template("errors/403.html"), 403

    @app.errorhandler(404)
    def not_found_error(_error):
        if request.path.startswith("/api/"):
            return jsonify({"success": False, "error": "Resource not found."}), 404
        return render_template("errors/404.html"), 404

    @app.errorhandler(500)
    def internal_error(_error):
        db.session.rollback()
        if request.path.startswith("/api/"):
            return jsonify({"success": False, "error": "Internal server error."}), 500
        return render_template("errors/500.html"), 500

    @app.errorhandler(CSRFError)
    def handle_csrf_error(error):
        if request.path.startswith("/api/"):
            return jsonify({"success": False, "error": error.description}), 400
        return render_template("errors/403.html", reason="Security token expired or invalid. Please go back and try again."), 400

    # CLI commands for repeatable DB setup
    @app.cli.command("init-db")
    def init_db_command():
        """Create all database tables."""
        db.create_all()
        print("Database tables initialized successfully.")

    @app.cli.command("seed-db")
    def seed_db_command():
        """Populate repeatable demo data and initial administrator account."""
        from app.services.seed import seed_database

        db.create_all()
        counts = seed_database()
        print(f"Database seeded successfully: {counts}")

    return app
