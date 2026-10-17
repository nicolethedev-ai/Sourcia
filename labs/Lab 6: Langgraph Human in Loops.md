# Lab 6: LangGraph và human-in-the-loop

**Dự án:** Sourcia
**Thời gian:** khoảng 3-4 giờ (gồm khoảng 30 phút vá lỗi Lab 5 ở Bước 0)
**Chi phí:**
- Chạy test: **[MIỄN PHÍ]**, toàn bộ dùng dữ liệu giả, không gọi AWS.
- Mỗi lần chạy thật cả luồng: **[TỐN TIỀN NHẸ]** (1 lần trích xuất JD và, nếu dùng vector search, 1 lần tạo embedding cho câu truy vấn). Đặt `RETRIEVAL_MODE=all` để bỏ qua embedding và OpenSearch.
- OpenSearch chỉ cần bật khi dùng `RETRIEVAL_MODE=vector` (RAM khoảng 1-2 GB, xem Lab 4).

**Học được:** dựng luồng nhiều bước bằng LangGraph, **dừng giữa chừng chờ người dùng xác nhận** (`interrupt`) rồi chạy tiếp, lưu trạng thái vào Postgres để API không giữ trạng thái trong bộ nhớ, viết test cho luồng mà không gọi AWS

> **Quy ước chi phí:** **[MIỄN PHÍ]** / **[TỐN TIỀN NHẸ]** / **[TỐN TIỀN THEO GIỜ]**. Chi tiết xem `cost-control-and-pause-guide.md`.

---

## Mục tiêu

Sau lab này bạn có:

- [ ] Bản vá cho bộ chấm điểm Lab 5 (xếp hạng không còn bị hòa 59,0, yêu cầu dạng "vai trò" được nhận diện)
- [ ] Đồ thị LangGraph: phân tích JD, **dừng chờ xác nhận**, lưu bản đã xác nhận, truy xuất ứng viên, chấm điểm
- [ ] Người dùng có thể **sửa yêu cầu** AI đề xuất trước khi tìm kiếm
- [ ] Trạng thái luồng lưu trong Postgres: tắt chương trình, mở lại vẫn tiếp tục được
- [ ] 3 endpoint: bắt đầu tìm kiếm, xem trạng thái, xác nhận
- [ ] Bộ test cho luồng (dùng checkpointer trong bộ nhớ và hàm giả)

---

## Bước 0: Vá lỗi của Lab 5

Kết quả chạy `try_score` của bạn cho thấy **hai lỗi thiết kế do mình**, không phải do bạn.

**Lỗi 1: giới hạn 59 điểm làm mọi người hòa nhau.** Top 10 đều là `59.0`, nên thứ tự thực chất chỉ là thứ tự bảng chữ cái. Giới hạn cứng xóa mất mọi khác biệt giữa những người thiếu Must-have.

**Lỗi 2: yêu cầu dạng "vai trò" không so khớp được với thẻ kỹ năng.** Yêu cầu "Machine learning or AI engineering experience" là một yêu cầu về loại vai trò, nhưng hồ sơ chỉ có thẻ kỹ năng (Python, LLM...). Vì thế **ngay cả Nguyễn Minh Anh**, người có đủ Python, LLM, Vector Search, AWS, cũng bị `failed` chỉ vì thiếu đúng yêu cầu này. Chức danh "AI Engineer" của chị ấy mới là bằng chứng.

Cách sửa:
1. Bỏ giới hạn 59. Điểm tổng giữ nguyên giá trị thật; **cổng Must-have thành khóa sắp xếp đầu tiên** (đủ Must-have xếp trước, chưa biết xếp giữa, thiếu xếp sau), trong mỗi nhóm xếp theo điểm.
2. Khi so khớp yêu cầu, xét thêm **chức danh** của từng vị trí làm việc, và nhận diện nhóm từ đồng nghĩa theo kiểu *chứa cụm từ* (ví dụ "Senior AI Engineer" chứa "ai engineer").

### 0.1 Sửa `backend/app/scoring.py`

**Xóa** dòng `MUST_HAVE_CAP = 59.0` và xóa dict `ALIAS_TO_CANON`.

**Thay** `SKILL_GROUPS` và `_skill_names` bằng:

```python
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
    "ai ml": ["ai engineer", "ai engineering", "machine learning",
              "machine learning engineer", "ml", "ml engineer", "artificial intelligence"],
}


def _skill_names(skill: str) -> set[str]:
    """Tên của kỹ năng và mọi từ đồng nghĩa của nhóm mà nó thuộc về (khớp theo cụm từ)."""
    f = fold(skill)
    names = {f}
    for canon, aliases in SKILL_GROUPS.items():
        if any(_contains_phrase(f, a) for a in [canon, *aliases]):
            names.update([canon, *aliases])
    return names
```

**Trong `_score_technical`**, đổi dòng tính `hits` để xét thêm chức danh:

```python
        hits = [(s, e) for e in exps
                for s in match_skills(r.skill, [*e["skills"], e["title"]])]
```

**Trong `_build_flags`**, bỏ phần nhắc giới hạn điểm:

```python
    if missing:
        flags.append(f"Thiếu Must-have: {', '.join(missing)}")
```

**Trong `score_candidate`**, bỏ hai dòng giới hạn, chỉ còn:

```python
    total = None
    if scored:
        total = round(sum(w * criteria[k].score for k, w in scored.items())
                      / sum(scored.values()), 1)
```

**Thay** `rank_candidates` bằng:

