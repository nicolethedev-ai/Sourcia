# Lab 10: Aurora PostgreSQL Serverless và Secrets Manager

**Dự án:** Sourcia
**Thời gian:** khoảng 4-5 giờ (Aurora mất 10-15 phút để tạo, nên có nhiều chỗ phải chờ)
**Tài nguyên chính:** một cơ sở dữ liệu Aurora riêng tư, mật khẩu do AWS giữ trong Secrets Manager, API trên AWS lần đầu đọc/ghi dữ liệu thật.

## Chi phí: đọc kỹ trước khi làm

| Thành phần | Nhãn | Dừng được không? | Ghi chú |
|---|---|---|---|
| **Aurora: tính toán** (ACU) | **[TỐN TIỀN THEO GIỜ]** khi đang hoạt động | **Có, tự động** | Lab đặt `MinCapacity=0` kèm tự tạm dừng sau 5 phút không có kết nối. Khi tạm dừng, **không tính tiền tính toán**. |
| **Aurora: lưu trữ + sao lưu** | **[TỐN TIỀN NHẸ]** nhưng **luôn tính** | Không | Tính theo dung lượng dữ liệu, tồn tại cho đến khi bạn **xóa cluster**. Với dữ liệu mẫu rất nhỏ thì chỉ vài cent mỗi tháng (ước lượng). |
| **Secrets Manager** | **[TỐN TIỀN NHẸ]** | Không | Tính theo từng secret mỗi tháng (cỡ vài chục cent, ước lượng), kể cả khi DB đang tạm dừng. Mất đi khi xóa cluster. |
| ECS one-off task (chạy migration, seed, truy vấn) | **[TỐN TIỀN NHẸ]** | Tự dừng | Chỉ tính trong vài chục giây mỗi lần chạy. |
| ALB + task của service (khi bạn bật lại `up.sh`) | **[TỐN TIỀN THEO GIỜ]** | Xóa bằng `down.sh` | Như Lab 9. |
| Bedrock (mỗi lần chạy smoke test) | **[TỐN TIỀN NHẸ]** | Không cần | Một lần trích xuất JD mỗi lượt. |
| IAM, security group, subnet group | **[MIỄN PHÍ]** | | |

**Giá thay đổi theo region và thời điểm; hãy kiểm tra bằng AWS Pricing Calculator.** Quy tắc nhớ: *tính toán thì tự ngừng được, lưu trữ thì chỉ hết khi xóa.*

> **Phương án dự phòng:** tính năng tự tạm dừng (`MinCapacity=0`) chỉ có ở một số phiên bản engine và region. Nếu `db-up.sh` báo không hỗ trợ, đặt `MIN_ACU=0.5`. Khi đó DB **luôn chạy ở mức tối thiểu và tính tiền theo giờ**, và bạn **bắt buộc phải chạy `db-destroy.sh` cuối mỗi buổi**.

### Hai cái bẫy chi phí của lab này

1. **Pool kết nối giữ cho DB "thức":** Aurora chỉ tự tạm dừng khi **không còn kết nối nào**. Pool của LangGraph (Lab 6) mặc định giữ 4 kết nối mở mãi, nên DB sẽ **không bao giờ tạm dừng** khi API đang chạy. Bước 1 sửa bằng `min_size=0`.
2. **Quên cluster:** ALB và task đã có `down.sh`. Cluster Aurora thì **không** bị `down.sh` xóa; nó vẫn tính tiền lưu trữ. Chỉ `db-destroy.sh` mới xóa hẳn.

> **Quy ước chi phí:** **[MIỄN PHÍ]** / **[TỐN TIỀN NHẸ]** / **[TỐN TIỀN THEO GIỜ]**. Chi tiết xem `cost-control-and-pause-guide.md`.

## Mục tiêu

Sau lab này bạn có:

- [ ] Cluster Aurora PostgreSQL Serverless v2: **riêng tư** (không có địa chỉ công khai), mã hóa, tự tạm dừng
- [ ] Mật khẩu **do AWS tạo và giữ** trong Secrets Manager, tiêm vào container lúc khởi động (không nằm trong code, biến môi trường thô, hay task definition)
- [ ] Security group chỉ cho **task của bạn** vào cổng 5432
- [ ] Migration và seed chạy bằng **one-off Fargate task**, không cần mở DB ra ngoài
- [ ] `scripts/smoke_remote.py`: kiểm tra từ đầu đến cuối luồng JD, xác nhận, xếp hạng, quyết định, trên AWS
- [ ] Hiểu cách DB tạm dừng và thức dậy, chi phí của nó, và rủi ro khi mật khẩu bị xoay vòng
- [ ] Test cho phần mã mới (chạy offline)

## Vì sao thiết kế như vậy

| Quyết định | Lý do |
|---|---|
| **DB không có địa chỉ công khai** | Không ai trên Internet chạm tới cổng 5432. Đây là mặc định nên có cho mọi DB. |
| **Security group nguồn là security group của task** | Chỉ container của bạn vào được, không phải "dải IP nào đó". |
| **Mật khẩu do RDS tạo và quản lý** (`--manage-master-user-password`) | Bạn không bao giờ nhìn thấy hay gõ mật khẩu, nên không thể commit nhầm hay dán vào chat. |
| **Tiêm bí mật bằng `secrets` của ECS** | Execution role lấy bí mật lúc khởi động; code chỉ đọc biến môi trường. Đơn giản và là mẫu chuẩn. |
| **Migration bằng one-off task** | Chạy một lần, có log, dùng cùng image và cùng quyền với ứng dụng; không phải mở cổng DB hay cài công cụ lên máy bạn. |
| **Aurora Serverless v2 tự tạm dừng** | Phù hợp tải thất thường của một dự án demo, tránh trả tiền cho DB nhàn rỗi. |

**Hệ quả cần chấp nhận:** bạn **không thể** kết nối `psql` từ máy mình vào DB. Mọi thao tác (migration, truy vấn kiểm tra) đi qua one-off task. Lab có sẵn script `scripts/sql.py` để chạy truy vấn **chỉ đọc**.

## Khái niệm cần biết

| Thuật ngữ | Hiểu đơn giản |
|---|---|
| **Aurora** | DB tương thích PostgreSQL do AWS xây dựng, lưu dữ liệu ở tầng lưu trữ riêng và tự nhân bản. |
| **Cluster / Instance** | Cluster là "bộ DB" (dữ liệu, endpoint, mật khẩu). Instance là phần cung cấp sức tính toán. Tạo cả hai. |
| **Serverless v2 / ACU** | Sức tính toán co giãn từng bước nhỏ, đo bằng ACU (Aurora Capacity Unit). |
| **Tự tạm dừng (auto-pause)** | Khi `MinCapacity=0` và không còn kết nối, DB về 0 ACU sau một khoảng thời gian. Kết nối mới sẽ "đánh thức" nó (mất khoảng chục giây). |
| **Secrets Manager** | Két sắt giữ mật khẩu/khóa API, có kiểm soát truy cập và nhật ký. |
| **Secret do RDS quản lý** | RDS tự tạo secret, tự đổi mật khẩu định kỳ (mặc định 7 ngày). |
| **DB subnet group** | Danh sách subnet (ít nhất hai vùng khả dụng) mà DB được đặt vào. |
| **One-off task** | Chạy một container một lần để làm một việc rồi tự thoát (migration, kiểm tra). |

## Kiến trúc của lab

