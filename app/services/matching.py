"""Explainable rule-based skill-matching service for SmartHire.

This module intentionally uses transparent, deterministic string-normalization
and set-intersection rules rather than opaque machine-learning models so every
match percentage can be explained to students and recruiters.
"""

from __future__ import annotations

from typing import Iterable


def normalize_skill(skill: str) -> str:
    """Normalize a skill string by trimming and collapsing whitespace, lowercasing."""
    if not skill:
        return ""
    return " ".join(skill.strip().split()).lower()


def parse_skills(raw_skills: str | Iterable[str] | None) -> list[str]:
    """Parse comma-separated skills or an iterable into deduplicated display names."""
    if not raw_skills:
        return []

    if isinstance(raw_skills, str):
        items = raw_skills.split(",")
    else:
        items = list(raw_skills)

    seen: set[str] = set()
    cleaned: list[str] = []
    for item in items:
        if not isinstance(item, str):
            continue
        display = " ".join(item.strip().split())
        key = normalize_skill(display)
        if key and key not in seen:
            seen.add(key)
            cleaned.append(display)
    return cleaned


def calculate_skill_match(
    student_skills: str | Iterable[str] | None,
    job_required_skills: str | Iterable[str] | None,
) -> dict:
    """Calculate transparent skill match percentage and matched/missing skill lists.

    Formula:
        Match Percentage = (Number of Matched Required Skills / Total Required Skills) * 100
    """
    parsed_student = parse_skills(student_skills)
    parsed_required = parse_skills(job_required_skills)

    student_map = {normalize_skill(s): s for s in parsed_student}

    if not parsed_required:
        return {
            "has_requirements": False,
            "match_percentage": None,
            "matched_skills": [],
            "missing_skills": [],
            "matched_count": 0,
            "total_required": 0,
            "badge_class": "secondary",
            "explanation": "No specific required skills were listed for this position.",
        }

    matched_skills: list[str] = []
    missing_skills: list[str] = []

    for req in parsed_required:
        norm_req = normalize_skill(req)
        if norm_req in student_map:
            matched_skills.append(req)
        else:
            missing_skills.append(req)

    total_required = len(parsed_required)
    matched_count = len(matched_skills)
    percentage = round((matched_count / total_required) * 100, 1)
    if percentage.is_integer():
        percentage_display: int | float = int(percentage)
    else:
        percentage_display = percentage

    if percentage >= 75:
        badge_class = "success"
    elif percentage >= 45:
        badge_class = "primary"
    elif percentage > 0:
        badge_class = "warning"
    else:
        badge_class = "secondary"

    explanation = (
        f"You match {matched_count} of {total_required} required skill"
        f"{'s' if total_required != 1 else ''} ({percentage_display}%)."
    )

    return {
        "has_requirements": True,
        "match_percentage": percentage_display,
        "matched_skills": matched_skills,
        "missing_skills": missing_skills,
        "matched_count": matched_count,
        "total_required": total_required,
        "badge_class": badge_class,
        "explanation": explanation,
    }


def get_recommended_jobs_for_student(student_profile, jobs: Iterable, limit: int | None = None) -> list[dict]:
    """Rank open jobs for a student using rule-based skill match percentage."""
    student_skills = student_profile.skills_list if student_profile else []
    ranked: list[dict] = []

    for job in jobs:
        match = calculate_skill_match(student_skills, job.required_skills_list)
        ranked.append({"job": job, "match": match})

    ranked.sort(
        key=lambda item: (
            item["match"]["has_requirements"],
            item["match"]["match_percentage"] if item["match"]["match_percentage"] is not None else -1,
            item["match"]["matched_count"],
            item["job"].created_at.timestamp() if item["job"].created_at else 0,
        ),
        reverse=True,
    )

    if limit is not None:
        return ranked[:limit]
    return ranked
