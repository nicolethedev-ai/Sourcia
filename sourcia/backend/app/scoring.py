import re
import unicodedata
from datetime import date, timedelta
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas import JDExtraction

Status = Literal["scored", "unverified", "not_applicable"]
Gate = Literal["passed", "failed", "unknown"]

# ---- Chính sách chấm điểm (chỉnh ở đây) ----
WEIGHTS = {
    "technical": 0.35,
    "experience": 0.25,
    "domain": 0.10,
    "location": 0.15,
    "availability": 0.15,
}
KIND_WEIGHT = {"must_have": 3, "nice_to_have": 1, "unclear": 1}
# MUST_HAVE_CAP = 59.0
AVAILABILITY_SCORE = {
    "immediately": 100.0,
    "2_weeks": 85.0,
    "1_month": 60.0,
    "not_looking": 10.0,
}
OTHER_CITY_SCORE = 25.0
GAP_DAYS = 180
SHORT_ROLE_DAYS = 365
HOP_COUNT = 3
HOP_WINDOW_DAYS = 365 * 5
SENIOR_MIN_YEARS = 3.0
LOW_COVERAGE = 0.6


class CriterionScore(BaseModel):
    status: Status
    score: float | None = None
    evidence: list[str] = Field(default_factory=list)
    note: str = ""


class CandidateScore(BaseModel):
    candidate_id: str
    full_name: str
    total: float | None
    coverage: float
    gate: Gate
    must_have_missing: list[str]
    criteria: dict[str, CriterionScore]
    flags: list[str]


# ---- Tiện ích văn bản ----
def fold(text: str) -> str:
    """Chữ thường, bỏ dấu tiếng Việt, bỏ dấu câu. Dùng để so khớp."""
    text = unicodedata.normalize("NFD", text.replace("đ", "d").replace("Đ", "D"))
    text = "".join(ch for ch in text if unicodedata.category(ch) != "Mn")
    text = re.sub(r"[^\w\s]", " ", text)
    return re.sub(r"\s+", " ", text).strip().casefold()


def _contains_phrase(haystack: str, phrase: str) -> bool:
    if not phrase:
        return False
    return re.search(rf"(?<!\w){re.escape(phrase)}(?!\w)", haystack) is not None


def _fmt_exp(e: dict) -> str:
    end = "nay" if e["end_date"] is None else e["end_date"].isoformat()
    return f"{e['title']} @ {e['company']} ({e['start_date'].isoformat()} → {end})"


# ---- Kỹ năng ----
SKILL_GROUPS = {
    "llm": [
        "llm",
        "llms",
        "large language model",
        "large language models",
        "generative ai",
        "genai",
    ],
    "vector search": [
        "vector search",
        "vector database",
        "vector databases",
        "vector db",
        "semantic search",
    ],
    "aws": ["aws", "amazon web services"],
    "postgresql": ["postgresql", "postgres"],
    "ci cd": ["ci cd", "cicd", "continuous integration"],
    "kubernetes": ["kubernetes", "k8s"],
    "microservices": ["microservices", "microservice"],
    "ai ml": [
        "ai engineer",
        "ai engineering",
        "machine learning",
        "machine learning engineer",
        "ml",
        "ml engineer",
        "artificial intelligence",
    ],
}
# ALIAS_TO_CANON = {a: canon for canon, aliases in SKILL_GROUPS.items() for a in aliases}

# def _skill_names(skill: str) -> set[str]:
#     f = fold(skill)
#     canon = ALIAS_TO_CANON.get(f, f)
#     return {f, canon, *SKILL_GROUPS.get(canon, [])}

def _skill_names(skill: str) -> set[str]:
    """Tên của kỹ năng và mọi từ đồng nghĩa của nhóm mà nó thuộc về (khớp theo cụm từ)."""
    f = fold(skill)
    names = {f}
    for canon, aliases in SKILL_GROUPS.items():
        if any(_contains_phrase(f, a) for a in [canon, *aliases]):
            names.update([canon, *aliases])
    return names


