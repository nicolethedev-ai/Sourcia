# Lab 13: Tìm kiếm vector bằng pgvector (thay cho OpenSearch trên AWS)

**Dự án:** Sourcia
**Thời gian:** khoảng 3-4 giờ
**Kết quả:** tìm kiếm ngữ nghĩa chạy **ngay trong Aurora PostgreSQL** bằng pgvector, không cần dịch vụ nào mới trên AWS. Luồng `POST /searches` dùng nó để lấy nhóm ứng viên trước khi chấm điểm.

> Lab này thay thế "Lab 13: OpenSearch trên AWS" trong kế hoạch ban đầu. Lab 4 (OpenSearch bằng Docker trên máy bạn) vẫn có giá trị: nó là cơ sở để bạn **so sánh** hai cách làm.

## Câu trả lời ngắn cho "có thể thay bằng pgvector hoặc thứ miễn phí không?"

**Có, và với quy mô của Sourcia thì đây là lựa chọn tốt hơn.** Lý do: bạn đã có Aurora, nên pgvector chỉ là một **tiện ích** (extension) cài vào DB đang chạy, không thêm dịch vụ, không thêm hóa đơn theo giờ. OpenSearch trên AWS là khoản đắt nhất của dự án và bạn chỉ dùng cho vài chục (hoặc vài nghìn) ứng viên.

| Lựa chọn | Chi phí thêm | Vận hành | Hợp khi | Nhận xét cho Sourcia |
|---|---|---|---|---|
| **pgvector trên Aurora** (lab này) | Gần như 0 (thêm một ít lưu trữ) | Một hệ thống duy nhất; ứng viên và vector nằm cùng nơi, cùng giao dịch | Đến khoảng vài trăm nghìn vector, đôi khi hơn nếu cấp đủ bộ nhớ | **Chọn.** |
| OpenSearch (managed hoặc Serverless) | **Cao, tính theo giờ**; Serverless còn có mức tối thiểu | Thêm một cụm; phải **đồng bộ** dữ liệu từ Postgres | Hàng triệu vector, lưu lượng lớn, tìm kiếm kết hợp từ khóa + vector, phân tích dữ liệu | Quá mức cần thiết lúc này. |
| Vector trong bộ nhớ của ứng dụng (numpy/FAISS) | 0 | Phải nạp lại mỗi lần container khởi động; mỗi task giữ một bản riêng | Rất ít vector, thử nghiệm nhanh | Không hợp khi chạy nhiều task. |
| Dịch vụ vector khác của AWS (ví dụ S3 Vectors) | Tính theo lượng dùng | Dịch vụ riêng, mới | Kho vector lớn, truy vấn thưa | Có thể xem xét sau; hãy kiểm tra trạng thái và giá hiện tại trước khi chọn. |
| Bedrock Knowledge Bases | Phụ thuộc kho vector phía sau (thường là OpenSearch Serverless hoặc Aurora) | Quản lý hộ phần nạp dữ liệu | Hỏi đáp trên tài liệu | Không khớp mô hình chấm điểm có bằng chứng của Sourcia. |

### Cái giá của pgvector (nói thật)

- **Dùng chung tài nguyên với DB giao dịch:** tìm kiếm vector nặng có thể tranh bộ nhớ và CPU với các truy vấn thường.
- **Chỉ mục HNSW phải nằm trong bộ nhớ** để nhanh: số vector lớn thì cần nhiều ACU hơn (tiền theo giờ khi Aurora hoạt động).
- **Lọc kết hợp tìm kiếm gần đúng có bẫy** (mục "Ghi chú về scale").
- **Không có sẵn** tìm kiếm từ khóa chuyên dụng (BM25), phân tích, hay cân bằng tải riêng như OpenSearch.

Đó là lý do bài benchmark ở Bước 5 quan trọng: bạn **đo** rồi quyết định, thay vì tin lời mình.

### Điều phải làm với CV (đừng bỏ qua)

Nếu CV hiện có dòng kiểu *"semantic vector search via Amazon OpenSearch"* thì **sau lab này dòng đó không còn đúng**. Đừng để CV nói điều hệ thống không làm. Hãy sửa thành đúng thứ bạn đã làm, ví dụ:

> *"Implemented semantic candidate retrieval with pgvector (HNSW) on Amazon Aurora PostgreSQL, using Amazon Bedrock embeddings; benchmarked recall and latency against OpenSearch before choosing it."*

Câu cuối chỉ ghi nếu bạn **thật sự đã chạy phép so sánh** (thực nghiệm 2 và 3 giúp bạn làm điều này). Một quyết định kiến trúc có số đo đứng sau thường gây ấn tượng hơn một danh sách dịch vụ.

## Chi phí

| Thành phần | Nhãn | Ghi chú |
|---|---|---|
| Extension pgvector | **[MIỄN PHÍ]** | Dùng Aurora đã có từ Lab 10. |
| Lưu trữ vector | **[TỐN TIỀN NHẸ]** | Mỗi vector 512 chiều khoảng 2 KB, cộng chỉ mục. Với dữ liệu mẫu thì không đáng kể. |
| Aurora (tính toán) | Như Lab 10 | Có thể lên ACU cao hơn một chút khi đánh chỉ mục hoặc chạy benchmark, rồi tự tạm dừng. |
| Embedding bằng Bedrock | **[TỐN TIỀN NHẸ]** | Khoảng 40 lần cho ứng viên, mỗi truy vấn thêm một lần. Có cơ chế **bỏ qua hồ sơ không đổi** nên chạy lại không tốn thêm. |
| Benchmark trên máy local | **[MIỄN PHÍ]** | Dùng dữ liệu ngẫu nhiên, không gọi Bedrock. |
| ALB + task (khi bật `up.sh`) | **[TỐN TIỀN THEO GIỜ]** | Như Lab 9-12. |
| OpenSearch trên AWS | **Không tạo** | Đây chính là khoản bạn tránh được. |

**Lab này không tạo tài nguyên AWS mới**, nên `docs/aws-resources.md` không có dòng mới (chỉ ghi lại quyết định "dùng pgvector thay OpenSearch").

> **Quy ước chi phí:** **[MIỄN PHÍ]** / **[TỐN TIỀN NHẸ]** / **[TỐN TIỀN THEO GIỜ]**. Chi tiết xem `cost-control-and-pause-guide.md`.

## Mục tiêu

Sau lab này bạn có:

- [ ] Postgres (local và Aurora) có extension `vector` và bảng `candidate_embeddings` có chỉ mục HNSW
- [ ] Script đánh chỉ mục **bỏ qua hồ sơ không đổi** (không gọi Bedrock lại vô ích)
- [ ] `RETRIEVAL_MODE=pgvector` làm việc trong luồng `/searches`; OpenSearch chỉ còn là công cụ thử nghiệm ở máy local
- [ ] Kết quả benchmark của chính bạn: chính xác (recall) và độ trễ của chỉ mục so với quét toàn bộ
- [ ] Image sản phẩm nhẹ hơn (bỏ `opensearch-py` khỏi phần chạy thật)
- [ ] Test chạy offline (và test DB tự bỏ qua nếu chưa có pgvector)
- [ ] CV được sửa cho đúng

## Khái niệm cần biết

| Thuật ngữ | Hiểu đơn giản |
|---|---|
| **pgvector** | Tiện ích của PostgreSQL thêm kiểu dữ liệu `vector` và phép đo khoảng cách giữa các vector. |
| **`<=>`** | Toán tử khoảng cách cosine của pgvector. Càng nhỏ càng giống. Độ tương đồng = `1 - khoảng cách`. |
| **Quét chính xác (exact)** | So sánh với mọi vector rồi sắp xếp. Luôn đúng, chậm khi dữ liệu lớn. |
| **HNSW** | Chỉ mục gần đúng dạng đồ thị: nhanh hơn rất nhiều nhưng có thể bỏ sót vài kết quả. |
| **Recall@k** | Trong k kết quả đúng (từ quét chính xác), chỉ mục tìm lại được bao nhiêu. 1,0 là hoàn hảo. |
| **`ef_search`** | Mức "kỹ lưỡng" lúc tìm: lớn hơn thì chính xác hơn nhưng chậm hơn. |
| **Băm hồ sơ (profile hash)** | Mã rút gọn của văn bản hồ sơ + model + số chiều. Nếu không đổi thì không cần tạo embedding lại. |

---

## Bước 1: Chuẩn bị (miễn phí, trên máy)

### 1.1 Đổi image Postgres local sang bản có pgvector

Image `postgres:16` chuẩn **không có** pgvector. Trong `docker-compose.yml`, đổi dòng image của dịch vụ `postgres`:

```yaml
  postgres:
    image: pgvector/pgvector:pg16
```

Rồi:

```bash
docker compose pull postgres
docker compose up -d postgres
docker compose exec postgres psql -U sourcia -d sourcia -c "SELECT name, default_version FROM pg_available_extensions WHERE name='vector';"
```

Phải thấy một dòng `vector`. Dữ liệu cũ vẫn dùng được (cùng phiên bản chính 16). Nếu gặp cảnh báo lạ (ví dụ về collation) hoặc không khởi động được, cách đơn giản là tạo lại DB local vì dữ liệu chỉ là dữ liệu mẫu: `docker compose down -v`, `docker compose up -d postgres`, rồi `python -m scripts.migrate` và `python -m scripts.seed_candidates` (lưu ý `-v` cũng xóa dữ liệu OpenSearch local, cần lập chỉ mục lại nếu bạn muốn so sánh ở thực nghiệm 2).

### 1.2 Tách thư viện của phần chạy thật và phần thử nghiệm

`opensearch-py` chỉ còn phục vụ thử nghiệm ở máy local. Chuyển nó khỏi `backend/requirements.txt` sang `backend/requirements-dev.txt`:

`backend/requirements.txt` (bỏ dòng `opensearch-py`):

```
fastapi
uvicorn[standard]
boto3
psycopg[binary,pool]
langgraph
langgraph-checkpoint-postgres
```

`backend/requirements-dev.txt`:

```
-r requirements.txt
pytest
httpx
opensearch-py
```

```bash
cd backend && source .venv/bin/activate && pip install -r requirements-dev.txt && cd ..
```

Image Docker (chỉ cài `requirements.txt`) nhẹ hơn và ít thư viện cần cập nhật bảo mật hơn.

### 1.3 Migration 005

`backend/db/migrations/005_pgvector.sql`:

```sql
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE candidate_embeddings (
    candidate_id uuid PRIMARY KEY REFERENCES candidates (id) ON DELETE CASCADE,
    model_id     text        NOT NULL,
    profile_hash text        NOT NULL,
    embedding    vector(512) NOT NULL,
    updated_at   timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX idx_candidate_embeddings_hnsw
    ON candidate_embeddings USING hnsw (embedding vector_cosine_ops)
    WITH (m = 16, ef_construction = 64);
```

Quyết định thiết kế:

- **Bảng riêng cho vector** thay vì thêm cột vào `candidates`: bảng ứng viên gọn, và dễ thay đổi cách tạo vector.
- **`model_id` và `profile_hash`**: biết vector nào tạo bằng model nào và từ văn bản nào; thay model hoặc đổi hồ sơ thì phát hiện được và tạo lại.
- **`ON DELETE CASCADE`**: xóa ứng viên là xóa luôn vector. Không có chuyện vector mồ côi (khác với OpenSearch, nơi phải tự đồng bộ).
- **`vector(512)`**: số chiều cố định theo model ở Lab 4. Đổi số chiều nghĩa là cần migration mới.

```bash
cd backend
python -m scripts.migrate
docker compose exec postgres psql -U sourcia -d sourcia -c "SELECT extname, extversion FROM pg_extension WHERE extname='vector';"
```

(Chạy lệnh `docker compose` từ thư mục gốc.) Phải thấy `vector` và một phiên bản.

## Bước 2: Viết mã

### 2.1 `backend/app/profiles.py`: phần dùng chung

Chuyển hai hàm `candidate_profile_text` và `query_text_from_extraction` từ `search_index.py` sang file mới, và thêm hai hàm tiện ích. Việc tách này giúp phần chạy thật không phụ thuộc vào `opensearch-py`.

