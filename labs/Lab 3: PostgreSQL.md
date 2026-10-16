# Lab 3: PostgreSQL local, lưu JD và ứng viên mẫu

**Dự án:** Sourcia
**Thời gian:** khoảng 90-120 phút
**Chi phí:** **[MIỄN PHÍ]** Mọi thứ chạy trên máy bạn, không dùng AWS (không gọi Bedrock trong lab này).
**Học được:** chạy Postgres bằng Docker, thiết kế schema, viết migration đơn giản, tạo dữ liệu ứng viên **tổng hợp**, truy vấn bằng SQL, nối FastAPI với DB

> **Quy ước chi phí:** **[MIỄN PHÍ]** / **[TỐN TIỀN NHẸ]** / **[TỐN TIỀN THEO GIỜ]**. Chi tiết xem `cost-control-and-pause-guide.md`.

---

## Mục tiêu

Sau lab này bạn có:

- [ ] Postgres 16 chạy bằng Docker Compose, dữ liệu không mất khi tắt máy
- [ ] Schema gồm 3 bảng: `jobs`, `candidates`, `experiences`
- [ ] Script migration để tạo bảng lặp lại được
- [ ] 40 ứng viên **tổng hợp** (có cả các trường hợp "khó" để thử chấm điểm ở Lab 5)
- [ ] Endpoint lưu và đọc JD, danh sách và chi tiết ứng viên
- [ ] Test chạy qua

## Vì sao làm lab này

- Lab 2 mới trích xuất JD ra bộ nhớ rồi mất. Từ giờ JD và kết quả trích xuất được **lưu lại** để người dùng xác nhận ở bước sau.
- Chấm điểm (Lab 5) cần **lịch sử làm việc có ngày tháng** để tính số năm kinh nghiệm từ dữ liệu thật, thay vì đoán từ chức danh. Vì vậy ứng viên được lưu theo từng vị trí làm việc (`experiences`), không phải một con số "số năm kinh nghiệm".
- Vector search (Lab 4) cần dữ liệu ứng viên đã có sẵn để tạo embedding.

## Về dữ liệu ứng viên: chỉ dùng dữ liệu tổng hợp

Toàn bộ ứng viên trong lab là **dữ liệu bịa** (tên, công ty đều hư cấu, nguồn đánh dấu `synthetic`). Lý do: dữ liệu thật của người khác là dữ liệu cá nhân, cần cơ sở pháp lý và cơ chế bảo vệ (ví dụ Nghị định 13/2023 ở Việt Nam). Với một dự án học tập và demo CV thì dữ liệu tổng hợp là đủ và an toàn. Đừng dán CV hay hồ sơ thật của ai vào DB.

## Khái niệm cần biết

| Thuật ngữ | Hiểu đơn giản |
|---|---|
| **Migration** | File SQL mô tả thay đổi schema, chạy theo thứ tự để môi trường nào cũng có cùng cấu trúc. |
| **Khóa ngoại (foreign key)** | Cột trỏ sang bảng khác. `experiences.candidate_id` trỏ về `candidates.id`. |
| **`jsonb`** | Kiểu cột lưu JSON, truy vấn được. Dùng để lưu kết quả trích xuất JD. |
| **Array (`text[]`)** | Cột chứa danh sách. Dùng để lưu kỹ năng của từng vị trí làm việc. |
| **Index (GIN)** | Chỉ mục giúp tìm nhanh trong array/jsonb. |

---

## Bước 1: Bật Postgres bằng Docker Compose

Tạo `docker-compose.yml` ở **thư mục gốc** `sourcia/` (Lab 14 sẽ mở rộng file này, dịch vụ `postgres` giữ nguyên):

```yaml
services:
  postgres:
    image: postgres:16
    environment:
      POSTGRES_USER: sourcia
      POSTGRES_PASSWORD: sourcia_local_only
      POSTGRES_DB: sourcia
    ports:
      - "5432:5432"
    volumes:
      - pgdata:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U sourcia -d sourcia"]
      interval: 5s
      timeout: 3s
      retries: 10

volumes:
  pgdata:
```

Bật và kiểm tra:

```bash
docker compose up -d postgres
docker compose ps                                  # STATUS phải là healthy
docker compose exec postgres psql -U sourcia -d sourcia -c "SELECT version();"
```

