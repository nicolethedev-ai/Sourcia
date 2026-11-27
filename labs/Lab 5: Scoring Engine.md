# Lab 5: Bộ chấm điểm 5 tiêu chí có bằng chứng

**Dự án:** Sourcia
**Thời gian:** khoảng 3-4 giờ (đây là lab quan trọng nhất của dự án, đừng vội)
**Chi phí:**
- Bộ chấm điểm là Python thuần, không gọi AI: **[MIỄN PHÍ]**.
- Lưu 5 kết quả trích xuất JD bằng Bedrock (chạy một lần): **[TỐN TIỀN NHẸ]**.
- Chế độ tùy chọn `--retrieve` cần OpenSearch đang chạy và gọi Bedrock tạo embedding: **[TỐN TIỀN NHẸ]**.

**Học được:** thiết kế chấm điểm có thể giải thích được, gộp khoảng thời gian chồng lấn, phân biệt "điểm thấp" với "chưa xác minh", đo độ tin cậy của điểm, viết test cho các quy tắc

> **Quy ước chi phí:** **[MIỄN PHÍ]** / **[TỐN TIỀN NHẸ]** / **[TỐN TIỀN THEO GIỜ]**. Chi tiết xem `cost-control-and-pause-guide.md`.

---

## Mục tiêu

Sau lab này bạn có:

- [ ] Hàm `score_candidate()` chấm 5 tiêu chí (Technical Skills, Experience, Domain, Location, Availability) trên thang 0-100
- [ ] Mỗi điểm kèm **bằng chứng** từ hồ sơ; thiếu dữ liệu thì trả `unverified`, không đoán, không ghi 0
- [ ] Số năm kinh nghiệm tính từ ngày tháng thật, **gộp phần chồng lấn**
- [ ] Cờ cảnh báo: khoảng trống công việc, nhảy việc, chức danh Senior nhưng ít năm, thiếu Must-have
- [ ] Chỉ số **độ tin cậy (coverage)** cho tổng điểm
- [ ] Bảng `scores` trong Postgres và 2 endpoint chấm điểm / xem xếp hạng
- [ ] Bộ test mô tả từng quy tắc bằng các ứng viên "khó" đã chuẩn bị ở Lab 3

## Vì sao làm lab này (và vì sao không dùng AI để chấm)

Đây là lab giải quyết đúng vấn đề đã nêu ngay từ đầu: AI đoán "likely 5+ years" chỉ vì chức danh là "Senior".

Bộ chấm điểm ở đây **xác định (deterministic) và không dùng LLM**. Lý do:

| Tiêu chí | Chấm bằng quy tắc | Chấm bằng LLM |
|---|---|---|
| Giải thích được | Từng điểm truy ngược được về dòng dữ liệu | Khó, mô hình có thể "nghe có lý" nhưng sai |
| Lặp lại được | Cùng đầu vào, cùng điểm | Có thể lệch giữa các lần chạy |
| Test được | Viết test như code thường | Rất khó |
| Chi phí | 0 đồng, chạy trong mili giây | Tốn token, tốn thời gian |
| Dễ sửa chính sách | Đổi một hằng số | Phải thử prompt |

LLM vẫn có chỗ dùng sau này (ví dụ nhận ra hai kỹ năng là đồng nghĩa), nhưng ngay cả khi đó kết quả cũng phải đi qua lớp kiểm tra bằng chứng như ở Lab 2.

## Khái niệm cần biết

| Thuật ngữ | Hiểu đơn giản |
|---|---|
| **Gộp khoảng thời gian (interval merging)** | Hai công việc trùng thời gian chỉ được tính một lần. Làm toàn thời gian 4 năm và freelance 20 tháng nằm gọn trong đó thì tổng vẫn là 4 năm, không phải 5,6 năm. |
| **Trạng thái tiêu chí** | `scored` (đã chấm từ dữ liệu có sẵn), `unverified` (không đủ dữ liệu để kết luận), `not_applicable` (JD không yêu cầu tiêu chí này). |
| **Coverage (độ tin cậy)** | Tỷ lệ trọng số của các tiêu chí đã chấm được trên tổng trọng số các tiêu chí áp dụng. Thấp nghĩa là điểm dựa trên ít dữ liệu. |
| **Gate (cổng Must-have)** | `passed` (đủ Must-have), `failed` (thiếu ít nhất một Must-have), `unknown` (hồ sơ thiếu dữ liệu nên chưa kết luận được). |
| **Cờ (flag)** | Cảnh báo để TA quyết định. Cờ **không** tự trừ điểm, để mọi việc minh bạch. |

---

## Bước 1: Chốt quy tắc chấm điểm

