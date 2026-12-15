def test_api_auth_jobs_applications_and_admin(client, app):
    # Unauthenticated request returns 401 JSON
    unauth = client.get("/api/v1/auth/me")
    assert unauth.status_code == 401
    assert unauth.get_json()["success"] is False

    # Public jobs list returns seeded open jobs
    jobs_resp = client.get("/api/v1/jobs?q=Python")
    assert jobs_resp.status_code == 200
    jobs_data = jobs_resp.get_json()
    assert jobs_data["success"] is True
    assert jobs_data["count"] >= 1

    # Recruiter login via API and create + update job
    rec_login = client.post(
        "/api/v1/auth/login",
        json={"email": "hr@technova.smarthire.demo", "password": "Recruiter@123"},
    )
    assert rec_login.status_code == 200
    assert rec_login.get_json()["user"]["role"] == "recruiter"

    create_job = client.post(
        "/api/v1/jobs",
        json={
            "title": "API Platform Engineer",
            "description": "Build and maintain RESTful APIs with Python, Flask, and SQLAlchemy.",
            "required_skills": ["Python", "Flask", "SQL"],
            "location": "Bengaluru",
            "job_type": "Full-Time",
            "experience_level": "0-1 Years",
        },
    )
    assert create_job.status_code == 201
    new_job_id = create_job.get_json()["job"]["id"]

    # Update profile via API
    upd_prof = client.patch("/api/v1/profile", json={"company_tagline": "API-first engineering"})
    assert upd_prof.status_code == 200
    assert upd_prof.get_json()["profile"]["company_tagline"] == "API-first engineering"

    # Logout recruiter and login student
    client.post("/api/v1/auth/logout")
    stu_login = client.post(
        "/api/v1/auth/login",
        json={"email": "aarav.sharma@student.smarthire.demo", "password": "Student@123"},
    )
    assert stu_login.status_code == 200

    # Student sees skill match on job detail
    job_detail = client.get(f"/api/v1/jobs/{new_job_id}")
    assert job_detail.status_code == 200
    assert job_detail.get_json()["job"]["skill_match"]["match_percentage"] == 100

    # Student applies via API
    apply_resp = client.post(
        f"/api/v1/jobs/{new_job_id}/apply",
        json={"cover_letter": "Applying via REST API."},
    )
    assert apply_resp.status_code == 201
    app_id = apply_resp.get_json()["application"]["id"]

    # Duplicate apply returns 409
    dup_apply = client.post(f"/api/v1/jobs/{new_job_id}/apply", json={})
    assert dup_apply.status_code == 409

    # Student forbidden from admin stats
    assert client.get("/api/v1/admin/stats").status_code == 403

    # Recruiter updates application status via API
    client.post("/api/v1/auth/logout")
    client.post(
        "/api/v1/auth/login",
        json={"email": "hr@technova.smarthire.demo", "password": "Recruiter@123"},
    )
    patch_status = client.patch(
        f"/api/v1/applications/{app_id}/status",
        json={"status": "shortlisted", "recruiter_notes": "Shortlisted via API"},
    )
    assert patch_status.status_code == 200
    assert patch_status.get_json()["application"]["status"] == "shortlisted"

    # Admin checks stats via API
    client.post("/api/v1/auth/logout")
    client.post(
        "/api/v1/auth/login",
        json={"email": app.config["ADMIN_EMAIL"], "password": app.config["ADMIN_PASSWORD"]},
    )
    stats_resp = client.get("/api/v1/admin/stats")
    assert stats_resp.status_code == 200
    assert stats_resp.get_json()["stats"]["total_jobs"] >= 7