```python
GATE_ORDER = {"passed": 0, "unknown": 1, "failed": 2}


def rank_candidates(ex: JDExtraction, candidates: list[dict],
                    today: date | None = None) -> list[CandidateScore]:
    scores = [score_candidate(ex, c, today) for c in candidates]
    return sorted(scores, key=lambda s: (GATE_ORDER[s.gate], s.total is None,
                                         -(s.total or 0.0)))
```

Đây là **một chính sách sản phẩm**: thiếu Must-have thì xếp sau người đủ Must-have dù điểm tổng cao hơn. Nếu TA muốn mềm hơn (chỉ phạt điểm thay vì xếp sau), đây là chỗ để đổi.

**Trong `scripts/try_score.py`**, cắt bớt dòng cờ cho bảng dễ đọc: đổi `flag = s.flags[0] if s.flags else ""` thành

```python
    flag = (s.flags[0][:90] if s.flags else "")
```

### 0.2 Sửa test

Trong `tests/test_scoring.py`, ở `test_senior_title_with_short_experience_fails_gate_and_is_flagged`, **thay** dòng

```python
    assert s.total is not None and s.total <= 59
```

bằng

```python
    assert s.total is not None
```

**Thêm** hai test:

```python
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
```

Chạy `python -m pytest -v tests/test_scoring.py`, tất cả phải pass.

### 0.3 Chạy lại và kiểm tra

```bash
python -m scripts.try_score ../data/extractions/jd_01.json --detail 0 --name "Minh Anh"
```

Kỳ vọng (nếu file extraction của bạn giữ nguyên như lần trước): **Nguyễn Minh Anh** có gate `passed`, đứng trong nhóm đầu bảng; top 10 không còn toàn điểm 59,0; Vũ Đức Khải vẫn `failed` vì thiếu vector database và AWS, vẫn có cờ "Senior nhưng chỉ 1,5 năm". Nếu kết quả khác kỳ vọng, hãy xem chi tiết từng tiêu chí rồi gửi mình.

**Bài học cần nhớ:** yêu cầu AI trích ra là **câu mô tả**, không phải thẻ kỹ năng sạch ("Python skills", "Vector databases experience"). Bộ chấm điểm xác định chỉ xử lý được những gì nó hiểu. Đó là lý do bước tiếp theo của lab này, **cho người dùng xác nhận và sửa yêu cầu trước khi tìm kiếm**, là phần thiết yếu chứ không phải trang trí.

---

## Khái niệm cần biết

| Thuật ngữ | Hiểu đơn giản |
|---|---|
| **LangGraph** | Thư viện dựng luồng nhiều bước thành một đồ thị: mỗi bước là một nút, các cạnh quy định thứ tự. |
| **State (trạng thái)** | Bộ dữ liệu chạy xuyên suốt luồng. Mỗi nút đọc state và trả về phần cập nhật. |
| **Checkpointer** | Nơi lưu lại state sau từng bước. Có nó thì luồng dừng được và chạy tiếp được, kể cả sau khi chương trình tắt. |
| **thread_id** | Mã định danh một lượt chạy. Ta dùng chính `search_id` làm `thread_id`. |
| **`interrupt()`** | Dừng luồng và gửi một thông điệp ra ngoài ("hãy xác nhận yêu cầu này"). |
| **`Command(resume=...)`** | Trả lời cho `interrupt()` để luồng chạy tiếp. Giá trị `resume` chính là kết quả mà `interrupt()` trả về trong nút. |

**Điều quan trọng nhất cần nhớ:** khi luồng chạy tiếp sau `interrupt()`, **nút chứa `interrupt()` được chạy lại từ đầu hàm**. Vì vậy trong nút đó **không được đặt tác vụ có tác dụng phụ** (ghi DB, gọi Bedrock) trước `interrupt()`, nếu không chúng sẽ chạy hai lần. Ta tách các việc đó ra nút riêng.

## Thiết kế luồng

```
START
  │
  ▼
analyze_jd            gọi Bedrock trích xuất, lưu JD vào DB
  │
  ▼
confirm_requirements  CHỈ gọi interrupt() và chờ người dùng (có thể sửa yêu cầu)
  │
  ├── huỷ ──────────► END
  ▼
save_confirmed        lưu bản đã xác nhận vào DB (giữ cả bản AI đề xuất)
  │
  ▼
retrieve              lấy nhóm ứng viên (vector search hoặc toàn bộ)
  │
  ▼
score                 chấm điểm bằng bộ chấm Lab 5, lưu vào bảng scores
  │
  ▼
END
```

Điểm hay để kể khi phỏng vấn: hệ thống lưu **cả bản AI đề xuất (`extraction`) lẫn bản người dùng đã xác nhận (`confirmed_extraction`)**, nên luôn kiểm tra lại được ai quyết định điều gì.

---

## Bước 1: Cài thư viện và cấu hình

Thêm vào `backend/requirements.txt`:

```
fastapi
uvicorn[standard]
boto3
psycopg[binary,pool]
opensearch-py
langgraph
langgraph-checkpoint-postgres
```

```bash
cd backend
source .venv/bin/activate
pip install -r requirements-dev.txt
```

> Nếu `pip` báo lỗi tương thích với Python 3.14, tạo lại venv bằng Python 3.12 (`python3.12 -m venv .venv`) rồi cài lại. Tên và vị trí một số lớp của LangGraph có thể đổi giữa các phiên bản; nếu `InMemorySaver` không import được thì dùng `MemorySaver` (cùng chức năng).

Thêm vào `backend/app/config.py`:

```python
RETRIEVAL_MODE = os.getenv("RETRIEVAL_MODE", "vector")   # "vector" hoặc "all"
RETRIEVE_K = int(os.getenv("RETRIEVE_K", "50"))
```