> Mật khẩu `sourcia_local_only` **chỉ dành cho máy local**. Môi trường AWS (Lab 10) dùng mật khẩu khác, lưu trong Secrets Manager.
> Nếu máy đã có Postgres chiếm cổng 5432, đổi thành `"5433:5432"` và sửa `DATABASE_URL` tương ứng.
> `docker compose down` giữ dữ liệu; `docker compose down -v` **xóa sạch** dữ liệu.

## Bước 2: Viết schema (migration)

Tạo thư mục và file ở **thư mục gốc**:

```bash
mkdir -p db/migrations
```

`db/migrations/001_init.sql`:

```sql
CREATE TABLE jobs (
    id                  uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    raw_text            text        NOT NULL,
    extraction          jsonb,
    unverified_evidence jsonb       NOT NULL DEFAULT '[]'::jsonb,
    status              text        NOT NULL DEFAULT 'draft'
                        CHECK (status IN ('draft', 'confirmed')),
    created_at          timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE candidates (
    id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    full_name     text        NOT NULL,
    headline      text,
    location_city text,
    availability  text        NOT NULL DEFAULT 'unknown'
                  CHECK (availability IN
                         ('immediately', '2_weeks', '1_month', 'not_looking', 'unknown')),
    summary       text,
    source        text        NOT NULL DEFAULT 'synthetic',
    created_at    timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE experiences (
    id           uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    candidate_id uuid  NOT NULL REFERENCES candidates (id) ON DELETE CASCADE,
    company      text  NOT NULL,
    title        text  NOT NULL,
    start_date   date  NOT NULL,
    end_date     date,                       -- NULL nghĩa là đang làm
    description  text,
    skills       text[] NOT NULL DEFAULT '{}',
    CHECK (end_date IS NULL OR end_date >= start_date)
);

CREATE INDEX idx_experiences_candidate ON experiences (candidate_id);
CREATE INDEX idx_experiences_skills    ON experiences USING GIN (skills);
CREATE INDEX idx_candidates_location   ON candidates (location_city);
```

Vài lựa chọn thiết kế đáng nhớ:

- **`end_date` cho phép NULL** để biểu diễn "đang làm". Số năm kinh nghiệm sẽ tính từ các khoảng ngày này (Lab 5), không lưu sẵn một con số có thể sai.
- **`availability` có giá trị `unknown`**: thiếu dữ liệu thì ghi "chưa biết" thay vì đoán. Đây là nền tảng cho nhãn "chưa xác minh".
- **Kỹ năng gắn với từng vị trí** (`experiences.skills`): sau này mỗi điểm kỹ thuật có thể dẫn chứng "dùng Python tại công ty X, 2021-2023".
- **`extraction jsonb`**: kết quả trích xuất JD đổi cấu trúc thường xuyên trong giai đoạn đầu, lưu dạng JSON đỡ phải sửa schema mỗi lần.

## Bước 3: Cài thư viện và cấu hình

Thêm vào `backend/requirements.txt`:

```
fastapi
uvicorn[standard]
boto3
psycopg[binary]
```

```bash
cd backend
source .venv/bin/activate     # hoặc .venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
```

Mở `backend/app/config.py`, thêm dòng:

```python
DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql://sourcia:sourcia_local_only@localhost:5432/sourcia",
)
```

Cấu trúc thêm vào:

```
sourcia/
├── docker-compose.yml
├── db/
│   └── migrations/
│       └── 001_init.sql
└── backend/
    ├── app/
    │   ├── db.py
    │   └── repo.py
    ├── scripts/
    │   ├── migrate.py
    │   └── seed_candidates.py
    └── tests/
        └── test_db.py
```

### `backend/app/db.py`

```python
import psycopg
from psycopg.rows import dict_row

from app.config import DATABASE_URL


def get_conn():
    """Mở một kết nối. Dùng với `with` để tự commit và đóng khi xong."""
    return psycopg.connect(DATABASE_URL, row_factory=dict_row, connect_timeout=3)
```

> Mỗi lần gọi mở một kết nối mới, đủ cho lab. Khi lên AWS và có nhiều container, ta sẽ cần connection pooling (RDS Proxy hoặc `psycopg_pool`), nếu không Aurora sẽ bị quá tải kết nối. Đó là một trong các điểm "scale" đã ghi trong kế hoạch, hoãn đến khi cần.