```python
import hashlib
from collections.abc import Sequence

from app.schemas import JDExtraction


def candidate_profile_text(c: dict) -> str:
    """Văn bản dùng để tạo embedding. CỐ Ý không đưa tên và địa điểm vào."""
    parts = []
    if c.get("headline"):
        parts.append(f"Headline: {c['headline']}")
    if c.get("summary"):
        parts.append(f"Summary: {c['summary']}")
    for e in c.get("experiences", []):
        skills = ", ".join(e["skills"])
        desc = e.get("description") or ""
        parts.append(f"Experience: {e['title']} at {e['company']}. Skills: {skills}. {desc}".strip())
    return "\n".join(parts)


def query_text_from_extraction(ex: JDExtraction) -> str:
    must = [r.skill for r in ex.requirements if r.kind == "must_have"]
    nice = [r.skill for r in ex.requirements if r.kind == "nice_to_have"]
    unclear = [r.skill for r in ex.requirements if r.kind == "unclear"]
    parts = []
    if ex.job_title:
        parts.append(f"Job title: {ex.job_title}")
    if must:
        parts.append("Must have: " + ", ".join(must))
    if nice:
        parts.append("Nice to have: " + ", ".join(nice))
    if unclear:
        parts.append("Also mentioned: " + ", ".join(unclear))
    if ex.domain:
        parts.append(f"Domain: {ex.domain}")
    return ". ".join(parts)


def profile_hash(text: str, model_id: str, dim: int) -> str:
    """Đổi văn bản, model hoặc số chiều thì mã băm đổi, nghĩa là cần tạo embedding lại."""
    return hashlib.sha256(f"{model_id}|{dim}|{text}".encode("utf-8")).hexdigest()


def vector_literal(vector: Sequence[float]) -> str:
    """Chuỗi '[0.1,0.2,...]' để truyền cho Postgres rồi ép kiểu ::vector (không cần thư viện thêm)."""
    return "[" + ",".join(f"{float(x):.8g}" for x in vector) + "]"
```

Trong `backend/app/search_index.py`, **xóa** định nghĩa hai hàm `candidate_profile_text` và `query_text_from_extraction`, và thay bằng một dòng import để mã và test cũ vẫn chạy:

```python
from app.profiles import candidate_profile_text, query_text_from_extraction  # noqa: F401
```

### 2.2 Hàm truy cập dữ liệu

Thêm vào `backend/app/repo.py` (import thêm `from app.profiles import vector_literal`):

```python
def upsert_embedding(candidate_id: str, model_id: str, profile_hash: str,
                     vector: list[float]) -> None:
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO candidate_embeddings (candidate_id, model_id, profile_hash, embedding) "
            "VALUES (%s, %s, %s, %s::vector) "
            "ON CONFLICT (candidate_id) DO UPDATE SET model_id = EXCLUDED.model_id, "
            "profile_hash = EXCLUDED.profile_hash, embedding = EXCLUDED.embedding, "
            "updated_at = now()",
            (candidate_id, model_id, profile_hash, vector_literal(vector)),
        )


def embedding_hashes() -> dict[str, str]:
    """candidate_id → profile_hash của vector đang lưu (để bỏ qua hồ sơ không đổi)."""
    with get_conn() as conn:
        rows = conn.execute("SELECT candidate_id, profile_hash FROM candidate_embeddings").fetchall()
    return {str(r["candidate_id"]): r["profile_hash"] for r in rows}


def search_by_vector(vector: list[float], k: int = 10, location: str | None = None,
                     ef_search: int | None = None) -> list[dict]:
    literal = vector_literal(vector)
    sql = ("SELECT c.id, c.full_name, c.headline, c.location_city, "
           "1 - (e.embedding <=> %s::vector) AS similarity "
           "FROM candidate_embeddings e JOIN candidates c ON c.id = e.candidate_id ")
    params: list = [literal]
    if location:
        sql += "WHERE c.location_city = %s "
        params.append(location)
    sql += "ORDER BY e.embedding <=> %s::vector LIMIT %s"
    params += [literal, k]
    with get_conn() as conn:
        if ef_search:
            conn.execute(f"SET LOCAL hnsw.ef_search = {int(ef_search)}")
        rows = conn.execute(sql, params).fetchall()
    return [{"candidate_id": str(r["id"]), "full_name": r["full_name"],
             "headline": r["headline"], "location_city": r["location_city"],
             "similarity": float(r["similarity"])} for r in rows]
```

Điều cần để ý: giá trị luôn truyền qua tham số `%s` (an toàn với SQL injection); riêng `ef_search` được ép `int(...)` vì `SET` không nhận tham số.

### 2.3 Script đánh chỉ mục (bỏ qua hồ sơ không đổi)

`backend/scripts/index_pgvector.py`:

```python
import argparse

from app import repo
from app.config import EMBEDDING_DIM, EMBEDDING_MODEL_ID
from app.embeddings import embed_text, get_bedrock_client
from app.profiles import candidate_profile_text, profile_hash


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--force", action="store_true", help="Tạo embedding lại cho tất cả")
    args = parser.parse_args()

    bedrock = get_bedrock_client()
    existing = {} if args.force else repo.embedding_hashes()
    calls = unchanged = 0
    skipped: list[str] = []
    total_tokens = 0

    for c in repo.all_candidates_full():
        text = candidate_profile_text(c)
        if not text.strip():
            skipped.append(c["full_name"])
            continue
        digest = profile_hash(text, EMBEDDING_MODEL_ID, EMBEDDING_DIM)
        if existing.get(str(c["id"])) == digest:
            unchanged += 1
            continue
        vector, tokens = embed_text(text, bedrock)
        repo.upsert_embedding(str(c["id"]), EMBEDDING_MODEL_ID, digest, vector)
        calls += 1
        total_tokens += tokens

    print(f"Gọi Bedrock: {calls} lần ({total_tokens} token). Không đổi, bỏ qua: {unchanged}.")
    if skipped:
        print("Bỏ qua (không đủ dữ liệu để tạo embedding):", ", ".join(skipped))


if __name__ == "__main__":
    main()
```

Dòng "Gọi Bedrock: N lần" là thứ bạn sẽ dùng ở thực nghiệm 1 để **chứng minh** cơ chế tiết kiệm hoạt động.

### 2.4 Công thức truy xuất trong luồng

Trong `backend/app/config.py`, đổi giá trị mặc định:

```python
RETRIEVAL_MODE = os.getenv("RETRIEVAL_MODE", "pgvector")   # "pgvector" | "all" | "opensearch" (chỉ local)
```

Trong `backend/app/deps.py`, **thay** hàm `_retrieve` bằng:

```python
def _retrieve(ex: JDExtraction) -> list[str]:
    if RETRIEVAL_MODE == "all":
        return repo.all_candidate_ids()

    from app.embeddings import embed_text
    from app.profiles import query_text_from_extraction

    if RETRIEVAL_MODE not in ("pgvector", "opensearch"):
        raise ValueError(f"RETRIEVAL_MODE không hợp lệ: {RETRIEVAL_MODE!r}")

    vector, _ = embed_text(query_text_from_extraction(ex))
    if RETRIEVAL_MODE == "pgvector":
        return [h["candidate_id"] for h in repo.search_by_vector(vector, RETRIEVE_K)]

    # Chế độ cũ (Lab 4): chỉ dùng ở máy local khi muốn so sánh.
    from app.search_index import get_os_client, search_candidates
    return [h["candidate_id"] for h in search_candidates(get_os_client(), vector, k=RETRIEVE_K)]
```