```
                       ┌──────────────────────────┐
Máy bạn ──HTTP──► ALB ─┤ Fargate task (service)   │
(IP /32)               │  env: DB_HOST, DB_NAME   │      ┌────────────────────┐
                       │  secrets: DB_USER,       │─────►│ Aurora (riêng tư)  │
One-off task ─────────►│           DB_PASSWORD ◄──┼──┐   │ cổng 5432          │
(migrate/seed/sql)     └──────────────────────────┘  │   │ chỉ từ SG của task │
                                                     │   └────────────────────┘
          Execution role đọc secret lúc khởi động ───┘
                          ▲
                 Secrets Manager (mật khẩu do RDS tạo + xoay vòng)
```

---

## Bước 0: Điều kiện trước

- Lab 9 đã xong, và bạn đã chạy `down.sh` (ALB và service đã tắt). Chạy `./infra/lab9/status.sh` để chắc.
- Các biến môi trường như Lab 9 đã được đặt trong terminal này: `AWS_PROFILE`, `AWS_REGION` (region của bạn), `BEDROCK_MODEL_ID`, `LAMBDA_REGION`. Chạy `aws sso login --profile sourcia` nếu cần.
- **Đặt báo thức** nhắc kiểm tra `status.sh` trước khi kết thúc buổi.

## Bước 1: Sửa mã nguồn (toàn bộ miễn phí, test trên máy)

Làm hết bước này và cho test pass **trước khi tạo bất cứ thứ gì trên AWS**.

### 1.1 Đưa thư mục `db/` vào trong `backend/`

Hiện `db/migrations/` nằm ở gốc dự án, ngoài phạm vi build image (`backend/`), nên container không có file migration. Chuyển vào trong:

```bash
git mv db backend/db
```

Sửa `backend/scripts/migrate.py`, đổi dòng khai báo đường dẫn thành:

```python
MIGRATIONS = Path(__file__).resolve().parents[1] / "db" / "migrations"
```

(`parents[1]` là thư mục `backend/` khi chạy trên máy, và là `/srv` trong container. Đường dẫn này đúng ở cả hai nơi.)

### 1.2 Dockerfile và `.dockerignore`

Trong `backend/Dockerfile`, ngay sau dòng `COPY app ./app`, thêm:

```dockerfile
COPY scripts ./scripts
COPY db ./db
```

Trong `backend/.dockerignore`, **xóa dòng `scripts`** (giữ nguyên các dòng còn lại).

### 1.3 `config.py`: ghép địa chỉ DB từ các biến môi trường

Trong `backend/app/config.py`, **thay** dòng `DATABASE_URL = os.getenv(...)` cũ bằng:

```python
from collections.abc import Mapping
from urllib.parse import quote

LOCAL_DATABASE_URL = "postgresql://sourcia:sourcia_local_only@localhost:5432/sourcia"


def build_database_url(env: Mapping[str, str]) -> str:
    """Local: DATABASE_URL hoặc mặc định. Trên AWS: ghép từ DB_HOST/DB_USER/DB_PASSWORD (từ Secrets Manager)."""
    host = env.get("DB_HOST")
    if not host:
        return env.get("DATABASE_URL", LOCAL_DATABASE_URL)
    try:
        user, password = env["DB_USER"], env["DB_PASSWORD"]
    except KeyError as exc:
        raise RuntimeError(f"Đã đặt DB_HOST thì phải có cả {exc.args[0]}") from exc
    port = env.get("DB_PORT", "5432")
    name = env.get("DB_NAME", "sourcia")
    # quote(): mật khẩu có thể chứa ký tự đặc biệt như @ / : !
    return (f"postgresql://{quote(user, safe='')}:{quote(password, safe='')}"
            f"@{host}:{port}/{name}?sslmode=require")


DATABASE_URL = build_database_url(os.environ)
DB_CONNECT_TIMEOUT = int(os.getenv("DB_CONNECT_TIMEOUT", "3"))
```

Hai điểm quan trọng:

- `sslmode=require`: bắt buộc mã hóa kết nối tới Aurora.
- `DB_CONNECT_TIMEOUT`: ở máy local giữ 3 giây, nhưng trên AWS ta đặt **30 giây**, vì DB đang tạm dừng cần khoảng chục giây để thức dậy. Nếu để 3 giây thì request đầu tiên sau khi DB ngủ sẽ báo lỗi.

### 1.4 `db.py` và `deps.py`

Trong `backend/app/db.py`:

```python
from app.config import DATABASE_URL, DB_CONNECT_TIMEOUT


def get_conn():
    """Mở một kết nối. Dùng với `with` để tự commit và đóng khi xong."""
    return psycopg.connect(DATABASE_URL, row_factory=dict_row, connect_timeout=DB_CONNECT_TIMEOUT)
```

Trong `backend/app/deps.py`, import thêm `DB_CONNECT_TIMEOUT` từ `app.config`, và **thay** khối tạo pool trong `make_postgres_saver` bằng:

```python
    pool = ConnectionPool(
        conninfo=DATABASE_URL, min_size=0, max_size=5, max_idle=60, open=True,
        kwargs={"autocommit": True, "prepare_threshold": 0, "row_factory": dict_row,
                "connect_timeout": DB_CONNECT_TIMEOUT},
    )
```

`min_size=0` và `max_idle=60` làm cho pool **đóng các kết nối nhàn rỗi sau 60 giây**, để DB có thể tự tạm dừng. Đây chính là cái bẫy chi phí số 1 ở trên.

### 1.5 Script truy vấn chỉ đọc

`backend/scripts/sql.py`:

```python
import sys

from app.db import get_conn

ALLOWED_PREFIXES = ("select", "with", "explain", "show")


def is_read_only(sql: str) -> bool:
    body = sql.strip().rstrip(";").strip()
    return bool(body) and body.lower().startswith(ALLOWED_PREFIXES) and ";" not in body


def main():
    sql = " ".join(sys.argv[1:]).strip()
    if not is_read_only(sql):
        sys.exit("Chỉ cho phép một câu lệnh SELECT / WITH / EXPLAIN / SHOW.")
    with get_conn() as conn:
        conn.read_only = True      # lớp bảo vệ thứ hai: DB từ chối mọi thao tác ghi
        for row in conn.execute(sql).fetchall():
            print(dict(row))


if __name__ == "__main__":
    main()
```

### 1.6 Script kiểm tra đầu-cuối

`backend/scripts/smoke_remote.py` chạy cả luồng qua HTTP, dùng được cho máy local lẫn AWS (và sẽ dùng lại ở Lab 14). Mỗi lần chạy gọi Bedrock một lần, **[TỐN TIỀN NHẸ]**.

