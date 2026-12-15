from app.extensions import db, login_manager
from app.models.user import User, StudentProfile, RecruiterProfile
from app.models.job import Job, Application
from app.models.notification import Notification, ContactMessage


@login_manager.user_loader
def load_user(user_id: str):
    if not user_id:
        return None
    try:
        user = db.session.get(User, int(user_id))
        if user and not user.is_active:
            return None
        return user
    except (ValueError, TypeError):
        return None


__all__ = [
    "User",
    "StudentProfile",
    "RecruiterProfile",
    "Job",
    "Application",
    "Notification",
    "ContactMessage",
]
