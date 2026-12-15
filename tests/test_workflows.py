import io
from tests.conftest import extract_csrf_token, login_web


def test_student_profile_edit_and_resume_validation(client):
    login_web(client, "aarav.sharma@student.smarthire.demo", "Student@123")

    # Edit profile
    edit_page = client.get("/student/profile/edit")
    token = extract_csrf_token(edit_page.data)
    resp = client.post(
        "/student/profile/edit",
        data={
            "full_name": "Aarav Sharma",
            "headline": "Updated Backend Engineer",
            "phone": "+91-9999999999",
            "location": "Bengaluru, India",
            "bio": "Updated bio text",
            "skills": "Python, Flask, SQL, Docker",
            "degree[]": ["B.Tech CS"],
            "institution[]": ["NIT"],
            "year[]": ["2027"],
            "grade[]": ["8.8"],
            "csrf_token": token,
        },
        follow_redirects=True,
    )
    assert resp.status_code == 200
    assert b"Updated Backend Engineer" in resp.data
    assert b"Docker" in resp.data

    # Invalid fake PDF (wrong magic header) should be rejected with 400
    res_page = client.get("/student/resume")
    res_token = extract_csrf_token(res_page.data)
    bad_upload = client.post(
        "/student/resume",
        data={
            "csrf_token": res_token,
            "resume": (io.BytesIO(b"NOT_A_PDF_CONTENT"), "fake.pdf"),
        },
        content_type="multipart/form-data",
    )
    assert bad_upload.status_code == 400
    assert b"Invalid PDF file signature" in bad_upload.data

    # Non-PDF extension rejected by WTForms validator
    bad_ext = client.post(
        "/student/resume",
        data={
            "csrf_token": res_token,
            "resume": (io.BytesIO(b"hello"), "notes.txt"),
        },
        content_type="multipart/form-data",
    )
    assert b"Only PDF" in bad_ext.data

    # Valid PDF upload succeeds and can be downloaded
    good_pdf = b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog >>\nendobj\ntrailer\n<< /Root 1 0 R >>\n%%EOF"
    good_upload = client.post(
        "/student/resume",
        data={
            "csrf_token": res_token,
            "resume": (io.BytesIO(good_pdf), "aarav_cv.pdf"),
        },
        content_type="multipart/form-data",
        follow_redirects=True,
    )
    assert good_upload.status_code == 200
    assert b"Resume uploaded and validated successfully" in good_upload.data

    dl = client.get("/student/resume/download")
    assert dl.status_code == 200
    assert dl.data.startswith(b"%PDF-")


def test_job_search_apply_duplicate_prevention_and_recruiter_status_update(client, app):
    from app.models import Application, Job

    # 1. Student browses and filters jobs
    login_web(client, "aarav.sharma@student.smarthire.demo", "Student@123")
    filtered = client.get("/jobs?q=Data&job_type=Full-Time")
    assert filtered.status_code == 200
    assert b"Associate Data Analyst" in filtered.data

    with app.app_context():
        target_job = Job.query.filter_by(title="Associate Data Analyst").first()
        target_job_id = target_job.id

    # 2. Student applies for job
    detail = client.get(f"/jobs/{target_job_id}")
    token = extract_csrf_token(detail.data)
    apply_resp = client.post(
        f"/student/jobs/{target_job_id}/apply",
        data={"cover_letter": "Strong SQL and Python experience.", "csrf_token": token},
        follow_redirects=True,
    )
    assert apply_resp.status_code == 200
    assert b"Application submitted" in apply_resp.data

    # 3. Duplicate application is prevented
    dup_resp = client.post(
        f"/student/jobs/{target_job_id}/apply",
        data={"cover_letter": "Second attempt", "csrf_token": token},
        follow_redirects=True,
    )
    assert dup_resp.status_code == 200
    assert b"already applied" in dup_resp.data

    with app.app_context():
        assert Application.query.filter_by(job_id=target_job_id).count() >= 1
        aarav_app = (
            Application.query.join(Application.student)
            .filter(Application.job_id == target_job_id, Application.student.has(email="aarav.sharma@student.smarthire.demo"))
            .first()
        )
        aarav_app_id = aarav_app.id

    # 4. Other recruiter (TechNova) cannot view/manage CloudPeak's applicant
    client.post("/logout", data={"csrf_token": extract_csrf_token(dup_resp.data)})
    login_web(client, "hr@technova.smarthire.demo", "Recruiter@123")
    assert client.get(f"/recruiter/applications/{aarav_app_id}").status_code == 403

    # 5. Owning recruiter (CloudPeak) updates application status to shortlisted
    dash = client.get("/recruiter/dashboard")
    client.post("/logout", data={"csrf_token": extract_csrf_token(dash.data)})
    login_web(client, "talent@cloudpeak.smarthire.demo", "Recruiter@123")

    review_page = client.get(f"/recruiter/applications/{aarav_app_id}")
    assert review_page.status_code == 200
    rev_token = extract_csrf_token(review_page.data)
    update_resp = client.post(
        f"/recruiter/applications/{aarav_app_id}",
        data={
            "status": "shortlisted",
            "recruiter_notes": "Moving forward to interview stage.",
            "csrf_token": rev_token,
        },
        follow_redirects=True,
    )
    assert update_resp.status_code == 200
    assert b"Application status updated successfully" in update_resp.data
    assert b"Shortlisted" in update_resp.data