```python
import argparse
import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

DEFAULT_JD = (
    "Senior AI Engineer - Ho Chi Minh City. Requirements: at least 3 years of machine "
    "learning experience, strong Python, experience with LLM applications and AWS. "
    "Nice to have: fintech experience. Location: Ho Chi Minh City."
)
FAILURES: list[str] = []


def call(base, method, path, body=None, timeout=120):
    data = json.dumps(body).encode("utf-8") if body is not None else None
    request = urllib.request.Request(base + path, data=data, method=method,
                                     headers={"Content-Type": "application/json"})
    started = time.perf_counter()
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            raw, status = response.read(), response.status
    except urllib.error.HTTPError as exc:
        raw, status = exc.read(), exc.code
    elapsed = time.perf_counter() - started
    try:
        payload = json.loads(raw) if raw else None
    except ValueError:
        payload = raw.decode("utf-8", errors="replace")
    return status, payload, elapsed


def check(name, ok, detail=""):
    print(f"[{'PASS' if ok else 'FAIL'}] {name} {detail}")
    if not ok:
        FAILURES.append(name)
    return ok


def field(body, key):
    return body.get(key) if isinstance(body, dict) else None


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("base_url", help="Ví dụ http://localhost:8000 hoặc http://<DNS của ALB>")
    parser.add_argument("--jd", help="File JD (mặc định dùng một JD mẫu ngắn)")
    args = parser.parse_args()
    base = args.base_url.rstrip("/")
    jd = Path(args.jd).read_text(encoding="utf-8") if args.jd else DEFAULT_JD

    status, _, t = call(base, "GET", "/health")
    check("GET /health", status == 200, f"({t:.1f}s)")

    status, body, t = call(base, "GET", "/candidates?limit=5")
    if not check("GET /candidates (cần DB đã seed)",
                 status == 200 and isinstance(body, list) and len(body) > 0,
                 f"(HTTP {status}, {t:.1f}s)"):
        print("   Dừng sớm: DB chưa sẵn sàng hoặc chưa seed.")
        return 1

    status, body, t = call(base, "POST", "/searches", {"text": jd})
    ok = status == 201 and field(body, "status") == "awaiting_confirmation"
    if not check("POST /searches (gọi Bedrock, dừng chờ xác nhận)", ok, f"(HTTP {status}, {t:.1f}s)"):
        print("  ", body)
        return 1
    search_id = body["search_id"]
    print("   Yêu cầu AI đề xuất:",
          [r["skill"] for r in body["extraction"].get("requirements", [])][:6])

    status, body, t = call(base, "POST", f"/searches/{search_id}/confirm", {"approve": True})
    ok = status == 200 and field(body, "status") == "done" and bool(field(body, "ranking"))
    if not check("POST /confirm (truy xuất và chấm điểm)", ok, f"(HTTP {status}, {t:.1f}s)"):
        print("  ", body)
        return 1
    job_id = body["job_id"]
    for i, r in enumerate(body["ranking"][:3], 1):
        total = "n/a" if r["total"] is None else f"{r['total']:.1f}"
        print(f"   {i}. {total:>5}  {r['gate']:<7} {r['full_name']}")

    status, ranking, t = call(base, "GET", f"/jobs/{job_id}/ranking?limit=3")
    check("GET /jobs/{id}/ranking", status == 200 and isinstance(ranking, list) and len(ranking) > 0,
          f"({t:.1f}s)")
    if not isinstance(ranking, list) or not ranking:
        return 1

    cid = ranking[0]["candidate_id"]
    status, _, _ = call(base, "PUT", f"/jobs/{job_id}/decisions/{cid}", {"decision": "shortlisted"})
    check("PUT decision", status == 200)
    status, decisions, _ = call(base, "GET", f"/jobs/{job_id}/decisions")
    check("GET decisions", status == 200 and field(decisions, cid) == "shortlisted")
    status, _, _ = call(base, "DELETE", f"/jobs/{job_id}/decisions/{cid}")
    check("DELETE decision", status == 204)

    print("\nKẾT QUẢ:", "TẤT CẢ PASS" if not FAILURES else f"{len(FAILURES)} MỤC LỖI: {FAILURES}")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except urllib.error.URLError as exc:
        sys.exit(f"Không kết nối được: {exc.reason}")
```

### 1.7 Test (offline)

`backend/tests/test_config_db.py`:

```python
import pytest

from app.config import LOCAL_DATABASE_URL, build_database_url


def test_local_default():
    assert build_database_url({}) == LOCAL_DATABASE_URL


def test_database_url_env_is_used_locally():
    assert build_database_url({"DATABASE_URL": "postgresql://x/y"}) == "postgresql://x/y"


def test_cloud_url_quotes_special_characters_and_requires_ssl():
    url = build_database_url({"DB_HOST": "h.example", "DB_USER": "u",
                              "DB_PASSWORD": "p@ss/w:rd!", "DB_NAME": "sourcia"})
    assert url == "postgresql://u:p%40ss%2Fw%3Ard%21@h.example:5432/sourcia?sslmode=require"


def test_cloud_requires_credentials_when_host_is_set():
    with pytest.raises(RuntimeError, match="DB_USER"):
        build_database_url({"DB_HOST": "h.example"})
```

`backend/tests/test_sql_guard.py`:

```python
from scripts.sql import is_read_only


def test_select_is_allowed():
    assert is_read_only("SELECT COUNT(*) FROM candidates;")
    assert is_read_only("  with x as (select 1) select * from x")


def test_writes_are_rejected():
    for sql in ("DELETE FROM candidates", "DROP TABLE jobs", "UPDATE jobs SET status='x'",
                "TRUNCATE candidates", ""):
        assert not is_read_only(sql)


def test_multiple_statements_are_rejected():
    assert not is_read_only("SELECT 1; DROP TABLE jobs")
```

Chạy:

```bash
cd backend
python -m pytest -v
```

Toàn bộ test từ Lab 1 đến Lab 10 phải pass. Sau đó kiểm tra image vẫn build được và có đủ file:

```bash
docker build --platform linux/arm64 -t sourcia-check backend/
docker run --rm sourcia-check ls /srv/db/migrations /srv/scripts
```

Phải thấy các file `.sql` và `sql.py`, `migrate.py`. Chạy thử smoke script với máy local (Postgres đang chạy, API đang chạy bằng `uvicorn`, **[TỐN TIỀN NHẸ]** một lần gọi Bedrock) để chắc script đúng trước khi dùng trên AWS:

```bash
python -m scripts.smoke_remote http://localhost:8000
```

## Bước 2: Cập nhật các script của Lab 9 và thêm script Lab 10

```bash
mkdir -p infra/lab10
```

### 2.1 Thêm vào `infra/lab9/common.sh` (cuối file)

```bash
DB_CLUSTER=$APP-db
DB_INSTANCE=$APP-db-1
DB_SG_NAME=$APP-db-sg
DB_SUBNET_GROUP=$APP-db-subnets

ensure_sg() {   # ensure_sg <tên> <mô tả ASCII> → in ra id
  local name="$1" desc="$2" id
  id="$(sg_id "$name")"
  if [ "$id" = "None" ]; then
    id="$(aws ec2 create-security-group --group-name "$name" --description "$desc" \
      --vpc-id "$(vpc_id)" \
      --tag-specifications 'ResourceType=security-group,Tags=[{Key=Project,Value=sourcia}]' \
      --query GroupId --output text)"
  fi
  echo "$id"
}

# Dung lượng tính toán của Aurora trong 15 phút gần nhất (ACU). 0 nghĩa là đang tạm dừng.
db_capacity() {
  local start end
  start="$(python3 -c "from datetime import datetime,timedelta,timezone;print((datetime.now(timezone.utc)-timedelta(minutes=15)).strftime('%Y-%m-%dT%H:%M:%SZ'))")"
  end="$(python3 -c "from datetime import datetime,timezone;print(datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'))")"
  aws cloudwatch get-metric-statistics --namespace AWS/RDS --metric-name ServerlessDatabaseCapacity \
    --dimensions Name=DBClusterIdentifier,Value="$DB_CLUSTER" \
    --start-time "$start" --end-time "$end" --period 300 --statistics Maximum \
    --query 'sort_by(Datapoints,&Timestamp)[].[Timestamp,Maximum]' --output table
}
```

### 2.2 Thay hàm `register_taskdef` trong `common.sh`

**Xóa hàm `register_taskdef` cũ và thay bằng hàm này.** Nó tự nhận biết nếu đã có Aurora thì thêm thông tin kết nối và bí mật; nếu chưa thì giống Lab 9.