Đây là **quyết định sản phẩm**, không phải chân lý. Số liệu dưới đây là điểm khởi đầu hợp lý, cần chỉnh cùng TA thật khi có cơ hội. Mỗi quy tắc nằm trong một hằng số ở đầu file code để dễ đổi.

### Trọng số các tiêu chí

| Tiêu chí | Trọng số | Nguồn dữ liệu |
|---|---|---|
| Technical Skills | 0,35 | Kỹ năng ghi trong từng vị trí làm việc |
| Experience | 0,25 | Số năm tính từ ngày bắt đầu/kết thúc, đã gộp phần trùng |
| Location | 0,15 | Thành phố của ứng viên so với địa điểm trong JD |
| Availability | 0,15 | Mức sẵn sàng đi làm |
| Domain | 0,10 | Lĩnh vực xuất hiện trong hồ sơ |

### Các quy tắc chi tiết

| Chủ đề | Quy tắc |
|---|---|
| Kỹ năng | Mỗi yêu cầu có trọng số: Must-have = 3, Nice-to-have = 1, chưa rõ = 1. Điểm = tổng trọng số yêu cầu đã phủ / tổng trọng số. |
| Thiếu Must-have | Tổng điểm bị **giới hạn tối đa 59** và gate = `failed`. |
| Số năm | Đủ hoặc vượt mức tối thiểu của JD = 100. Thiếu thì tỷ lệ thuận (ví dụ có 3 trên 5 năm = 60). JD không nêu số năm thì tiêu chí `not_applicable`. |
| Địa điểm | Cùng thành phố = 100. JD cho phép làm từ xa = 100. Khác thành phố = 25. Hồ sơ không ghi thành phố = `unverified`. |
| Sẵn sàng | `immediately` 100, `2_weeks` 85, `1_month` 60, `not_looking` 10, `unknown` = `unverified`. |
| Lĩnh vực | Thấy từ khóa lĩnh vực trong hồ sơ = 100. Hồ sơ có chữ nhưng không thấy = 0. Hồ sơ không có chữ nào = `unverified`. JD không nêu = `not_applicable`. |
| Tổng điểm | Trung bình có trọng số **chỉ trên các tiêu chí `scored`**. `unverified` và `not_applicable` không bị tính là 0. |
| Cờ khoảng trống | Giữa hai giai đoạn làm việc liên tiếp cách nhau hơn 180 ngày. |
| Cờ nhảy việc | Từ 3 vị trí đã kết thúc, mỗi vị trí dưới 12 tháng, trong 5 năm gần nhất. |
| Cờ chức danh | Chức danh có "Senior" nhưng tổng kinh nghiệm dưới 3 năm. |
| Cờ dữ liệu thiếu | Coverage dưới 60%. |

**Điểm đáng nói khi phỏng vấn:** "unverified" khác "0". Nếu hồ sơ thiếu dữ liệu mà ta ghi 0 thì ta đang phạt người đó vì hệ thống không biết, và đó là một dạng thiên lệch vô hình. Thay vào đó ta tách rõ "thấp" và "chưa biết", và báo độ tin cậy.

## Bước 2: Chuẩn bị 5 JD và lưu kết quả trích xuất

Bạn đã có `jd_01`, `jd_02`, `jd_03` từ Lab 2. Thêm hai JD để thử số năm kinh nghiệm và phần chồng lấn.

**`data/jds/jd_04.txt`:**

```
DevOps Engineer - Ho Chi Minh City

Requirements:
- At least 3 years of DevOps experience.
- Strong AWS and Terraform skills.

Nice to have:
- Kubernetes experience.

Location: Ho Chi Minh City.
```

**`data/jds/jd_05.txt`:**

```
Senior DevOps Engineer - Ho Chi Minh City

Requirements:
- At least 5 years of DevOps experience.
- Strong AWS and Terraform skills.

Nice to have:
- Kubernetes experience.

Location: Ho Chi Minh City.
```

Tạo script lưu kết quả trích xuất ra file để các lần sau chạy **offline và miễn phí**.

`backend/scripts/save_extraction.py`:

```python
import sys
from pathlib import Path

from app.extraction import extract_jd


def main():
    src, out = Path(sys.argv[1]), Path(sys.argv[2])
    result = extract_jd(src.read_text(encoding="utf-8"))
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(result.extraction.model_dump_json(indent=2, ensure_ascii=False),
                   encoding="utf-8")
    print(f"Đã lưu {out}  (token vào/ra: {result.input_tokens}/{result.output_tokens})")


if __name__ == "__main__":
    main()
```

Chạy một lần (5 lần gọi Bedrock, **[TỐN TIỀN NHẸ]**; nhớ đăng nhập SSO và đặt biến môi trường như Lab 2):

```bash
cd backend
for n in 01 02 03 04 05; do
  python -m scripts.save_extraction ../data/jds/jd_$n.txt ../data/extractions/jd_$n.json
done
```

