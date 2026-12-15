"""WTForms definitions with server-side validation and CSRF protection."""

from flask_wtf import FlaskForm
from flask_wtf.file import FileField, FileAllowed
from wtforms import (
    StringField,
    PasswordField,
    BooleanField,
    TextAreaField,
    SelectField,
    DateField,
    SubmitField,
)
from wtforms.validators import (
    DataRequired,
    Email,
    EqualTo,
    Length,
    Optional,
    URL,
)

from app.models.job import Job, Application


class LoginForm(FlaskForm):
    email = StringField("Email Address", validators=[DataRequired(), Email(), Length(max=120)])
    password = PasswordField("Password", validators=[DataRequired()])
    remember_me = BooleanField("Keep me signed in")
    submit = SubmitField("Sign In")


class StudentRegisterForm(FlaskForm):
    full_name = StringField("Full Name", validators=[DataRequired(), Length(min=2, max=120)])
    email = StringField("Email Address", validators=[DataRequired(), Email(), Length(max=120)])
    location = StringField("City / Location", validators=[Optional(), Length(max=120)])
    skills = StringField(
        "Key Skills (comma-separated)",
        validators=[Optional(), Length(max=500)],
        description="Example: Python, Flask, SQL, HTML, CSS",
    )
    password = PasswordField("Password", validators=[DataRequired(), Length(min=8, max=128)])
    confirm_password = PasswordField(
        "Confirm Password",
        validators=[DataRequired(), EqualTo("password", message="Passwords must match.")],
    )
    submit = SubmitField("Create Student Account")


class RecruiterRegisterForm(FlaskForm):
    full_name = StringField("Your Full Name", validators=[DataRequired(), Length(min=2, max=120)])
    email = StringField("Work Email Address", validators=[DataRequired(), Email(), Length(max=120)])
    company_name = StringField("Company Name", validators=[DataRequired(), Length(min=2, max=150)])
    company_location = StringField("Company Location", validators=[DataRequired(), Length(max=120)])
    company_website = StringField("Company Website", validators=[Optional(), URL(), Length(max=255)])
    password = PasswordField("Password", validators=[DataRequired(), Length(min=8, max=128)])
    confirm_password = PasswordField(
        "Confirm Password",
        validators=[DataRequired(), EqualTo("password", message="Passwords must match.")],
    )
    submit = SubmitField("Create Recruiter Account")


class ContactForm(FlaskForm):
    name = StringField("Full Name", validators=[DataRequired(), Length(min=2, max=120)])
    email = StringField("Email Address", validators=[DataRequired(), Email(), Length(max=120)])
    subject = StringField("Subject", validators=[DataRequired(), Length(min=3, max=200)])
    message = TextAreaField("Message", validators=[DataRequired(), Length(min=10, max=2000)])
    submit = SubmitField("Send Message")


class StudentProfileForm(FlaskForm):
    full_name = StringField("Full Name", validators=[DataRequired(), Length(min=2, max=120)])
    headline = StringField("Professional Headline", validators=[Optional(), Length(max=180)])
    phone = StringField("Phone Number", validators=[Optional(), Length(max=30)])
    location = StringField("Location", validators=[Optional(), Length(max=120)])
    bio = TextAreaField("About / Summary", validators=[Optional(), Length(max=2000)])
    skills = StringField("Technical & Professional Skills (comma-separated)", validators=[Optional(), Length(max=1000)])
    linkedin_url = StringField("LinkedIn URL", validators=[Optional(), URL(), Length(max=255)])
    github_url = StringField("GitHub URL", validators=[Optional(), URL(), Length(max=255)])
    portfolio_url = StringField("Portfolio / Website URL", validators=[Optional(), URL(), Length(max=255)])
    submit = SubmitField("Save Profile")


class ResumeUploadForm(FlaskForm):
    resume = FileField(
        "Upload Resume (PDF only, max 5 MB)",
        validators=[
            DataRequired(message="Please select a PDF file."),
            FileAllowed(["pdf"], "Only PDF (.pdf) files are allowed."),
        ],
    )
    submit = SubmitField("Upload Resume")