```bash
register_taskdef() {
  local tag="$1" db_endpoint db_secret db_env="" secrets_block=""
  : "${BEDROCK_MODEL_ID:?Hãy đặt BEDROCK_MODEL_ID}"

  db_endpoint="$(aws rds describe-db-clusters --db-cluster-identifier "$DB_CLUSTER" \
    --query 'DBClusters[0].Endpoint' --output text 2>/dev/null || true)"
  db_secret="$(aws rds describe-db-clusters --db-cluster-identifier "$DB_CLUSTER" \
    --query 'DBClusters[0].MasterUserSecret.SecretArn' --output text 2>/dev/null || true)"

  if [ -n "$db_endpoint" ] && [ "$db_endpoint" != "None" ] && [ -n "$db_secret" ] && [ "$db_secret" != "None" ]; then
    db_env=',
      {"name": "DB_HOST", "value": "'"$db_endpoint"'"},
      {"name": "DB_PORT", "value": "5432"},
      {"name": "DB_NAME", "value": "sourcia"}'
    secrets_block=',
    "secrets": [
      {"name": "DB_USER", "valueFrom": "'"$db_secret"':username::"},
      {"name": "DB_PASSWORD", "valueFrom": "'"$db_secret"':password::"}
    ]'
    echo ">> Task definition nối với Aurora $db_endpoint (mật khẩu lấy từ Secrets Manager)" >&2
  else
    echo ">> Chưa có Aurora: task definition không có thông tin DB" >&2
  fi

  cat > /tmp/sourcia-taskdef.json <<EOF
{
  "family": "$FAMILY",
  "networkMode": "awsvpc",
  "requiresCompatibilities": ["FARGATE"],
  "cpu": "${TASK_CPU:-512}",
  "memory": "${TASK_MEMORY:-1024}",
  "runtimePlatform": {"cpuArchitecture": "ARM64", "operatingSystemFamily": "LINUX"},
  "executionRoleArn": "arn:aws:iam::$ACCOUNT_ID:role/$EXEC_ROLE",
  "taskRoleArn": "arn:aws:iam::$ACCOUNT_ID:role/$TASK_ROLE",
  "containerDefinitions": [{
    "name": "api",
    "image": "$IMAGE_URI:$tag",
    "essential": true,
    "portMappings": [{"containerPort": 8000, "protocol": "tcp"}],
    "environment": [
      {"name": "TOOL_MODE", "value": "${TOOL_MODE:-local}"},
      {"name": "RETRIEVAL_MODE", "value": "all"},
      {"name": "AWS_REGION", "value": "$AWS_REGION"},
      {"name": "LAMBDA_REGION", "value": "$LAMBDA_REGION"},
      {"name": "BEDROCK_MODEL_ID", "value": "$BEDROCK_MODEL_ID"},
      {"name": "DB_CONNECT_TIMEOUT", "value": "30"}${db_env}
    ]${secrets_block},
    "logConfiguration": {
      "logDriver": "awslogs",
      "options": {
        "awslogs-group": "$LOG_GROUP",
        "awslogs-region": "$AWS_REGION",
        "awslogs-stream-prefix": "api"
      }
    },
    "healthCheck": {
      "command": ["CMD-SHELL", "python -c \"import urllib.request; urllib.request.urlopen('http://localhost:8000/health')\" || exit 1"],
      "interval": 30, "timeout": 5, "retries": 3, "startPeriod": 30
    }
  }]
}
EOF
  aws ecs register-task-definition --cli-input-json file:///tmp/sourcia-taskdef.json \
    --query 'taskDefinition.taskDefinitionArn' --output text
}
```

> Dòng `file:///tmp/sourcia-task-def-placeholder.json` ngay trước lệnh đăng ký thật là **thừa**, hãy xóa nó khi dán. Chỉ giữ lệnh `register-task-definition` cuối cùng đọc `/tmp/sourcia-taskdef.json`.

Các thông báo trạng thái được in ra **stderr** (`>&2`) để đầu ra của hàm chỉ chứa ARN của task definition, vì `deploy.sh` đọc giá trị đó.

### 2.3 Thêm vào `infra/lab9/status.sh` (trước dòng cuối "SẠCH khi...")

```bash
echo
echo "== Aurora (lưu trữ luôn tính tiền; tính toán chỉ khi ACU > 0) =="
aws rds describe-db-clusters \
  --query "DBClusters[?starts_with(DBClusterIdentifier,'sourcia')].[DBClusterIdentifier,Status,ServerlessV2ScalingConfiguration.MinCapacity,ServerlessV2ScalingConfiguration.MaxCapacity]" \
  --output table
echo "-- ACU trong 15 phút gần nhất (0 = đang tạm dừng) --"
db_capacity 2>/dev/null || echo "(chưa có số liệu)"
```

Và sửa dòng cuối thành: `echo "SẠCH khi: không ALB, service không tồn tại, không task, không NAT/Elastic IP. Aurora: ACU = 0 (tạm dừng); xóa hẳn bằng infra/lab10/db-destroy.sh."`

### 2.4 `infra/lab10/db-up.sh`: tạo Aurora

```bash
#!/usr/bin/env bash
# Tạo Aurora Serverless v2 (riêng tư, mã hóa, tự tạm dừng). Chạy lại an toàn.
# BẮT ĐẦU TÍNH TIỀN: lưu trữ (luôn luôn) + tính toán (khi đang hoạt động).
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/../lab9/common.sh"

MIN_ACU="${MIN_ACU:-0}"      # 0 = tự tạm dừng. Nếu không hỗ trợ, dùng MIN_ACU=0.5 và NHỚ db-destroy.sh
MAX_ACU="${MAX_ACU:-2}"

if [ -z "${ENGINE_VERSION:-}" ]; then
  ENGINE_VERSION="$(aws rds describe-db-engine-versions --engine aurora-postgresql \
    --query 'DBEngineVersions[?starts_with(EngineVersion, `16.`) && ServerlessV2FeaturesSupport.MinCapacity==`0`].EngineVersion' \
    --output text | tr '\t' '\n' | sort -V | tail -1)"
fi
if [ -z "$ENGINE_VERSION" ] && [ "$MIN_ACU" = "0" ]; then
  echo "!! Không tìm thấy bản Aurora PostgreSQL 16 hỗ trợ MinCapacity=0 ở $AWS_REGION."
  echo "   Thử: ENGINE_VERSION=<phiên bản> ./db-up.sh, hoặc MIN_ACU=0.5 (khi đó phải db-destroy.sh cuối buổi)."
  exit 1
fi
if [ -z "$ENGINE_VERSION" ]; then
  ENGINE_VERSION="$(aws rds describe-db-engine-versions --engine aurora-postgresql \
    --query 'DBEngineVersions[?starts_with(EngineVersion, `16.`)].EngineVersion' \
    --output text | tr '\t' '\n' | sort -V | tail -1)"
fi
echo ">> Engine: aurora-postgresql $ENGINE_VERSION | ACU: $MIN_ACU - $MAX_ACU"

TASK_SG="$(sg_id "$TASK_SG_NAME")"
if [ "$TASK_SG" = "None" ]; then echo "!! Chưa có task SG, hãy chạy infra/lab9/setup.sh trước."; exit 1; fi

echo ">> Security group của DB: chỉ nhận cổng 5432 từ task"
DB_SG="$(ensure_sg "$DB_SG_NAME" "Sourcia Aurora - only from tasks")"
aws ec2 authorize-security-group-ingress --group-id "$DB_SG" --protocol tcp --port 5432 \
  --source-group "$TASK_SG" >/dev/null 2>&1 || true

echo ">> DB subnet group"
if ! aws rds describe-db-subnet-groups --db-subnet-group-name "$DB_SUBNET_GROUP" >/dev/null 2>&1; then
  aws rds create-db-subnet-group --db-subnet-group-name "$DB_SUBNET_GROUP" \
    --db-subnet-group-description "Sourcia DB subnets" \
    --subnet-ids $(default_subnets) --tags Key=Project,Value=sourcia >/dev/null
fi

if ! aws rds describe-db-clusters --db-cluster-identifier "$DB_CLUSTER" >/dev/null 2>&1; then
  echo ">> Tạo cluster (mật khẩu do RDS tạo và lưu trong Secrets Manager)"
  aws rds create-db-cluster \
    --db-cluster-identifier "$DB_CLUSTER" \
    --engine aurora-postgresql --engine-version "$ENGINE_VERSION" \
    --master-username sourcia_admin --manage-master-user-password \
    --database-name sourcia \
    --db-subnet-group-name "$DB_SUBNET_GROUP" --vpc-security-group-ids "$DB_SG" \
    --serverless-v2-scaling-configuration "MinCapacity=$MIN_ACU,MaxCapacity=$MAX_ACU,SecondsUntilAutoPause=300" \
    --storage-encrypted --backup-retention-period 1 \
    --tags Key=Project,Value=sourcia >/dev/null
fi

if ! aws rds describe-db-instances --db-instance-identifier "$DB_INSTANCE" >/dev/null 2>&1; then
  echo ">> Tạo instance (db.serverless, không địa chỉ công khai)"
  aws rds create-db-instance --db-instance-identifier "$DB_INSTANCE" \
    --db-cluster-identifier "$DB_CLUSTER" --engine aurora-postgresql \
    --db-instance-class db.serverless --no-publicly-accessible \
    --tags Key=Project,Value=sourcia >/dev/null
fi

echo ">> Đợi instance sẵn sàng (khoảng 10-15 phút)..."
aws rds wait db-instance-available --db-instance-identifier "$DB_INSTANCE"

SECRET_ARN="$(aws rds describe-db-clusters --db-cluster-identifier "$DB_CLUSTER" \
  --query 'DBClusters[0].MasterUserSecret.SecretArn' --output text)"
ENDPOINT="$(aws rds describe-db-clusters --db-cluster-identifier "$DB_CLUSTER" \
  --query 'DBClusters[0].Endpoint' --output text)"

echo ">> Cho execution role quyền đọc ĐÚNG secret này (không phải mọi secret)"
cat > /tmp/sourcia-exec-secret-policy.json <<EOF
{"Version":"2012-10-17","Statement":[{"Sid":"ReadDbSecret","Effect":"Allow","Action":"secretsmanager:GetSecretValue","Resource":"$SECRET_ARN"}]}
EOF
aws iam put-role-policy --role-name "$EXEC_ROLE" --policy-name sourcia-read-db-secret \
  --policy-document file:///tmp/sourcia-exec-secret-policy.json

echo
echo "Aurora sẵn sàng."
echo "  Endpoint: $ENDPOINT"
echo "  Secret:   $SECRET_ARN"
echo "Bước tiếp: ./infra/lab9/deploy.sh v5   (để task definition có thông tin DB)"
```