def test_seed_is_idempotent(app):
    from app.models import Job, User
    from app.services.seed import seed_database

    with app.app_context():
        user_count_before = User.query.count()
        job_count_before = Job.query.count()
        counts = seed_database()
        assert counts == {"users": 0, "jobs": 0, "applications": 0, "notifications": 0}
        assert User.query.count() == user_count_before
        assert Job.query.count() == job_count_before


def test_recruiter_job_crud_and_admin_user_deactivation(client, app):
    from app.models import Job

    # Recruiter creates, edits, closes, and deletes a job
    login_web(client, "hr@technova.smarthire.demo", "Recruiter@123")
    create_page = client.get("/recruiter/jobs/create")
    token = extract_csrf_token(create_page.data)
    resp = client.post(
        "/recruiter/jobs/create",
        data={
            "title": "QA Automation Intern",
            "job_type": "Internship",
            "experience_level": "Fresher / Entry Level",
            "location": "Bengaluru",
            "salary_range": "20,000 / month",
            "required_skills": "Python, Pytest, Git",
            "description": "Write automated pytest suites for Flask web applications and APIs.",
            "requirements": "Python basics and familiarity with HTTP.",
            "status": "open",
            "csrf_token": token,
        },
        follow_redirects=True,
    )
    assert resp.status_code == 200
    assert b"QA Automation Intern" in resp.data

    with app.app_context():
        job = Job.query.filter_by(title="QA Automation Intern").first()
        assert job is not None
        job_id = job.id

    edit_page = client.get(f"/recruiter/jobs/{job_id}/edit")
    edit_tok = extract_csrf_token(edit_page.data)
    edit_resp = client.post(
        f"/recruiter/jobs/{job_id}/edit",
        data={
            "title": "QA Automation Engineer",
            "job_type": "Full-Time",
            "experience_level": "0-1 Years",
            "location": "Remote",
            "salary_range": "5 - 7 LPA",
            "required_skills": "Python, Pytest",
            "description": "Updated description for QA Automation Engineer role in Python.",
            "requirements": "Pytest experience.",
            "status": "open",
            "csrf_token": edit_tok,
        },
        follow_redirects=True,
    )
    assert edit_resp.status_code == 200
    assert b"QA Automation Engineer" in edit_resp.data

    # Close and delete job
    jobs_page = client.get("/recruiter/jobs")
    tok = extract_csrf_token(jobs_page.data)
    client.post(f"/recruiter/jobs/{job_id}/toggle-status", data={"csrf_token": tok}, follow_redirects=True)
    client.post(f"/recruiter/jobs/{job_id}/delete", data={"csrf_token": tok}, follow_redirects=True)
    with app.app_context():
        assert Job.query.filter_by(id=job_id).first() is None

    # Admin deactivates student and verifies login blocked
    client.post("/logout", data={"csrf_token": tok})
    login_web(client, app.config["ADMIN_EMAIL"], app.config["ADMIN_PASSWORD"])
    stu_list = client.get("/admin/students")
    admin_tok = extract_csrf_token(stu_list.data)

    from app.models import User

    with app.app_context():
        rohan = User.query.filter_by(email="rohan.verma@student.smarthire.demo").first()
        rohan_id = rohan.id

    toggle = client.post(
        f"/admin/users/{rohan_id}/toggle-active",
        data={"csrf_token": admin_tok},
        follow_redirects=True,
    )
    assert toggle.status_code == 200
    assert b"deactivated" in toggle.data

    client.post("/logout", data={"csrf_token": extract_csrf_token(toggle.data)})
    blocked_login = login_web(client, "rohan.verma@student.smarthire.demo", "Student@123")
    assert b"deactivated" in blocked_login.data


def test_contact_form_and_404(client):
    contact_page = client.get("/contact")
    token = extract_csrf_token(contact_page.data)
    resp = client.post(
        "/contact",
        data={
            "name": "Jane Doe",
            "email": "jane@example.com",
            "subject": "Campus Placement Inquiry",
            "message": "Interested in onboarding our graduating batch onto SmartHire.",
            "csrf_token": token,
        },
        follow_redirects=True,
    )
    assert resp.status_code == 200
    assert b"Thank you for contacting SmartHire" in resp.data

    not_found = client.get("/nonexistent-page-xyz")
    assert not_found.status_code == 404
