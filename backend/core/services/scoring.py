"""Deterministic job-match scoring out of 100.

must-have skills 45, preferred skills 15, experience 20,
education 10, projects/keywords 10. Related skills earn half credit.
"""
from .skills import normalize_skill, related_skills

WEIGHTS = {"must_have_skills": 45, "preferred_skills": 15, "experience": 20, "education": 10, "projects_keywords": 10}

EDUCATION_LEVELS = [
    (4, ["phd", "doctorate", "doctoral"]),
    (3, ["master", "ms ", "m.s", "msc", "mba", "mphil"]),
    (2, ["bachelor", "bs ", "b.s", "bsc", "bba", "undergraduate", "degree"]),
    (1, ["diploma", "intermediate", "associate", "college"]),
]


def _education_level(texts):
    joined = " ".join(texts or []).lower()
    for level, keywords in EDUCATION_LEVELS:
        if any(k in joined for k in keywords):
            return level
    return 0


def _skill_component(required, candidate_skills, weight):
    """Return (points, matched, partial, missing)."""
    required_norm = [normalize_skill(s) for s in (required or []) if str(s).strip()]
    if not required_norm:
        return float(weight), [], [], []
    candidate_set = {normalize_skill(s) for s in (candidate_skills or [])}
    matched, partial, missing, credit = [], [], [], 0.0
    for skill in required_norm:
        if skill in candidate_set:
            matched.append(skill)
            credit += 1.0
        elif any(rel in candidate_set for rel in related_skills(skill)):
            partial.append(skill)
            credit += 0.5
        else:
            missing.append(skill)
    return round(weight * credit / len(required_norm), 2), matched, partial, missing


def score_candidate(job, profile):
    """job: Job model or dict-like with fields. profile: extracted profile dict."""
    get = (lambda k, d=None: job.get(k, d)) if isinstance(job, dict) else (lambda k, d=None: getattr(job, k, d))
    skills = profile.get("skills", [])

    must_pts, matched, partial, missing = _skill_component(get("must_have_skills", []), skills, WEIGHTS["must_have_skills"])
    pref_pts, pref_matched, pref_partial, pref_missing = _skill_component(get("preferred_skills", []), skills, WEIGHTS["preferred_skills"])

    min_years = float(get("min_experience_years", 0) or 0)
    years = float(profile.get("experience_years", 0) or 0)
    if min_years <= 0:
        experience_pts = float(WEIGHTS["experience"])
    else:
        experience_pts = round(WEIGHTS["experience"] * min(years / min_years, 1.0), 2)

    required_education = (get("education", "") or "").strip()
    if not required_education:
        education_pts = float(WEIGHTS["education"])
    else:
        required_level = _education_level([required_education])
        candidate_level = _education_level(profile.get("education", []))
        if required_level == 0:
            education_pts = 10.0 if candidate_level else 5.0
        elif candidate_level >= required_level:
            education_pts = 10.0
        elif candidate_level > 0:
            education_pts = 5.0
        else:
            education_pts = 0.0

    projects = profile.get("projects", []) or []
    project_text = " ".join(projects).lower()
    keywords = [normalize_skill(s) for s in (get("must_have_skills", []) or []) + (get("preferred_skills", []) or [])]
    keyword_hits = sum(1 for k in keywords if k and k in project_text)
    project_pts = round(min(10.0, min(len(projects), 4) * 1.5 + keyword_hits * 1.0), 2) if projects else 0.0

    breakdown = {
        "must_have_skills": {"points": must_pts, "max": WEIGHTS["must_have_skills"]},
        "preferred_skills": {"points": pref_pts, "max": WEIGHTS["preferred_skills"]},
        "experience": {"points": experience_pts, "max": WEIGHTS["experience"],
                       "candidate_years": years, "required_years": min_years},
        "education": {"points": education_pts, "max": WEIGHTS["education"]},
        "projects_keywords": {"points": project_pts, "max": WEIGHTS["projects_keywords"],
                              "project_count": len(projects), "keyword_hits": keyword_hits},
    }
    total = round(must_pts + pref_pts + experience_pts + education_pts + project_pts, 2)
    return {
        "score": total,
        "breakdown": breakdown,
        "matched_skills": matched + pref_matched,
        "partial_skills": partial + pref_partial,
        "missing_skills": missing + pref_missing,
    }