> Mình dùng `$(default_subnets)` không đặt trong dấu nháy kép để bash tách thành nhiều subnet. Script này chạy bằng bash nên đúng; đừng `source` nó vào zsh.

### 2.5 `infra/lab10/run-task.sh`: chạy một lệnh một lần trong VPC

```bash
#!/usr/bin/env bash
# Dùng: ./run-task.sh python -m scripts.migrate
# Chạy một container một lần với cùng image, quyền và bí mật như service, rồi in log.
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/../lab9/common.sh"

[ "$#" -ge 1 ] || { echo "Cách dùng: run-task.sh <lệnh...>"; exit 1; }
COMMAND_JSON="$(python3 -c 'import json,sys; print(json.dumps(sys.argv[1:]))' "$@")"
TASK_SG="$(sg_id "$TASK_SG_NAME")"
read -r SUBNET_A SUBNET_B _ <<< "$(default_subnets)"

TASK_ARN="$(aws ecs run-task --cluster "$CLUSTER" --task-definition "$FAMILY" \
  --launch-type FARGATE --count 1 \
  --network-configuration "awsvpcConfiguration={subnets=[$SUBNET_A,$SUBNET_B],securityGroups=[$TASK_SG],assignPublicIp=ENABLED}" \
  --overrides "{\"containerOverrides\":[{\"name\":\"api\",\"command\":$COMMAND_JSON}]}" \
  --query 'tasks[0].taskArn' --output text)"
if [ -z "$TASK_ARN" ] || [ "$TASK_ARN" = "None" ]; then
  echo "!! Không chạy được task. Kiểm tra: đã deploy.sh chưa, cluster có tồn tại không."
  exit 1
fi
TASK_ID="${TASK_ARN##*/}"
echo ">> Task $TASK_ID đang chạy (tính tiền Fargate trong vài chục giây)"
aws ecs wait tasks-stopped --cluster "$CLUSTER" --tasks "$TASK_ARN"
sleep 5   # chờ log kịp đẩy lên CloudWatch

EXIT_CODE="$(aws ecs describe-tasks --cluster "$CLUSTER" --tasks "$TASK_ARN" \
  --query 'tasks[0].containers[0].exitCode' --output text)"
REASON="$(aws ecs describe-tasks --cluster "$CLUSTER" --tasks "$TASK_ARN" \
  --query 'tasks[0].stoppedReason' --output text)"
echo ">> ===== Log ====="
aws logs get-log-events --log-group-name "$LOG_GROUP" --log-stream-name "api/api/$TASK_ID" \
  --query 'events[].message' --output text 2>/dev/null | tr '\t' '\n' || echo "(chưa có log)"
echo ">> Mã thoát: $EXIT_CODE | Lý do dừng: $REASON"
[ "$EXIT_CODE" = "0" ]
```

### 2.6 `infra/lab10/db-status.sh`

```bash
#!/usr/bin/env bash
set -uo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/../lab9/common.sh"
echo "== Cluster =="
aws rds describe-db-clusters --db-cluster-identifier "$DB_CLUSTER" \
  --query 'DBClusters[0].[Status,Endpoint,ServerlessV2ScalingConfiguration]' --output json 2>&1 | head -20
echo "== ACU 15 phút gần nhất (0 = tạm dừng) =="
db_capacity
echo "== Rotation của secret =="
SECRET="$(aws rds describe-db-clusters --db-cluster-identifier "$DB_CLUSTER" \
  --query 'DBClusters[0].MasterUserSecret.SecretArn' --output text 2>/dev/null)"
[ -n "$SECRET" ] && [ "$SECRET" != "None" ] && aws secretsmanager describe-secret --secret-id "$SECRET" \
  --query '[RotationEnabled,NextRotationDate]' --output text
```

### 2.7 `infra/lab10/db-destroy.sh`: xóa hẳn DB

```bash
#!/usr/bin/env bash
# XÓA Aurora và secret của nó. DỮ LIỆU SẼ MẤT (không có bản sao cuối cùng; dữ liệu mẫu seed lại được).
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/../lab9/common.sh"

read -r -p "Gõ '$DB_CLUSTER' để xác nhận XÓA DB: " ANSWER
[ "$ANSWER" = "$DB_CLUSTER" ] || { echo "Đã hủy."; exit 1; }

if aws rds describe-db-instances --db-instance-identifier "$DB_INSTANCE" >/dev/null 2>&1; then
  aws rds delete-db-instance --db-instance-identifier "$DB_INSTANCE" --skip-final-snapshot >/dev/null
  aws rds wait db-instance-deleted --db-instance-identifier "$DB_INSTANCE"
fi
if aws rds describe-db-clusters --db-cluster-identifier "$DB_CLUSTER" >/dev/null 2>&1; then
  aws rds delete-db-cluster --db-cluster-identifier "$DB_CLUSTER" --skip-final-snapshot >/dev/null
  aws rds wait db-cluster-deleted --db-cluster-identifier "$DB_CLUSTER"
fi
aws rds delete-db-subnet-group --db-subnet-group-name "$DB_SUBNET_GROUP" 2>/dev/null || true
aws iam delete-role-policy --role-name "$EXEC_ROLE" --policy-name sourcia-read-db-secret 2>/dev/null || true
DB_SG="$(sg_id "$DB_SG_NAME")"
[ "$DB_SG" != "None" ] && aws ec2 delete-security-group --group-id "$DB_SG" 2>/dev/null || true
echo "Đã xóa Aurora. Chạy status.sh để xác nhận."
```