## Bước 4: Script migration

`backend/scripts/migrate.py`:

```python
from pathlib import Path

from app.db import get_conn

MIGRATIONS = Path(__file__).resolve().parents[2] / "db" / "migrations"


def main():
    with get_conn() as conn:
        conn.execute(
            "CREATE TABLE IF NOT EXISTS schema_migrations ("
            " version text PRIMARY KEY,"
            " applied_at timestamptz NOT NULL DEFAULT now())"
        )
        done = {r["version"] for r in conn.execute("SELECT version FROM schema_migrations")}
        for f in sorted(MIGRATIONS.glob("*.sql")):
            if f.name in done:
                continue
            print("Áp dụng:", f.name)
            conn.execute(f.read_text(encoding="utf-8"))
            conn.execute("INSERT INTO schema_migrations (version) VALUES (%s)", (f.name,))
    print("Xong.")


if __name__ == "__main__":
    main()
```

Chạy từ `backend/`:

```bash
python -m scripts.migrate
python -m scripts.migrate    # lần 2 không làm gì, chứng tỏ chạy lặp lại được
```

Kiểm tra:

```bash
docker compose exec postgres psql -U sourcia -d sourcia -c "\dt"
```

Phải thấy các bảng `jobs`, `candidates`, `experiences`, `schema_migrations`.

> Sau này khi dự án lớn hơn có thể chuyển sang công cụ như Alembic. Bây giờ script 20 dòng này là đủ để hiểu migration hoạt động thế nào.

## Bước 5: Tạo 40 ứng viên tổng hợp

Dữ liệu gồm 34 ứng viên ngẫu nhiên (có `seed` cố định nên lặp lại được) và **6 ứng viên được thiết kế sẵn** để thử các tình huống khó ở Lab 5.

| # | Ứng viên đặc biệt | Dùng để thử |
|---|---|---|
| 1 | Hồ sơ sạch, khoảng 6 năm | Trường hợp lý tưởng |
| 2 | Nhảy việc: 5 vị trí, mỗi vị trí ~8 tháng | Cờ job-hopping |
| 3 | Có khoảng trống 14 tháng giữa hai công việc | Cờ employment gap |
| 4 | Không có kinh nghiệm nào, availability `unknown` | Thiếu dữ liệu, phải ghi "chưa xác minh" |
| 5 | Hai vị trí **chồng lấn thời gian** (toàn thời gian + freelance) | Tính số năm không được cộng trùng |
| 6 | Chức danh "Senior" nhưng chỉ ~1,5 năm làm việc | Chức danh không bằng số năm |

`backend/scripts/seed_candidates.py`:

```python
import random
from datetime import date, timedelta

from app.db import get_conn

rng = random.Random(42)
TODAY = date.today()

FIRST = ["Anh", "Bình", "Châu", "Dũng", "Giang", "Hà", "Khôi", "Lan", "Minh", "Nam",
         "Phương", "Quân", "Thảo", "Trang", "Vy"]
LAST = ["Nguyễn", "Trần", "Lê", "Phạm", "Hoàng", "Vũ", "Đặng", "Bùi"]
CITIES = ["Hồ Chí Minh", "Hà Nội", "Đà Nẵng"]
COMPANIES = ["Lotus Data", "Saigon Pixel", "Mekong Labs", "Red River Soft",
             "Hoi An Cloud", "Pho Analytics", "Banyan Systems", "Lantern AI"]
DOMAINS = ["fintech", "thương mại điện tử", "logistics", "y tế", "giáo dục"]
AVAILABILITY = ["immediately", "2_weeks", "1_month", "not_looking"]
ROLES = {
    "AI Engineer": ["Python", "PyTorch", "LLM", "LangChain", "Vector Search", "AWS", "Docker"],
    "Data Engineer": ["Python", "SQL", "Airflow", "Spark", "AWS", "Redshift"],
    "Backend Developer": ["Java", "Go", "Microservices", "PostgreSQL", "Docker", "Kafka"],
    "Frontend Developer": ["TypeScript", "React", "CSS", "Testing"],
    "DevOps Engineer": ["AWS", "Terraform", "Docker", "Kubernetes", "CI/CD"],
}


def months_ago(n):
    return TODAY - timedelta(days=30 * n)


def exp(company, title, start, end, skills, desc=None):
    return dict(company=company, title=title, start_date=start, end_date=end,
                skills=skills, description=desc or f"{title} tại {company}")


def make_history(role, n_jobs):
    pool, items, prev_start = ROLES[role], [], TODAY
    for i in range(n_jobs):
        if i == 0:
            end = None if rng.random() < 0.6 else TODAY - timedelta(days=rng.randint(30, 200))
        else:
            end = prev_start - timedelta(days=rng.randint(0, 60))
        start = (end or TODAY) - timedelta(days=rng.randint(10, 40) * 30)
        prev_start = start
        level = rng.choice(["", "", "Senior "])
        items.append(exp(rng.choice(COMPANIES), f"{level}{role}", start, end,
                         rng.sample(pool, k=min(len(pool), rng.randint(2, 4)))))
    return items


def special_candidates():
    return [
        dict(full_name="Nguyễn Minh Anh", headline="Senior AI Engineer", city="Hồ Chí Minh",
             availability="2_weeks", summary="Hồ sơ sạch, khoảng 6 năm kinh nghiệm AI/ML.",
             exps=[exp("Mekong Labs", "AI Engineer", months_ago(72), months_ago(30), ["Python", "PyTorch"]),
                   exp("Lantern AI", "Senior AI Engineer", months_ago(30), None,
                       ["Python", "LLM", "Vector Search", "AWS"])]),
        dict(full_name="Trần Quốc Bảo", headline="Backend Developer", city="Hà Nội",
             availability="immediately", summary="Thay đổi công việc thường xuyên.",
             exps=[exp(c, "Backend Developer", months_ago(s), months_ago(e) if e else None, ["Java", "PostgreSQL"])
                   for c, s, e in [("Saigon Pixel", 40, 32), ("Red River Soft", 32, 24),
                                   ("Banyan Systems", 24, 16), ("Pho Analytics", 16, 8),
                                   ("Hoi An Cloud", 8, None)]]),
        dict(full_name="Lê Thu Hà", headline="Data Engineer", city="Đà Nẵng",
             availability="1_month", summary="Có khoảng nghỉ dài giữa hai công việc.",
             exps=[exp("Pho Analytics", "Data Engineer", months_ago(60), months_ago(40), ["Python", "SQL", "Airflow"]),
                   exp("Lotus Data", "Data Engineer", months_ago(26), None, ["Python", "SQL", "AWS"])]),
        dict(full_name="Phạm Gia Huy", headline=None, city=None, availability="unknown",
             summary=None, exps=[]),
        dict(full_name="Hoàng Mai Linh", headline="DevOps Engineer", city="Hồ Chí Minh",
             availability="2_weeks", summary="Vừa làm toàn thời gian vừa nhận dự án freelance.",
             exps=[exp("Hoi An Cloud", "DevOps Engineer", months_ago(48), None, ["AWS", "Terraform", "Docker"]),
                   exp("Freelance", "DevOps Consultant", months_ago(30), months_ago(10), ["Kubernetes", "CI/CD"])]),
        dict(full_name="Vũ Đức Khải", headline="Senior AI Engineer", city="Hồ Chí Minh",
             availability="immediately", summary="Chức danh Senior nhưng thời gian làm việc ngắn.",
             exps=[exp("Banyan Systems", "Senior AI Engineer", months_ago(18), None, ["Python", "LLM"])]),
    ]


def random_candidates(n):
    out = []
    for _ in range(n):
        role = rng.choice(list(ROLES))
        out.append(dict(
            full_name=f"{rng.choice(LAST)} {rng.choice(FIRST)} {rng.choice(FIRST)}",
            headline=role, city=rng.choice(CITIES),
            availability=rng.choice(AVAILABILITY),
            summary=f"Làm việc trong lĩnh vực {rng.choice(DOMAINS)}.",
            exps=make_history(role, rng.randint(1, 4)),
        ))
    return out


def main():
    people = special_candidates() + random_candidates(34)
    with get_conn() as conn:
        conn.execute("TRUNCATE candidates CASCADE")
        for p in people:
            cid = conn.execute(
                "INSERT INTO candidates (full_name, headline, location_city, availability, summary) "
                "VALUES (%s, %s, %s, %s, %s) RETURNING id",
                (p["full_name"], p["headline"], p["city"], p["availability"], p["summary"]),
            ).fetchone()["id"]
            with conn.cursor() as cur:
                cur.executemany(
                    "INSERT INTO experiences (candidate_id, company, title, start_date, end_date, description, skills) "
                    "VALUES (%s, %s, %s, %s, %s, %s, %s)",
                    [(cid, e["company"], e["title"], e["start_date"], e["end_date"],
                      e["description"], e["skills"]) for e in p["exps"]],
                )
    print(f"Đã nạp {len(people)} ứng viên tổng hợp.")


if __name__ == "__main__":
    main()
```