def match_skills(requirement: str, candidate_skills: list[str]) -> list[str]:
    """Các kỹ năng của ứng viên khớp với một yêu cầu trong JD (khớp nguyên cụm từ)."""
    req = fold(requirement)
    if not req:
        return []
    matched = []
    for skill in candidate_skills:
        in_req = any(_contains_phrase(req, n) for n in _skill_names(skill))
        short_req_in_skill = len(req.split()) <= 3 and _contains_phrase(
            fold(skill), req
        )
        if in_req or short_req_in_skill:
            matched.append(skill)
    return matched


# ---- Thời gian làm việc ----
def merge_intervals(exps: list[dict], today: date) -> list[tuple[date, date]]:
    spans = sorted((e["start_date"], e["end_date"] or today) for e in exps)
    merged: list[tuple[date, date]] = []
    for start, end in spans:
        if end < start:
            continue
        if merged and start <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))
        else:
            merged.append((start, end))
    return merged


def total_years(merged: list[tuple[date, date]]) -> float:
    return sum((end - start).days for start, end in merged) / 365.25


# ---- Địa điểm ----
def canon_city(text: str) -> str | None:
    f = fold(text)
    if any(
        k in f for k in ("ho chi minh", "hcm", "sai gon", "saigon", "thu duc")
    ) or re.search(r"\bquan \d+\b", f):
        return "hcm"
    if "ha noi" in f or "hanoi" in f:
        return "hanoi"
    if "da nang" in f or "danang" in f:
        return "danang"
    return None


def _is_remote(text: str) -> bool:
    f = fold(text)
    return any(k in f for k in ("remote", "tu xa", "work from home", "wfh"))


# ---- Lĩnh vực ----
DOMAIN_GROUPS = {
    "fintech": ["tai chinh", "ngan hang", "banking", "payment", "thanh toan"],
    "thuong mai dien tu": ["e commerce", "ecommerce"],
    "logistics": ["van tai", "chuoi cung ung", "supply chain"],
    "y te": ["healthcare", "health care", "benh vien"],
    "giao duc": ["education", "edtech"],
}


def _domain_terms(domain: str) -> list[str]:
    f = fold(domain)
    for canon, aliases in DOMAIN_GROUPS.items():
        if any(_contains_phrase(f, a) for a in [canon, *aliases]):
            return [canon, *aliases]
    return [f]


# ---- Từng tiêu chí ----
def _score_technical(ex: JDExtraction, cand: dict) -> tuple[CriterionScore, list[str]]:
    if not ex.requirements:
        return CriterionScore(
            status="not_applicable", note="JD không nêu yêu cầu kỹ năng"
        ), []
    exps = cand.get("experiences", [])
    if not any(e["skills"] for e in exps):
        return CriterionScore(
            status="unverified", note="Hồ sơ chưa ghi kỹ năng nào"
        ), []
    total = covered = 0
    evidence: list[str] = []
    missing: list[str] = []
    for r in ex.requirements:
        w = KIND_WEIGHT[r.kind]
        total += w
        hits = [(s, e) for e in exps for s in match_skills(r.skill, [*e["skills"], e["title"]])]
        if hits:
            covered += w
            skill, e = hits[0]
            more = f" (+{len(hits) - 1} chỗ khác)" if len(hits) > 1 else ""
            evidence.append(f"[{r.kind}] {r.skill} ← {skill} · {_fmt_exp(e)}{more}")
        else:
            evidence.append(f"[{r.kind}] {r.skill} ← KHÔNG thấy trong hồ sơ")
            if r.kind == "must_have":
                missing.append(r.skill)
    return CriterionScore(
        status="scored",
        score=round(100 * covered / total, 1),
        evidence=evidence,
        note=f"Phủ {covered}/{total} điểm trọng số yêu cầu",
    ), missing


