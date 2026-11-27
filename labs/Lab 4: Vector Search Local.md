# Lab 4: Vector search local (OpenSearch + embedding)

**Dự án:** Sourcia
**Thời gian:** khoảng 2-3 giờ
**Chi phí:**
- OpenSearch chạy bằng Docker trên máy bạn: **[MIỄN PHÍ]** (nhưng cần khoảng 1-2 GB RAM trống).
- Tạo embedding bằng Bedrock: **[TỐN TIỀN NHẸ]**. Lab này gọi khoảng 40 lần cho ứng viên và vài lần cho câu truy vấn. Embedding là loại gọi rẻ nhất của Bedrock, nhưng vẫn tính theo token, hãy xem giá hiện tại ở trang Bedrock Pricing.
- **Không tạo OpenSearch trên AWS ở lab này.** Bản trên AWS là **[TỐN TIỀN THEO GIỜ]** và để dành cho Lab 13.

**Học được:** embedding là gì, tạo chỉ mục k-NN trong OpenSearch, tìm ứng viên "gần nghĩa" với JD, lọc theo thành phố, và quan trọng nhất là hiểu **vector search làm được gì và không làm được gì**

> **Quy ước chi phí:** **[MIỄN PHÍ]** / **[TỐN TIỀN NHẸ]** / **[TỐN TIỀN THEO GIỜ]**. Chi tiết xem `cost-control-and-pause-guide.md`.

---

## Mục tiêu

Sau lab này bạn có:

- [ ] OpenSearch chạy local trong Docker Compose
- [ ] Hàm tạo embedding bằng Bedrock
- [ ] Chỉ mục `candidates_v1` chứa ứng viên (vector + vài trường để lọc)
- [ ] Script tìm ứng viên từ một câu truy vấn hoặc từ file JD
- [ ] Bảng ghi nhận kết quả thực nghiệm, kèm nhận xét về điểm mạnh và điểm yếu của vector search
- [ ] Test chạy được cả khi không có AWS lẫn OpenSearch

## Vì sao làm lab này

Trong luồng chính của Sourcia, **tìm** và **xếp hạng** là hai việc khác nhau:

| Bước | Công cụ | Việc làm |
|---|---|---|
| **Tìm (retrieval)** | Vector search (lab này) | Từ hàng nghìn ứng viên, lấy ra nhóm nhỏ (ví dụ 20-50 người) có hồ sơ gần nghĩa với JD |
| **Xếp hạng (ranking)** | Bộ chấm điểm 5 tiêu chí (Lab 5) | Chấm điểm từng người trong nhóm đó, có bằng chứng |

Vector search giỏi ở chỗ "hồ sơ này nói về chuyện gần giống JD", nhưng **không biết** ứng viên có đủ 3 năm kinh nghiệm hay không, có sẵn sàng đi làm hay không. Phần cuối lab sẽ cho bạn tự thấy điều này bằng dữ liệu, không phải chỉ đọc lý thuyết.

## Khái niệm cần biết

| Thuật ngữ | Hiểu đơn giản |
|---|---|
| **Embedding** | Biến một đoạn văn thành dãy số (vector). Hai đoạn văn có ý nghĩa gần nhau thì vector gần nhau. |
| **Dimension (số chiều)** | Độ dài của vector (ở lab này là 512). Càng nhiều chiều càng chính xác nhưng tốn bộ nhớ hơn. |
| **Cosine similarity** | Cách đo "hai vector chỉ cùng hướng đến mức nào". Càng gần 1 càng giống. |
| **k-NN** | Tìm k vector gần nhất với vector truy vấn. |
| **HNSW** | Cấu trúc giúp k-NN tìm gần đúng rất nhanh mà không phải so từng vector một. |
| **Recall vs ranking** | Recall: có lấy đủ người phù hợp vào danh sách không. Ranking: sắp xếp họ đúng thứ tự không. |

---

## Bước 1: Kiểm tra model embedding trên Bedrock