Thêm vào `.gitignore` ở thư mục gốc:

```
backend/edit_extraction.json
```

Cấu trúc thêm vào:

```
sourcia/
├── db/migrations/003_confirmed_extraction.sql
└── backend/
    ├── app/
    │   ├── graph.py
    │   └── deps.py
    ├── scripts/run_search.py
    └── tests/
        ├── conftest.py
        ├── test_graph.py
        └── test_searches_api.py
```

## Bước 2: Migration và hàm truy cập dữ liệu

`db/migrations/003_confirmed_extraction.sql`:

```sql
ALTER TABLE jobs ADD COLUMN confirmed_extraction jsonb;
```

```bash
python -m scripts.migrate
```

Thêm vào `backend/app/repo.py`:

```python
def save_confirmed(job_id: str, extraction: dict) -> None:
    with get_conn() as conn:
        conn.execute(
            "UPDATE jobs SET confirmed_extraction = %s, status = 'confirmed' WHERE id = %s",
            (Jsonb(extraction), job_id),
        )


def all_candidate_ids() -> list[str]:
    with get_conn() as conn:
        return [str(r["id"]) for r in conn.execute("SELECT id FROM candidates")]


def candidates_by_ids(ids: list[str]) -> list[dict]:
    """Ứng viên kèm lịch sử làm việc, chỉ cho các id được yêu cầu."""
    if not ids:
        return []
    with get_conn() as conn:
        cands = conn.execute(
            "SELECT id, full_name, headline, location_city, availability, summary "
            "FROM candidates WHERE id = ANY(%s::uuid[]) ORDER BY full_name",
            (ids,),
        ).fetchall()
        exps = conn.execute(
            "SELECT candidate_id, company, title, start_date, end_date, description, skills "
            "FROM experiences WHERE candidate_id = ANY(%s::uuid[]) ORDER BY start_date DESC",
            (ids,),
        ).fetchall()
    by_candidate: dict = {}
    for e in exps:
        by_candidate.setdefault(e["candidate_id"], []).append(e)
    for c in cands:
        c["experiences"] = by_candidate.get(c["id"], [])
    return cands
```

`candidates_by_ids` chỉ nạp đúng nhóm ứng viên cần chấm. Đây là điều cần thiết khi dữ liệu lớn: truy xuất top-K trước, rồi chỉ chấm K người đó.

## Bước 3: Viết đồ thị

`backend/app/graph.py`:

```python
from dataclasses import dataclass
from typing import Callable, TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt

from app.schemas import ExtractionResult, JDExtraction
from app.scoring import CandidateScore

TOP_N = 20


class SearchState(TypedDict, total=False):
    jd_text: str
    job_id: str
    extraction: dict               # bản AI đề xuất
    unverified_evidence: list[str]
    cancelled: bool
    confirmed: dict                # bản người dùng đã xác nhận
    candidate_ids: list[str]
    ranking: list[dict]            # gọn: chỉ id, tên, điểm, độ tin cậy, gate
    status: str


@dataclass
class Deps:
    """Các hàm có tác dụng phụ, tách riêng để test có thể thay bằng hàm giả."""
    extract: Callable[[str], ExtractionResult]
    save_job: Callable[[str, ExtractionResult], str]
    save_confirmed: Callable[[str, dict], None]
    retrieve: Callable[[JDExtraction], list[str]]
    score: Callable[[JDExtraction, list[str]], list[CandidateScore]]
    save_scores: Callable[[str, list[CandidateScore]], int]


def build_graph(deps: Deps, checkpointer):
    def analyze_jd(state: SearchState) -> dict:
        result = deps.extract(state["jd_text"])
        job_id = deps.save_job(state["jd_text"], result)
        return {
            "job_id": job_id,
            "extraction": result.extraction.model_dump(),
            "unverified_evidence": result.unverified_evidence,
            "status": "awaiting_confirmation",
        }

    def confirm_requirements(state: SearchState) -> dict:
        # CHÚ Ý: khi chạy tiếp, cả hàm này chạy lại từ đầu.
        # Không đặt tác vụ có tác dụng phụ (ghi DB, gọi Bedrock) ở đây.
        decision = interrupt({
            "type": "confirm_requirements",
            "job_id": state["job_id"],
            "extraction": state["extraction"],
            "unverified_evidence": state["unverified_evidence"],
        })
        if not decision.get("approve", True):
            return {"cancelled": True, "status": "cancelled"}
        chosen = decision.get("extraction") or state["extraction"]
        return {"confirmed": JDExtraction.model_validate(chosen).model_dump(),
                "status": "confirmed"}

    def save_confirmed(state: SearchState) -> dict:
        deps.save_confirmed(state["job_id"], state["confirmed"])
        return {"status": "confirmed_saved"}

    def retrieve(state: SearchState) -> dict:
        ex = JDExtraction.model_validate(state["confirmed"])
        return {"candidate_ids": deps.retrieve(ex), "status": "retrieved"}

    def score(state: SearchState) -> dict:
        ex = JDExtraction.model_validate(state["confirmed"])
        ranked = deps.score(ex, state["candidate_ids"])
        deps.save_scores(state["job_id"], ranked)
        compact = [
            {"candidate_id": s.candidate_id, "full_name": s.full_name, "total": s.total,
             "coverage": s.coverage, "gate": s.gate}
            for s in ranked[:TOP_N]
        ]
        return {"ranking": compact, "status": "done"}

    g = StateGraph(SearchState)
    g.add_node("analyze_jd", analyze_jd)
    g.add_node("confirm_requirements", confirm_requirements)
    g.add_node("save_confirmed", save_confirmed)
    g.add_node("retrieve", retrieve)
    g.add_node("score", score)

    g.add_edge(START, "analyze_jd")
    g.add_edge("analyze_jd", "confirm_requirements")
    g.add_conditional_edges(
        "confirm_requirements",
        lambda s: "stop" if s.get("cancelled") else "go",
        {"go": "save_confirmed", "stop": END},
    )
    g.add_edge("save_confirmed", "retrieve")
    g.add_edge("retrieve", "score")
    g.add_edge("score", END)
    return g.compile(checkpointer=checkpointer)


def describe(graph, config) -> dict | None:
    """Mô tả trạng thái hiện tại của một lượt tìm kiếm; None nếu không tồn tại."""
    snapshot = graph.get_state(config)
    values = snapshot.values
    if not values:
        return None
    for task in snapshot.tasks:
        if task.interrupts:
            return {"status": "awaiting_confirmation", **task.interrupts[0].value}
    if values.get("cancelled"):
        return {"status": "cancelled", "job_id": values.get("job_id")}
    if values.get("status") == "done":
        return {"status": "done", "job_id": values["job_id"],
                "ranking": values.get("ranking", [])}
    return {"status": "running", "job_id": values.get("job_id")}
```