Chạy (từ `backend/`):

```bash
python -m scripts.seed_candidates
```

Script chạy lại được: nó xóa bảng ứng viên rồi nạp lại. Tên công ty đều hư cấu.

## Bước 6: Tập truy vấn SQL

Mở psql:

```bash
docker compose exec postgres psql -U sourcia -d sourcia
```

**Truy vấn 1: số ứng viên theo thành phố**

```sql
SELECT location_city, COUNT(*) FROM candidates GROUP BY location_city ORDER BY 2 DESC;
```

**Truy vấn 2: ứng viên từng dùng Python**

```sql
SELECT DISTINCT c.full_name
FROM candidates c
JOIN experiences e ON e.candidate_id = c.id
WHERE 'Python' = ANY (e.skills);
```

**Truy vấn 3: số năm kinh nghiệm theo cách ngây thơ (cộng thẳng các khoảng)**

```sql
SELECT c.full_name,
       ROUND(SUM((COALESCE(e.end_date, CURRENT_DATE) - e.start_date) / 365.25)::numeric, 1) AS years_naive
FROM candidates c
LEFT JOIN experiences e ON e.candidate_id = c.id
GROUP BY c.id
ORDER BY years_naive DESC NULLS LAST
LIMIT 10;
```

Hãy tìm **Hoàng Mai Linh** (ứng viên chồng lấn). Con số của chị ấy bị phồng lên vì khoảng freelance được cộng thêm dù trùng thời gian với công việc chính. Đây chính là lý do Lab 5 phải gộp các khoảng chồng lấn trước khi tính.

Cũng nhìn **Phạm Gia Huy**: số năm là `NULL`, không phải 0. Thiếu dữ liệu và "0 năm" là hai điều khác nhau.

**Truy vấn 4: tìm khoảng trống hơn 6 tháng giữa các công việc**

```sql
SELECT full_name, gap_days
FROM (
    SELECT c.full_name,
           e.start_date - LAG(e.end_date) OVER (
               PARTITION BY e.candidate_id ORDER BY e.start_date) AS gap_days
    FROM candidates c
    JOIN experiences e ON e.candidate_id = c.id
) t
WHERE gap_days > 180;
```

Phải thấy **Lê Thu Hà** (khoảng 14 tháng). Thoát psql bằng `\q`.

**Thử thách tự làm:** viết truy vấn đếm số vị trí làm việc của mỗi ứng viên và tìm ai có từ 5 vị trí trở lên (ứng viên nhảy việc).

## Bước 7: Lớp truy cập dữ liệu

`backend/app/repo.py`:

```python
from psycopg.types.json import Jsonb

from app.db import get_conn
from app.schemas import ExtractionResult


def save_job(raw_text: str, result: ExtractionResult) -> str:
    with get_conn() as conn:
        row = conn.execute(
            "INSERT INTO jobs (raw_text, extraction, unverified_evidence) "
            "VALUES (%s, %s, %s) RETURNING id",
            (raw_text, Jsonb(result.extraction.model_dump()), Jsonb(result.unverified_evidence)),
        ).fetchone()
    return str(row["id"])


def get_job(job_id: str) -> dict | None:
    with get_conn() as conn:
        return conn.execute(
            "SELECT id, raw_text, extraction, unverified_evidence, status, created_at "
            "FROM jobs WHERE id = %s",
            (job_id,),
        ).fetchone()


def list_candidates(location: str | None = None, limit: int = 20, offset: int = 0) -> list[dict]:
    sql = "SELECT id, full_name, headline, location_city, availability FROM candidates"
    params: list = []
    if location:
        sql += " WHERE location_city = %s"
        params.append(location)
    sql += " ORDER BY full_name LIMIT %s OFFSET %s"
    params += [limit, offset]
    with get_conn() as conn:
        return conn.execute(sql, params).fetchall()


def get_candidate(candidate_id: str) -> dict | None:
    with get_conn() as conn:
        cand = conn.execute(
            "SELECT id, full_name, headline, location_city, availability, summary "
            "FROM candidates WHERE id = %s",
            (candidate_id,),
        ).fetchone()
        if cand is None:
            return None
        cand["experiences"] = conn.execute(
            "SELECT company, title, start_date, end_date, description, skills "
            "FROM experiences WHERE candidate_id = %s ORDER BY start_date DESC",
            (candidate_id,),
        ).fetchall()
        return cand
```