Lab dùng **Amazon Titan Text Embeddings V2** (hỗ trợ nhiều ngôn ngữ, cho phép chọn số chiều). Kiểm tra model có ở region của bạn không:

```bash
aws bedrock list-foundation-models --by-output-modality EMBEDDING \
  --query "modelSummaries[].modelId" --region ap-southeast-1
```

Thấy `amazon.titan-embed-text-v2:0` trong danh sách là được. Nếu không có, thử region khác (ví dụ `us-east-1`, `us-west-2`) hoặc dùng model embedding khác (xem ghi chú cuối bước này). Nếu model yêu cầu bật quyền truy cập, làm theo hướng dẫn trong Bedrock Console (giao diện có thể thay đổi theo thời gian).

Gọi thử một lần:

```bash
aws bedrock-runtime invoke-model \
  --model-id amazon.titan-embed-text-v2:0 \
  --body '{"inputText":"Python engineer with LLM experience","dimensions":512,"normalize":true}' \
  --cli-binary-format raw-in-base64-out \
  --region ap-southeast-1 \
  out.json

python -c "import json; d=json.load(open('out.json')); print(len(d['embedding']), d['inputTextTokenCount'])"
```

Kết quả mong đợi: `512` và một số token nhỏ. Xóa file `out.json` sau khi xem.

> **Nếu dùng model embedding khác** (ví dụ Cohere Embed Multilingual): định dạng yêu cầu và phản hồi khác (`texts`, `input_type`, `embeddings`) và số chiều cố định (thường 1024). Bạn cần sửa hàm `embed_text` ở bước 4 và đặt `EMBEDDING_DIM` cho khớp. Cách làm đơn giản nhất cho lab là dùng Titan V2.

## Bước 2: Bật OpenSearch bằng Docker Compose

Mở `docker-compose.yml` ở thư mục gốc (đã có `postgres` từ Lab 3). Thêm dịch vụ `opensearch` và volume `osdata`:

```yaml
services:
  postgres:
    # ... giữ nguyên như Lab 3 ...

  opensearch:
    image: opensearchproject/opensearch:2
    environment:
      - discovery.type=single-node
      - DISABLE_SECURITY_PLUGIN=true
      - DISABLE_INSTALL_DEMO_CONFIG=true
      - OPENSEARCH_JAVA_OPTS=-Xms512m -Xmx512m
    ulimits:
      nofile:
        soft: 65536
        hard: 65536
    ports:
      - "9200:9200"
    volumes:
      - osdata:/usr/share/opensearch/data
    healthcheck:
      test: ["CMD-SHELL", "curl -fs http://localhost:9200/_cluster/health || exit 1"]
      interval: 10s
      timeout: 5s
      retries: 12

volumes:
  pgdata:
  osdata:
```

Bật và kiểm tra:

```bash
docker compose up -d opensearch
docker compose ps                     # đợi opensearch healthy (có thể mất 30-60 giây)
curl http://localhost:9200            # trả JSON thông tin cluster
```

> **Cảnh báo bảo mật:** `DISABLE_SECURITY_PLUGIN=true` tắt toàn bộ xác thực. Chỉ dùng cho máy cá nhân. Môi trường AWS thật phải bật bảo mật.
> **Cảnh báo tài nguyên:** `-Xms512m -Xmx512m` giới hạn bộ nhớ Java ở 512 MB cho gọn. Nếu máy yếu, tắt bớt ứng dụng nặng trước khi bật.
> **Liên quan Lab 14:** cấu hình OpenSearch trong Lab 14 nên dùng cùng các biến này; hãy thêm `DISABLE_INSTALL_DEMO_CONFIG=true` vào đó cho đồng bộ.

Khi không làm lab, bạn có thể dừng OpenSearch để nhường RAM: `docker compose stop opensearch` (dữ liệu vẫn còn trong volume).

## Bước 3: Cài thư viện và cấu hình

Thêm vào `backend/requirements.txt`:

```
fastapi
uvicorn[standard]
boto3
psycopg[binary]
opensearch-py
```

```bash
cd backend
source .venv/bin/activate
pip install -r requirements-dev.txt
```

Thêm vào `backend/app/config.py`:

```python
OPENSEARCH_URL = os.getenv("OPENSEARCH_URL", "http://localhost:9200")
EMBEDDING_MODEL_ID = os.getenv("EMBEDDING_MODEL_ID", "amazon.titan-embed-text-v2:0")
EMBEDDING_DIM = int(os.getenv("EMBEDDING_DIM", "512"))
INDEX_NAME = os.getenv("OPENSEARCH_INDEX", "candidates_v1")
```

Cấu trúc thêm vào:

```
backend/
├── app/
│   ├── embeddings.py
│   └── search_index.py
├── scripts/
│   ├── index_candidates.py
│   └── try_search.py
└── tests/
    └── test_search.py
```

Nhớ đặt lại biến môi trường của Lab 2 (`AWS_PROFILE`, `AWS_REGION`) và chạy `aws sso login --profile sourcia` nếu phiên đã hết hạn.

## Bước 4: Viết code

### Thêm hàm lấy ứng viên đầy đủ vào `backend/app/repo.py`

```python
def all_candidates_full() -> list[dict]:
    """Toàn bộ ứng viên kèm lịch sử làm việc (dùng để tạo chỉ mục)."""
    with get_conn() as conn:
        cands = conn.execute(
            "SELECT id, full_name, headline, location_city, availability, summary "
            "FROM candidates ORDER BY full_name"
        ).fetchall()
        exps = conn.execute(
            "SELECT candidate_id, company, title, start_date, end_date, description, skills "
            "FROM experiences ORDER BY start_date DESC"
        ).fetchall()
    by_candidate: dict = {}
    for e in exps:
        by_candidate.setdefault(e["candidate_id"], []).append(e)
    for c in cands:
        c["experiences"] = by_candidate.get(c["id"], [])
    return cands
```

### `backend/app/embeddings.py`

```python
import json

import boto3
from botocore.config import Config

from app.config import AWS_REGION, EMBEDDING_DIM, EMBEDDING_MODEL_ID


class EmbeddingError(Exception):
    pass


def get_bedrock_client():
    return boto3.client(
        "bedrock-runtime",
        region_name=AWS_REGION,
        config=Config(retries={"max_attempts": 3, "mode": "standard"}, read_timeout=60),
    )


def embed_text(text: str, client=None) -> tuple[list[float], int]:
    """Trả về (vector, số token đầu vào)."""
    if not text.strip():
        raise EmbeddingError("Văn bản rỗng, không thể tạo embedding")
    client = client or get_bedrock_client()
    response = client.invoke_model(
        modelId=EMBEDDING_MODEL_ID,
        contentType="application/json",
        accept="application/json",
        body=json.dumps({"inputText": text, "dimensions": EMBEDDING_DIM, "normalize": True}),
    )
    payload = json.loads(response["body"].read())
    vector = payload.get("embedding")
    if not vector or len(vector) != EMBEDDING_DIM:
        raise EmbeddingError(
            f"Embedding có {len(vector) if vector else 0} chiều, cần {EMBEDDING_DIM}"
        )
    return vector, payload.get("inputTextTokenCount", 0)
```

Lưu ý: số chiều trả về phải đúng bằng số chiều của chỉ mục. Nếu lệch, OpenSearch sẽ từ chối, nên ta kiểm tra sớm ở đây.

### `backend/app/search_index.py`