### 2.8 Kiểm tra cú pháp

```bash
chmod +x infra/lab9/*.sh infra/lab10/*.sh
bash -n infra/lab9/*.sh infra/lab10/*.sh && echo "Cú pháp OK"
```

Dọn lại `common.sh`: nhớ **xóa dòng `placeholder` thừa** trong `register_taskdef` như đã ghi chú ở 2.2.

## Bước 3: Tạo Aurora (bắt đầu tính tiền)

> **Ghi vào `docs/aws-resources.md`:** Aurora cluster `sourcia-db`, instance `sourcia-db-1`, secret do RDS quản lý, security group `sourcia-db-sg`, subnet group `sourcia-db-subnets`. Ghi cả ngày giờ tạo.

```bash
time ./infra/lab10/db-up.sh
```

Mất khoảng 10-15 phút. Trong lúc chờ, đọc lại phần "Hai cái bẫy chi phí". Khi xong, script in endpoint và ARN của secret.

Kiểm tra:

```bash
./infra/lab10/db-status.sh
```

**Quan sát và ghi lại:**

| Mục | Giá trị |
|---|---|
| Thời gian tạo (từ `time`) | |
| `Status` của cluster | |
| Có tên máy chủ công khai không? (endpoint có dạng `...cluster-xxxx.<region>.rds.amazonaws.com`, nhưng chỉ phân giải ra IP **riêng** trong VPC) | |
| `RotationEnabled` và `NextRotationDate` | |
| ACU hiện tại | |

Thử xem bạn có thể thấy mật khẩu không (không nên làm bằng cách in ra màn hình, chỉ cần kiểm tra bạn **chưa từng nhìn thấy** nó): mật khẩu nằm trong Secrets Manager, và mã nguồn của bạn không có chỗ nào chứa nó.

## Bước 4: Triển khai bản mới có thông tin DB

```bash
./infra/lab9/deploy.sh v5
```

Script build image mới (có `scripts/` và `db/`), đẩy lên ECR, rồi đăng ký task definition mới. Trong log của bước đăng ký, bạn phải thấy dòng `Task definition nối với Aurora ...`. Chưa có service nên chưa chạy gì.

Kiểm tra task definition **không chứa mật khẩu**:

```bash
aws ecs describe-task-definition --task-definition sourcia-api \
  --query 'taskDefinition.containerDefinitions[0].[environment[].name,secrets]' --output json
```

Bạn sẽ thấy tên các biến (`DB_HOST`, `DB_PORT`, `DB_NAME`...) và phần `secrets` chỉ có **ARN tham chiếu** (`...:username::`, `...:password::`), không có giá trị mật khẩu nào.

## Bước 5: Chạy migration và seed bằng one-off task

Không cần ALB hay service cho bước này, chỉ cần Fargate vài chục giây.

```bash
./infra/lab10/run-task.sh python -m scripts.migrate
./infra/lab10/run-task.sh python -m scripts.seed_candidates
./infra/lab10/run-task.sh python -m scripts.sql "SELECT COUNT(*) AS candidates FROM candidates"
./infra/lab10/run-task.sh python -m scripts.sql "SELECT version FROM schema_migrations ORDER BY version"
```

Kết quả mong đợi: migration áp dụng các file `001` đến `004` (hoặc đến số lớn nhất bạn có), seed nạp 40 ứng viên, truy vấn đếm trả `40`.

> **Cảnh báo:** `seed_candidates` thực hiện `TRUNCATE candidates CASCADE`, xóa luôn dữ liệu ở các bảng phụ thuộc (`experiences`, `scores`, `decisions`). **Chỉ chạy một lần** trên DB này; chạy lại sẽ xóa kết quả chấm điểm và quyết định đã lưu.

Lần chạy đầu tiên sau khi DB tạm dừng sẽ chậm hơn vài chục giây vì DB thức dậy (đó là lý do `DB_CONNECT_TIMEOUT=30`).

**Truy vấn chỉ đọc để kiểm tra**, ví dụ:

```bash
./infra/lab10/run-task.sh python -m scripts.sql \
  "SELECT location_city, COUNT(*) FROM candidates GROUP BY 1 ORDER BY 2 DESC"
./infra/lab10/run-task.sh python -m scripts.sql "SELECT tablename FROM pg_tables WHERE schemaname='public' ORDER BY 1"
```

Hãy thử một truy vấn ghi để thấy lớp bảo vệ hoạt động:

```bash
./infra/lab10/run-task.sh python -m scripts.sql "DELETE FROM candidates"
```

Phải bị từ chối ngay (`Chỉ cho phép một câu lệnh SELECT...`) và dữ liệu không bị đụng tới.

Kiểm tra bảng của LangGraph chưa xuất hiện (nó chỉ được tạo ở lần gọi API đầu tiên). Bạn sẽ thấy ở bước sau.

## Bước 6: Bật API và chạy smoke test trên AWS

> **Đặt báo thức** rồi mới bật. Từ đây ALB và task tính tiền theo giờ.

```bash
./infra/lab9/up.sh
DNS=$(aws elbv2 describe-load-balancers --names sourcia-alb --query 'LoadBalancers[0].DNSName' --output text)
python -m scripts.smoke_remote http://$DNS      # chạy từ thư mục backend/, gọi Bedrock một lần
```

Kết quả mong đợi: tất cả `[PASS]`, in ra top 3 ứng viên và kết thúc bằng `TẤT CẢ PASS`.

Lần chạy đầu có thể chậm hơn vì DB tạm dừng thức dậy và LangGraph tạo bảng checkpoint (`checkpoints`, `checkpoint_writes`...). Xem các bảng đó:

```bash
./infra/lab10/run-task.sh python -m scripts.sql \
  "SELECT tablename FROM pg_tables WHERE schemaname='public' ORDER BY 1"
```

Xem log của API để thấy request thật:

```bash
aws logs tail /ecs/sourcia-api --since 10m
```

Điền bảng:

| Bước smoke | Thời gian | Ghi chú |
|---|---|---|
| `GET /health` | | |
| `GET /candidates` (lần đầu, DB có thể đang ngủ) | | |
| `POST /searches` | | |
| `POST /confirm` | | |

## Bước 7: Thực nghiệm

### Thực nghiệm 1: DB tự tạm dừng và thức dậy

1. Chạy `./infra/lab10/db-status.sh` ngay sau smoke test: ACU phải **lớn hơn 0**.
2. **Đừng gọi API** nữa. Pool đóng kết nối nhàn rỗi sau 60 giây, rồi DB đợi thêm 300 giây không có kết nối. Chờ khoảng 7-10 phút.
3. Chạy lại `db-status.sh`: ACU phải về **0**.
4. Gọi `curl -s -o /dev/null -w "%{time_total}\n" http://$DNS/candidates?limit=1` và ghi thời gian (đây là request đánh thức DB).
5. Gọi lần nữa ngay sau đó và ghi thời gian (DB đã thức).

| | Giá trị |
|---|---|
| ACU sau smoke test | |
| ACU sau 7-10 phút nghỉ | |
| Thời gian request đánh thức DB | |
| Thời gian request kế tiếp | |