Những điểm đáng dừng lại đọc:

- **`confirm_requirements` chỉ làm một việc** là gọi `interrupt()`. Mọi tác vụ có tác dụng phụ nằm ở các nút khác.
- **Tên nút không được trùng tên trường của state** (LangGraph sẽ báo lỗi). Vì thế nút lưu mang tên `save_confirmed`, khác với trường `confirmed`.
- **State chỉ giữ dữ liệu gọn** (id, tên, điểm). Chi tiết đầy đủ nằm trong bảng `scores`. Checkpoint được ghi sau từng bước nên state càng nhỏ càng tốt. Ở môi trường thật nên bỏ cả tên ứng viên khỏi checkpoint để không lưu thông tin cá nhân ở nơi thứ hai; trong lab dữ liệu là giả nên ta giữ cho dễ đọc.
- **`Deps`** gom các hàm có tác dụng phụ, nhờ vậy test thay được bằng hàm giả mà không đổi đồ thị.
- Đồ thị này **không có vòng lặp**. Nếu sau này bạn thêm vòng lặp có gọi Bedrock, hãy đặt giới hạn số vòng, nếu không lỗi logic có thể gọi Bedrock liên tục và tốn tiền.

## Bước 4: Nối với các thành phần thật

`backend/app/deps.py`:

```python
from functools import lru_cache

from app import repo
from app.config import DATABASE_URL, RETRIEVAL_MODE, RETRIEVE_K
from app.extraction import extract_jd
from app.graph import Deps, build_graph
from app.schemas import JDExtraction
from app.scoring import rank_candidates


def _retrieve(ex: JDExtraction) -> list[str]:
    if RETRIEVAL_MODE == "all":
        return repo.all_candidate_ids()
    from app.embeddings import embed_text
    from app.search_index import get_os_client, query_text_from_extraction, search_candidates
    vector, _ = embed_text(query_text_from_extraction(ex))
    hits = search_candidates(get_os_client(), vector, k=RETRIEVE_K)
    return [h["candidate_id"] for h in hits]


def _score(ex: JDExtraction, ids: list[str]):
    return rank_candidates(ex, repo.candidates_by_ids(ids))


def real_deps() -> Deps:
    return Deps(
        extract=extract_jd,
        save_job=repo.save_job,
        save_confirmed=repo.save_confirmed,
        retrieve=_retrieve,
        score=_score,
        save_scores=repo.save_scores,
    )


def make_postgres_saver():
    from langgraph.checkpoint.postgres import PostgresSaver
    from psycopg.rows import dict_row
    from psycopg_pool import ConnectionPool

    pool = ConnectionPool(
        conninfo=DATABASE_URL, max_size=5, open=True,
        kwargs={"autocommit": True, "prepare_threshold": 0, "row_factory": dict_row},
    )
    saver = PostgresSaver(pool)
    saver.setup()   # tạo các bảng checkpoint nếu chưa có
    return saver


@lru_cache(maxsize=1)
def get_graph():
    """Đồ thị dùng chung của ứng dụng, trạng thái lưu trong Postgres."""
    return build_graph(real_deps(), make_postgres_saver())
```

Hai ghi chú:

- **`RETRIEVAL_MODE=all`** lấy mọi ứng viên, không cần OpenSearch hay embedding. Với 40 ứng viên thì kết quả gần như giống nhau, và chế độ này miễn phí.
- **Chế độ `vector` không bao giờ trả về Phạm Gia Huy** (không có vector). Đó là một vấn đề thiết kế chưa được giải quyết, bạn sẽ thấy nó ở phần thực nghiệm.

### Script chạy tương tác

`backend/scripts/run_search.py`:

```python
import argparse
import sys
from pathlib import Path
from uuid import uuid4

from langgraph.types import Command
from pydantic import ValidationError

from app.deps import get_graph, real_deps
from app.graph import build_graph, describe
from app.schemas import JDExtraction

EDIT_FILE = Path("edit_extraction.json")


def build(persist: bool):
    if persist:
        return get_graph()
    from langgraph.checkpoint.memory import InMemorySaver
    return build_graph(real_deps(), InMemorySaver())


def show_extraction(ex: dict, unverified: list[str]):
    print(f"\nChức danh: {ex.get('job_title')}")
    print(f"Số năm tối thiểu: {ex.get('min_years_experience')}")
    print(f"Địa điểm: {ex.get('locations')}   Lĩnh vực: {ex.get('domain')}")
    print("Yêu cầu:")
    for i, r in enumerate(ex.get("requirements", []), 1):
        print(f"  {i:>2}. [{r['kind']}] {r['skill']}")
    if unverified:
        print("\nCẢNH BÁO, bằng chứng không có nguyên văn trong JD:")
        for e in unverified:
            print(f"  - {e}")


def ask_confirmation(ex: dict) -> dict:
    answer = input("\nEnter = chấp nhận | e = sửa bằng file JSON | n = huỷ: ").strip().lower()
    if answer == "n":
        return {"approve": False}
    if answer != "e":
        return {"approve": True}
    EDIT_FILE.write_text(JDExtraction.model_validate(ex).model_dump_json(indent=2),
                         encoding="utf-8")
    while True:
        input(f"Sửa file {EDIT_FILE} rồi nhấn Enter...")
        try:
            edited = JDExtraction.model_validate_json(EDIT_FILE.read_text(encoding="utf-8"))
            return {"approve": True, "extraction": edited.model_dump()}
        except ValidationError as exc:
            print("File chưa hợp lệ:", exc)


def print_result(view: dict):
    if view["status"] == "cancelled":
        print("\nĐã huỷ.")
        return
    print(f"\nKết quả (job {view['job_id']}):")
    for i, r in enumerate(view.get("ranking", [])[:10], 1):
        total = f"{r['total']:5.1f}" if r["total"] is not None else "  n/a"
        print(f"{i:>2}. {total}  tin cậy {r['coverage']:>4.0%}  "
              f"gate={r['gate']:<7} {r['full_name']}")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("jd", nargs="?", help="File JD, ví dụ ../data/jds/jd_01.txt")
    p.add_argument("--persist", action="store_true", help="Lưu trạng thái vào Postgres")
    p.add_argument("--pause-only", action="store_true", help="Dừng ở bước xác nhận rồi thoát")
    p.add_argument("--resume", help="search_id cần chạy tiếp (cần --persist)")
    a = p.parse_args()

    if a.pause_only and not a.persist:
        sys.exit("--pause-only cần --persist, nếu không trạng thái sẽ mất khi thoát.")

    graph = build(a.persist)
    if a.resume:
        search_id = a.resume
        config = {"configurable": {"thread_id": search_id}}
        if describe(graph, config) is None:
            sys.exit("Không tìm thấy search_id này (bạn đã dùng --persist chưa?).")
    else:
        if not a.jd:
            p.error("Cần file JD hoặc --resume")
        search_id = str(uuid4())
        config = {"configurable": {"thread_id": search_id}}
        graph.invoke({"jd_text": Path(a.jd).read_text(encoding="utf-8")}, config)

    print("search_id:", search_id)
    view = describe(graph, config)
    if view["status"] == "awaiting_confirmation":
        show_extraction(view["extraction"], view["unverified_evidence"])
        if a.pause_only:
            print(f"\nĐã dừng chờ xác nhận. Chạy tiếp bằng:\n"
                  f"  python -m scripts.run_search --resume {search_id} --persist")
            return
        graph.invoke(Command(resume=ask_confirmation(view["extraction"])), config)
        view = describe(graph, config)
    print_result(view)


if __name__ == "__main__":
    main()
```

## Bước 5: Thực nghiệm 1, người dùng can thiệp vào yêu cầu

Dùng chế độ không cần OpenSearch để tiết kiệm (vẫn gọi Bedrock một lần để trích xuất JD, **[TỐN TIỀN NHẸ]**). Đặt biến môi trường như Lab 2 rồi chạy từ `backend/`:

```bash
export RETRIEVAL_MODE=all
python -m scripts.run_search ../data/jds/jd_01.txt
```

Luồng: in yêu cầu AI đề xuất, hỏi bạn. Làm hai lượt:

**Lượt A:** nhấn Enter (chấp nhận nguyên bản AI). Ghi lại top 5.

**Lượt B:** chạy lại, gõ `e` để sửa. Trong file JSON, thử một thay đổi có ý nghĩa, ví dụ:
- đổi yêu cầu "Machine learning or AI engineering experience" từ `must_have` sang `nice_to_have`, hoặc
- đổi `skill` thành tên ngắn gọn ("Python", "LLM", "Vector Search", "AWS"), hoặc
- tăng `min_years_experience` lên 5.

Ghi lại top 5 sau khi sửa.

| | Lượt A (AI đề xuất) | Lượt B (đã sửa: ghi rõ bạn sửa gì) |
|---|---|---|
| Hạng 1 | | |
| Hạng 2 | | |
| Hạng 3 | | |
| Ai lên/xuống hạng nhiều nhất? | | |

Hãy mở psql và xem hai bản được lưu riêng:

```bash
docker compose exec postgres psql -U sourcia -d sourcia -c \
"SELECT id, status, extraction->>'min_years_experience' AS ai_years, confirmed_extraction->>'min_years_experience' AS human_years FROM jobs ORDER BY created_at DESC LIMIT 3;"
```

## Bước 6: Thực nghiệm 2, dừng giữa chừng và chạy tiếp (lưu trong Postgres)

Dùng `--persist` để trạng thái nằm trong Postgres thay vì bộ nhớ.

```bash
python -m scripts.run_search ../data/jds/jd_01.txt --persist --pause-only
```

Chương trình in `search_id`, in yêu cầu rồi **thoát hẳn**. Bây giờ **đóng terminal, mở terminal mới** (nhớ đặt lại biến môi trường), rồi:

```bash
python -m scripts.run_search --resume <search_id> --persist
```