Hai điểm đáng nhớ:

- **Không im lặng chuyển sang chế độ khác** khi cấu hình sai: tên chế độ lạ thì báo lỗi ngay. Lỗi cấu hình thầm lặng là loại khó phát hiện nhất.
- `opensearch-py` chỉ được import **trong nhánh `opensearch`**, nên image sản phẩm không có nó vẫn chạy bình thường.

### 2.5 Script thử tìm kiếm (và so sánh với OpenSearch)

`backend/scripts/try_pgsearch.py`:

```python
import argparse
from pathlib import Path

from app import repo
from app.embeddings import embed_text
from app.profiles import query_text_from_extraction


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("query", nargs="?", help="Câu truy vấn tự do")
    parser.add_argument("--jd", help="File JD (gọi Bedrock để trích xuất, tốn thêm một lần)")
    parser.add_argument("--location", help="Lọc theo thành phố, ví dụ 'Hà Nội'")
    parser.add_argument("-k", type=int, default=10)
    parser.add_argument("--ef-search", type=int, help="Mức kỹ lưỡng của HNSW (mặc định 40)")
    parser.add_argument("--compare-opensearch", action="store_true",
                        help="So sánh với OpenSearch local của Lab 4 (cần đang chạy và đã lập chỉ mục)")
    args = parser.parse_args()

    if args.jd:
        from app.extraction import extract_jd
        text = query_text_from_extraction(extract_jd(Path(args.jd).read_text(encoding="utf-8")).extraction)
    elif args.query:
        text = args.query
    else:
        parser.error("Cần một câu truy vấn hoặc --jd")

    print("Truy vấn:", text)
    vector, tokens = embed_text(text)
    hits = repo.search_by_vector(vector, k=args.k, location=args.location, ef_search=args.ef_search)
    print(f"(token embedding: {tokens})\n")
    for i, h in enumerate(hits, 1):
        print(f"{i:>2}. {h['similarity']:.3f}  {h['full_name']:<24} "
              f"{(h['headline'] or '-'):<22} {h['location_city'] or '-'}")

    if args.compare_opensearch:
        from app.search_index import get_os_client, search_candidates
        os_hits = search_candidates(get_os_client(), vector, k=args.k, location=args.location)
        mine = {h["candidate_id"] for h in hits}
        theirs = {h["candidate_id"] for h in os_hits}
        print(f"\nTrùng với OpenSearch: {len(mine & theirs)}/{args.k}")
        print("Chỉ có ở pgvector:", sorted(h["full_name"] for h in hits if h["candidate_id"] not in theirs))
        print("Chỉ có ở OpenSearch:", sorted(h["full_name"] for h in os_hits if h["candidate_id"] not in mine))


if __name__ == "__main__":
    main()
```

### 2.6 Script benchmark (dữ liệu ngẫu nhiên, miễn phí)

Không gọi Bedrock: sinh vector ngẫu nhiên trong DB rồi so sánh quét chính xác với chỉ mục HNSW.

`backend/scripts/bench_vectors.py`:

```python
import sys
import time

from app.db import get_conn

DIM = 512
QUERIES = 20
K = 10


def timed(fn):
    start = time.perf_counter()
    result = fn()
    return result, (time.perf_counter() - start) * 1000


def top_ids(conn, qvec: str) -> list[int]:
    rows = conn.execute(
        "SELECT id FROM bench_vectors ORDER BY embedding <=> %s::vector LIMIT %s", (qvec, K)
    ).fetchall()
    return [r["id"] for r in rows]


def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 20000
    keep = "--keep" in sys.argv
    with get_conn() as conn:
        conn.execute("DROP TABLE IF EXISTS bench_vectors")
        conn.execute(f"CREATE TABLE bench_vectors (id int PRIMARY KEY, embedding vector({DIM}))")
        _, ms = timed(lambda: conn.execute(
            f"INSERT INTO bench_vectors SELECT g, "
            f"ARRAY(SELECT random() - 0.5 + 0 * g FROM generate_series(1, {DIM}))::vector({DIM}) "
            f"FROM generate_series(1, %s) g", (n,)))
        print(f"Sinh {n} vector ngẫu nhiên: {ms / 1000:.1f}s")
        conn.execute("ANALYZE bench_vectors")

        queries = [r["embedding"] for r in conn.execute(
            "SELECT embedding FROM bench_vectors ORDER BY random() LIMIT %s", (QUERIES,)).fetchall()]

        # Quét chính xác: tắt chỉ mục
        conn.execute("SET enable_indexscan = off")
        exact, exact_ms = [], 0.0
        for q in queries:
            ids, ms = timed(lambda: top_ids(conn, q))
            exact.append(ids)
            exact_ms += ms
        conn.execute("SET enable_indexscan = on")

        conn.execute("SET maintenance_work_mem = '512MB'")
        _, build_ms = timed(lambda: conn.execute(
            "CREATE INDEX idx_bench_hnsw ON bench_vectors USING hnsw (embedding vector_cosine_ops) "
            "WITH (m = 16, ef_construction = 64)"))
        size_mb = conn.execute("SELECT pg_relation_size('idx_bench_hnsw') / 1048576.0 AS mb").fetchone()["mb"]

        plan = conn.execute("EXPLAIN SELECT id FROM bench_vectors ORDER BY embedding <=> %s::vector LIMIT 10",
                            (queries[0],)).fetchall()
        print("Kế hoạch truy vấn:", " | ".join(r["QUERY PLAN"].strip() for r in plan[:3]))

        print(f"\nN={n}  Dựng chỉ mục: {build_ms / 1000:.1f}s  Kích thước chỉ mục: {size_mb:.0f} MB")
        print(f"Quét chính xác: {exact_ms / QUERIES:.1f} ms/truy vấn\n")
        print(f"{'ef_search':>10} {'ms/truy vấn':>12} {'recall@10':>10}")
        for ef in (10, 40, 100, 200):
            conn.execute(f"SET hnsw.ef_search = {ef}")
            approx_ms, recall = 0.0, 0.0
            for q, truth in zip(queries, exact):
                ids, ms = timed(lambda: top_ids(conn, q))
                approx_ms += ms
                recall += len(set(ids) & set(truth)) / K
            print(f"{ef:>10} {approx_ms / QUERIES:>12.1f} {recall / QUERIES:>10.2f}")

        if not keep:
            conn.execute("DROP TABLE bench_vectors")


if __name__ == "__main__":
    main()
```