Mở từng file JSON và kiểm tra bằng mắt: số năm, địa điểm, phân loại Must-have/Nice-to-have có đúng không. Nếu model trích sai thì sửa tay trong file JSON (đó chính là việc "người dùng xác nhận yêu cầu" sẽ làm ở Lab 6).

## Bước 3: Bảng `scores` (migration 002)

`db/migrations/002_scores.sql`:

```sql
CREATE TABLE scores (
    job_id            uuid         NOT NULL REFERENCES jobs (id) ON DELETE CASCADE,
    candidate_id      uuid         NOT NULL REFERENCES candidates (id) ON DELETE CASCADE,
    total             numeric(5,1),
    coverage          numeric(4,3) NOT NULL,
    gate              text         NOT NULL CHECK (gate IN ('passed', 'failed', 'unknown')),
    criteria          jsonb        NOT NULL,
    flags             jsonb        NOT NULL DEFAULT '[]'::jsonb,
    must_have_missing jsonb        NOT NULL DEFAULT '[]'::jsonb,
    created_at        timestamptz  NOT NULL DEFAULT now(),
    PRIMARY KEY (job_id, candidate_id)
);

CREATE INDEX idx_scores_job_total ON scores (job_id, total DESC NULLS LAST);
```

```bash
python -m scripts.migrate
```

`total` cho phép NULL, vì ứng viên không đủ dữ liệu để chấm tiêu chí nào thì **không có tổng điểm** chứ không phải 0 điểm.

## Bước 4: Viết bộ chấm điểm

Tạo `backend/app/scoring.py`. File dài nhưng chia thành các hàm nhỏ, mỗi hàm một quy tắc.