Chú ý: mọi giá trị đều truyền qua `%s` (tham số), **không bao giờ** ghép chuỗi vào câu SQL. Đây là cách chống SQL injection, và là thói quen bắt buộc.

## Bước 8: Thêm endpoint

Mở `backend/app/main.py`, bổ sung import:

```python
from uuid import UUID

from fastapi import FastAPI, HTTPException, Query

from app import repo
```

(Giữ các import của Lab 1 và Lab 2.) Thêm các endpoint, giữ nguyên `/health`, `/jd`, `/jd/extract`:

```python
@app.post("/jobs", status_code=201)
def create_job(req: JDRequest):
    try:
        result = extract_jd(req.text)
    except ExtractionError as exc:
        raise HTTPException(status_code=502, detail=str(exc))
    job_id = repo.save_job(req.text, result)
    return {"job_id": job_id, "result": result}


@app.get("/jobs/{job_id}")
def read_job(job_id: UUID):
    job = repo.get_job(str(job_id))
    if job is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy JD")
    return job


@app.get("/candidates")
def read_candidates(
    location: str | None = None,
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
):
    return repo.list_candidates(location, limit, offset)


@app.get("/candidates/{candidate_id}")
def read_candidate(candidate_id: UUID):
    cand = repo.get_candidate(str(candidate_id))
    if cand is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy ứng viên")
    return cand
```

Chạy API **trên máy** (Postgres chạy trong Docker, API chạy ngoài):

```bash
uvicorn app.main:app --reload
```

Thử ở `http://localhost:8000/docs`:

1. `GET /candidates` thấy danh sách, thử thêm `location=Hà Nội`.
2. Copy một `id`, gọi `GET /candidates/{id}` thấy lịch sử làm việc.
3. `POST /jobs` với một JD (cần đăng nhập AWS và biến môi trường của Lab 2 vì gọi Bedrock) rồi `GET /jobs/{job_id}`.

Nếu muốn thử `POST /jobs` mà **chưa muốn gọi Bedrock**, bạn vẫn có thể kiểm tra phần DB bằng test ở bước sau.

## Bước 9: Viết test

Test dùng Postgres local, và **tự bỏ qua** nếu Postgres chưa chạy. Test API dùng hàm trích xuất giả để không gọi Bedrock.

`backend/tests/test_db.py`:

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


def _make_result() -> ExtractionResult:
    return ExtractionResult(
        extraction=JDExtraction(job_title="Test Engineer", min_years_experience=3, locations=["Hà Nội"]),
        unverified_evidence=[],
        input_tokens=10,
        output_tokens=5,
    )


def _delete_job(job_id: str):
    with get_conn() as conn:
        conn.execute("DELETE FROM jobs WHERE id = %s", (job_id,))


def test_seed_loaded():
    assert len(repo.list_candidates(limit=100)) >= 40, "Chạy: python -m scripts.seed_candidates"


def test_job_roundtrip():
    job_id = repo.save_job("JD thử nghiệm đủ dài để lưu", _make_result())
    try:
        job = repo.get_job(job_id)
        assert job["status"] == "draft"
        assert job["extraction"]["min_years_experience"] == 3
    finally:
        _delete_job(job_id)


def test_candidate_detail_has_sorted_experiences():
    first = repo.list_candidates(limit=1)[0]
    cand = repo.get_candidate(str(first["id"]))
    starts = [e["start_date"] for e in cand["experiences"]]
    assert starts == sorted(starts, reverse=True)


def test_candidate_without_experience_returns_empty_list():
    people = repo.list_candidates(limit=100)
    huy = next(p for p in people if p["full_name"] == "Phạm Gia Huy")
    cand = repo.get_candidate(str(huy["id"]))
    assert cand["experiences"] == []


