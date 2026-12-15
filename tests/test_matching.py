from app.services.matching import (
    calculate_skill_match,
    get_recommended_jobs_for_student,
    normalize_skill,
    parse_skills,
)


def test_normalize_and_parse_skills():
    assert normalize_skill("  Python  ") == "python"
    assert normalize_skill("  REST   API ") == "rest api"
    parsed = parse_skills(" Python,  flask , python,  REST   API , ")
    assert parsed == ["Python", "flask", "REST API"]


def test_calculate_skill_match_partial_and_full():
    student = "  python ,  Flask, sql , git "
    job_req = "Python, FLASK, Docker, REST API"
    result = calculate_skill_match(student, job_req)

    assert result["has_requirements"] is True
    assert result["matched_count"] == 2
    assert result["total_required"] == 4
    assert result["match_percentage"] == 50
    assert result["matched_skills"] == ["Python", "FLASK"]
    assert result["missing_skills"] == ["Docker", "REST API"]


def test_calculate_skill_match_no_required_skills():
    result = calculate_skill_match("Python, SQL", "")
    assert result["has_requirements"] is False
    assert result["match_percentage"] is None
    assert result["matched_skills"] == []
    assert result["missing_skills"] == []


def test_recommended_jobs_ordering(app):
    from app.models import Job, User

    with app.app_context():
        student = User.query.filter_by(email="aarav.sharma@student.smarthire.demo").first()
        jobs = Job.query.filter_by(status="open").all()
        ranked = get_recommended_jobs_for_student(student.student_profile, jobs)
        assert len(ranked) == len(jobs)
        scores = [
            item["match"]["match_percentage"]
            for item in ranked
            if item["match"]["match_percentage"] is not None
        ]
        assert scores == sorted(scores, reverse=True)