```python
import re
import unicodedata
from datetime import date, timedelta
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas import JDExtraction

Status = Literal["scored", "unverified", "not_applicable"]
Gate = Literal["passed", "failed", "unknown"]

# ---- Chính sách chấm điểm (chỉnh ở đây) ----
WEIGHTS = {"technical": 0.35, "experience": 0.25, "domain": 0.10,
           "location": 0.15, "availability": 0.15}
KIND_WEIGHT = {"must_have": 3, "nice_to_have": 1, "unclear": 1}
MUST_HAVE_CAP = 59.0
AVAILABILITY_SCORE = {"immediately": 100.0, "2_weeks": 85.0, "1_month": 60.0, "not_looking": 10.0}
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
    "llm": ["llm", "llms", "large language model", "large language models",
            "generative ai", "genai"],
    "vector search": ["vector search", "vector database", "vector databases",
                      "vector db", "semantic search"],
    "aws": ["aws", "amazon web services"],
    "postgresql": ["postgresql", "postgres"],
    "ci cd": ["ci cd", "cicd", "continuous integration"],
    "kubernetes": ["kubernetes", "k8s"],
    "microservices": ["microservices", "microservice"],
    "machine learning": ["machine learning", "ml"],
}
ALIAS_TO_CANON = {a: canon for canon, aliases in SKILL_GROUPS.items() for a in aliases}


def _skill_names(skill: str) -> set[str]:
    f = fold(skill)
    canon = ALIAS_TO_CANON.get(f, f)
    return {f, canon, *SKILL_GROUPS.get(canon, [])}


def match_skills(requirement: str, candidate_skills: list[str]) -> list[str]:
    """Các kỹ năng của ứng viên khớp với một yêu cầu trong JD (khớp nguyên cụm từ)."""
    req = fold(requirement)
    if not req:
        return []
    matched = []
    for skill in candidate_skills:
        in_req = any(_contains_phrase(req, n) for n in _skill_names(skill))
        short_req_in_skill = len(req.split()) <= 3 and _contains_phrase(fold(skill), req)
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
    if (any(k in f for k in ("ho chi minh", "hcm", "sai gon", "saigon", "thu duc"))
            or re.search(r"\bquan \d+\b", f)):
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
        return CriterionScore(status="not_applicable", note="JD không nêu yêu cầu kỹ năng"), []
    exps = cand.get("experiences", [])
    if not any(e["skills"] for e in exps):
        return CriterionScore(status="unverified", note="Hồ sơ chưa ghi kỹ năng nào"), []
    total = covered = 0
    evidence: list[str] = []
    missing: list[str] = []
    for r in ex.requirements:
        w = KIND_WEIGHT[r.kind]
        total += w
        hits = [(s, e) for e in exps for s in match_skills(r.skill, e["skills"])]
        if hits:
            covered += w
            skill, e = hits[0]
            more = f" (+{len(hits) - 1} chỗ khác)" if len(hits) > 1 else ""
            evidence.append(f"[{r.kind}] {r.skill} ← {skill} · {_fmt_exp(e)}{more}")
        else:
            evidence.append(f"[{r.kind}] {r.skill} ← KHÔNG thấy trong hồ sơ")
            if r.kind == "must_have":
                missing.append(r.skill)
    return CriterionScore(status="scored", score=round(100 * covered / total, 1),
                          evidence=evidence,
                          note=f"Phủ {covered}/{total} điểm trọng số yêu cầu"), missing


def _score_experience(ex: JDExtraction, merged: list, years: float | None,
                      today: date) -> CriterionScore:
    need = ex.min_years_experience
    if need is None:
        return CriterionScore(status="not_applicable",
                              note="JD không nêu số năm kinh nghiệm tối thiểu")
    if not merged:
        return CriterionScore(status="unverified", note="Hồ sơ chưa có lịch sử làm việc")
    spans = [f"{s.isoformat()} → {'nay' if e == today else e.isoformat()}" for s, e in merged]
    score = 100.0 if need <= 0 else round(min(1.0, years / need) * 100, 1)
    return CriterionScore(
        status="scored", score=score,
        evidence=[*spans, f"Tổng sau khi gộp phần trùng: {years:.1f} năm "
                          f"(JD yêu cầu tối thiểu {need})"])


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
            return CriterionScore(status="scored", score=100.0,
                                  evidence=[f'{label}: "{text[:80]}"'])
    return CriterionScore(status="scored", score=0.0,
                          note=f"Không thấy đề cập lĩnh vực '{ex.domain}' trong hồ sơ "
                               "(có thể do hồ sơ chưa ghi)")


def _score_location(ex: JDExtraction, cand: dict) -> CriterionScore:
    if not ex.locations:
        return CriterionScore(status="not_applicable", note="JD không nêu địa điểm")
    city = cand.get("location_city")
    if not city:
        return CriterionScore(status="unverified", note="Hồ sơ chưa ghi thành phố")
    remote_ok = any(_is_remote(loc) for loc in ex.locations)
    jd_cities = {canon_city(loc) or fold(loc) for loc in ex.locations if not _is_remote(loc)}
    mine = canon_city(city) or fold(city)
    if mine in jd_cities:
        return CriterionScore(status="scored", score=100.0,
                              evidence=[f"Ứng viên ở {city}, trùng địa điểm JD"])
    if remote_ok:
        return CriterionScore(status="scored", score=100.0,
                              evidence=[f"Ứng viên ở {city}; JD cho phép làm từ xa"])
    return CriterionScore(status="scored", score=OTHER_CITY_SCORE,
                          evidence=[f"Ứng viên ở {city}; JD cần: {', '.join(ex.locations)}"])


def _score_availability(cand: dict) -> CriterionScore:
    a = cand.get("availability") or "unknown"
    if a not in AVAILABILITY_SCORE:
        return CriterionScore(status="unverified", note="Chưa biết mức độ sẵn sàng")
    return CriterionScore(status="scored", score=AVAILABILITY_SCORE[a],
                          evidence=[f"availability = {a}"])


# ---- Cờ cảnh báo ----
def _build_flags(ex, cand, merged, years, tech, missing, coverage, today) -> list[str]:
    flags: list[str] = []
    exps = cand.get("experiences", [])
    has_must = any(r.kind == "must_have" for r in ex.requirements)

    if missing:
        flags.append(f"Thiếu Must-have: {', '.join(missing)} "
                     f"(tổng điểm bị giới hạn tối đa {MUST_HAVE_CAP:.0f})")
    elif has_must and tech.status == "unverified":
        flags.append("Chưa xác minh được Must-have (hồ sơ thiếu dữ liệu kỹ năng)")

    need = ex.min_years_experience
    if need is not None and years is not None and years < need:
        flags.append(f"Chưa đủ số năm tối thiểu: {years:.1f}/{need} năm")

    for (_, prev_end), (next_start, _) in zip(merged, merged[1:]):
        days = (next_start - prev_end).days
        if days > GAP_DAYS:
            flags.append(f"Khoảng trống {round(days / 30.4)} tháng ({prev_end} → {next_start})")

    window_start = today - timedelta(days=HOP_WINDOW_DAYS)
    short = [e for e in exps
             if e["end_date"] is not None and e["end_date"] >= window_start
             and (e["end_date"] - e["start_date"]).days < SHORT_ROLE_DAYS]
    if len(short) >= HOP_COUNT:
        flags.append(f"Có dấu hiệu nhảy việc: {len(short)} vị trí dưới 12 tháng "
                     "trong 5 năm gần nhất")

    titles = [cand.get("headline") or ""] + [e["title"] for e in exps]
    if (years is not None and years < SENIOR_MIN_YEARS
            and any("senior" in t.lower() for t in titles)):
        flags.append(f"Chức danh có 'Senior' nhưng tổng kinh nghiệm chỉ {years:.1f} năm")

    if coverage < LOW_COVERAGE:
        flags.append(f"Dữ liệu thiếu (độ tin cậy {coverage:.0%}): điểm chỉ mang tính tham khảo")
    return flags


# ---- Hàm chính ----
def score_candidate(ex: JDExtraction, cand: dict, today: date | None = None,
                    weights: dict | None = None) -> CandidateScore:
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

    applicable = {k: w for k, w in weights.items() if criteria[k].status != "not_applicable"}
    scored = {k: w for k, w in applicable.items() if criteria[k].status == "scored"}
    coverage = sum(scored.values()) / sum(applicable.values()) if applicable else 0.0

    total = None
    if scored:
        total = sum(w * criteria[k].score for k, w in scored.items()) / sum(scored.values())
        if missing:
            total = min(total, MUST_HAVE_CAP)
        total = round(total, 1)

    has_must = any(r.kind == "must_have" for r in ex.requirements)
    if missing:
        gate: Gate = "failed"
    elif has_must and tech.status == "unverified":
        gate = "unknown"
    else:
        gate = "passed"

    return CandidateScore(
        candidate_id=str(cand["id"]), full_name=cand["full_name"], total=total,
        coverage=round(coverage, 3), gate=gate, must_have_missing=missing,
        criteria=criteria,
        flags=_build_flags(ex, cand, merged, years, tech, missing, coverage, today),
    )


def rank_candidates(ex: JDExtraction, candidates: list[dict],
                    today: date | None = None) -> list[CandidateScore]:
    scores = [score_candidate(ex, c, today) for c in candidates]
    return sorted(scores, key=lambda s: (s.total is None, -(s.total or 0.0)))
```