class RecruiterProfileForm(FlaskForm):
    full_name = StringField("Recruiter Name", validators=[DataRequired(), Length(min=2, max=120)])
    company_name = StringField("Company Name", validators=[DataRequired(), Length(min=2, max=150)])
    company_tagline = StringField("Company Tagline", validators=[Optional(), Length(max=200)])
    company_description = TextAreaField("Company Description", validators=[Optional(), Length(max=3000)])
    industry = StringField("Industry", validators=[Optional(), Length(max=100)])
    company_size = SelectField(
        "Company Size",
        choices=[
            ("", "Select company size"),
            ("1-10 employees", "1-10 employees"),
            ("11-50 employees", "11-50 employees"),
            ("51-200 employees", "51-200 employees"),
            ("201-500 employees", "201-500 employees"),
            ("500+ employees", "500+ employees"),
        ],
        validators=[Optional()],
    )
    company_website = StringField("Company Website", validators=[Optional(), URL(), Length(max=255)])
    company_location = StringField("Company Location", validators=[DataRequired(), Length(max=120)])
    phone = StringField("Contact Phone", validators=[Optional(), Length(max=30)])
    logo = FileField(
        "Company Logo (PNG, JPG, WEBP, max 2 MB)",
        validators=[Optional(), FileAllowed(["png", "jpg", "jpeg", "webp"], "Images only (PNG/JPG/WEBP).")],
    )
    submit = SubmitField("Save Company Profile")


class JobForm(FlaskForm):
    title = StringField("Job Title", validators=[DataRequired(), Length(min=3, max=150)])
    job_type = SelectField(
        "Employment Type",
        choices=[(t, t) for t in Job.JOB_TYPES],
        validators=[DataRequired()],
    )
    experience_level = SelectField(
        "Experience Level",
        choices=[(e, e) for e in Job.EXPERIENCE_LEVELS],
        validators=[DataRequired()],
    )
    location = StringField("Job Location", validators=[DataRequired(), Length(min=2, max=120)])
    salary_range = StringField("Salary / Stipend Range", validators=[Optional(), Length(max=80)])
    deadline = DateField("Application Deadline", format="%Y-%m-%d", validators=[Optional()])
    required_skills = StringField(
        "Required Skills (comma-separated)",
        validators=[Optional(), Length(max=500)],
    )
    description = TextAreaField("Job Description", validators=[DataRequired(), Length(min=20, max=5000)])
    requirements = TextAreaField("Qualifications & Requirements", validators=[Optional(), Length(max=3000)])
    status = SelectField(
        "Posting Status",
        choices=[("open", "Open (Accepting Applications)"), ("closed", "Closed")],
        default="open",
        validators=[DataRequired()],
    )
    submit = SubmitField("Save Job Posting")


class ApplicationForm(FlaskForm):
    cover_letter = TextAreaField(
        "Cover Letter / Why You're a Great Fit",
        validators=[Optional(), Length(max=2500)],
    )
    submit = SubmitField("Submit Application")


class ApplicationStatusForm(FlaskForm):
    status = SelectField(
        "Application Status",
        choices=[(s, Application.STATUS_LABELS[s]) for s in Application.ALLOWED_STATUSES],
        validators=[DataRequired()],
    )
    recruiter_notes = TextAreaField("Recruiter Notes (Internal / Feedback)", validators=[Optional(), Length(max=2000)])
    submit = SubmitField("Update Application")


class ChangePasswordForm(FlaskForm):
    current_password = PasswordField("Current Password", validators=[DataRequired()])
    new_password = PasswordField("New Password", validators=[DataRequired(), Length(min=8, max=128)])
    confirm_password = PasswordField(
        "Confirm New Password",
        validators=[DataRequired(), EqualTo("new_password", message="New passwords must match.")],
    )
    submit = SubmitField("Update Password")