```python
from opensearchpy import OpenSearch, helpers

from app.config import EMBEDDING_DIM, INDEX_NAME, OPENSEARCH_URL
from app.schemas import JDExtraction


def get_os_client() -> OpenSearch:
    return OpenSearch(hosts=[OPENSEARCH_URL], timeout=10)


def index_body(dim: int) -> dict:
    return {
        "settings": {"index": {"knn": True, "number_of_shards": 1, "number_of_replicas": 0}},
        "mappings": {
            "properties": {
                "candidate_id": {"type": "keyword"},
                "full_name": {"type": "text"},
                "headline": {"type": "text"},
                "location_city": {"type": "keyword"},
                "availability": {"type": "keyword"},
                "skills": {"type": "keyword"},
                "profile_text": {"type": "text"},
                "embedding": {
                    "type": "knn_vector",
                    "dimension": dim,
                    "method": {"name": "hnsw", "space_type": "cosinesimil", "engine": "lucene"},
                },
            }
        },
    }


def ensure_index(client, index_name: str = INDEX_NAME, dim: int = EMBEDDING_DIM,
                 recreate: bool = False) -> None:
    exists = client.indices.exists(index=index_name)
    if exists and recreate:
        client.indices.delete(index=index_name)
        exists = False
    if not exists:
        client.indices.create(index=index_name, body=index_body(dim))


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


def candidate_doc(c: dict, vector: list[float], text: str) -> dict:
    skills = sorted({s for e in c.get("experiences", []) for s in e["skills"]})
    return {
        "candidate_id": str(c["id"]),
        "full_name": c["full_name"],
        "headline": c["headline"],
        "location_city": c["location_city"],
        "availability": c["availability"],
        "skills": skills,
        "profile_text": text,
        "embedding": vector,
    }


def bulk_index(client, docs: list[dict], index_name: str = INDEX_NAME) -> int:
    actions = [{"_index": index_name, "_id": d["candidate_id"], "_source": d} for d in docs]
    ok, _ = helpers.bulk(client, actions, refresh=True)
    return ok


def search_candidates(client, vector: list[float], k: int = 10, location: str | None = None,
                      index_name: str = INDEX_NAME) -> list[dict]:
    knn: dict = {"vector": vector, "k": k}
    if location:
        knn["filter"] = {"term": {"location_city": location}}
    body = {
        "size": k,
        "_source": {"excludes": ["embedding", "profile_text"]},
        "query": {"knn": {"embedding": knn}},
    }
    hits = client.search(index=index_name, body=body)["hits"]["hits"]
    return [
        {
            "candidate_id": h["_source"]["candidate_id"],
            "full_name": h["_source"]["full_name"],
            "headline": h["_source"]["headline"],
            "location_city": h["_source"]["location_city"],
            "skills": h["_source"]["skills"],
            "score": h["_score"],
        }
        for h in hits
    ]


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
```

Những quyết định thiết kế đáng nhớ:

- **Không đưa tên và địa điểm vào văn bản embedding.** Tên có thể gợi giới tính hoặc vùng miền và làm kết quả thiên lệch một cách vô hình. Địa điểm nên được xử lý bằng bộ lọc và điểm riêng (Lab 5), không nên trộn vào ý nghĩa của hồ sơ.
- **`_id` của tài liệu là `candidate_id`**: chạy lại script thì ghi đè, không tạo bản trùng.
- **`number_of_replicas: 0`** vì chỉ có một node local; nếu để mặc định, trạng thái cluster sẽ là `yellow` mãi.
- **Lọc theo thành phố nằm bên trong truy vấn k-NN** (filtered k-NN của engine Lucene), nên bạn vẫn nhận đủ k kết quả đã được lọc, thay vì lấy k kết quả rồi mới lọc bớt.
- Chất lượng tìm kiếm phụ thuộc chất lượng `profile_text`. Hồ sơ sơ sài thì vector sơ sài.

### `backend/scripts/index_candidates.py`