Những điểm đáng dừng lại đọc kỹ:

- **`merge_intervals`**: sắp xếp theo ngày bắt đầu, khoảng nào bắt đầu trước khi khoảng trước kết thúc thì gộp. Đây là thuật toán kinh điển, hay được hỏi khi phỏng vấn.
- **`total`** chỉ tính trên tiêu chí `scored`, và **`coverage`** nói lên điểm đó dựa trên bao nhiêu phần dữ liệu.
- **`today` là tham số**: để test cố định ngày và luôn cho kết quả giống nhau.
- **`match_skills` khớp nguyên cụm từ**: "Java" không khớp "JavaScript". Đây vẫn là cách khớp đơn giản; yêu cầu viết thành câu dài hoặc kỹ năng đồng nghĩa chưa có trong `SKILL_GROUPS` sẽ bị bỏ sót. Đó là giới hạn có chủ đích và nên được ghi vào README.

## Bước 5: Chạy thử trên dữ liệu thật

`backend/scripts/try_score.py`:

```python
import argparse
from pathlib import Path

from app import repo
from app.schemas import JDExtraction
from app.scoring import CandidateScore, rank_candidates


def show_row(rank: int, s: CandidateScore):
    total = f"{s.total:5.1f}" if s.total is not None else "  n/a"
    flag = s.flags[0] if s.flags else ""
    print(f"{rank:>2}. {total}  tin cậy {s.coverage:>4.0%}  gate={s.gate:<7} "
          f"{s.full_name:<24} {flag}")


def show_detail(s: CandidateScore):
    print(f"\n=== {s.full_name} (tổng {s.total}, tin cậy {s.coverage:.0%}, gate {s.gate}) ===")
    for name, c in s.criteria.items():
        score = f"{c.score:.0f}" if c.score is not None else "-"
        print(f"- {name:<12} [{c.status}] {score:>3}  {c.note}")
        for line in c.evidence:
            print(f"      · {line}")
    for f in s.flags:
        print(f"  CỜ: {f}")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("extraction", help="File JSON trích xuất, ví dụ ../data/extractions/jd_01.json")
    p.add_argument("--top", type=int, default=10)
    p.add_argument("--detail", type=int, default=3, help="In chi tiết N ứng viên đầu")
    p.add_argument("--name", help="In chi tiết ứng viên có tên chứa chuỗi này")
    p.add_argument("--retrieve", action="store_true",
                   help="Chỉ chấm ứng viên lấy từ vector search (cần OpenSearch và Bedrock)")
    args = p.parse_args()

    ex = JDExtraction.model_validate_json(Path(args.extraction).read_text(encoding="utf-8"))
    candidates = repo.all_candidates_full()

    if args.retrieve:
        from app.embeddings import embed_text
        from app.search_index import get_os_client, query_text_from_extraction, search_candidates
        vector, _ = embed_text(query_text_from_extraction(ex))
        ids = {h["candidate_id"] for h in search_candidates(get_os_client(), vector, k=50)}
        candidates = [c for c in candidates if str(c["id"]) in ids]
        print(f"(Truy xuất {len(candidates)} ứng viên từ vector search)\n")

    ranked = rank_candidates(ex, candidates)
    for i, s in enumerate(ranked[:args.top], 1):
        show_row(i, s)
    for s in ranked[:args.detail]:
        show_detail(s)
    if args.name:
        for s in ranked:
            if args.name.lower() in s.full_name.lower():
                show_detail(s)


if __name__ == "__main__":
    main()
```