Lưu ý quan trọng về cách đọc kết quả:

- Vector **ngẫu nhiên** là trường hợp **xấu nhất** cho chỉ mục gần đúng (không có cấu trúc để đồ thị tận dụng). Embedding thật có nhóm và cụm nên recall thường **cao hơn** con số bạn đo. Hãy dùng benchmark để thấy **xu hướng** (độ trễ giảm bao nhiêu, recall đổi thế nào theo `ef_search`), không coi nó là số tuyệt đối cho dữ liệu thật.
- Trên máy local đừng chọn `N` quá lớn: 20.000 là đủ để thấy sự khác biệt. Bảng tạm `bench_vectors` bị xóa khi chạy xong (trừ khi thêm `--keep`).

### 2.7 Test (offline)

`backend/tests/test_profiles.py`:

```python
from app.profiles import profile_hash, vector_literal


def test_vector_literal_formatting():
    assert vector_literal([1, 0.5, 0.123456789]) == "[1,0.5,0.12345679]"


def test_profile_hash_changes_with_text_model_and_dimension():
    base = profile_hash("hồ sơ A", "titan-v2", 512)
    assert base == profile_hash("hồ sơ A", "titan-v2", 512)          # ổn định
    assert base != profile_hash("hồ sơ B", "titan-v2", 512)          # đổi hồ sơ
    assert base != profile_hash("hồ sơ A", "other-model", 512)       # đổi model
    assert base != profile_hash("hồ sơ A", "titan-v2", 1024)         # đổi số chiều
```

`backend/tests/test_retrieval_modes.py`:

```python
import pytest

from app import deps
from app.schemas import JDExtraction


def test_retrieve_all(monkeypatch):
    monkeypatch.setattr(deps, "RETRIEVAL_MODE", "all")
    monkeypatch.setattr(deps.repo, "all_candidate_ids", lambda: ["a", "b"])
    assert deps._retrieve(JDExtraction()) == ["a", "b"]


def test_retrieve_pgvector(monkeypatch):
    monkeypatch.setattr(deps, "RETRIEVAL_MODE", "pgvector")
    monkeypatch.setattr("app.embeddings.embed_text", lambda text: ([0.1, 0.2], 3))
    monkeypatch.setattr(deps.repo, "search_by_vector",
                        lambda vector, k: [{"candidate_id": "x"}, {"candidate_id": "y"}])
    assert deps._retrieve(JDExtraction(job_title="AI Engineer")) == ["x", "y"]


def test_unknown_mode_fails_loudly(monkeypatch):
    monkeypatch.setattr(deps, "RETRIEVAL_MODE", "magic")
    with pytest.raises(ValueError, match="RETRIEVAL_MODE"):
        deps._retrieve(JDExtraction())
```

`backend/tests/test_pgvector_db.py` (tự bỏ qua nếu DB chưa có pgvector):

```python
import pytest

from app import repo
from app.db import get_conn
from app.profiles import vector_literal


def _pgvector_ready() -> bool:
    try:
        with get_conn() as conn:
            row = conn.execute("SELECT to_regclass('candidate_embeddings') AS t").fetchone()
            return row["t"] is not None
    except Exception:
        return False


pytestmark = pytest.mark.skipif(not _pgvector_ready(),
                                reason="Postgres chưa có pgvector hoặc chưa chạy migration 005")


def _vec(*head: float) -> list[float]:
    return list(head) + [0.0] * (512 - len(head))


def test_search_orders_by_similarity_and_filters_by_city():
    ids: list[str] = []
    cases = [("TEST-A", "TestCity", _vec(1.0)), ("TEST-B", "TestCity", _vec(0.9, 0.1)),
             ("TEST-C", "TestCity", _vec(0.0, 1.0)), ("TEST-D", "OtherCity", _vec(1.0))]
    try:
        with get_conn() as conn:
            for name, city, vec in cases:
                row = conn.execute("INSERT INTO candidates (full_name, location_city) "
                                   "VALUES (%s, %s) RETURNING id", (name, city)).fetchone()
                ids.append(str(row["id"]))
                conn.execute("INSERT INTO candidate_embeddings (candidate_id, model_id, profile_hash, embedding) "
                             "VALUES (%s, 'test', 'h', %s::vector)", (row["id"], vector_literal(vec)))
        hits = repo.search_by_vector(_vec(1.0), k=10, location="TestCity")
        assert [h["full_name"] for h in hits] == ["TEST-A", "TEST-B", "TEST-C"]
        assert hits[0]["similarity"] > hits[1]["similarity"] > hits[2]["similarity"]
    finally:
        with get_conn() as conn:
            conn.execute("DELETE FROM candidates WHERE id = ANY(%s::uuid[])", (ids,))
```

Bài test cuối dùng **ứng viên giả có thành phố riêng** (`TestCity`) nên không đụng dữ liệu thật và dọn sạch sau khi chạy.

```bash
cd backend
python -m pytest -v
cd ..
```

Toàn bộ test từ Lab 1 đến Lab 13 phải pass.

## Bước 3: Chạy trên máy local

Đặt biến như các lab trước (`AWS_PROFILE`, `AWS_REGION`, `BEDROCK_MODEL_ID`, và **`BEDROCK_REGION`** nếu model của bạn ở region khác; nhớ `aws sso login`). Từ `backend/`:

```bash
python -m scripts.seed_candidates          # nếu bạn vừa tạo lại DB; nếu không thì bỏ qua
python -m scripts.index_pgvector           # lần đầu: gọi Bedrock khoảng 39 lần, [TỐN TIỀN NHẸ]
python -m scripts.index_pgvector           # lần hai: phải gọi 0 lần
```

### Thực nghiệm 1: cơ chế tiết kiệm chi phí

| | Lần 1 | Lần 2 | Sau khi sửa một hồ sơ rồi chạy lại |
|---|---|---|---|
| "Gọi Bedrock: N lần" | | | |

Để làm cột thứ ba: sửa `summary` của một ứng viên (ví dụ bằng `UPDATE` trong psql), chạy lại script và xem số lần gọi. Kết quả phải đúng 1. Đây là lý do `profile_hash` có mặt: tạo embedding lại chỉ khi **cần**.