```python
import argparse

from app import repo
from app.embeddings import embed_text, get_bedrock_client
from app.search_index import (bulk_index, candidate_doc, candidate_profile_text,
                              ensure_index, get_os_client)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--recreate", action="store_true", help="Xóa và tạo lại chỉ mục")
    args = parser.parse_args()

    client = get_os_client()
    ensure_index(client, recreate=args.recreate)
    bedrock = get_bedrock_client()

    docs, skipped, total_tokens = [], [], 0
    for c in repo.all_candidates_full():
        text = candidate_profile_text(c)
        if not text.strip():
            skipped.append(c["full_name"])
            continue
        vector, tokens = embed_text(text, bedrock)
        total_tokens += tokens
        docs.append(candidate_doc(c, vector, text))

    ok = bulk_index(client, docs)
    print(f"Đã lập chỉ mục {ok} ứng viên. Tổng token embedding: {total_tokens}")
    if skipped:
        print("Bỏ qua (không đủ dữ liệu để tạo embedding):", ", ".join(skipped))


if __name__ == "__main__":
    main()
```

### `backend/scripts/try_search.py`

```python
import argparse
from pathlib import Path

from app.embeddings import embed_text
from app.search_index import get_os_client, query_text_from_extraction, search_candidates


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("query", nargs="?", help="Câu truy vấn tự do")
    parser.add_argument("--jd", help="Đường dẫn file JD (sẽ gọi Bedrock để trích xuất)")
    parser.add_argument("--location", help="Lọc theo thành phố, ví dụ 'Hà Nội'")
    parser.add_argument("-k", type=int, default=10)
    args = parser.parse_args()

    if args.jd:
        from app.extraction import extract_jd
        result = extract_jd(Path(args.jd).read_text(encoding="utf-8"))
        text = query_text_from_extraction(result.extraction)
    elif args.query:
        text = args.query
    else:
        parser.error("Cần một câu truy vấn hoặc --jd")

    print("Truy vấn:", text)
    vector, tokens = embed_text(text)
    hits = search_candidates(get_os_client(), vector, k=args.k, location=args.location)
    print(f"(token embedding: {tokens})\n")
    for i, h in enumerate(hits, 1):
        print(f"{i:>2}. {h['score']:.3f}  {h['full_name']:<24} "
              f"{(h['headline'] or '-'):<22} {h['location_city'] or '-'}")


if __name__ == "__main__":
    main()
```

## Bước 5: Lập chỉ mục

Chạy từ `backend/` (Postgres và OpenSearch đều phải đang chạy, đã seed ứng viên ở Lab 3):

```bash
python -m scripts.index_candidates --recreate
```

**Kết quả mong đợi:** `Đã lập chỉ mục 39 ứng viên` và dòng `Bỏ qua: Phạm Gia Huy`. Ứng viên này không có headline, summary hay kinh nghiệm nên không có gì để tạo embedding. Đây là **hành vi đúng và có chủ đích**: hệ thống không bịa hồ sơ cho người thiếu dữ liệu. Ở các lab sau ta sẽ quyết định cách xử lý nhóm này (ví dụ gắn nhãn "hồ sơ chưa đủ dữ liệu").

Kiểm tra bằng curl:

```bash
curl "http://localhost:9200/candidates_v1/_count?pretty"
curl "http://localhost:9200/_cluster/health?pretty"   # status green
```

## Bước 6: Thực nghiệm tìm kiếm

Chạy bốn câu truy vấn và ghi lại kết quả:

```bash
python -m scripts.try_search "Python LLM vector search AWS"
python -m scripts.try_search "Java Go microservices Kafka"
python -m scripts.try_search "React TypeScript"
python -m scripts.try_search "Terraform Kubernetes CI/CD"
```

Thử thêm bộ lọc và giá trị `k`:

```bash
python -m scripts.try_search "Python LLM vector search AWS" --location "Hà Nội" -k 5
```

Thử từ file JD (tốn thêm một lần gọi Bedrock để trích xuất, **[TỐN TIỀN NHẸ]**):

```bash
python -m scripts.try_search --jd ../data/jds/jd_01.txt
```

### Bảng ghi nhận

Điền cho từng truy vấn (3-5 kết quả đầu):

| Truy vấn | Hạng | Ứng viên | Headline | Điểm | Hợp lý? |
|---|---|---|---|---|---|
| Python LLM... | 1 | | | | |
| | 2 | | | | |
| | 3 | | | | |
| Java Go... | 1 | | | | |
| React TypeScript | 1 | | | | |
| Terraform... | 1 | | | | |