Chạy (từ `backend/`, Postgres đang chạy):

```bash
python -m scripts.try_score ../data/extractions/jd_01.json
python -m scripts.try_score ../data/extractions/jd_01.json --detail 0 --name "Khải"
python -m scripts.try_score ../data/extractions/jd_01.json --detail 0 --name "Gia Huy"
```

> Cờ `--name` chỉ nhận một giá trị mỗi lần chạy, nên để xem nhiều người hãy chạy nhiều lần như trên. `--detail 0` tắt phần in chi tiết top đầu để chỉ thấy người bạn cần xem.

### Bảng đáp án gợi ý (để đối chiếu)

Kỳ vọng dưới đây đúng **nếu model trích xuất JD đúng** như Lab 2. Nếu kết quả khác, hãy kiểm tra file JSON trong `data/extractions/` trước khi nghi ngờ bộ chấm điểm.

| JD | Ứng viên cần xem | Điều phải thấy |
|---|---|---|
| 01 (AI Engineer, TP.HCM, từ 3 năm) | **Nguyễn Minh Anh** | Gần top; kỹ năng gần đủ (có thể thiếu LangGraph); khoảng 5,9 năm |
| 01 | **Vũ Đức Khải** | Dưới Minh Anh; gate `failed` vì thiếu vector database và AWS; cờ "chưa đủ số năm" và cờ "Senior nhưng chỉ 1,5 năm" |
| 01 | **Phạm Gia Huy** | `total = n/a`, độ tin cậy gần 0, mọi tiêu chí là `unverified`, **không** có điểm 0 |
| 02 (Data Engineer, Hà Nội hoặc từ xa, từ 2 năm) | **Lê Thu Hà** | Địa điểm 100 nhờ từ xa; cờ **khoảng trống 14 tháng** |
| 03 (Backend mơ hồ) | **Trần Quốc Bảo** | Tiêu chí Experience là `not_applicable` (JD không nêu số năm); cờ **nhảy việc**; địa điểm 25 nếu JD chỉ nêu Quận 7 và Đà Nẵng |
| 04 (DevOps, từ 3 năm) | **Hoàng Mai Linh** | Experience = 100, bằng chứng cho thấy khoảng đã gộp, khoảng 3,9 năm |
| 05 (DevOps, từ 5 năm) | **Hoàng Mai Linh** | Experience khoảng 79 và có cờ "chưa đủ số năm". Nếu cộng ngây thơ thì chị ấy đạt (5,6 năm), đây chính là lý do phải gộp khoảng trùng |

### Câu hỏi quan sát (ghi câu trả lời của bạn)

1. So sánh Hoàng Mai Linh ở JD 04 và JD 05. Điều gì thay đổi, và vì sao cộng ngây thơ sẽ cho kết luận sai ở JD 05?
2. Khải và Minh Anh khác nhau ở những tiêu chí nào? Vector search (Lab 4) có phân biệt được hai người này không?
3. Vì sao Phạm Gia Huy có tổng điểm `n/a` thay vì 0? Điều này công bằng hơn ở chỗ nào?
4. Ở JD 03, vì sao tiêu chí Experience là `not_applicable`? Điều gì sẽ sai nếu hệ thống tự gán "3 năm" cho JD này?
5. Có ai ở top 5 mà bạn thấy không hợp lý không? Nếu có, quy tắc nào cần chỉnh?

**Thử thách (tùy chọn):** thử chạy với `--retrieve` và so sánh danh sách có và không có vector search. Ứng viên nào mất đi? Phạm Gia Huy có xuất hiện không? Vì sao điều này là một vấn đề thiết kế cần quyết định?

## Bước 6: Viết test cho các quy tắc

Mỗi quy tắc có một test, dùng ứng viên dựng tay và ngày cố định, **không cần Postgres, OpenSearch hay AWS**.

`backend/tests/test_scoring.py`:

```python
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
    assert s.total is not None and s.total <= 59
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
```

Chạy:

```bash
python -m pytest -v
```

Toàn bộ test từ Lab 1 đến Lab 5 phải pass. Thử đổi `MUST_HAVE_CAP` hoặc `GAP_DAYS` và xem test nào đỏ: đó là cách test bảo vệ chính sách của bạn.

## Bước 7: Lưu điểm và thêm endpoint