def _score_experience(
    ex: JDExtraction, merged: list, years: float | None, today: date
) -> CriterionScore:
    need = ex.min_years_experience
    if need is None:
        return CriterionScore(
            status="not_applicable", note="JD không nêu số năm kinh nghiệm tối thiểu"
        )
    if not merged:
        return CriterionScore(
            status="unverified", note="Hồ sơ chưa có lịch sử làm việc"
        )
    spans = [
        f"{s.isoformat()} → {'nay' if e == today else e.isoformat()}" for s, e in merged
    ]
    score = 100.0 if need <= 0 else round(min(1.0, years / need) * 100, 1)
    return CriterionScore(
        status="scored",
        score=score,
        evidence=[
            *spans,
            f"Tổng sau khi gộp phần trùng: {years:.1f} năm "
            f"(JD yêu cầu tối thiểu {need})",
        ],
    )


def _score_domain(ex: JDExtraction, cand: dict) -> CriterionScore:
    if not ex.domain:
        return CriterionScore(status="not_applicable", note="JD không nêu lĩnh vực")
    pieces = [("headline", cand.get("headline")), ("summary", cand.get("summary"))]
    for e in cand.get("experiences", []):
        pieces.append((f"{e['title']} @ {e['company']}", e.get("description")))
    pieces = [(label, text) for label, text in pieces if text]
    if not pieces:
        return CriterionScore(status="unverified", note="Hồ sơ chưa có văn bản mô tả")
    terms = _domain_terms(ex.domain)
    for label, text in pieces:
        folded = fold(text)
        if any(_contains_phrase(folded, t) for t in terms):
            return CriterionScore(
                status="scored", score=100.0, evidence=[f'{label}: "{text[:80]}"']
            )
    return CriterionScore(
        status="scored",
        score=0.0,
        note=f"Không thấy đề cập lĩnh vực '{ex.domain}' trong hồ sơ "
        "(có thể do hồ sơ chưa ghi)",
    )


def _score_location(ex: JDExtraction, cand: dict) -> CriterionScore:
    if not ex.locations:
        return CriterionScore(status="not_applicable", note="JD không nêu địa điểm")
    city = cand.get("location_city")
    if not city:
        return CriterionScore(status="unverified", note="Hồ sơ chưa ghi thành phố")
    remote_ok = any(_is_remote(loc) for loc in ex.locations)
    jd_cities = {
        canon_city(loc) or fold(loc) for loc in ex.locations if not _is_remote(loc)
    }
    mine = canon_city(city) or fold(city)
    if mine in jd_cities:
        return CriterionScore(
            status="scored",
            score=100.0,
            evidence=[f"Ứng viên ở {city}, trùng địa điểm JD"],
        )
    if remote_ok:
        return CriterionScore(
            status="scored",
            score=100.0,
            evidence=[f"Ứng viên ở {city}; JD cho phép làm từ xa"],
        )
    return CriterionScore(
        status="scored",
        score=OTHER_CITY_SCORE,
        evidence=[f"Ứng viên ở {city}; JD cần: {', '.join(ex.locations)}"],
    )


def _score_availability(cand: dict) -> CriterionScore:
    a = cand.get("availability") or "unknown"
    if a not in AVAILABILITY_SCORE:
        return CriterionScore(status="unverified", note="Chưa biết mức độ sẵn sàng")
    return CriterionScore(
        status="scored", score=AVAILABILITY_SCORE[a], evidence=[f"availability = {a}"]
    )