### Câu hỏi quan sát (ghi câu trả lời của bạn)

1. Với truy vấn về AI/LLM, **Vũ Đức Khải** (chức danh Senior AI Engineer nhưng chỉ làm khoảng 1,5 năm) xếp hạng thế nào? Nếu JD yêu cầu tối thiểu 3 năm, người này có đáng ở top không? Vector search có cách nào biết điều đó không?
2. **Phạm Gia Huy** có xuất hiện không? Vì sao?
3. Điểm số (`score`) có phải là "phần trăm phù hợp" không? Hãy nhìn khoảng cách giữa hạng 1 và hạng 10. (Gợi ý: với cosine trong OpenSearch, điểm được quy về khoảng 0 đến 1 và **thường dồn gần nhau**. Dùng nó để so thứ hạng, đừng đọc như phần trăm.)
4. Khi lọc `--location "Hà Nội"`, danh sách có đủ `k` người không? Người xếp đầu có đổi không?
5. Có ứng viên nào đáng lẽ phải xuất hiện nhưng bị thiếu, hoặc người không liên quan lại xuất hiện không?

**Kết luận cần rút ra:** vector search tốt cho **lấy nhóm ứng viên có hồ sơ cùng chủ đề** (recall), nhưng **không kiểm tra được** số năm kinh nghiệm, khả năng sẵn sàng, hay việc kỹ năng đó có thật sự được dùng. Đó là việc của bộ chấm điểm có bằng chứng ở Lab 5. Hiểu rõ ranh giới này là một ý rất đáng nói khi phỏng vấn.

**Thử thách (tùy chọn): tìm kiếm kết hợp (hybrid).** Thử thêm một truy vấn từ khóa trên trường `skills` (ví dụ `terms` hoặc `match`) rồi so với kết quả vector. Khi nào từ khóa chính xác thắng vector, khi nào ngược lại? (Ví dụ truy vấn một tên công cụ hiếm.)

## Bước 7: Viết test

Test tạo embedding dùng client giả. Test OpenSearch dùng chỉ mục tạm 3 chiều và **tự bỏ qua** nếu OpenSearch chưa chạy.

`backend/tests/test_search.py`:

```python
import io
import json

import pytest

from app.config import EMBEDDING_DIM
from app.embeddings import EmbeddingError, embed_text
from app.schemas import JDExtraction
from app.search_index import (bulk_index, candidate_profile_text, ensure_index,
                              get_os_client, index_body, query_text_from_extraction,
                              search_candidates)


class FakeBedrock:
    def __init__(self, vector):
        self.vector = vector

    def invoke_model(self, **kwargs):
        body = json.dumps({"embedding": self.vector, "inputTextTokenCount": 7}).encode()
        return {"body": io.BytesIO(body)}


def test_embed_text_ok():
    vec, tokens = embed_text("hello", client=FakeBedrock([0.1] * EMBEDDING_DIM))
    assert len(vec) == EMBEDDING_DIM
    assert tokens == 7


def test_embed_text_wrong_dimension():
    with pytest.raises(EmbeddingError):
        embed_text("hello", client=FakeBedrock([0.1] * 3))


def test_embed_text_empty():
    with pytest.raises(EmbeddingError):
        embed_text("   ", client=FakeBedrock([0.1] * EMBEDDING_DIM))


CANDIDATE = {
    "full_name": "Nguyễn Văn A",
    "headline": "AI Engineer",
    "summary": "Làm việc với LLM.",
    "experiences": [
        {"title": "AI Engineer", "company": "Lantern AI", "skills": ["Python", "LLM"],
         "description": None},
    ],
}


def test_profile_text_excludes_name():
    text = candidate_profile_text(CANDIDATE)
    assert "Nguyễn Văn A" not in text
    assert "Python" in text and "Lantern AI" in text


def test_profile_text_empty_for_candidate_without_data():
    assert candidate_profile_text({"headline": None, "summary": None, "experiences": []}) == ""


def test_index_body_uses_dimension():
    body = index_body(8)
    assert body["mappings"]["properties"]["embedding"]["dimension"] == 8


def test_query_text_from_extraction():
    ex = JDExtraction.model_validate({
        "job_title": "AI Engineer",
        "domain": "fintech",
        "requirements": [
            {"skill": "Python", "kind": "must_have", "evidence": "Python"},
            {"skill": "LangGraph", "kind": "nice_to_have", "evidence": "LangGraph"},
        ],
    })
    text = query_text_from_extraction(ex)
    assert "Must have: Python" in text
    assert "Nice to have: LangGraph" in text
    assert "fintech" in text


def _os_available() -> bool:
    try:
        get_os_client().info()
        return True
    except Exception:
        return False


def _doc(cid, city, vector):
    return {"candidate_id": cid, "full_name": cid, "headline": "x", "location_city": city,
            "availability": "unknown", "skills": [], "profile_text": "x", "embedding": vector}


@pytest.mark.skipif(not _os_available(), reason="OpenSearch local chưa chạy")
def test_knn_search_and_location_filter():
    client = get_os_client()
    name = "candidates_test"
    ensure_index(client, name, dim=3, recreate=True)
    try:
        bulk_index(client, [
            _doc("a", "Hà Nội", [1.0, 0.0, 0.0]),
            _doc("b", "Hồ Chí Minh", [0.9, 0.1, 0.0]),
            _doc("c", "Hà Nội", [0.0, 1.0, 0.0]),
        ], name)
        hits = search_candidates(client, [1.0, 0.0, 0.0], k=3, index_name=name)
        assert hits[0]["candidate_id"] == "a"
        filtered = search_candidates(client, [1.0, 0.0, 0.0], k=3,
                                     location="Hà Nội", index_name=name)
        assert {h["candidate_id"] for h in filtered} == {"a", "c"}
    finally:
        client.indices.delete(index=name)
```

Chạy:

```bash
python -m pytest -v
```

Các test của Lab 1, 2, 3, 4 phải pass. Thử `docker compose stop opensearch` rồi chạy lại: test k-NN thật sẽ được **skip**, các test còn lại vẫn pass.

> Cảnh báo `httpx` / `StarletteDeprecationWarning` mà bạn thấy ở Lab 3 là vô hại, do thư viện kiểm thử đang chuyển đổi. Chưa cần xử lý.

## Bước 8: Commit và dọn dẹp

```bash
cd ..
git checkout -b lab-04-vector-search
git add .
git commit -m "Lab 4: OpenSearch k-NN index, Bedrock embeddings, candidate retrieval"
```

Khi xong lab, nhường RAM:

```bash
docker compose stop opensearch
```

---

## Ghi chú về scale (đọc để hiểu, chưa cần làm)

- **Bộ nhớ vector:** mỗi vector 512 chiều dạng float32 chiếm khoảng 2 KB, vậy **1 triệu ứng viên cần khoảng 2 GB** chỉ riêng vector (chưa tính cấu trúc HNSW và các trường khác). Nếu dùng 1024 chiều thì gấp đôi. Đây là lý do chọn 512 chiều cho giai đoạn đầu.
- **Chi phí tạo embedding** tỷ lệ với số ứng viên và chỉ cần làm lại khi hồ sơ thay đổi. Khi dữ liệu lớn, nên chỉ embedding lại hồ sơ đã đổi, và chạy bất đồng bộ.
- **Đổi model embedding = phải lập lại toàn bộ chỉ mục**, vì vector của hai model không so sánh với nhau được. Tên chỉ mục `candidates_v1` có đuôi phiên bản để sau này tạo `v2` song song rồi chuyển.
- **OpenSearch trên AWS** (Lab 13) chọn kích thước theo số vector; đây là nơi tốn tiền nhất của dự án.
- **PostgreSQL là nguồn dữ liệu chính**, OpenSearch chỉ là chỉ mục có thể dựng lại bất cứ lúc nào từ Postgres. Hãy giữ nguyên tắc này.