Thêm vào `backend/app/repo.py` (import thêm `from app.scoring import CandidateScore` ở đầu file):

```python
def save_scores(job_id: str, scores: list[CandidateScore]) -> int:
    rows = [
        (job_id, s.candidate_id, s.total, s.coverage, s.gate,
         Jsonb({k: v.model_dump() for k, v in s.criteria.items()}),
         Jsonb(s.flags), Jsonb(s.must_have_missing))
        for s in scores
    ]
    with get_conn() as conn:
        conn.execute("DELETE FROM scores WHERE job_id = %s", (job_id,))
        with conn.cursor() as cur:
            cur.executemany(
                "INSERT INTO scores (job_id, candidate_id, total, coverage, gate, criteria, "
                "flags, must_have_missing) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)", rows)
    return len(rows)


def get_ranking(job_id: str, limit: int = 20) -> list[dict]:
    with get_conn() as conn:
        return conn.execute(
            "SELECT s.candidate_id, c.full_name, c.headline, s.total, s.coverage, s.gate, "
            "s.flags, s.criteria "
            "FROM scores s JOIN candidates c ON c.id = s.candidate_id "
            "WHERE s.job_id = %s ORDER BY s.total DESC NULLS LAST LIMIT %s",
            (job_id, limit),
        ).fetchall()
```

Thêm vào `backend/app/main.py` (import `JDExtraction` từ `app.schemas` và `rank_candidates` từ `app.scoring`):

```python
@app.post("/jobs/{job_id}/score")
def score_job(job_id: UUID):
    job = repo.get_job(str(job_id))
    if job is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy JD")
    if not job["extraction"]:
        raise HTTPException(status_code=409, detail="JD chưa có kết quả trích xuất")
    ex = JDExtraction.model_validate(job["extraction"])
    ranked = rank_candidates(ex, repo.all_candidates_full())
    repo.save_scores(str(job_id), ranked)
    return {"job_id": str(job_id), "scored": len(ranked)}


@app.get("/jobs/{job_id}/ranking")
def read_ranking(job_id: UUID, limit: int = Query(20, ge=1, le=100)):
    return repo.get_ranking(str(job_id), limit)
```

Hai điều cần nhớ về thiết kế hiện tại:

- Endpoint chấm **tất cả** ứng viên trong DB. Với 40 người thì ổn; với hàng chục nghìn người phải **truy xuất top-K bằng vector search trước rồi mới chấm** (đó là vai trò của chế độ `--retrieve`, và LangGraph ở Lab 6 sẽ nối hai bước này).
- Hiện chấm theo `extraction` gốc do AI trích xuất. Ở Lab 6, người dùng xác nhận/sửa yêu cầu trước, và hệ thống sẽ chấm theo bản đã xác nhận.

Test nhanh (tự bỏ qua nếu Postgres không chạy), thêm `backend/tests/test_scoring_api.py`:

```python
import pytest
from fastapi.testclient import TestClient

from app import repo
from app.db import get_conn
from app.main import app
from app.schemas import ExtractionResult, JDExtraction


def _db_available() -> bool:
    try:
        with get_conn():
            return True
    except Exception:
        return False


pytestmark = pytest.mark.skipif(not _db_available(), reason="Postgres local chưa chạy")
client = TestClient(app)


def test_score_and_read_ranking():
    ex = JDExtraction.model_validate({
        "job_title": "AI Engineer", "min_years_experience": 3, "locations": ["Ho Chi Minh City"],
        "requirements": [{"skill": "Python", "kind": "must_have", "evidence": "Python"}],
    })
    job_id = repo.save_job("JD thử nghiệm cho chấm điểm", ExtractionResult(extraction=ex))
    try:
        r = client.post(f"/jobs/{job_id}/score")
        assert r.status_code == 200
        assert r.json()["scored"] >= 40
        ranking = client.get(f"/jobs/{job_id}/ranking", params={"limit": 5}).json()
        assert len(ranking) == 5
        assert ranking[0]["total"] is not None
    finally:
        with get_conn() as conn:
            conn.execute("DELETE FROM jobs WHERE id = %s", (job_id,))
```

## Bước 8: Commit

```bash
cd ..
git checkout -b lab-05-scoring
git add .
git commit -m "Lab 5: deterministic 5-criteria scoring with evidence, coverage, flags"
```

---

## Ghi chú về scale và hướng phát triển (đọc để hiểu, chưa cần làm)