Chạy truy vấn mẫu, so sánh với bảng ghi nhận ở Lab 4:

```bash
python -m scripts.try_pgsearch "Python LLM vector search AWS"
python -m scripts.try_pgsearch "Java Go microservices Kafka"
python -m scripts.try_pgsearch "React TypeScript"
python -m scripts.try_pgsearch "Terraform Kubernetes CI/CD"
python -m scripts.try_pgsearch "Python LLM vector search AWS" --location "Hà Nội" -k 5
```

### Thực nghiệm 2: pgvector có cho kết quả giống OpenSearch không? (tùy chọn)

Cần OpenSearch local đang chạy và đã lập chỉ mục từ Lab 4 (`docker compose up -d opensearch`, `python -m scripts.index_candidates --recreate`; nhớ tắt khi xong).

```bash
python -m scripts.try_pgsearch "Python LLM vector search AWS" --compare-opensearch
```

| Truy vấn | Trùng/10 | Chỉ có ở pgvector | Chỉ có ở OpenSearch |
|---|---|---|---|
| Python LLM... | | | |
| Java Go... | | | |
| React TypeScript | | | |
| Terraform... | | | |

Với 39 vector, cả hai đều gần như **chính xác**, nên kỳ vọng độ trùng rất cao (khác biệt nhỏ có thể do cách quy đổi điểm hoặc thứ tự khi điểm bằng nhau). Nếu thấy khác nhiều, hãy tìm nguyên nhân (ví dụ cùng vector truy vấn nhưng hai nơi đang chứa vector của các phiên bản hồ sơ khác nhau).

## Bước 4: Xem chỉ mục thật sự làm gì ở quy mô nhỏ

```bash
docker compose exec postgres psql -U sourcia -d sourcia
```

Trong psql (cần một vector truy vấn; lấy luôn vector của một ứng viên):

```sql
EXPLAIN SELECT c.full_name
FROM candidate_embeddings e JOIN candidates c ON c.id = e.candidate_id
ORDER BY e.embedding <=> (SELECT embedding FROM candidate_embeddings LIMIT 1)
LIMIT 10;
```

Với 39 dòng, kế hoạch gần như chắc chắn là **quét tuần tự (`Seq Scan`)** chứ không dùng chỉ mục HNSW, vì quét 39 dòng nhanh hơn việc dùng chỉ mục. Đó là hành vi đúng của bộ tối ưu và là bài học: **chỉ mục chỉ có ích khi dữ liệu đủ lớn.** Benchmark ở bước sau cho thấy ngưỡng đó.

## Bước 5: Benchmark (miễn phí, trên máy)

```bash
cd backend
python -m scripts.bench_vectors 5000
python -m scripts.bench_vectors 20000
cd ..
```

Điền bảng cho từng `N`:

| N | Dựng chỉ mục (s) | Kích thước chỉ mục (MB) | Quét chính xác (ms) |
|---|---|---|---|
| 5.000 | | | |
| 20.000 | | | |

| N | ef_search | ms/truy vấn | recall@10 |
|---|---|---|---|
| 20.000 | 10 | | |
| 20.000 | 40 | | |
| 20.000 | 100 | | |
| 20.000 | 200 | | |

**Câu hỏi quan sát:**

1. Ở N nào chỉ mục bắt đầu nhanh hơn quét chính xác? Kế hoạch truy vấn (dòng "Kế hoạch truy vấn") chuyển từ `Seq Scan` sang loại nào?
2. Tăng `ef_search` thì độ trễ và recall thay đổi thế nào? Với yêu cầu "lấy 50 ứng viên rồi chấm điểm lại ở bước sau", bạn có cần recall gần 1,0 không? (Gợi ý: bước chấm điểm xếp hạng lại, nên truy xuất chỉ cần *không bỏ sót người phù hợp*, không cần đúng thứ tự.)
3. Kích thước chỉ mục so với dữ liệu gốc (khoảng 2 KB mỗi vector) thế nào? Với 1 triệu vector thì ước lượng ra bao nhiêu? (Cẩn thận: chỉ mục nằm trong bộ nhớ khi chạy nhanh.)
4. Dữ liệu ngẫu nhiên khác dữ liệu thật ở điểm nào, và điều đó làm con số recall của bạn thiên về hướng nào?

**Dự đoán của mình (bạn kiểm tra bằng số đo):** ở 5.000 vector sự khác biệt gần như không đáng kể, ở 20.000 trở lên chỉ mục nhanh hơn rõ rệt; recall với dữ liệu ngẫu nhiên sẽ thấp hơn mong đợi ở `ef_search` nhỏ.

```bash
N=5000  Dựng chỉ mục: 3.9s  Kích thước chỉ mục: 13 MB
Quét chính xác: 10.0 ms/truy vấn

 ef_search  ms/truy vấn  recall@10
        10          0.7       0.75
        40          1.2       0.78
       100          2.3       0.85
       200          3.6       0.97


N=20000  Dựng chỉ mục: 16.4s  Kích thước chỉ mục: 52 MB
Quét chính xác: 54.0 ms/truy vấn

 ef_search  ms/truy vấn  recall@10
        10          1.5       0.43
        40          1.6       0.49
       100          2.9       0.59
       200          4.0       0.70

```

## Bước 6: Chạy trên AWS

Bật bằng cách triển khai image mới (không còn `opensearch-py`) và đặt chế độ truy xuất mặc định là `pgvector` cho task.

**6.1 Sửa `infra/lab9/common.sh`**, trong `register_taskdef`, đổi dòng biến môi trường:

```json
      {"name": "RETRIEVAL_MODE", "value": "${TASK_RETRIEVAL_MODE:-pgvector}"},
```

(Dùng tên biến riêng `TASK_RETRIEVAL_MODE` để biến `RETRIEVAL_MODE=all` mà bạn từng `export` ở máy local không vô tình đi vào task.)

**6.2 Triển khai, chạy migration và đánh chỉ mục bằng one-off task:**

```bash
./infra/lab9/deploy.sh v7
./infra/lab10/run-task.sh python -m scripts.migrate
./infra/lab10/run-task.sh python -m scripts.index_pgvector
./infra/lab10/run-task.sh python -m scripts.sql "SELECT extversion FROM pg_extension WHERE extname='vector'"
./infra/lab10/run-task.sh python -m scripts.sql "SELECT COUNT(*) AS embeddings FROM candidate_embeddings"
```