Luồng tiếp tục đúng chỗ dừng, không phân tích lại JD, không gọi Bedrock lần nữa. Đó là điều làm cho API **không giữ trạng thái trong bộ nhớ**: bất kỳ container nào cũng đọc được trạng thái từ Postgres và chạy tiếp.

Xem các bảng checkpoint mà LangGraph đã tự tạo:

```bash
docker compose exec postgres psql -U sourcia -d sourcia -c "\dt"
docker compose exec postgres psql -U sourcia -d sourcia -c \
"SELECT thread_id, checkpoint_id FROM checkpoints WHERE thread_id = '<search_id>' ORDER BY checkpoint_id;"
```

Bạn sẽ thấy nhiều dòng cho cùng một `thread_id`: mỗi bước là một checkpoint.

### Thực nghiệm 3: so sánh vector và toàn bộ (tùy chọn, cần OpenSearch)

Bật OpenSearch (`docker compose up -d opensearch`, đã lập chỉ mục từ Lab 4), rồi chạy với `RETRIEVAL_MODE=vector` và `RETRIEVAL_MODE=all`. Ghi lại: ứng viên nào xuất hiện ở chế độ `all` mà không có ở `vector`? **Phạm Gia Huy** có xuất hiện không? Vì sao điều này đáng lo (người có hồ sơ sơ sài **không bao giờ được xem xét**)? Bạn sẽ giải quyết thế nào? (Gợi ý: một danh sách riêng "hồ sơ chưa đủ dữ liệu" hiển thị cho TA.) Nhớ tắt OpenSearch khi xong: `docker compose stop opensearch`.

## Bước 7: Thêm API

Mở `backend/app/main.py`, bổ sung import:

```python
from uuid import UUID, uuid4

from fastapi import Depends
from langgraph.types import Command

from app.deps import get_graph
from app.graph import describe
```

(Giữ các import có sẵn, và đảm bảo đã import `JDExtraction` từ `app.schemas`.) Thêm:

```python
def graph_dep():
    return get_graph()


class ConfirmRequest(BaseModel):
    approve: bool = True
    extraction: JDExtraction | None = None   # nếu người dùng sửa yêu cầu


def _config(search_id) -> dict:
    return {"configurable": {"thread_id": str(search_id)}}


@app.post("/searches", status_code=201)
def start_search(req: JDRequest, graph=Depends(graph_dep)):
    search_id = uuid4()
    try:
        graph.invoke({"jd_text": req.text}, _config(search_id))
    except ExtractionError as exc:
        raise HTTPException(status_code=502, detail=str(exc))
    return {"search_id": str(search_id), **describe(graph, _config(search_id))}


@app.get("/searches/{search_id}")
def read_search(search_id: UUID, graph=Depends(graph_dep)):
    view = describe(graph, _config(search_id))
    if view is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy lượt tìm kiếm")
    return {"search_id": str(search_id), **view}


@app.post("/searches/{search_id}/confirm")
def confirm_search(search_id: UUID, req: ConfirmRequest, graph=Depends(graph_dep)):
    config = _config(search_id)
    view = describe(graph, config)
    if view is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy lượt tìm kiếm")
    if view["status"] != "awaiting_confirmation":
        raise HTTPException(status_code=409,
                            detail=f"Không thể xác nhận, trạng thái hiện tại: {view['status']}")
    payload = {"approve": req.approve,
               "extraction": req.extraction.model_dump() if req.extraction else None}
    graph.invoke(Command(resume=payload), config)
    return {"search_id": str(search_id), **describe(graph, config)}
```

Điểm thiết kế đáng nhớ:

- **Kiểm tra dữ liệu người dùng sửa trước khi chạy tiếp.** Kiểu `JDExtraction` của FastAPI từ chối payload sai với mã 422 **trước khi** đụng tới luồng, nên luồng không bị kẹt vì đầu vào lỗi.
- **Mã 409** khi xác nhận một lượt không còn ở trạng thái chờ (ví dụ đã xác nhận rồi), nên bấm hai lần không chạy lại luồng. Nếu hai yêu cầu đến cùng lúc vẫn còn khe hở nhỏ; khi lên AWS với nhiều container, ta sẽ cần khóa hoặc idempotency chặt hơn.
- **`graph.invoke` chạy đồng bộ.** Với demo thì ổn (FastAPI chạy hàm thường trong luồng riêng). Khi việc chấm điểm nặng hoặc lên nhiều người dùng, cần chuyển sang job bất đồng bộ (đã ghi trong kế hoạch scale).

Chạy API và thử trong `http://localhost:8000/docs`:

```bash
export RETRIEVAL_MODE=all
uvicorn app.main:app --reload
```

1. `POST /searches` với một JD, nhận `search_id` và các yêu cầu AI đề xuất.
2. `GET /searches/{search_id}` thấy `awaiting_confirmation`.
3. `POST /searches/{search_id}/confirm` với `{"approve": true}`, nhận `status: done` và `ranking`.
4. Gọi lại bước 3, nhận mã 409.

## Bước 8: Viết test

Tất cả test dưới đây dùng checkpointer trong bộ nhớ và hàm giả: không cần AWS, Postgres hay OpenSearch.

`backend/tests/conftest.py`:

```python
import pytest
from fastapi.testclient import TestClient
from langgraph.checkpoint.memory import InMemorySaver

from app.graph import Deps, build_graph
from app.main import app, graph_dep
from app.schemas import ExtractionResult, JDExtraction, Requirement
from app.scoring import CandidateScore


def make_deps(calls: dict) -> Deps:
    def extract(text):
        return ExtractionResult(extraction=JDExtraction(
            job_title="AI Engineer", min_years_experience=3, locations=["Hà Nội"],
            requirements=[Requirement(skill="Python", kind="must_have", evidence="Python")]))

    def retrieve(ex):
        calls["retrieve"] = True
        return ["a"]

    def score(ex, ids):
        calls["score_ex"] = ex
        return [CandidateScore(candidate_id="a", full_name="A", total=80.0, coverage=1.0,
                               gate="passed", must_have_missing=[], criteria={}, flags=[])]

    return Deps(
        extract=extract,
        save_job=lambda text, result: "job-1",
        save_confirmed=lambda job_id, ex: calls.setdefault("confirmed", ex),
        retrieve=retrieve,
        score=score,
        save_scores=lambda job_id, ranked: len(ranked),
    )


@pytest.fixture
def calls():
    return {}


@pytest.fixture
def saver():
    return InMemorySaver()


@pytest.fixture
def graph_factory(saver):
    return lambda c: build_graph(make_deps(c), saver)


@pytest.fixture
def graph(calls, graph_factory):
    return graph_factory(calls)


@pytest.fixture
def api(graph, calls):
    app.dependency_overrides[graph_dep] = lambda: graph
    yield TestClient(app), calls
    app.dependency_overrides.clear()
```

`backend/tests/test_graph.py`:

```python
from langgraph.types import Command

from app.graph import describe
from app.schemas import JDExtraction

JD = "Senior AI Engineer, 3+ years Python, LLM experience."
CONFIG = {"configurable": {"thread_id": "t1"}}


def test_pauses_before_retrieval(graph, calls):
    graph.invoke({"jd_text": JD}, CONFIG)
    view = describe(graph, CONFIG)
    assert view["status"] == "awaiting_confirmation"
    assert view["extraction"]["job_title"] == "AI Engineer"
    assert "retrieve" not in calls


def test_approve_without_edit_uses_ai_proposal(graph, calls):
    graph.invoke({"jd_text": JD}, CONFIG)
    graph.invoke(Command(resume={"approve": True}), CONFIG)
    assert describe(graph, CONFIG)["status"] == "done"
    assert calls["score_ex"].min_years_experience == 3


def test_resume_uses_human_edit(graph, calls):
    graph.invoke({"jd_text": JD}, CONFIG)
    edited = JDExtraction(job_title="AI Engineer", min_years_experience=5,
                          locations=["Hà Nội"], requirements=[]).model_dump()
    graph.invoke(Command(resume={"approve": True, "extraction": edited}), CONFIG)
    assert calls["score_ex"].min_years_experience == 5
    assert calls["confirmed"]["min_years_experience"] == 5


def test_cancel_stops_the_flow(graph, calls):
    graph.invoke({"jd_text": JD}, CONFIG)
    graph.invoke(Command(resume={"approve": False}), CONFIG)
    assert describe(graph, CONFIG)["status"] == "cancelled"
    assert "retrieve" not in calls


def test_resume_in_a_new_graph_instance(graph_factory):
    first = graph_factory({})
    first.invoke({"jd_text": JD}, CONFIG)

    calls = {}
    second = graph_factory(calls)          # mô phỏng khởi động lại tiến trình
    second.invoke(Command(resume={"approve": True}), CONFIG)
    assert describe(second, CONFIG)["status"] == "done"
    assert calls["retrieve"]


def test_unknown_thread_has_no_state(graph):
    assert describe(graph, {"configurable": {"thread_id": "nope"}}) is None
```

`backend/tests/test_searches_api.py`:

```python
from uuid import uuid4

JD = "Senior AI Engineer, 3+ years Python, LLM experience."


def test_start_then_confirm(api):
    client, calls = api
    r = client.post("/searches", json={"text": JD})
    assert r.status_code == 201
    assert r.json()["status"] == "awaiting_confirmation"
    search_id = r.json()["search_id"]

    done = client.post(f"/searches/{search_id}/confirm", json={"approve": True}).json()
    assert done["status"] == "done"
    assert done["ranking"][0]["full_name"] == "A"

    again = client.post(f"/searches/{search_id}/confirm", json={"approve": True})
    assert again.status_code == 409


def test_unknown_search_is_404(api):
    client, _ = api
    assert client.get(f"/searches/{uuid4()}").status_code == 404


def test_invalid_edit_is_rejected_before_resuming(api):
    client, calls = api
    search_id = client.post("/searches", json={"text": JD}).json()["search_id"]
    bad = {"approve": True, "extraction": {"min_years_experience": "abc"}}
    assert client.post(f"/searches/{search_id}/confirm", json=bad).status_code == 422
    assert "retrieve" not in calls
    # luồng vẫn còn chờ xác nhận
    assert client.get(f"/searches/{search_id}").json()["status"] == "awaiting_confirmation"
```

Chạy:

```bash
python -m pytest -v
```

Toàn bộ test của Lab 1 đến Lab 6 phải pass (test k-NN thật của Lab 4 có thể `SKIPPED` nếu OpenSearch đang tắt). Đặc biệt `test_resume_in_a_new_graph_instance` chứng minh trạng thái nằm ở checkpointer, không nằm trong tiến trình.

## Bước 9: Commit

```bash
cd ..
git checkout -b lab-06-langgraph
git add .
git commit -m "Lab 6: scoring patch, LangGraph flow with human confirmation, Postgres checkpointer, search API"
```

---

## Ghi chú về scale (đọc để hiểu, chưa cần làm)