## Checklist hoàn thành Lab 4

- [ ] `curl http://localhost:9200` trả về thông tin cluster, health là `green`
- [ ] Gọi thử Titan V2 bằng CLI, ra vector 512 chiều
- [ ] `python -m scripts.index_candidates --recreate` lập chỉ mục 39 ứng viên, bỏ qua Phạm Gia Huy
- [ ] Chạy được 4 truy vấn mẫu và có bảng ghi nhận
- [ ] Trả lời 5 câu hỏi quan sát bằng dữ liệu bạn thấy
- [ ] `python -m pytest -v` pass toàn bộ
- [ ] Đã commit trên nhánh `lab-04-vector-search`
- [ ] Đã dừng OpenSearch khi không dùng

## Lỗi thường gặp

| Triệu chứng | Cách xử lý |
|---|---|
| OpenSearch container thoát ngay (Linux) | Đặt `sudo sysctl -w vm.max_map_count=262144`. Docker Desktop trên Mac/Windows thường đã đủ. |
| Container chạy rồi bị kill, log có `Killed` hoặc `OOM` | Thiếu RAM. Tăng bộ nhớ cho Docker Desktop (Settings, Resources) hoặc đóng ứng dụng khác. |
| `ConnectionError` khi chạy script | OpenSearch chưa healthy. Đợi hoặc xem `docker compose logs opensearch`. |
| `AccessDeniedException` / `ValidationException` khi gọi `invoke_model` | Chưa có quyền model, sai region, hoặc sai model ID. Làm lại bước 1. |
| `Embedding có ... chiều, cần 512` | `EMBEDDING_DIM` không khớp với model. Đặt lại biến môi trường cho đúng. |
| `mapper_parsing_exception` hoặc lỗi dimension khi lập chỉ mục | Chỉ mục cũ tạo với số chiều khác. Chạy lại với `--recreate`. |
| `The SSO session ... has expired` | `aws sso login --profile sourcia`. |
| Chỉ mục có 40 tài liệu thay vì 39 | Có thể bạn đã thêm headline/summary cho Phạm Gia Huy, hoặc dữ liệu seed đã đổi. Kiểm tra bằng SQL. |
| Kết quả tìm kiếm trống khi lọc | Giá trị lọc phải **trùng khít** với dữ liệu, ví dụ `Hồ Chí Minh` (có dấu), không phải `HCM`. |

## Câu hỏi tự kiểm tra

1. Vì sao không đưa tên và địa điểm vào văn bản dùng để tạo embedding?
2. Vector search trả lời được câu hỏi nào, và không trả lời được câu hỏi nào về một ứng viên?
3. Vì sao `_id` của tài liệu là `candidate_id`?
4. Vì sao đổi model embedding thì phải lập lại toàn bộ chỉ mục?
5. Vì sao Postgres là nguồn dữ liệu chính còn OpenSearch chỉ là chỉ mục?

*(Đáp án: 1. Tránh thiên lệch (tên gợi giới tính/vùng miền) và để địa điểm được xử lý riêng bằng bộ lọc và điểm số. 2. Trả lời được "hồ sơ này gần chủ đề JD không"; không trả lời được số năm kinh nghiệm, độ sẵn sàng hay bằng chứng. 3. Để lập chỉ mục lại thì ghi đè, không tạo bản trùng. 4. Vector của hai model nằm ở hai không gian khác nhau, không so sánh được. 5. Chỉ mục có thể xóa và dựng lại bất cứ lúc nào từ Postgres, còn dữ liệu gốc thì không được mất.)*

---

**Tiếp theo:** Lab 5, bộ chấm điểm 5 tiêu chí (Technical Skills, Experience, Domain, Location, Availability), mỗi điểm kèm bằng chứng. Đây là lab quan trọng nhất của dự án.