Việc này chỉ cần Fargate vài chục giây mỗi lệnh, **không cần ALB**. Task role đã có quyền Bedrock nên `index_pgvector` chạy được. Aurora có thể đang tạm dừng và mất khoảng chục giây để thức dậy lần đầu.

Kết quả mong đợi: một phiên bản của `vector`, và số vector bằng số ứng viên có hồ sơ đủ dữ liệu (39 nếu dùng dữ liệu mẫu).

**6.3 Bật dịch vụ và kiểm tra đầu-cuối** (đặt báo thức, từ đây tính tiền theo giờ):

```bash
./infra/lab9/up.sh
cd backend
PASS=$(aws ssm get-parameter --name /sourcia/basic-auth-password --with-decryption --query Parameter.Value --output text)
SMOKE_AUTH="sourcia:$PASS" python -m scripts.smoke_remote https://sourcia.nicolethedev.top --prefix /api
cd ..
```

(Nếu `POST /searches` còn lỗi vì vấn đề Bedrock/region từ trước, hãy sửa trước; lab này không đổi nó.) Khi `smoke_remote` chạy đủ, luồng `/searches` đang dùng **pgvector trên Aurora** để lấy nhóm ứng viên.

Cuối buổi: `./infra/lab9/down.sh` và `./infra/lab9/status.sh` như thường lệ.

## Bước 7: Đối chiếu CV và tài liệu

- [ ] Sửa dòng CV về tìm kiếm vector (xem mục đầu lab) và mọi nơi khác nhắc OpenSearch (README, LinkedIn)
- [ ] Ghi vào README một đoạn ngắn **"Vì sao pgvector thay vì OpenSearch"**: quy mô hiện tại, chi phí, kết quả benchmark của bạn, và **ngưỡng** mà bạn sẽ cân nhắc lại (ví dụ "khi vượt vài trăm nghìn vector hoặc cần tìm kiếm kết hợp từ khóa")
- [ ] Ghi vào `docs/aws-resources.md`: quyết định dùng pgvector, và rằng OpenSearch trên AWS không được tạo

## Bước 8: Commit

```bash
git checkout -b lab-13-pgvector
git add .
git commit -m "Lab 13: pgvector on Aurora replaces OpenSearch; hash-based re-embedding skip; benchmark"
```

---

## Ghi chú về scale và kiến trúc (đọc để hiểu, chưa cần làm)

- **Bộ nhớ:** mỗi vector 512 chiều khoảng 2 KB, nên 100 nghìn vector khoảng 200 MB, 1 triệu khoảng 2 GB, **chưa kể** cấu trúc chỉ mục. Aurora Serverless v2 có khoảng 2 GiB bộ nhớ cho mỗi ACU, nên để chỉ mục nằm gọn trong bộ nhớ ở quy mô triệu vector bạn cần nhiều ACU (tiền theo giờ khi hoạt động). Đây là ước lượng thô; hãy đo bằng `bench_vectors`.
- **Giảm dung lượng:** pgvector hỗ trợ kiểu `halfvec` (độ chính xác 16 bit, giảm một nửa dung lượng) và các kỹ thuật nén khác ở phiên bản mới. Tính năng tùy phiên bản; kiểm tra phiên bản pgvector trên Aurora của bạn.
- **Bẫy "lọc + tìm gần đúng":** truy vấn có `WHERE location_city = ...` đi kèm chỉ mục HNSW có thể trả về **ít hơn k kết quả**, vì chỉ mục tìm k ứng viên gần nhất rồi mới lọc. Phiên bản mới của pgvector có "quét lặp" (`hnsw.iterative_scan`) để khắc phục; hoặc dùng quét chính xác cho truy vấn đã lọc mạnh; hoặc chia bảng theo nhóm. Ở 39 ứng viên bạn chưa gặp, nhưng đây là điều cần biết.
- **Tìm kiếm kết hợp (hybrid):** Postgres có tìm kiếm toàn văn (`tsvector`). Có thể kết hợp điểm từ khóa và điểm vector trong cùng một truy vấn (ví dụ bằng "reciprocal rank fusion"). Đây là một thử thách thú vị, và là điều OpenSearch làm sẵn.
- **Đổi model embedding:** vector của hai model không so sánh được. Với `model_id` và `profile_hash` sẵn có, quy trình an toàn là thêm bảng hoặc cột mới cho model mới, tạo lại dần, rồi chuyển truy vấn sang, thay vì ghi đè tại chỗ.
- **Chi phí của việc tạo embedding** tỷ lệ với số hồ sơ **thay đổi** chứ không phải tổng số hồ sơ (nhờ băm). Khi dữ liệu lớn, chạy việc này bất đồng bộ (hàng đợi) thay vì lúc bấm nút.
- **Khi nào quay lại OpenSearch:** hàng triệu vector kèm lưu lượng cao, cần tìm kiếm từ khóa và vector song song ở quy mô lớn, cần tách tải khỏi DB giao dịch, hoặc cần phân tích/tổng hợp dữ liệu. Có số đo của chính bạn là cách tốt nhất để biết mình đã tới ngưỡng đó chưa.
- **Một hệ thống thay vì hai:** lợi ích ít được nhắc nhất của pgvector: không có bài toán **đồng bộ** giữa DB và chỉ mục. Xóa ứng viên là vector mất theo (khóa ngoại), và mọi thứ nằm trong cùng giao dịch và cùng sao lưu.
- **Dữ liệu cá nhân:** vector (embedding) của hồ sơ là dữ liệu dẫn xuất từ thông tin con người. Với dữ liệu thật, nó cần cùng chính sách bảo vệ, xóa và hết hạn như hồ sơ gốc.

## Thử thách (tùy chọn)

1. **Hybrid search:** thêm cột `tsvector` cho kỹ năng và kết hợp điểm với điểm vector. So sánh kết quả với chỉ dùng vector ở truy vấn có tên công cụ hiếm.
2. **Lọc kết hợp chỉ mục:** thêm cột thành phố vào bảng benchmark, thử truy vấn có `WHERE` và kiểm tra có trả đủ k kết quả không; thử `SET hnsw.iterative_scan = relaxed_order` nếu phiên bản của bạn hỗ trợ.
3. **Danh sách hồ sơ chưa đủ dữ liệu:** như Phạm Gia Huy không có vector nên không bao giờ được truy xuất. Thêm endpoint trả danh sách người chưa được lập chỉ mục để TA thấy họ.
4. **Truy xuất theo bộ lọc cứng:** thêm tham số `location` vào luồng `/searches` (chỉ lấy ứng viên ở thành phố đã chọn) bằng `search_by_vector(..., location=...)`.

