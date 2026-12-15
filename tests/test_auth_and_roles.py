from tests.conftest import extract_csrf_token, login_web


def test_public_pages_load(client):
    for path in ("/", "/about", "/jobs", "/contact", "/login", "/register/student", "/register/recruiter"):
        resp = client.get(path)
        assert resp.status_code == 200, f"Expected 200 for {path}, got {resp.status_code}"


def test_student_registration_login_logout(client):
    reg_page = client.get("/register/student")
    token = extract_csrf_token(reg_page.data)
    resp = client.post(
        "/register/student",
        data={
            "full_name": "New Student",
            "email": "new.student@example.com",
            "location": "Chennai",
            "skills": "Python, SQL",
            "password": "StrongPassword123",
            "confirm_password": "StrongPassword123",
            "csrf_token": token,
        },
        follow_redirects=True,
    )
    assert resp.status_code == 200
    assert b"Welcome, New Student" in resp.data

    # Logout via POST with CSRF
    csrf_tok = extract_csrf_token(resp.data)
    out = client.post("/logout", data={"csrf_token": csrf_tok}, follow_redirects=True)
    assert out.status_code == 200
    assert b"signed out safely" in out.data

    # Protected page should redirect to login after logout
    dash = client.get("/student/dashboard", follow_redirects=False)
    assert dash.status_code == 302
    assert "/login" in dash.headers["Location"]


def test_recruiter_registration_and_role_restrictions(client):
    reg_page = client.get("/register/recruiter")
    token = extract_csrf_token(reg_page.data)
    resp = client.post(
        "/register/recruiter",
        data={
            "full_name": "Recruiter One",
            "email": "recruiter1@example.com",
            "company_name": "Acme Tech",
            "company_location": "Pune",
            "company_website": "https://acme.example.com",
            "password": "StrongPassword123",
            "confirm_password": "StrongPassword123",
            "csrf_token": token,
        },
        follow_redirects=True,
    )
    assert resp.status_code == 200
    assert b"Acme Tech" in resp.data

    # Recruiter cannot access student or admin routes
    assert client.get("/student/dashboard").status_code == 403
    assert client.get("/admin/dashboard").status_code == 403


def test_admin_login_and_rbac(client, app):
    # Student cannot access admin routes
    login_web(client, "aarav.sharma@student.smarthire.demo", "Student@123")
    assert client.get("/admin/dashboard").status_code == 403
    assert client.get("/recruiter/dashboard").status_code == 403

    # Logout and login as seeded admin
    dash = client.get("/student/dashboard")
    client.post("/logout", data={"csrf_token": extract_csrf_token(dash.data)})

    admin_resp = login_web(client, app.config["ADMIN_EMAIL"], app.config["ADMIN_PASSWORD"])
    assert admin_resp.status_code == 200
    assert b"Administrator Dashboard" in admin_resp.data
    assert client.get("/admin/students").status_code == 200
    assert client.get("/admin/recruiters").status_code == 200
    assert client.get("/admin/jobs").status_code == 200
    assert client.get("/admin/applications").status_code == 200
    assert client.get("/admin/analytics").status_code == 200