- **API không giữ trạng thái:** mọi trạng thái nằm trong checkpointer ở Postgres. Khi chạy nhiều container Fargate, request nào đến container nào cũng được. Đây là điều kiện để autoscaling hoạt động.
- **Số kết nối Postgres:** mỗi container có một pool (ở đây tối đa 5). Nhiều container nhân với pool sẽ chạm giới hạn kết nối của Aurora. Khi đó cần RDS Proxy và giảm kích thước pool.
- **Checkpoint ghi sau mỗi bước:** state càng gọn càng rẻ. Đừng nhét danh sách lớn hay văn bản dài vào state; chỉ để id và đưa dữ liệu thật vào bảng riêng.
- **Thông tin cá nhân trong checkpoint:** state là một nơi lưu dữ liệu thứ hai. Ở môi trường thật, chỉ lưu id ứng viên trong state, và nhớ cả checkpoint cũng phải có chính sách xóa/hết hạn.
- **Đổi cấu trúc đồ thị khi có lượt đang chờ:** đổi tên nút hoặc thứ tự có thể làm các lượt đang dừng không chạy tiếp được. Khi triển khai bản mới, hãy giữ tương thích hoặc cho các lượt cũ chạy xong trước.
- **Chạy lâu:** `invoke` đồng bộ chặn một worker. Khi chấm điểm hàng loạt hoặc dùng LLM nặng, tách `score` ra thành job chạy nền (SQS/Lambda ở Lab 8) và để giao diện hỏi trạng thái.
- **Đo thời gian:** thử đo thời gian từng nút (log) để biết nút nào là nút thắt, thay vì đoán.

## Checklist hoàn thành Lab 6

- [ ] Bước 0: đã vá `scoring.py`, test pass, top 10 không còn toàn điểm 59,0, Minh Anh có gate `passed`
- [ ] Migration 003 đã chạy, có cột `confirmed_extraction`
- [ ] Chạy được `run_search` ở chế độ bộ nhớ, thử cả chấp nhận và sửa yêu cầu, có bảng so sánh A/B
- [ ] `--persist --pause-only` rồi `--resume` ở terminal mới tiếp tục đúng chỗ dừng
- [ ] Đã xem bảng `checkpoints` trong Postgres
- [ ] Gọi được 3 endpoint `/searches` qua Swagger, gọi lần hai nhận 409
- [ ] `python -m pytest -v` pass toàn bộ
- [ ] Trả lời các câu hỏi quan sát
- [ ] Đã commit trên nhánh `lab-06-langgraph`
- [ ] Đã tắt OpenSearch nếu có bật

## Lỗi thường gặp

| Triệu chứng | Cách xử lý |
|---|---|
| `ImportError: InMemorySaver` | Phiên bản LangGraph cũ hơn. Dùng `from langgraph.checkpoint.memory import MemorySaver`. |
| Lỗi nói tên nút trùng với khóa của state | Đổi tên nút. Tên nút không được trùng tên trường trong `SearchState`. |
| `ValueError: ... thread_id` hoặc báo thiếu checkpointer | Quên truyền `config` có `{"configurable": {"thread_id": ...}}` khi gọi `invoke`/`get_state`. |
| `--resume` báo "Không tìm thấy search_id" | Quên `--persist`, hoặc search_id sai. Chế độ bộ nhớ không giữ trạng thái giữa các lần chạy. |
| Lỗi khi tạo `PostgresSaver` về `prepare_threshold` hoặc `row_factory` | Pool phải có `kwargs={"autocommit": True, "prepare_threshold": 0, "row_factory": dict_row}` như trong `deps.py`. |
| Bedrock bị gọi hai lần cho một lượt | Bạn đã đặt tác vụ có tác dụng phụ **trước** `interrupt()` trong cùng một nút. Chuyển sang nút riêng. |
| 422 khi gọi `/confirm` | Payload sai kiểu (ví dụ số năm là chữ). Dùng đúng schema `JDExtraction`. |
| `relation "scores" does not exist` hoặc cột `confirmed_extraction` không tồn tại | Chưa chạy `python -m scripts.migrate` cho migration 002/003. |
| Mọi ứng viên bị `failed` Must-have dù hồ sơ có kỹ năng | Yêu cầu viết dạng câu dài. Dùng bước sửa yêu cầu để rút gọn thành tên kỹ năng, hoặc bổ sung `SKILL_GROUPS`. |

## Câu hỏi tự kiểm tra

1. Vì sao `confirm_requirements` chỉ được gọi `interrupt()` mà không được ghi DB hay gọi Bedrock?
2. Checkpointer cho phép gì mà biến trong bộ nhớ không làm được?
3. Vì sao API kiểm tra payload trước khi gọi `Command(resume=...)`?
4. Vì sao lưu cả `extraction` (AI) và `confirmed_extraction` (người dùng)?
5. Chế độ `vector` thiếu những ứng viên nào, và vì sao đó là vấn đề thiết kế?

*(Đáp án: 1. Khi chạy tiếp, nút được chạy lại từ đầu, tác dụng phụ trước `interrupt()` sẽ chạy hai lần. 2. Dừng và chạy tiếp qua nhiều request, nhiều tiến trình và cả sau khi khởi động lại, nên API không giữ trạng thái. 3. Để dữ liệu sai bị chặn trước khi luồng chạy tiếp, tránh làm luồng lỗi hoặc kẹt. 4. Để biết sau này ai quyết định điều gì và kiểm toán được cả AI lẫn người. 5. Người không có vector (hồ sơ sơ sài như Phạm Gia Huy) không bao giờ được xem xét; cần danh sách riêng cho hồ sơ chưa đủ dữ liệu.)*

---

**Tiếp theo:** Lab 7, giao diện tối thiểu: ô dán JD, màn hình xác nhận yêu cầu (sửa được), bảng kết quả có bằng chứng, nút Shortlist/Loại.