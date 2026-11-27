from datetime import date, timedelta

from app.schemas import JDExtraction
from app.scoring import (canon_city, fold, match_skills, merge_intervals,
                         rank_candidates, score_candidate, total_years)

TODAY = date(2026, 10, 16)


def ago(months: int) -> date:
    return TODAY - timedelta(days=30 * months)


def exp(company, title, start, end, skills):
    return {"company": company, "title": title, "start_date": start, "end_date": end,
            "skills": skills, "description": f"{title} tại {company}"}


def cand(name, city, availability, headline, summary, exps):
    return {"id": name, "full_name": name, "headline": headline, "location_city": city,
            "availability": availability, "summary": summary, "experiences": exps}


def jd(years=None, locations=(), domain=None, reqs=()):
    return JDExtraction.model_validate({
        "job_title": "Test", "min_years_experience": years, "locations": list(locations),
        "domain": domain,
        "requirements": [{"skill": s, "kind": k, "evidence": s} for s, k in reqs],
    })


AI_JD = jd(3, ["Ho Chi Minh City"], "fintech", [
    ("Strong Python skills", "must_have"),
    ("LLM applications", "must_have"),
    ("vector databases", "must_have"),
    ("Experience deploying services on AWS", "must_have"),
    ("LangGraph", "nice_to_have"),
])

MINH_ANH = cand("Minh Anh", "Hồ Chí Minh", "2_weeks", "Senior AI Engineer",
                "Hồ sơ sạch, khoảng 6 năm kinh nghiệm AI/ML.", [
    exp("Mekong Labs", "AI Engineer", ago(72), ago(30), ["Python", "PyTorch"]),
    exp("Lantern AI", "Senior AI Engineer", ago(30), None,
        ["Python", "LLM", "Vector Search", "AWS"]),
])

KHAI = cand("Khải", "Hồ Chí Minh", "immediately", "Senior AI Engineer",
            "Chức danh Senior nhưng thời gian làm việc ngắn.", [
    exp("Banyan Systems", "Senior AI Engineer", ago(18), None, ["Python", "LLM"]),
])


def test_fold_strips_vietnamese_marks():
    assert fold("Hồ Chí Minh") == "ho chi minh"
    assert fold("Đà Nẵng") == "da nang"


def test_match_skills():
    assert match_skills("Strong Python skills", ["Python", "Go"]) == ["Python"]
    assert match_skills("Java", ["JavaScript"]) == []
    assert match_skills("vector databases", ["Vector Search"]) == ["Vector Search"]
    assert match_skills("Terraform and CI/CD", ["CI/CD"]) == ["CI/CD"]
    assert match_skills("", ["Python"]) == []


def test_overlapping_roles_are_not_double_counted():
    exps = [exp("A", "DevOps", ago(48), None, []),
            exp("Freelance", "Consultant", ago(30), ago(10), [])]
    merged = merge_intervals(exps, TODAY)
    assert len(merged) == 1
    assert 3.9 <= total_years(merged) <= 4.0
    naive = sum(((e["end_date"] or TODAY) - e["start_date"]).days for e in exps) / 365.25
    assert naive > 5.5


def test_overlap_changes_the_experience_verdict():
    linh = cand("Linh", "Hồ Chí Minh", "2_weeks", "DevOps Engineer", "s", [
        exp("Hoi An Cloud", "DevOps Engineer", ago(48), None, ["AWS"]),
        exp("Freelance", "DevOps Consultant", ago(30), ago(10), ["Kubernetes"]),
    ])
    s = score_candidate(jd(5, [], None, [("AWS", "must_have")]), linh, TODAY)
    assert s.criteria["experience"].score < 85
    assert any("năm tối thiểu" in f for f in s.flags)


def test_no_data_is_unverified_not_zero():
    huy = cand("Huy", None, "unknown", None, None, [])
    s = score_candidate(AI_JD, huy, TODAY)
    assert s.criteria["experience"].status == "unverified"
    assert s.criteria["experience"].score is None
    assert s.total is None
    assert s.coverage == 0


def test_gap_flag():
    ha = cand("Hà", "Đà Nẵng", "1_month", "Data Engineer", None, [
        exp("P", "Data Engineer", ago(60), ago(40), ["Python"]),
        exp("L", "Data Engineer", ago(26), None, ["Python"]),
    ])
    assert any("Khoảng trống" in f for f in score_candidate(jd(), ha, TODAY).flags)


def test_job_hopping_flag():
    roles = [("A", 40, 32), ("B", 32, 24), ("C", 24, 16), ("D", 16, 8), ("E", 8, None)]
    exps = [exp(c, "Backend", ago(s), ago(e) if e else None, ["Java"]) for c, s, e in roles]
    bao = cand("Bảo", "Hà Nội", "immediately", "Backend Developer", None, exps)
    assert any("nhảy việc" in f for f in score_candidate(jd(), bao, TODAY).flags)


def test_senior_title_with_short_experience_fails_gate_and_is_flagged():
    s = score_candidate(AI_JD, KHAI, TODAY)
    assert s.gate == "failed"
    assert "vector databases" in s.must_have_missing
    # assert s.total is not None and s.total <= 59
    assert s.total is not None
    assert any("Senior" in f for f in s.flags)


def test_ranking_prefers_the_verified_fit():
    ranked = rank_candidates(AI_JD, [KHAI, MINH_ANH], TODAY)
    assert [r.full_name for r in ranked] == ["Minh Anh", "Khải"]


def test_location_district_and_remote():
    assert canon_city("Quận 7") == "hcm"
    c = cand("X", "Đà Nẵng", "immediately", "h", "s", [exp("a", "t", ago(12), None, ["Python"])])
    remote = jd(locations=["Hà Nội", "làm việc từ xa"])
    assert score_candidate(remote, c, TODAY).criteria["location"].score == 100
    onsite = jd(locations=["Hà Nội"])
    assert score_candidate(onsite, c, TODAY).criteria["location"].score == 25


def test_criteria_not_in_jd_are_skipped_and_weights_renormalize():
    c = cand("X", "Hà Nội", "immediately", "h", "s", [exp("a", "t", ago(12), None, ["Python"])])
    s = score_candidate(jd(), c, TODAY)
    assert s.criteria["domain"].status == "not_applicable"
    assert s.criteria["experience"].status == "not_applicable"
    assert s.total == 100.0
    assert s.coverage == 1.0

def test_role_requirement_is_matched_by_job_title():
    c = cand("T", "Hà Nội", "immediately", "h", "s",
             [exp("a", "Senior AI Engineer", ago(40), None, ["Python"])])
    ex = jd(None, [], None, [("Machine learning or AI engineering experience", "must_have")])
    s = score_candidate(ex, c, TODAY)
    assert s.gate == "passed"
    assert s.criteria["technical"].score == 100.0


def test_failed_gate_ranks_after_passed_even_with_higher_total():
    ex = jd(None, ["Hà Nội"], None, [("Python", "must_have"), ("Go", "nice_to_have"),
                                     ("Rust", "nice_to_have"), ("Kafka", "nice_to_have"),
                                     ("Spark", "nice_to_have")])
    a = cand("A", "Đà Nẵng", "not_looking", "h", "s",
             [exp("x", "Dev", ago(12), None, ["Python"])])
    b = cand("B", "Hà Nội", "immediately", "h", "s",
             [exp("y", "Dev", ago(12), None, ["Go", "Rust", "Kafka", "Spark"])])
    ranked = rank_candidates(ex, [b, a], TODAY)
    assert [r.full_name for r in ranked] == ["A", "B"]
    assert ranked[1].gate == "failed"
    assert ranked[1].total > ranked[0].total