Câu hỏi: nếu tôi để `min_size` mặc định (4) cho pool, điều gì xảy ra với ACU? Nếu bạn muốn kiểm chứng, hãy thử tạm đổi `min_size=4`, triển khai, rồi nhìn ACU không bao giờ về 0 (nhớ đổi lại). Đánh đổi của việc DB ngủ là gì với người dùng (request đầu chậm)?

### Thực nghiệm 2: bí mật không rò rỉ

Kiểm tra từng nơi bạn có thể tưởng tượng mật khẩu xuất hiện:

```bash
# 1. Mã nguồn và lịch sử git
git grep -n "password" -- . ':!*.md' | head
# 2. Task definition (chỉ ARN tham chiếu)
aws ecs describe-task-definition --task-definition sourcia-api \
  --query 'taskDefinition.containerDefinitions[0].secrets' --output json
# 3. Log của container
aws logs tail /ecs/sourcia-api --since 30m | grep -i password || echo "Không thấy password trong log"
```

Ghi lại: bí mật có xuất hiện ở đâu ngoài Secrets Manager không? Cũng xem thông tin xoay vòng:

```bash
./infra/lab10/db-status.sh      # mục RotationEnabled, NextRotationDate
```

**Hệ quả của việc xoay vòng:** mặc định RDS tự đổi mật khẩu mỗi 7 ngày. Container đã nhận mật khẩu **lúc khởi động**, nên sau lần xoay vòng, các kết nối mới của task đang chạy sẽ bị từ chối cho tới khi task được khởi động lại. Với demo bật/tắt hằng ngày thì không gặp, nhưng đây là điều bạn **phải** nhắc khi phỏng vấn, và cách xử lý nằm ở mục "Ghi chú về scale".

### Thực nghiệm 3: tập luyện lỗi

Mỗi tình huống ghi lại: triệu chứng bạn thấy, và vì sao.

**A. Mất quyền đọc secret.** Dùng `run-task` (không dùng service, để tránh vòng lặp khởi động lại tốn tiền):

```bash
aws iam delete-role-policy --role-name sourcia-ecs-exec-role --policy-name sourcia-read-db-secret
sleep 10
./infra/lab10/run-task.sh python -m scripts.sql "SELECT 1"
```

Kỳ vọng: task dừng ngay, lý do dừng nhắc đến `ResourceInitializationError` và việc không lấy được secret. **Khôi phục** bằng cách chạy lại phần cấp quyền (mục "Cho execution role quyền đọc" trong `db-up.sh`; script chạy lại an toàn), hoặc chạy `./infra/lab10/db-up.sh`.

**B. Gỡ quy tắc security group của DB.**

```bash
DB_SG=$(aws ec2 describe-security-groups --filters Name=group-name,Values=sourcia-db-sg --query 'SecurityGroups[0].GroupId' --output text)
aws ec2 revoke-security-group-ingress --group-id $DB_SG --source-group $(aws ec2 describe-security-groups --filters Name=group-name,Values=sourcia-task-sg --query 'SecurityGroups[0].GroupId' --output text) --protocol tcp --port 5432
curl -s -m 60 -o /dev/null -w "%{http_code} sau %{time_total}s\n" http://$DNS/candidates?limit=1
```

Kỳ vọng: request chờ khá lâu rồi lỗi 500 (hết thời gian kết nối, vì gói tin bị bỏ chứ không bị từ chối). **Khôi phục** bằng `./infra/lab10/db-up.sh` (nó thêm lại quy tắc).

**C. Truy cập từ máy bạn.** Thử `nc -vz <endpoint DB> 5432` hoặc `psql` từ máy. Phải thất bại (không phân giải ra địa chỉ có thể truy cập từ ngoài). Đó là chủ ý.

| Tình huống | Triệu chứng | Vì sao |
|---|---|---|
| A | | |
| B | | |
| C | | |

## Bước 8: Tắt và dọn dẹp (bắt buộc)

```bash
./infra/lab9/down.sh              # xóa ALB và service (dừng tiền theo giờ)
./infra/lab9/status.sh            # kiểm tra
```

**Aurora cần được xử lý riêng.** Có ba lựa chọn:

| Tình huống | Làm gì |
|---|---|
| Bạn sẽ làm Lab 11 trong vài ngày tới | Để DB tự tạm dừng. Sau 7-10 phút không kết nối, `status.sh` phải cho ACU = 0. Chỉ còn tiền lưu trữ và secret. |
| `MIN_ACU=0.5` (không có tự tạm dừng) | Chạy `./infra/lab10/db-destroy.sh` **ngay**, vì nó chạy và tính tiền theo giờ liên tục. |
| Sắp nghỉ nhiều ngày, hoặc kết thúc dự án | Chạy `./infra/lab10/db-destroy.sh`. Dữ liệu mẫu seed lại được. |

Muốn ép dừng ngay không chờ 7-10 phút: `aws rds stop-db-cluster --db-cluster-identifier sourcia-db` (cluster sẽ **tự bật lại sau 7 ngày** theo quy định của AWS, nên đừng quên nó). Bật lại bằng `start-db-cluster`.

**Quy trình cuối buổi:**

- [ ] `down.sh` đã chạy, `status.sh` không còn ALB/task
- [ ] ACU của Aurora đã về 0 (hoặc đã `db-destroy.sh`)
- [ ] `docs/aws-resources.md` ghi rõ tình trạng DB và ngày giờ
- [ ] Tắt báo thức
- [ ] Ngày hôm sau xem Cost Explorer, nhóm theo dịch vụ: bạn sẽ thấy dòng RDS (Aurora), Secrets Manager, ECS, ELB...

## Bước 9: Commit

```bash
git checkout -b lab-10-aurora
git add .
git commit -m "Lab 10: Aurora Serverless v2 with auto-pause, Secrets Manager injection, one-off migration tasks"
```

Kiểm tra `git status`: không có khóa truy cập, `.env`, hay mật khẩu nào.

---

## Ghi chú về scale và kiến trúc (đọc để hiểu, chưa cần làm)

- **Xoay vòng mật khẩu:** với secret do RDS quản lý, cách xử lý đúng gồm: (1) để ứng dụng **đọc secret bằng SDK** và đọc lại khi gặp lỗi xác thực, (2) khởi động lại task sau mỗi lần xoay vòng, hoặc (3) dùng **IAM database authentication** (token ngắn hạn, không có mật khẩu). Phương án (3) bỏ hẳn bài toán này nhưng đổi sang dùng token, trong khi mục tiêu CV là Secrets Manager.
- **Người dùng DB theo quyền tối thiểu:** lab dùng tài khoản quản trị (master) cho cả migration lẫn ứng dụng, để đơn giản. Ở môi trường thật, tạo một vai trò riêng chỉ có quyền `SELECT/INSERT/UPDATE/DELETE` cho ứng dụng, và dùng master chỉ khi chạy migration.
- **Giới hạn số kết nối:** số kết nối tối đa của Aurora tăng theo ACU. Khi có nhiều task, mỗi task một pool (tối đa 5 kết nối ở lab) có thể cạn kết nối. Lúc đó cần **RDS Proxy** để gom kết nối (tính tiền theo giờ nên đừng bật sớm) hoặc giảm kích thước pool.
- **Khả dụng cao:** một instance duy nhất, một vùng khả dụng: không có dự phòng. Thêm instance đọc ở vùng khác sẽ có độ sẵn sàng cao hơn nhưng **không còn tự tạm dừng** và tốn tiền hơn.
- **Sao lưu và khôi phục:** ở lab dùng 1 ngày lưu trữ bản sao lưu và `--skip-final-snapshot` khi xóa. Môi trường thật cần giữ bản sao lưu nhiều ngày, bật bảo vệ chống xóa (deletion protection) và chụp snapshot trước thao tác nguy hiểm.
- **Mã hóa đường truyền:** `sslmode=require` mã hóa nhưng không xác thực máy chủ. Mức cao hơn là `verify-full` với bộ chứng chỉ gốc của RDS.
- **Migration:** chạy bằng one-off task trong quy trình triển khai (trước khi bật bản mới) là mẫu chuẩn. Khi dự án lớn, dùng Alembic và nguyên tắc "migration tương thích ngược" để rolling deploy không lỗi.
- **Câu hỏi thiết kế cho Lab 13:** Aurora PostgreSQL hỗ trợ tiện ích `pgvector`, nghĩa là ở quy mô nhỏ có thể tìm kiếm vector ngay trong DB, không cần OpenSearch (là dịch vụ đắt nhất của dự án). Hãy cân nhắc: số lượng ứng viên bao nhiêu thì OpenSearch mới xứng đáng, và bạn có muốn giữ OpenSearch chỉ vì mục tiêu CV hay vì nhu cầu thật?
- **Dữ liệu cá nhân:** DB hiện chỉ có dữ liệu giả. Nếu dùng dữ liệu thật về con người, cần cơ sở pháp lý, phân quyền, thời hạn lưu trữ, nhật ký truy cập, và đánh giá tác động trước khi nạp.

