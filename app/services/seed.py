"""Idempotent database initialization and demo data seeding."""

from __future__ import annotations

from datetime import date, timedelta
from flask import current_app

from app.extensions import db
from app.models import (
    User,
    StudentProfile,
    RecruiterProfile,
    Job,
    Application,
    Notification,
)
from app.services.matching import calculate_skill_match


def seed_database() -> dict[str, int]:
    """Create repeatable demo data without duplicating existing records.

    Returns counts of created records by type.
    """
    created = {"users": 0, "jobs": 0, "applications": 0, "notifications": 0}

    # 1. Administrator account (configured via environment variables)
    admin_email = current_app.config["ADMIN_EMAIL"].strip().lower()
    admin_password = current_app.config["ADMIN_PASSWORD"]
    admin_name = current_app.config["ADMIN_NAME"]

    admin = User.query.filter_by(email=admin_email).first()
    if not admin:
        admin = User(
            email=admin_email,
            full_name=admin_name,
            role="admin",
            is_active=True,
        )
        admin.set_password(admin_password)
        db.session.add(admin)
        created["users"] += 1

    # 2. Demo Students
    demo_students = [
        {
            "email": "aarav.sharma@student.smarthire.demo",
            "password": "Student@123",
            "full_name": "Aarav Sharma",
            "profile": {
                "headline": "Final-Year B.Tech CS Student | Python & Flask Backend Developer",
                "phone": "+91-9876543210",
                "location": "Bengaluru, India",
                "bio": (
                    "Computer Science undergraduate passionate about building clean web applications, "
                    "REST APIs, and database-backed software systems."
                ),
                "skills": "Python, Flask, SQL, SQLite, HTML, CSS, JavaScript, Bootstrap, Git, REST API",
                "education": [
                    {
                        "degree": "B.Tech in Computer Science & Engineering",
                        "institution": "National Institute of Technology",
                        "year": "2023 - 2027",
                        "grade": "8.7 CGPA",
                    }
                ],
                "experience": [
                    {
                        "title": "Backend Engineering Intern",
                        "company": "CodeCraft Labs",
                        "duration": "May 2026 - Jul 2026",
                        "description": "Developed Flask REST endpoints and optimized SQLite/PostgreSQL queries.",
                    }
                ],
                "projects": [
                    {
                        "name": "SmartHire Recruitment Portal",
                        "tech_stack": "Python, Flask, SQLAlchemy, Bootstrap 5",
                        "url": "https://github.com/example/smarthire",
                        "description": "Full-stack recruitment portal with explainable skill-based job matching.",
                    }
                ],
                "certifications": [
                    {"name": "Python for Web Development", "issuer": "Coursera", "year": "2025"}
                ],
                "linkedin_url": "https://linkedin.com/in/aarav-sharma-demo",
                "github_url": "https://github.com/aarav-sharma-demo",
            },
        },
        {
            "email": "priya.nair@student.smarthire.demo",
            "password": "Student@123",
            "full_name": "Priya Nair",
            "profile": {
                "headline": "Data & Analytics Enthusiast | SQL, Python & BI Reporting",
                "phone": "+91-9123456780",
                "location": "Hyderabad, India",
                "bio": (
                    "Detail-oriented software engineering student focused on data analytics, "
                    "Python automation, SQL data modeling, and dashboard reporting."
                ),
                "skills": "Python, SQL, Pandas, Data Analysis, Excel, Chart.js, Power BI, Git",
                "education": [
                    {
                        "degree": "B.E. in Information Science",
                        "institution": "RV College of Engineering",
                        "year": "2023 - 2027",
                        "grade": "9.1 CGPA",
                    }
                ],
                "experience": [],
                "projects": [
                    {
                        "name": "Placement Analytics Dashboard",
                        "tech_stack": "Python, Pandas, Chart.js, Flask",
                        "url": "https://github.com/example/placement-analytics",
                        "description": "Interactive analytics dashboard tracking campus placement outcomes.",
                    }
                ],
                "certifications": [
                    {"name": "Google Data Analytics Certificate", "issuer": "Coursera", "year": "2026"}
                ],
                "linkedin_url": "https://linkedin.com/in/priya-nair-demo",
                "github_url": "https://github.com/priya-nair-demo",
            },
        },
        {
            "email": "rohan.verma@student.smarthire.demo",
            "password": "Student@123",
            "full_name": "Rohan Verma",
            "profile": {
                "headline": "Frontend UI Engineer | JavaScript, Bootstrap & Responsive Design",
                "phone": "+91-9988776655",
                "location": "Pune, India",
                "bio": "Aspiring frontend engineer crafting accessible, responsive web interfaces.",
                "skills": "HTML, CSS, JavaScript, Bootstrap, React, Figma, Git, REST API",
                "education": [
                    {
                        "degree": "BCA (Bachelor of Computer Applications)",
                        "institution": "Pune University",
                        "year": "2024 - 2027",
                        "grade": "8.4 CGPA",
                    }
                ],
                "experience": [],
                "projects": [
                    {
                        "name": "DevPortfolio UI Kit",
                        "tech_stack": "HTML5, CSS3, Bootstrap 5, JavaScript",
                        "url": "https://github.com/example/devportfolio",
                        "description": "Modular component kit for student portfolios.",
                    }
                ],
                "certifications": [],
                "github_url": "https://github.com/rohan-verma-demo",
            },
        },
    ]

    student_users: dict[str, User] = {}
    for entry in demo_students:
        user = User.query.filter_by(email=entry["email"]).first()
        if not user:
            user = User(
                email=entry["email"],
                full_name=entry["full_name"],
                role="student",
                is_active=True,
            )
            user.set_password(entry["password"])
            db.session.add(user)
            db.session.flush()

            p = entry["profile"]
            profile = StudentProfile(
                user_id=user.id,
                headline=p["headline"],
                phone=p["phone"],
                location=p["location"],
                bio=p["bio"],
                skills=p["skills"],
                linkedin_url=p.get("linkedin_url", ""),
                github_url=p.get("github_url", ""),
            )
            profile.education = p["education"]
            profile.experience = p["experience"]
            profile.projects = p["projects"]
            profile.certifications = p["certifications"]
            db.session.add(profile)
            created["users"] += 1
        student_users[entry["email"]] = user

    # 3. Demo Recruiters
    demo_recruiters = [
        {
            "email": "hr@technova.smarthire.demo",
            "password": "Recruiter@123",
            "full_name": "Meera Krishnan",
            "company": {
                "company_name": "TechNova Solutions",
                "company_tagline": "Building scalable cloud software for modern enterprises.",
                "company_description": (
                    "TechNova Solutions is a product engineering company specializing in Python web "
                    "platforms, enterprise APIs, and developer productivity tools."
                ),
                "industry": "Software & Cloud Services",
                "company_size": "201-500 employees",
                "company_website": "https://technova.example.com",
                "company_location": "Bengaluru, India",
                "phone": "+91-80-44556677",
            },
        },
        {
            "email": "talent@cloudpeak.smarthire.demo",
            "password": "Recruiter@123",
            "full_name": "Vikram Desai",
            "company": {
                "company_name": "CloudPeak Analytics",
                "company_tagline": "Turning operational data into clear business decisions.",
                "company_description": (
                    "CloudPeak Analytics partners with retail and fintech teams to deliver "
                    "reliable data pipelines, reporting dashboards, and analytics applications."
                ),
                "industry": "Data & Analytics",
                "company_size": "51-200 employees",
                "company_website": "https://cloudpeak.example.com",
                "company_location": "Hyderabad, India",
                "phone": "+91-40-22334455",
            },
        },
    ]

    recruiter_users: dict[str, User] = {}
    for entry in demo_recruiters:
        user = User.query.filter_by(email=entry["email"]).first()
        if not user:
            user = User(
                email=entry["email"],
                full_name=entry["full_name"],
                role="recruiter",
                is_active=True,
            )
            user.set_password(entry["password"])
            db.session.add(user)
            db.session.flush()

            c = entry["company"]
            profile = RecruiterProfile(
                user_id=user.id,
                company_name=c["company_name"],
                company_tagline=c["company_tagline"],
                company_description=c["company_description"],
                industry=c["industry"],
                company_size=c["company_size"],
                company_website=c["company_website"],
                company_location=c["company_location"],
                phone=c["phone"],
                is_verified=True,
            )
            db.session.add(profile)
            created["users"] += 1
        recruiter_users[entry["email"]] = user

    db.session.flush()

    # 4. Demo Jobs
    today = date.today()
    demo_jobs = [
        {
            "recruiter_email": "hr@technova.smarthire.demo",
            "title": "Junior Python & Flask Developer",
            "description": (
                "Join our core platform engineering team to design, build, and maintain modular "
                "Flask web services and RESTful APIs backed by relational databases."
            ),
            "requirements": (
                "Strong fundamentals in Python 3, Flask, SQL, REST API design, and Git version control. "
                "Familiarity with Bootstrap 5 or frontend integration is a plus."
            ),
            "required_skills": "Python, Flask, SQL, REST API, Git, HTML, CSS",
            "location": "Bengaluru, India",
            "salary_range": "6 - 9 LPA",
            "job_type": "Full-Time",
            "experience_level": "0-1 Years",
            "deadline": today + timedelta(days=30),
            "status": "open",
        },
        {
            "recruiter_email": "hr@technova.smarthire.demo",
            "title": "Software Engineering Intern (Web)",
            "description": (
                "A 6-month internship for final-year students to work closely with senior engineers "
                "on production web applications, automated tests, and UI enhancements."
            ),
            "requirements": (
                "Currently pursuing B.Tech/B.E./BCA/MCA. Hands-on academic or personal project experience "
                "in Python, JavaScript, HTML/CSS, and SQL."
            ),
            "required_skills": "Python, JavaScript, HTML, CSS, Bootstrap, Git, SQL",
            "location": "Bengaluru, India (Hybrid)",
            "salary_range": "25,000 / month",
            "job_type": "Internship",
            "experience_level": "Fresher / Entry Level",
            "deadline": today + timedelta(days=25),
            "status": "open",
        },
        {
            "recruiter_email": "hr@technova.smarthire.demo",
            "title": "Frontend UI Developer",
            "description": (
                "Build responsive, accessible web interfaces and reusable UI components for our "
                "customer-facing recruitment and analytics portals."
            ),
            "requirements": "Proficiency in HTML5, CSS3, JavaScript, Bootstrap, and modern UI workflows.",
            "required_skills": "HTML, CSS, JavaScript, Bootstrap, React, Figma, Git",
            "location": "Remote",
            "salary_range": "5.5 - 8 LPA",
            "job_type": "Remote",
            "experience_level": "0-1 Years",
            "deadline": today + timedelta(days=35),
            "status": "open",
        },
        {
            "recruiter_email": "talent@cloudpeak.smarthire.demo",
            "title": "Associate Data Analyst",
            "description": (
                "Analyze client datasets, create automated SQL/Python reporting pipelines, and build "
                "interactive executive dashboards."
            ),
            "requirements": "Hands-on experience with SQL, Python (Pandas), Excel, and BI visualization tools.",
            "required_skills": "Python, SQL, Pandas, Data Analysis, Power BI, Excel",
            "location": "Hyderabad, India",
            "salary_range": "5 - 7.5 LPA",
            "job_type": "Full-Time",
            "experience_level": "Fresher / Entry Level",
            "deadline": today + timedelta(days=28),
            "status": "open",
        },
        {
            "recruiter_email": "talent@cloudpeak.smarthire.demo",
            "title": "Data Visualization Intern",
            "description": (
                "Support our analytics product team by crafting clean Chart.js dashboards and "
                "preparing structured SQL datasets."
            ),
            "requirements": "Strong interest in analytics, JavaScript charting libraries, and SQL queries.",
            "required_skills": "SQL, Python, Chart.js, JavaScript, Data Analysis",
            "location": "Hyderabad, India",
            "salary_range": "20,000 / month",
            "job_type": "Internship",
            "experience_level": "Fresher / Entry Level",
            "deadline": today + timedelta(days=20),
            "status": "open",
        },
        {
            "recruiter_email": "talent@cloudpeak.smarthire.demo",
            "title": "Backend API Engineer (Contract)",
            "description": (
                "Short-term contract to build and document secure JSON APIs and automated pytest suites "
                "for our analytics ingestion service."
            ),
            "requirements": "1+ years experience with Python, Flask, SQL, and automated testing.",
            "required_skills": "Python, Flask, REST API, SQL, Pytest, Docker",
            "location": "Remote",
            "salary_range": "70,000 / month",
            "job_type": "Contract",
            "experience_level": "1-3 Years",
            "deadline": today + timedelta(days=40),
            "status": "open",
        },
    ]

    job_map: dict[str, Job] = {}
    for item in demo_jobs:
        recruiter = recruiter_users[item["recruiter_email"]]
        existing = Job.query.filter_by(recruiter_id=recruiter.id, title=item["title"]).first()
        if not existing:
            existing = Job(
                recruiter_id=recruiter.id,
                title=item["title"],
                description=item["description"],
                requirements=item["requirements"],
                required_skills=item["required_skills"],
                location=item["location"],
                salary_range=item["salary_range"],
                job_type=item["job_type"],
                experience_level=item["experience_level"],
                deadline=item["deadline"],
                status=item["status"],
            )
            db.session.add(existing)
            db.session.flush()
            created["jobs"] += 1
        job_map[item["title"]] = existing

    # 5. Demo Applications (varied statuses)
    demo_apps = [
        {
            "student_email": "aarav.sharma@student.smarthire.demo",
            "job_title": "Junior Python & Flask Developer",
            "status": "shortlisted",
            "cover_letter": "I have built full-stack Flask and SQLAlchemy applications and completed a backend internship.",
            "recruiter_notes": "Strong skill match and relevant Flask internship experience. Invite to technical round.",
        },
        {
            "student_email": "aarav.sharma@student.smarthire.demo",
            "job_title": "Software Engineering Intern (Web)",
            "status": "under_review",
            "cover_letter": "Excited to contribute to TechNova's web engineering projects during my final year.",
            "recruiter_notes": "Reviewing project portfolio.",
        },
        {
            "student_email": "priya.nair@student.smarthire.demo",
            "job_title": "Associate Data Analyst",
            "status": "hired",
            "cover_letter": "My experience with Python, Pandas, and Power BI aligns closely with CloudPeak's analytics role.",
            "recruiter_notes": "Excellent analytical skills and 100% core skill match.",
        },
        {
            "student_email": "priya.nair@student.smarthire.demo",
            "job_title": "Data Visualization Intern",
            "status": "pending",
            "cover_letter": "Built interactive placement dashboards using Chart.js and Flask.",
            "recruiter_notes": "",
        },
        {
            "student_email": "rohan.verma@student.smarthire.demo",
            "job_title": "Frontend UI Developer",
            "status": "shortlisted",
            "cover_letter": "Passionate about responsive Bootstrap 5 and React interfaces.",
            "recruiter_notes": "Great UI portfolio.",
        },
        {
            "student_email": "rohan.verma@student.smarthire.demo",
            "job_title": "Junior Python & Flask Developer",
            "status": "rejected",
            "cover_letter": "Interested in transitioning from frontend to full-stack backend roles.",
            "recruiter_notes": "Missing required Python and Flask backend skills at this time.",
        },
    ]

    for app_data in demo_apps:
        student = student_users[app_data["student_email"]]
        job = job_map[app_data["job_title"]]
        existing_app = Application.query.filter_by(job_id=job.id, student_id=student.id).first()
        if not existing_app:
            match = calculate_skill_match(
                student.student_profile.skills_list if student.student_profile else [],
                job.required_skills_list,
            )
            application = Application(
                job_id=job.id,
                student_id=student.id,
                cover_letter=app_data["cover_letter"],
                status=app_data["status"],
                match_score=match["match_percentage"],
                recruiter_notes=app_data["recruiter_notes"],
            )
            db.session.add(application)
            created["applications"] += 1

    # 6. Demo Notifications (only seed if user currently has zero notifications)
    aarav = student_users["aarav.sharma@student.smarthire.demo"]
    if aarav.notifications.count() == 0:
        db.session.add(
            Notification(
                user_id=aarav.id,
                title="Application Shortlisted!",
                message="Your application for Junior Python & Flask Developer at TechNova Solutions has been shortlisted.",
                category="application",
                link_url="/student/applications",
                is_read=False,
            )
        )
        db.session.add(
            Notification(
                user_id=aarav.id,
                title="Complete Your Resume",
                message="Upload a PDF resume in Resume Management so recruiters can download your CV.",
                category="system",
                link_url="/student/resume",
                is_read=False,
            )
        )
        created["notifications"] += 2

    hr_technova = recruiter_users["hr@technova.smarthire.demo"]
    if hr_technova.notifications.count() == 0:
        db.session.add(
            Notification(
                user_id=hr_technova.id,
                title="New Applicant Received",
                message="Aarav Sharma applied for Software Engineering Intern (Web).",
                category="application",
                link_url="/recruiter/applicants",
                is_read=False,
            )
        )
        created["notifications"] += 1

    db.session.commit()
    return created