def test_api_create_job_with_fake_extraction(monkeypatch):
    monkeypatch.setattr("app.main.extract_jd", lambda text: _make_result())
    r = client.post("/jobs", json={"text": "Senior AI Engineer, 3+ years Python, LLM experience."})
    assert r.status_code == 201
    job_id = r.json()["job_id"]
    try:
        assert client.get(f"/jobs/{job_id}").status_code == 200
    finally:
        _delete_job(job_id)


def test_api_candidate_not_found():
    r = client.get("/candidates/00000000-0000-0000-0000-000000000000")
    assert r.status_code == 404
```

Chạy:

```bash
python -m pytest -v
```

Toàn bộ test của Lab 1, 2, 3 phải pass. Thử tắt Postgres (`docker compose stop postgres`) và chạy lại: các test DB sẽ được **skip**, các test khác vẫn pass.

## Bước 10: Commit

```bash
cd ..
git checkout -b lab-03-postgres
git add .
git commit -m "Lab 3: Postgres schema, migration, synthetic candidates, repo layer"
```

Kiểm tra `.gitignore` vẫn có `.env`. Mật khẩu local trong `docker-compose.yml` là mật khẩu giả cho môi trường dev nên commit được, nhưng đừng dùng lại nó ở bất kỳ nơi nào khác.

---

## Checklist hoàn thành Lab 3

- [ ] `docker compose ps` hiện postgres `healthy`
- [ ] `python -m scripts.migrate` chạy được 2 lần liên tiếp mà không lỗi
- [ ] Có 40 ứng viên (`SELECT COUNT(*) FROM candidates;`)
- [ ] Truy vấn 3 cho thấy Hoàng Mai Linh bị cộng trùng và Phạm Gia Huy là `NULL`
- [ ] Truy vấn 4 tìm ra Lê Thu Hà
- [ ] `GET /candidates` và `GET /candidates/{id}` hoạt động
- [ ] `python -m pytest -v` pass toàn bộ
- [ ] Đã commit trên nhánh `lab-03-postgres`

## Lỗi thường gặp

| Triệu chứng | Cách xử lý |
|---|---|
| `port is already allocated` (5432) | Máy đã có Postgres. Đổi `"5433:5432"` trong compose và đặt `DATABASE_URL` dùng cổng 5433. |
| `connection refused` hoặc `Connection timeout` | Postgres chưa chạy hoặc chưa healthy. `docker compose up -d postgres`, đợi vài giây. |
| `password authentication failed` | Volume cũ còn mật khẩu khác. Chạy `docker compose down -v` (xóa dữ liệu) rồi bật lại, migrate và seed lại. |
| `relation "candidates" does not exist` | Chưa chạy `python -m scripts.migrate`. |
| `ModuleNotFoundError: psycopg` | Chưa `pip install -r requirements-dev.txt` trong đúng venv. |
| Tiếng Việt hiển thị lỗi trong terminal Windows | Đặt `chcp 65001` hoặc dùng Windows Terminal; dữ liệu trong DB vẫn đúng. |
| `invalid input syntax for type uuid` | Bạn truyền id không phải UUID. Endpoint đã chặn bằng kiểu `UUID`, lỗi này chỉ xuất hiện khi gọi repo trực tiếp. |

## Câu hỏi tự kiểm tra

1. Vì sao lưu lịch sử làm việc theo từng vị trí thay vì một cột "số năm kinh nghiệm"?
2. Vì sao `end_date` cho phép NULL, và vì sao số năm của ứng viên không có kinh nghiệm là `NULL` chứ không phải 0?
3. Vì sao truyền giá trị bằng `%s` thay vì ghép chuỗi vào SQL?
4. Vì sao test DB tự bỏ qua khi Postgres không chạy?

*(Đáp án: 1. Để tính số năm từ dữ liệu thật, xử lý chồng lấn, khoảng trống và dẫn chứng từng kỹ năng thay vì tin một con số. 2. NULL = đang làm; "không có dữ liệu" khác "0 năm", và phân biệt được thì mới ghi "chưa xác minh" đúng. 3. Chống SQL injection. 4. Để máy không có DB vẫn chạy được phần test còn lại, không báo lỗi giả.)*

---

**Tiếp theo:** Lab 4, vector search local (OpenSearch bằng Docker, tạo embedding cho ứng viên). Lưu ý OpenSearch ở máy local cần khoảng 1-2 GB RAM trống.