## Checklist hoàn thành Lab 10

- [ ] `git mv db backend/db` và `migrate.py` đã sửa đường dẫn
- [ ] `python -m pytest -v` pass (có thêm 2 file test mới)
- [ ] Image build được và có `/srv/db/migrations`, `/srv/scripts`
- [ ] `bash -n infra/lab9/*.sh infra/lab10/*.sh` không lỗi, và đã xóa dòng `placeholder` thừa trong `register_taskdef`
- [ ] `db-up.sh` chạy xong, có endpoint và secret ARN
- [ ] Task definition chỉ chứa **tham chiếu** tới secret, không có mật khẩu
- [ ] Migration và seed chạy qua `run-task.sh`, đếm được 40 ứng viên
- [ ] Thử một câu lệnh ghi qua `scripts.sql` và bị từ chối
- [ ] `smoke_remote.py` chạy trên ALB cho kết quả `TẤT CẢ PASS`
- [ ] Đã điền các bảng Thực nghiệm 1-3, đặc biệt quan sát ACU về 0 và thời gian DB thức dậy
- [ ] `down.sh` đã chạy; Aurora ở trạng thái ACU = 0 hoặc đã `db-destroy.sh`
- [ ] `docs/aws-resources.md` đã cập nhật
- [ ] Đã commit trên nhánh `lab-10-aurora`

## Lỗi thường gặp

| Triệu chứng | Cách xử lý |
|---|---|
| `Unknown parameter ... SecondsUntilAutoPause` | AWS CLI quá cũ. Cập nhật AWS CLI v2. |
| `InvalidParameterCombination` về `MinCapacity` 0 | Phiên bản engine/region chưa hỗ trợ tự tạm dừng. Thử `ENGINE_VERSION=<bản khác>` hoặc dùng `MIN_ACU=0.5` (rồi **bắt buộc** `db-destroy.sh` cuối buổi). |
| `DBSubnetGroupDoesNotCoverEnoughAZs` | Subnet group cần subnet ở ít nhất hai vùng khả dụng. Kiểm tra default VPC của region có đủ subnet. |
| `db-up.sh` không tìm được phiên bản engine | Trường dữ liệu lọc có thể khác ở CLI của bạn. Liệt kê tay: `aws rds describe-db-engine-versions --engine aurora-postgresql --query 'DBEngineVersions[].EngineVersion'` rồi đặt `ENGINE_VERSION`. |
| Task dừng với `ResourceInitializationError: unable to pull secrets` | Execution role thiếu `GetSecretValue` cho đúng secret, hoặc ARN sai. Chạy lại `db-up.sh` để cấp lại quyền. |
| `password authentication failed` | Mật khẩu đã xoay vòng sau khi task khởi động. Khởi động lại: `aws ecs update-service --cluster sourcia-cluster --service sourcia-api --force-new-deployment`. |
| `connection timeout expired` / `could not connect` | Security group DB thiếu quy tắc từ task, hoặc DB đang thức dậy mà `DB_CONNECT_TIMEOUT` quá ngắn. Kiểm tra biến này là 30 trong task definition. |
| `no pg_hba.conf entry ... no encryption` | Chưa dùng `sslmode=require`. Kiểm tra `build_database_url`. |
| `run-task.sh` không in log | Đợi lâu hơn một chút, hoặc xem `aws logs describe-log-streams --log-group-name /ecs/sourcia-api`. Đọc `stoppedReason` được in ở cuối. |
| Kết quả `GET /candidates` là mảng rỗng | Chưa chạy `seed_candidates` (Bước 5). |
| `relation "scores" does not exist` | Chưa chạy `scripts.migrate` trên DB này. |
| DB không bao giờ về 0 ACU | Còn kết nối giữ DB thức: kiểm tra pool đã `min_size=0`, và không còn tiến trình nào (task, script) đang kết nối. |
| `delete-db-cluster` báo còn instance | Xóa instance trước (script `db-destroy.sh` đã làm đúng thứ tự). |
| Không `psql` được từ máy | **Đúng thiết kế**: DB riêng tư. Dùng `run-task.sh python -m scripts.sql "..."`. |

## Câu hỏi tự kiểm tra

1. Vì sao DB không có địa chỉ công khai, và vì sao security group của DB lấy nguồn là security group của task chứ không phải một dải IP?
2. Execution role khác task role ở chỗ nào, và vì sao execution role mới là bên cần đọc secret?
3. Vì sao pool của LangGraph phải đặt `min_size=0`?
4. Vì sao `DB_CONNECT_TIMEOUT` là 3 giây ở local nhưng 30 giây trên AWS?
5. Vì sao chạy migration bằng one-off task thay vì khi ứng dụng khởi động hoặc từ máy bạn?
6. Điều gì xảy ra với kết nối của task đang chạy khi mật khẩu bị xoay vòng, và có những cách nào xử lý?

*(Đáp án: 1. Để không ai trên Internet chạm tới cổng DB; nguồn là security group giúp chỉ đúng các container của bạn vào được dù IP của chúng thay đổi. 2. Execution role dành cho ECS (kéo image, ghi log, lấy secret để tiêm vào container); task role dành cho code của bạn. Bí mật được tiêm lúc khởi động, trước khi code chạy, nên execution role phải có quyền. 3. Pool mặc định giữ 4 kết nối mở, nên DB không bao giờ hết kết nối để tự tạm dừng và tính tiền tính toán mãi. 4. DB đang tạm dừng cần khoảng chục giây để thức dậy; 3 giây sẽ làm request đầu tiên lỗi. 5. Chạy đúng một lần, có log, cùng quyền và image với ứng dụng, không phải mở DB ra ngoài, và không bị chạy lặp lại khi có nhiều task khởi động. 6. Kết nối đang mở vẫn dùng được nhưng kết nối mới bị từ chối vì dùng mật khẩu cũ; cách xử lý: đọc lại secret bằng SDK khi lỗi xác thực, khởi động lại task, hoặc dùng IAM database authentication.)*

---

**Tiếp theo:** Lab 11, đưa giao diện lên S3 và đặt CloudFront phía trước (HTTPS, định tuyến `/api/*` về ALB). Lab đó cũng phải đổi security group của ALB (CloudFront không phải IP của bạn) nên mình sẽ giữ lại một lớp bảo vệ để ALB không bị gọi thẳng.