## Checklist hoàn thành Lab 13

- [ ] Postgres local dùng image có pgvector; migration 005 đã chạy; `extversion` hiện ra
- [ ] `opensearch-py` đã chuyển sang `requirements-dev.txt`
- [ ] `python -m pytest -v` pass (test DB có thể `SKIPPED` nếu chưa có pgvector)
- [ ] `index_pgvector` lần 1 gọi Bedrock, lần 2 gọi **0 lần**; điền bảng Thực nghiệm 1
- [ ] `try_pgsearch` cho kết quả hợp lý; (tùy chọn) đã so sánh với OpenSearch
- [ ] Đã xem `EXPLAIN` ở 39 dòng (quét tuần tự) và hiểu vì sao
- [ ] Đã chạy `bench_vectors` ở hai mức N và điền hai bảng; trả lời 4 câu hỏi quan sát
- [ ] Migration và đánh chỉ mục đã chạy trên Aurora qua `run-task.sh`
- [ ] `smoke_remote` chạy được với `RETRIEVAL_MODE` mặc định `pgvector` (hoặc đỏ đúng chỗ bạn đang sửa riêng)
- [ ] `down.sh` + `status.sh` sạch cuối buổi
- [ ] CV, README và `docs/aws-resources.md` đã cập nhật đúng thực tế
- [ ] Đã commit trên nhánh `lab-13-pgvector`

## Lỗi thường gặp

| Triệu chứng | Cách xử lý |
|---|---|
| `could not open extension control file ".../vector.control"` | Image Postgres không có pgvector. Dùng `pgvector/pgvector:pg16` (Bước 1.1). Trên Aurora thì kiểm tra phiên bản engine có hỗ trợ pgvector. |
| `type "vector" does not exist` | Chưa chạy migration 005, hoặc extension chưa được tạo trong **đúng database** này. |
| `permission denied to create extension "vector"` | Cần quyền cao: dùng tài khoản master (`rds_superuser` trên Aurora, superuser ở local). |
| `expected 512 dimensions, not 1024` (hoặc ngược lại) | Số chiều embedding không khớp `vector(512)`. Kiểm tra `EMBEDDING_DIM` và model; đổi số chiều cần migration mới. |
| `index_pgvector` luôn gọi Bedrock lại cho mọi hồ sơ | Văn bản hồ sơ hoặc model thay đổi giữa các lần chạy, hoặc dùng `--force`, hoặc bảng `candidate_embeddings` bị xóa (seed lại có `TRUNCATE ... CASCADE`). |
| Truy vấn không dùng chỉ mục (`Seq Scan`) | Bình thường ở dữ liệu nhỏ. Với dữ liệu lớn: cần `ORDER BY embedding <=> ... LIMIT k` đúng dạng, chạy `ANALYZE`, và tránh các điều kiện làm planner bỏ chỉ mục. |
| Có `WHERE` nhưng trả ít hơn k dòng | Bẫy lọc + HNSW (xem Ghi chú về scale). Dùng quét lặp hoặc quét chính xác. |
| Dựng chỉ mục rất chậm hoặc hết bộ nhớ | Tăng `maintenance_work_mem` (script đã đặt 512 MB), giảm N ở local; trên Aurora nâng `MaxCapacity` ACU tạm thời. |
| `RETRIEVAL_MODE không hợp lệ` | Gõ sai tên chế độ. Chỉ nhận `pgvector`, `all`, `opensearch`. |
| `ModuleNotFoundError: opensearchpy` khi chạy test cũ ở máy | Chưa cài `requirements-dev.txt`. |
| `bench_vectors`: mọi vector giống nhau, recall = 1,0 vô nghĩa | Truy vấn con sinh vector không tương quan theo hàng. Kiểm tra câu `ARRAY(SELECT random() - 0.5 + 0 * g ...)`; phần `0 * g` là thứ làm nó tính lại cho mỗi dòng. |
| Cảnh báo collation sau khi đổi image local | Tạo lại DB local (`docker compose down -v`, migrate, seed): dữ liệu chỉ là dữ liệu mẫu. |

## Câu hỏi tự kiểm tra

1. Vì sao pgvector hợp với Sourcia hơn OpenSearch ở quy mô hiện tại?
2. `profile_hash` giúp tiết kiệm gì, và nó chứa những thành phần nào?
3. Vì sao với 39 ứng viên truy vấn dùng quét tuần tự chứ không dùng chỉ mục HNSW, và điều đó có sao không?
4. `recall@10` đo điều gì, và vì sao bước truy xuất không cần recall tuyệt đối trong thiết kế của Sourcia?
5. Vì sao `ON DELETE CASCADE` trên bảng vector là một lợi thế so với dùng OpenSearch riêng?
6. Điều gì khiến bạn quay lại cân nhắc OpenSearch trong tương lai?

*(Đáp án: 1. Dùng chính Aurora đã có, không thêm dịch vụ hay hóa đơn theo giờ, không phải đồng bộ giữa hai hệ thống, và quy mô vài chục đến vài nghìn ứng viên nằm xa dưới ngưỡng cần OpenSearch. 2. Tiết kiệm lượt gọi Bedrock: chỉ tạo lại embedding khi văn bản hồ sơ, model hoặc số chiều thay đổi; mã băm gồm cả ba thứ đó. 3. Quét 39 dòng nhanh hơn dùng chỉ mục nên bộ tối ưu chọn quét tuần tự; không sao, và đó là hành vi đúng; chỉ mục có ích khi dữ liệu đủ lớn. 4. Trong k kết quả đúng của quét chính xác, chỉ mục tìm lại được bao nhiêu; bước chấm điểm phía sau xếp hạng lại, nên truy xuất chỉ cần không bỏ sót người phù hợp. 5. Xóa ứng viên là vector tự mất theo, không có vector mồ côi hay lệch đồng bộ như khi giữ dữ liệu ở hai nơi. 6. Hàng triệu vector kèm lưu lượng cao, nhu cầu tìm kiếm từ khóa và vector kết hợp ở quy mô lớn, cần tách tải khỏi DB giao dịch, hoặc phân tích dữ liệu, tất cả nên được xác nhận bằng số đo của chính bạn.)*

---

**Tiếp theo:** Lab 14 (cuối): chạy toàn bộ dự án, gồm bản chạy bằng Docker Compose ở local, bản chạy trên AWS, bảng smoke test, kịch bản demo 5 phút, quy trình bật/tắt, và đối chiếu từng dòng của CV với những gì thật sự đang chạy.