# ---- Cờ cảnh báo ----
def _build_flags(ex, cand, merged, years, tech, missing, coverage, today) -> list[str]:
    flags: list[str] = []
    exps = cand.get("experiences", [])
    has_must = any(r.kind == "must_have" for r in ex.requirements)

    if missing:
        # flags.append(
        #     f"Thiếu Must-have: {', '.join(missing)} "
        #     f"(tổng điểm bị giới hạn tối đa {MUST_HAVE_CAP:.0f})"
        # )
        flags.append(f"Thiếu Must-have: {', '.join(missing)}")
        
    elif has_must and tech.status == "unverified":
        flags.append("Chưa xác minh được Must-have (hồ sơ thiếu dữ liệu kỹ năng)")

    need = ex.min_years_experience
    if need is not None and years is not None and years < need:
        flags.append(f"Chưa đủ số năm tối thiểu: {years:.1f}/{need} năm")

    for (_, prev_end), (next_start, _) in zip(merged, merged[1:]):
        days = (next_start - prev_end).days
        if days > GAP_DAYS:
            flags.append(
                f"Khoảng trống {round(days / 30.4)} tháng ({prev_end} → {next_start})"
            )

    window_start = today - timedelta(days=HOP_WINDOW_DAYS)
    short = [
        e
        for e in exps
        if e["end_date"] is not None
        and e["end_date"] >= window_start
        and (e["end_date"] - e["start_date"]).days < SHORT_ROLE_DAYS
    ]
    if len(short) >= HOP_COUNT:
        flags.append(
            f"Có dấu hiệu nhảy việc: {len(short)} vị trí dưới 12 tháng "
            "trong 5 năm gần nhất"
        )

    titles = [cand.get("headline") or ""] + [e["title"] for e in exps]
    if (
        years is not None
        and years < SENIOR_MIN_YEARS
        and any("senior" in t.lower() for t in titles)
    ):
        flags.append(
            f"Chức danh có 'Senior' nhưng tổng kinh nghiệm chỉ {years:.1f} năm"
        )

    if coverage < LOW_COVERAGE:
        flags.append(
            f"Dữ liệu thiếu (độ tin cậy {coverage:.0%}): điểm chỉ mang tính tham khảo"
        )
    return flags


# ---- Hàm chính ----
def score_candidate(
    ex: JDExtraction, cand: dict, today: date | None = None, weights: dict | None = None
) -> CandidateScore:
    today = today or date.today()
    weights = weights or WEIGHTS
    exps = cand.get("experiences", [])
    merged = merge_intervals(exps, today)
    years = total_years(merged) if merged else None

    tech, missing = _score_technical(ex, cand)
    criteria = {
        "technical": tech,
        "experience": _score_experience(ex, merged, years, today),
        "domain": _score_domain(ex, cand),
        "location": _score_location(ex, cand),
        "availability": _score_availability(cand),
    }

    applicable = {
        k: w for k, w in weights.items() if criteria[k].status != "not_applicable"
    }
    scored = {k: w for k, w in applicable.items() if criteria[k].status == "scored"}
    coverage = sum(scored.values()) / sum(applicable.values()) if applicable else 0.0

    total = None
    if scored:
        total = round(sum(w * criteria[k].score for k, w in scored.items()) / sum(scored.values()), 1)
        # if missing:
        #     total = min(total, MUST_HAVE_CAP)
        total = round(total, 1)

    has_must = any(r.kind == "must_have" for r in ex.requirements)
    if missing:
        gate: Gate = "failed"
    elif has_must and tech.status == "unverified":
        gate = "unknown"
    else:
        gate = "passed"

    return CandidateScore(
        candidate_id=str(cand["id"]),
        full_name=cand["full_name"],
        total=total,
        coverage=round(coverage, 3),
        gate=gate,
        must_have_missing=missing,
        criteria=criteria,
        flags=_build_flags(ex, cand, merged, years, tech, missing, coverage, today),
    )

GATE_ORDER = {"passed": 0, "unknown": 1, "failed": 2}

# def rank_candidates(
#     ex: JDExtraction, candidates: list[dict], today: date | None = None
# ) -> list[CandidateScore]:
#     scores = [score_candidate(ex, c, today) for c in candidates]
#     return sorted(scores, key=lambda s: (s.total is None, -(s.total or 0.0)))

def rank_candidates(ex: JDExtraction, candidates: list[dict],
                    today: date | None = None) -> list[CandidateScore]:
    scores = [score_candidate(ex, c, today) for c in candidates]
    return sorted(scores, key=lambda s: (GATE_ORDER[s.gate], s.total is None,
                                         -(s.total or 0.0)))