- **Hàm `score_candidate` là hàm thuần** (không đọc DB, không gọi mạng). Nhờ vậy ở Lab 8 nó chuyển sang Lambda `score_candidate` gần như nguyên vẹn, và chấm hàng loạt bằng nhiều Lambda chạy song song.
- **Chính sách nằm ở hằng số**, nên sau này có thể cho TA chỉnh trọng số theo từng JD (ví dụ "ưu tiên fintech" thì tăng trọng số Domain) mà không đổi thuật toán.
- **Lưu điểm kèm bằng chứng** nghĩa là TA bấm vào ứng viên là thấy lý do; đây là điểm khác biệt so với một công cụ chỉ trả về "điểm phù hợp 87%".
- **Cải tiến về sau:** tính năm kinh nghiệm **liên quan** (chỉ các vị trí dùng kỹ năng được yêu cầu) thay vì tổng mọi vị trí; khớp kỹ năng đồng nghĩa bằng embedding; mở rộng `SKILL_GROUPS`.
- **Rủi ro công bằng:** mọi quy tắc đều là lựa chọn có tác động đến con người (ví dụ cờ khoảng trống có thể bất lợi cho người nghỉ để chăm con hoặc chữa bệnh). Vì vậy cờ chỉ **hiển thị cho TA**, không tự trừ điểm, và quyết định cuối cùng luôn là của người.

## Checklist hoàn thành Lab 5

- [ ] Có 5 file `data/extractions/jd_0X.json` đã kiểm tra bằng mắt
- [ ] `python -m scripts.migrate` đã tạo bảng `scores`
- [ ] `try_score` chạy được trên JD 01 và bạn đã xem chi tiết Minh Anh, Khải, Phạm Gia Huy
- [ ] Hoàng Mai Linh cho kết quả khác nhau ở JD 04 và JD 05 đúng như bảng đáp án
- [ ] Phạm Gia Huy có `total = n/a`, không phải 0
- [ ] Trả lời 5 câu hỏi quan sát
- [ ] `python -m pytest -v` pass toàn bộ
- [ ] `POST /jobs/{id}/score` và `GET /jobs/{id}/ranking` hoạt động
- [ ] Đã commit trên nhánh `lab-05-scoring`

## Lỗi thường gặp

| Triệu chứng | Cách xử lý |
|---|---|
| `ValidationError` khi đọc file extraction | File JSON không đúng schema `JDExtraction`. Chạy lại `save_extraction` hoặc sửa tay cho đúng các trường. |
| `relation "scores" does not exist` | Chưa chạy `python -m scripts.migrate` sau khi thêm `002_scores.sql`. |
| Mọi ứng viên cùng một điểm | JD không có yêu cầu nào (extraction rỗng), nên chỉ còn Availability được chấm. Kiểm tra file extraction. |
| Technical luôn 0 dù ứng viên rõ ràng có kỹ năng | Yêu cầu viết bằng tên khác với kỹ năng trong hồ sơ. Thêm vào `SKILL_GROUPS`. |
| `KeyError: 'experiences'` | Bạn đang truyền ứng viên từ `list_candidates` (không có kinh nghiệm). Dùng `all_candidates_full`. |
| `total` là `None` ở hầu hết ứng viên | JD yêu cầu nhiều thứ mà hồ sơ không có dữ liệu (ví dụ nhiều JD chỉ có địa điểm). Xem `coverage` và trạng thái từng tiêu chí. |
| Test location/gap lệch ngày | Test dùng `TODAY` cố định; đừng thay bằng `date.today()` trong test. |
| `ModuleNotFoundError: scripts` | Chạy từ thư mục `backend/` bằng `python -m scripts.try_score ...`. |

## Câu hỏi tự kiểm tra

1. Vì sao bộ chấm điểm không dùng LLM?
2. `unverified`, `not_applicable` và điểm 0 khác nhau thế nào, và vì sao việc phân biệt chúng quan trọng?
3. Vì sao phải gộp khoảng thời gian chồng lấn trước khi tính số năm?
4. Coverage cho TA biết điều gì mà tổng điểm không cho biết?
5. Vì sao cờ cảnh báo không tự trừ điểm?

*(Đáp án: 1. Để giải thích được, lặp lại được, test được, miễn phí và dễ chỉnh chính sách. 2. `unverified` là chưa đủ dữ liệu để kết luận, `not_applicable` là JD không yêu cầu, 0 là đã xem và thấy không đạt; nhầm lẫn chúng sẽ phạt oan người thiếu dữ liệu. 3. Nếu không gộp, hai công việc trùng thời gian bị cộng hai lần và số năm bị thổi phồng. 4. Điểm dựa trên bao nhiêu phần dữ liệu thật, để biết có nên tin con số hay không. 5. Để mọi tác động lên điểm đều minh bạch và quyết định về con người thuộc về TA, tránh thiên lệch ngầm.)*

---

**Tiếp theo:** Lab 6, LangGraph và human-in-the-loop. Ta nối các bước thành một luồng: phân tích JD, **dừng chờ người dùng xác nhận**, truy xuất ứng viên, chấm điểm, trả kết quả.