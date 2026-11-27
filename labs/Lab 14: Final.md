# Lab 14 (cuối): Chạy toàn bộ dự án, demo, và đối chiếu CV

**Dự án:** Sourcia
**Thời gian:** khoảng 4-5 giờ
**Mục tiêu:** biến những gì bạn đã xây thành một **sản phẩm có thể bàn giao**: chạy được bằng một lệnh ở máy người khác, chạy được trên AWS bằng quy trình bật/tắt có kiểm soát, có bộ kiểm tra chất lượng, có kịch bản demo, README, và một CV **khớp từng dòng với thực tế**.

> Đây là bản viết lại của Lab 14. Kiến trúc đã thay đổi so với bản nháp ban đầu (pgvector thay OpenSearch, CloudFront, Route 53, Aurora), nên lab này dùng đúng những gì bạn đã dựng.

## Chi phí

| Phần | Nhãn | Ghi chú |
|---|---|---|
| **A. Chạy local bằng Docker Compose** | **[MIỄN PHÍ]** + **[TỐN TIỀN NHẸ]** | Chỉ tốn tiền Bedrock (khoảng 40 lần tạo embedding và vài lần trích xuất JD). |
| **B. Chạy trên AWS** | **[TỐN TIỀN THEO GIỜ]** | ALB, task, địa chỉ IPv4 công khai, và Aurora khi đang hoạt động. Chạy `demo-down.sh` khi xong. |
| **C. Bộ kiểm tra chất lượng (`run_eval`)** | **[MIỄN PHÍ]** | Chạy offline trên DB local, không gọi Bedrock. |
| D. Kết thúc dự án (xóa sạch) | Làm giảm chi phí về 0 | Thứ tự xóa có ý nghĩa, xem Bước 11. |

> **Quy ước chi phí:** **[MIỄN PHÍ]** / **[TỐN TIỀN NHẸ]** / **[TỐN TIỀN THEO GIỜ]**. Chi tiết xem `cost-control-and-pause-guide.md`.

### Ba chế độ vận hành lâu dài (chọn một cho demo CV của bạn)

| Chế độ | Trạng thái | Chi phí | Khi nào hợp |
|---|---|---|---|
| **1. Tắt hẳn** (mặc định) | Giao diện tĩnh vẫn mở (sau mật khẩu), API trả lỗi 502; Aurora tạm dừng | Chỉ còn khoản cố định nhỏ: vùng DNS, bí mật, lưu trữ Aurora, S3, CloudFront | Khi không phỏng vấn; dùng video demo và README |
| **2. Bật theo buổi** | `demo-up.sh` trước buổi phỏng vấn khoảng 30 phút, `demo-down.sh` sau | Vài chục cent đến khoảng 1 USD mỗi buổi (ước lượng) | **Khuyến nghị.** Demo trực tiếp khi cần |
| **3. Bật 24/7** | ALB + task chạy liên tục | Cỡ **40-60 USD mỗi tháng** (ước lượng thô theo bảng giá thường gặp; giá đổi theo region và thời điểm; chưa tính Aurora hoạt động liên tục) | Chỉ khi có lý do rõ (ví dụ nhà tuyển dụng tự thử mỗi ngày) |

Hãy tính lại bằng AWS Pricing Calculator và Cost Explorer của chính bạn (Bước 10); đừng tin con số ước lượng của mình.

---

## Mục tiêu

Sau lab này bạn có:

- [ ] `docker compose up` chạy **toàn bộ** hệ thống ở local (Postgres + pgvector, API, giao diện)
- [ ] Bộ lệnh **bật/tắt** trên AWS có kiểm tra trước (`preflight`), chạy kiểm tra sau (`smoke`), và tắt kèm xác nhận
- [ ] Bộ kiểm tra chất lượng `run_eval` với các kỳ vọng từ Lab 5 (chạy lại được bất cứ lúc nào)
- [ ] Kịch bản demo 5 phút, bản quay màn hình, và danh sách câu hỏi phỏng vấn kèm câu trả lời trung thực
- [ ] README có sơ đồ kiến trúc, cách chạy, quyết định thiết kế, giới hạn
- [ ] **CV khớp thực tế**, từng dòng một
- [ ] Hóa đơn thật đã được đối chiếu với ước lượng
- [ ] Quy trình xóa sạch khi kết thúc dự án

---

## Phần A: Chạy toàn bộ ở local bằng Docker Compose

Mục đích: bất kỳ ai (nhà tuyển dụng, bạn bè, chính bạn sau 6 tháng) có thể chạy dự án mà không cần AWS ngoài việc gọi Bedrock.

### A1. `docker-compose.yml` hoàn chỉnh

Thay toàn bộ file ở thư mục gốc bằng:

```yaml
services:
  postgres:
    image: pgvector/pgvector:pg16
    environment:
      POSTGRES_USER: sourcia
      POSTGRES_PASSWORD: sourcia_local_only      # CHỈ dùng ở local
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

  api:
    build: ./backend
    depends_on:
      postgres:
        condition: service_healthy
    ports:
      - "8000:8000"
    environment:
      DATABASE_URL: postgresql://sourcia:sourcia_local_only@postgres:5432/sourcia
      RETRIEVAL_MODE: pgvector
      TOOL_MODE: local
      AWS_REGION: ${AWS_REGION:?Hãy export AWS_REGION}
      BEDROCK_REGION: ${BEDROCK_REGION:?Hãy export BEDROCK_REGION}
      BEDROCK_MODEL_ID: ${BEDROCK_MODEL_ID:?Hãy export BEDROCK_MODEL_ID}
      AWS_ACCESS_KEY_ID: ${AWS_ACCESS_KEY_ID:?Hãy lấy thông tin đăng nhập (xem A2)}
      AWS_SECRET_ACCESS_KEY: ${AWS_SECRET_ACCESS_KEY:?}
      AWS_SESSION_TOKEN: ${AWS_SESSION_TOKEN:-}
    volumes:
      - ./frontend:/frontend:ro        # giao diện (image không chứa thư mục này)

  # Chỉ để so sánh ở local (Lab 4/13). Không bật mặc định vì tốn RAM:
  #   docker compose --profile opensearch up -d opensearch
  opensearch:
    profiles: ["opensearch"]
    image: opensearchproject/opensearch:2
    environment:
      - discovery.type=single-node
      - DISABLE_SECURITY_PLUGIN=true
      - DISABLE_INSTALL_DEMO_CONFIG=true
      - OPENSEARCH_JAVA_OPTS=-Xms512m -Xmx512m
    ports:
      - "9200:9200"
    volumes:
      - osdata:/usr/share/opensearch/data

volumes:
  pgdata:
  osdata:
```

Các điểm đáng chú ý:

- `api` đọc cấu hình từ biến môi trường của **shell**. Thông tin đăng nhập AWS **không** được ghi vào file nào.
- Cú pháp `${BIẾN:?thông báo}` làm Compose dừng ngay và báo rõ nếu bạn quên một biến, thay vì chạy rồi lỗi mơ hồ.
- Giao diện được gắn vào `/frontend` vì mã `main.py` tìm thư mục `frontend` ở gốc của container. (Trên AWS giao diện nằm ở S3 nên image không cần nó.)
- Mật khẩu `sourcia_local_only` chỉ có ở máy local; môi trường AWS dùng mật khẩu do Secrets Manager giữ.

### A2. Bật toàn bộ

Lấy thông tin đăng nhập tạm thời từ phiên SSO của bạn (hết hạn sau vài giờ; lúc đó chạy lại hai dòng đầu):

```bash
aws sso login --profile sourcia
eval "$(aws configure export-credentials --profile sourcia --format env)"
export AWS_REGION=<region hạ tầng của bạn>
export BEDROCK_REGION=<region dùng được Bedrock>
export BEDROCK_MODEL_ID=<ID model của bạn>
```

Bật theo đúng thứ tự (cơ sở dữ liệu → nạp dữ liệu → API):

```bash
docker compose up -d postgres
docker compose run --rm api python -m scripts.migrate
docker compose run --rm api python -m scripts.seed_candidates
docker compose run --rm api python -m scripts.index_pgvector      # gọi Bedrock, [TỐN TIỀN NHẸ]
docker compose up -d --build api
```

Mở `http://localhost:8000`. Kiểm tra bằng script (gọi Bedrock một lần), từ `backend/` với môi trường ảo đang bật:

```bash
cd backend
python -m scripts.smoke_remote http://localhost:8000
cd ..
```

Kết quả mong đợi: tất cả `[PASS]`. Tắt khi xong:

```bash
docker compose down          # giữ dữ liệu
docker compose down -v       # xóa luôn dữ liệu (làm sạch hoàn toàn)
```

### A3. Bảng kiểm tra Phần A

| # | Kiểm tra | Đạt |
|---|---|---|
| 1 | `docker compose up -d postgres` rồi `migrate` chạy xong, có bảng và extension | [ ] |
| 2 | `seed_candidates` nạp 40 ứng viên | [ ] |
| 3 | `index_pgvector` báo gọi Bedrock khoảng 39 lần | [ ] |
| 4 | `http://localhost:8000` mở được giao diện | [ ] |
| 5 | Chạy trọn luồng trong giao diện (dán JD, xác nhận, xem kết quả, Shortlist) | [ ] |
| 6 | `smoke_remote http://localhost:8000` toàn `[PASS]` | [ ] |
| 7 | `docker compose down -v` rồi làm lại từ đầu vẫn chạy (khả năng tái lập) | [ ] |

Mục 7 là điều nhà tuyển dụng thật sự sẽ làm. Nếu lần thứ hai không chạy được, hãy sửa README/script cho đến khi chạy được từ máy sạch.

---

## Phần B: Bộ lệnh bật/tắt trên AWS

Sau nhiều lab, quy trình bật/tắt gồm nhiều lệnh. Ta gói lại thành ba script để ngày phỏng vấn bạn chỉ chạy một lệnh, và tắt cũng một lệnh.

```bash
mkdir -p infra/runbook
```

### B1. `infra/runbook/preflight.sh`: kiểm tra trước khi bật

```bash
#!/usr/bin/env bash
# Kiểm tra mọi điều kiện trước khi bật demo. KHÔNG tạo gì, KHÔNG tốn tiền.
set -uo pipefail
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$DIR/../lab9/common.sh"

FAIL=0
ok()  { echo "[OK]   $1"; }
bad() { echo "[LỖI] $1"; FAIL=1; }

[ -n "$ACCOUNT_ID" ] && ok "Đã đăng nhập AWS (tài khoản $ACCOUNT_ID, region $AWS_REGION)" \
  || bad "Chưa đăng nhập AWS (aws sso login --profile sourcia)"
[ -n "${BEDROCK_MODEL_ID:-}" ] && ok "BEDROCK_MODEL_ID đã đặt" || bad "Thiếu BEDROCK_MODEL_ID"

STATUS="$(aws rds describe-db-clusters --db-cluster-identifier "$DB_CLUSTER" \
  --query 'DBClusters[0].Status' --output text 2>/dev/null || true)"
[ "$STATUS" = "available" ] && ok "Aurora $DB_CLUSTER: $STATUS (có thể đang tạm dừng, sẽ tự thức dậy)" \
  || bad "Aurora không sẵn sàng (trạng thái: ${STATUS:-không tồn tại})"

for pair in "us-east-1 $SITE_DOMAIN" "$AWS_REGION $ORIGIN_DOMAIN"; do
  set -- $pair
  ARN="$(cert_arn "$1" "$2")"
  if [ -n "$ARN" ] && [ "$(aws acm describe-certificate --region "$1" --certificate-arn "$ARN" \
      --query Certificate.Status --output text 2>/dev/null)" = "ISSUED" ]; then
    ok "Chứng chỉ $2 ($1): ISSUED"
  else
    bad "Chứng chỉ $2 ($1) chưa có hoặc chưa ISSUED"
  fi
done

"$DIR/../lab12/dns-check.sh" >/dev/null 2>&1 && ok "DNS $SITE_DOMAIN đã ủy quyền đúng" \
  || bad "DNS chưa ủy quyền đúng (chạy infra/lab12/dns-check.sh để xem chi tiết)"

DIST="$(dist_id)"
if [ -n "$DIST" ]; then
  [ "$(aws cloudfront get-distribution --id "$DIST" --query 'Distribution.Status' --output text)" = "Deployed" ] \
    && ok "CloudFront $DIST: Deployed" || bad "CloudFront chưa ở trạng thái Deployed"
else
  bad "Chưa có CloudFront distribution"
fi

[ -n "$(origin_token)" ] && ok "Token origin có trong SSM" || bad "Thiếu token origin trong SSM"
[ -n "$(ssm_get "$AUTH_PARAM")" ] && ok "Mật khẩu giao diện có trong SSM" || bad "Thiếu mật khẩu giao diện trong SSM"

IMAGES="$(aws ecr describe-images --repository-name "$REPO" --query 'length(imageDetails)' --output text 2>/dev/null || echo 0)"
[ "${IMAGES:-0}" -gt 0 ] 2>/dev/null && ok "ECR có $IMAGES image" || bad "ECR chưa có image (chạy infra/lab9/deploy.sh)"
[ "$(aws ecs describe-task-definition --task-definition "$FAMILY" --query 'taskDefinition.status' \
  --output text 2>/dev/null)" = "ACTIVE" ] && ok "Task definition $FAMILY đang hoạt động" || bad "Chưa có task definition"

ALB="$(alb_arn)"
if [ -n "$ALB" ] && [ "$ALB" != "None" ]; then
  echo "[CHÚ Ý] ALB ĐANG CHẠY (đang tính tiền theo giờ)"
fi

echo
if [ "$FAIL" = "0" ]; then echo "PREFLIGHT: SẴN SÀNG"; else echo "PREFLIGHT: CHƯA SẴN SÀNG, hãy sửa các mục [LỖI]"; exit 1; fi
```

### B2. `infra/runbook/demo-up.sh`: bật và kiểm tra

```bash
#!/usr/bin/env bash
# Bật toàn bộ demo rồi chạy kiểm tra. TỪ ĐÂY TÍNH TIỀN THEO GIỜ cho tới khi chạy demo-down.sh.
set -euo pipefail
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$DIR/../lab9/common.sh"

"$DIR/preflight.sh"
echo ">> Bật backend (ALB + service + bản ghi DNS)..."
"$DIR/../lab9/up.sh"

PASS="$(ssm_get "$AUTH_PARAM")"
echo ">> Kiểm tra từ bên ngoài (DNS, TLS, mật khẩu, tiêu đề) và luồng đầu-cuối..."
(
  cd "$ROOT/backend"
  # shellcheck disable=SC1091
  source .venv/bin/activate
  CHECK_AUTH="sourcia:$PASS" python -m scripts.check_domain "$SITE_DOMAIN"
  SMOKE_AUTH="sourcia:$PASS" python -m scripts.smoke_remote "https://$SITE_DOMAIN" --prefix /api
)

echo
echo "DEMO SẴN SÀNG: https://$SITE_DOMAIN/   (đăng nhập: sourcia / mật khẩu trong SSM)"
echo "Lấy mật khẩu:  aws ssm get-parameter --name $AUTH_PARAM --with-decryption --query Parameter.Value --output text"
echo "NHỚ chạy demo-down.sh khi xong. Đồng hồ tiền đang chạy."
```

### B3. `infra/runbook/demo-down.sh`: tắt và xác nhận

```bash
#!/usr/bin/env bash
set -uo pipefail
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$DIR/../lab9/common.sh"

"$DIR/../lab9/down.sh"
echo
"$DIR/../lab9/status.sh"
echo
echo "Việc còn lại: Aurora tự tạm dừng sau khoảng 5-10 phút không có kết nối. Kiểm tra: ./infra/lab10/db-status.sh"
```

```bash
chmod +x infra/runbook/*.sh
bash -n infra/runbook/*.sh && echo "Cú pháp OK"
```

### B4. Chạy thật

> **Đặt báo thức 2 giờ.**

```bash
./infra/runbook/preflight.sh                    # miễn phí; chạy trước, sửa mọi mục [LỖI]
time ./infra/runbook/demo-up.sh                 # bắt đầu tính tiền theo giờ
```

**Thực nghiệm 1: thời gian sẵn sàng.** Ghi lại:

| Mốc | Thời gian |
|---|---|
| `preflight.sh` | |
| `up.sh` (ALB + service + DNS) | |
| `check_domain` + `smoke_remote` (gồm Aurora thức dậy) | |
| **Tổng `demo-up.sh`** | |

Con số tổng này là thứ bạn cần biết để lên kế hoạch buổi phỏng vấn: **bật trước bao lâu?** (Gợi ý: cộng thêm một khoảng dự phòng.)

Sau khi `demo-up.sh` xong, làm bảng kiểm tra giao diện:

| # | Kiểm tra (trên `https://sourcia.nicolethedev.top`) | Đạt |
|---|---|---|
| 1 | Hỏi mật khẩu; đăng nhập được | [ ] |
| 2 | Dán JD, bấm "Phân tích JD", sang màn xác nhận | [ ] |
| 3 | Sửa yêu cầu (rút gọn tên kỹ năng, đổi Bắt buộc/Ưu tiên), xác nhận | [ ] |
| 4 | Bảng kết quả hiện; ứng viên đủ Must-have xếp trước | [ ] |
| 5 | Mở một ứng viên: 5 tiêu chí kèm bằng chứng và cờ | [ ] |
| 6 | Mở ứng viên thiếu dữ liệu: "chưa xác minh", không có điểm 0 | [ ] |
| 7 | Shortlist 2 người, Loại 1 người; tải lại trang vẫn đúng | [ ] |
| 8 | Tải CSV Shortlist | [ ] |
| 9 | Ổ khóa hợp lệ; `http://` tự chuyển sang `https://` | [ ] |
| 10 | Mở cửa sổ ẩn danh: bị chặn nếu không có mật khẩu | [ ] |

Khi xong **chưa tắt vội**: làm Phần C và rehearsal demo (Bước 7) trong lúc nó đang chạy nếu bạn muốn. Nhưng nhớ giới hạn thời gian.

---

## Phần C: Bộ kiểm tra chất lượng (chạy offline, miễn phí)

Ở Lab 5 bạn kiểm tra các ca khó bằng mắt. Giờ biến chúng thành **bộ kiểm tra chạy lại được**: sau này sửa quy tắc chấm điểm mà làm hỏng một ca thì biết ngay.

### C1. Kỳ vọng

`data/eval/expectations.json`:

```json
[
  {
    "extraction": "data/extractions/jd_01.json",
    "checks": [
      {"type": "above", "a": "Nguyễn Minh Anh", "b": "Vũ Đức Khải"},
      {"type": "gate", "name": "Vũ Đức Khải", "gate": "failed"},
      {"type": "flag_contains", "name": "Vũ Đức Khải", "text": "Senior"},
      {"type": "total_none", "name": "Phạm Gia Huy"}
    ]
  },
  {
    "extraction": "data/extractions/jd_02.json",
    "checks": [
      {"type": "flag_contains", "name": "Lê Thu Hà", "text": "Khoảng trống"}
    ]
  },
  {
    "extraction": "data/extractions/jd_03.json",
    "checks": [
      {"type": "criterion_status", "name": "Trần Quốc Bảo", "criterion": "experience", "status": "not_applicable"},
      {"type": "flag_contains", "name": "Trần Quốc Bảo", "text": "nhảy việc"}
    ]
  },
  {
    "extraction": "data/extractions/jd_04.json",
    "checks": [
      {"type": "criterion_min", "name": "Hoàng Mai Linh", "criterion": "experience", "min": 100}
    ]
  },
  {
    "extraction": "data/extractions/jd_05.json",
    "checks": [
      {"type": "criterion_max", "name": "Hoàng Mai Linh", "criterion": "experience", "max": 85},
      {"type": "flag_contains", "name": "Hoàng Mai Linh", "text": "năm tối thiểu"}
    ]
  }
]
```

Các kỳ vọng này chính là bảng đáp án ở Lab 5 (ứng viên "khó" đã được thiết kế sẵn ở Lab 3). Nếu file trích xuất JD của bạn khác bản mình giả định (ví dụ số năm yêu cầu của JD 04/05), hãy chỉnh kỳ vọng cho khớp file, **không** chỉnh chính sách chấm điểm cho khớp kỳ vọng.

### C2. Bộ chạy kiểm tra

`backend/scripts/run_eval.py`:

```python
import json
import sys
from pathlib import Path

from app import repo
from app.schemas import JDExtraction
from app.scoring import CandidateScore, rank_candidates

ROOT = Path(__file__).resolve().parents[2]


def _find(ranked: list[CandidateScore], name: str) -> CandidateScore:
    for s in ranked:
        if s.full_name == name:
            return s
    raise KeyError(f"Không thấy ứng viên '{name}'")


def evaluate_check(check: dict, ranked: list[CandidateScore]) -> tuple[bool, str]:
    kind = check["type"]
    if kind == "above":
        a, b = _find(ranked, check["a"]), _find(ranked, check["b"])
        ia, ib = ranked.index(a), ranked.index(b)
        return ia < ib, f"{check['a']} (hạng {ia + 1}) so với {check['b']} (hạng {ib + 1})"

    s = _find(ranked, check["name"])
    if kind == "gate":
        return s.gate == check["gate"], f"gate = {s.gate}, kỳ vọng {check['gate']}"
    if kind == "total_none":
        return s.total is None, f"tổng = {s.total}"
    if kind == "flag_contains":
        return any(check["text"] in f for f in s.flags), f"cờ: {s.flags}"

    crit = s.criteria[check["criterion"]]
    if kind == "criterion_status":
        return crit.status == check["status"], f"{check['criterion']} = {crit.status}"
    if kind == "criterion_min":
        return crit.score is not None and crit.score >= check["min"], f"{check['criterion']} = {crit.score}"
    if kind == "criterion_max":
        return crit.score is not None and crit.score <= check["max"], f"{check['criterion']} = {crit.score}"
    raise ValueError(f"Loại kiểm tra không hợp lệ: {kind}")


def main() -> int:
    cases = json.loads((ROOT / "data" / "eval" / "expectations.json").read_text(encoding="utf-8"))
    candidates = repo.all_candidates_full()
    failures = 0
    for case in cases:
        path = ROOT / case["extraction"]
        ex = JDExtraction.model_validate_json(path.read_text(encoding="utf-8"))
        ranked = rank_candidates(ex, candidates)
        print(f"\n== {case['extraction']} ==")
        for check in case["checks"]:
            try:
                ok, detail = evaluate_check(check, ranked)
            except (KeyError, ValueError) as exc:
                ok, detail = False, str(exc)
            failures += 0 if ok else 1
            label = check.get("name") or f"{check.get('a')} > {check.get('b')}"
            print(f"[{'PASS' if ok else 'FAIL'}] {check['type']:<17} {label}  ({detail})")
    print("\nKẾT QUẢ:", "TẤT CẢ PASS" if failures == 0 else f"{failures} KIỂM TRA LỖI")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
```

### C3. Test cho chính bộ kiểm tra (offline)

`backend/tests/test_run_eval.py`:

```python
import pytest

from app.scoring import CandidateScore, CriterionScore
from scripts.run_eval import evaluate_check


def _score(name, total=50.0, gate="passed", flags=(), exp_score=None, exp_status="scored"):
    return CandidateScore(
        candidate_id=name, full_name=name, total=total, coverage=1.0, gate=gate,
        must_have_missing=[], flags=list(flags),
        criteria={"experience": CriterionScore(status=exp_status, score=exp_score)},
    )


RANKED = [_score("A", 90), _score("B", 40, gate="failed", flags=["Chưa đủ số năm tối thiểu: 1.5/3 năm"],
                                  exp_score=49.0), _score("C", None, gate="unknown")]


def test_above():
    assert evaluate_check({"type": "above", "a": "A", "b": "B"}, RANKED)[0]
    assert not evaluate_check({"type": "above", "a": "B", "b": "A"}, RANKED)[0]


def test_gate_flag_and_total_none():
    assert evaluate_check({"type": "gate", "name": "B", "gate": "failed"}, RANKED)[0]
    assert evaluate_check({"type": "flag_contains", "name": "B", "text": "năm tối thiểu"}, RANKED)[0]
    assert evaluate_check({"type": "total_none", "name": "C"}, RANKED)[0]
    assert not evaluate_check({"type": "total_none", "name": "A"}, RANKED)[0]


def test_criterion_checks():
    assert evaluate_check({"type": "criterion_max", "name": "B", "criterion": "experience", "max": 85}, RANKED)[0]
    assert not evaluate_check({"type": "criterion_min", "name": "B", "criterion": "experience", "min": 100}, RANKED)[0]
    assert evaluate_check({"type": "criterion_status", "name": "A", "criterion": "experience",
                           "status": "scored"}, RANKED)[0]


def test_unknown_check_type_and_missing_candidate_fail_loudly():
    with pytest.raises(ValueError):
        evaluate_check({"type": "magic", "name": "A"}, RANKED)
    with pytest.raises(KeyError):
        evaluate_check({"type": "gate", "name": "Z", "gate": "passed"}, RANKED)
```

```bash
cd backend
python -m pytest -v
python -m scripts.run_eval          # cần Postgres local đã seed (docker compose up -d postgres)
cd ..
```

Toàn bộ test từ Lab 1 đến Lab 14 phải pass. `run_eval` phải cho `TẤT CẢ PASS`. Nếu một kiểm tra đỏ, **đọc phần chi tiết trong ngoặc** (nó nói rõ giá trị thực tế) rồi quyết định: quy tắc chấm điểm sai, hay kỳ vọng sai.

Ghi lại số test của bạn (`python -m pytest -q | tail -1`), vì đó là một **số liệu thật** bạn có thể ghi vào CV:

| Số liệu | Giá trị |
|---|---|
| Tổng số test tự động | |
| Số kiểm tra trong `run_eval` | |

### C4. Cập nhật `try_score.py` cho khớp pgvector

Ở Lab 5, chế độ `--retrieve` của `scripts/try_score.py` dùng OpenSearch. Từ Lab 13 luồng thật dùng pgvector, nên sửa khối `if args.retrieve:` thành:

```python
    if args.retrieve:
        from app.config import RETRIEVE_K
        from app.embeddings import embed_text
        from app.profiles import query_text_from_extraction
        vector, _ = embed_text(query_text_from_extraction(ex))
        ids = {h["candidate_id"] for h in repo.search_by_vector(vector, RETRIEVE_K)}
        candidates = [c for c in candidates if str(c["id"]) in ids]
        print(f"(Truy xuất {len(candidates)} ứng viên từ pgvector)\n")
```

Sau đó thử `python -m scripts.try_score ../data/extractions/jd_01.json --retrieve` (gọi Bedrock một lần) và so sánh với chạy không có `--retrieve`: ứng viên nào biến mất? (Phạm Gia Huy vì không có vector, đã nêu từ Lab 4.)

---

## Bước 7: Kịch bản demo 5 phút

Luyện **ít nhất hai lần** trước giờ thật, có bấm đồng hồ. Mỗi lần luyện là một lần phát hiện chỗ vấp.

| Phút | Việc làm trên màn hình | Điều cần nói |
|---|---|---|
| 0:00-0:30 | Mở trang, đăng nhập | **Vấn đề:** TA mất nhiều giờ lọc hồ sơ thủ công; công cụ AI hay "đoán" ("likely 5+ years" chỉ vì chức danh Senior). **Hướng giải:** AI đề xuất, người xác nhận, mọi điểm có bằng chứng. |
| 0:30-1:00 | Dán JD, bấm "Phân tích JD" | JD được phân tích bằng Bedrock (tool use). Trong lúc chờ: nói về việc mỗi trích dẫn được kiểm tra có nằm nguyên văn trong JD không. |
| 1:00-2:00 | Màn xác nhận: sửa yêu cầu | **Điểm nhấn 1: người dùng kiểm soát.** AI trích yêu cầu ở dạng câu dài; TA rút gọn, đổi Bắt buộc/Ưu tiên, thêm yêu cầu. Cả bản AI lẫn bản người dùng đều được lưu. |
| 2:00-3:30 | Bảng kết quả; mở một ứng viên tốt | **Điểm nhấn 2: bằng chứng.** 5 tiêu chí, mỗi điểm truy ngược về dòng hồ sơ ("Python ← Lantern AI 2023-nay"). Số năm tính từ ngày tháng thật, **gộp phần chồng lấn**. |
| 3:30-4:15 | Mở ứng viên "Senior nhưng 1,5 năm", rồi ứng viên thiếu dữ liệu | **Điểm nhấn 3: không suy đoán.** Cờ "Senior nhưng chỉ 1,5 năm"; ứng viên thiếu dữ liệu là "chưa xác minh", **không phải 0**, kèm độ tin cậy. |
| 4:15-4:40 | Shortlist/Loại, tải CSV | Quyết định cuối cùng là của người; lưu vào Postgres. |
| 4:40-5:00 | Chuyển sang sơ đồ kiến trúc (README) | Một câu về mỗi lớp (xem dưới). |

**Lời kể kiến trúc 30 giây:** "Giao diện tĩnh trên S3 sau CloudFront, có mật khẩu ở cạnh mạng và CSP. API là FastAPI với LangGraph trên ECS Fargate sau ALB chỉ nhận từ CloudFront qua HTTPS. Dữ liệu và vector nằm trong Aurora PostgreSQL Serverless với pgvector, tự tạm dừng khi nhàn rỗi. Bedrock dùng cho trích xuất JD và embedding; trích xuất JD chạy trong một Lambda. Mật khẩu DB do Secrets Manager giữ."

### Kế hoạch B (rất quan trọng)

| Sự cố | Cách xử lý |
|---|---|
| Aurora đang ngủ, request đầu chậm khoảng chục giây | **Làm nóng trước:** `demo-up.sh` đã chạy `smoke_remote` nên DB đã thức; nếu lâu hơn 10 phút, gọi `curl` tới `/api/candidates?limit=1` trước buổi demo. Nếu vẫn gặp, kể thẳng "DB tự tạm dừng để tiết kiệm, nên lần đầu chậm" như một quyết định thiết kế. |
| Bedrock chậm hoặc bị giới hạn tốc độ | Dùng **video quay sẵn** của đúng luồng này. |
| Mạng yếu | Chạy bản local bằng `docker compose` (Phần A) hoặc phát video. |
| Quên bật hạ tầng | Phần giao diện tĩnh vẫn mở được; kể và chiếu video. Đừng cố bật khi người phỏng vấn đang chờ. |

**Quay video demo:** quay đúng kịch bản 5 phút ở trên (công cụ quay màn hình có sẵn của hệ điều hành là đủ). Che mật khẩu và mọi thông tin tài khoản (số tài khoản AWS, ARN) trong lúc quay. Lưu video ở nơi bạn có thể gửi liên kết (ví dụ liên kết không công khai).

---

## Bước 8: Chuẩn bị phỏng vấn

Đây là các câu hỏi một người phỏng vấn kỹ thuật có thể hỏi, kèm hướng trả lời **trung thực dựa trên những gì bạn đã làm**. Hãy diễn đạt bằng lời của chính bạn, kèm số liệu của bạn.

| Câu hỏi | Hướng trả lời |
|---|---|
| **Vì sao chấm điểm bằng quy tắc thay vì để LLM chấm?** | Giải thích được từng điểm, lặp lại được, test được, miễn phí, đổi chính sách bằng một hằng số. LLM dùng ở nơi nó mạnh (hiểu văn bản JD), còn tính toán ngày tháng và chấm điểm thì cần xác định. Kèm ví dụ gộp khoảng thời gian chồng lấn. |
| **"unverified" khác 0 thế nào?** | Ghi 0 là phạt người thiếu dữ liệu vì hệ thống không biết, một dạng thiên lệch vô hình. Ta tách "thấp" với "chưa biết" và báo độ tin cậy (coverage). |
| **Vì sao pgvector thay vì OpenSearch?** | Dùng Aurora có sẵn, không dịch vụ mới, không phải đồng bộ hai hệ thống, quy mô vài chục đến vài nghìn ứng viên. **Kèm số đo benchmark của bạn** và ngưỡng bạn sẽ cân nhắc lại. |
| **Pgvector có nhược điểm gì?** | Tranh tài nguyên với DB giao dịch; chỉ mục cần nằm trong bộ nhớ; bẫy lọc kết hợp tìm gần đúng; không có BM25/phân tích sẵn. |
| **Làm sao biết kết quả AI trích xuất JD không bịa?** | Bắt buộc mỗi yêu cầu kèm trích dẫn nguyên văn, kiểm tra trích dẫn có trong JD; cờ cảnh báo nếu không; người dùng xác nhận trước khi tìm. |
| **Human-in-the-loop trong LangGraph hoạt động ra sao?** | `interrupt()` dừng luồng, trạng thái lưu trong Postgres, API không giữ trạng thái; chạy tiếp bằng `Command(resume=...)`; lưu ý nút chứa `interrupt` chạy lại từ đầu nên không đặt tác dụng phụ ở đó. |
| **Vì sao chỉ một tool là Lambda?** | `parse_jd` chủ yếu chờ Bedrock, không cần VPC; `search` cần DB (kéo theo NAT/VPC endpoint tốn tiền); chấm điểm local nhanh hơn Lambda theo số đo của bạn ở Lab 8 (nếu bạn đã làm). |
| **Bảo mật hệ thống ra sao?** | Bucket riêng tư (OAC), ALB chỉ nhận dải IP CloudFront + tiêu đề bí mật qua HTTPS, mật khẩu ở cạnh mạng, CSP, bí mật trong Secrets Manager, DB riêng tư, quyền IAM tối thiểu. **Nói thẳng giới hạn:** mật khẩu Basic dùng chung, chưa có WAF/Cognito. |
| **Kiểm soát chi phí thế nào?** | Budget và cảnh báo từ ngày đầu, DB tự tạm dừng, ALB/task bật tắt bằng script, pool kết nối `min_size=0` để DB ngủ được, bỏ qua hồ sơ không đổi khi tạo embedding, `status.sh` liệt kê mọi thứ tính tiền theo giờ. |
| **Nếu có 1.000 người dùng đồng thời?** | Dùng "bảng bậc thang scale" bạn đã học: nhiều task + autoscaling, RDS Proxy cho kết nối, hàng đợi cho việc chấm điểm nặng, giới hạn tốc độ ở WAF, Bedrock bị giới hạn token nên cần hàng đợi và cache. Nói rõ **cái gì đã làm** và **cái gì chỉ thiết kế**. |
| **Bạn không làm gì (và vì sao)?** | Nêu trung thực: chưa có đăng nhập thật, CI/CD, phân tích CV thực, nhắc việc/lên lịch phỏng vấn; dữ liệu là dữ liệu giả vì dữ liệu cá nhân thật cần cơ sở pháp lý. Đây là điểm cộng khi bạn nói rõ. |
| **Nếu làm lại bạn đổi gì?** | Ví dụ: dùng IaC (Terraform/CDK) ngay từ đầu thay vì script bash; thiết kế để mật khẩu DB xoay vòng được; thêm đăng nhập thật. Chọn điều bạn thật sự thấy. |

**Quy tắc vàng:** chỉ nói những gì bạn có thể mở ra và chỉ vào code hoặc số đo. Bất cứ chỗ nào bạn "nghe nói nên làm" thì nói rõ là hướng phát triển, không phải đã làm.

---

## Bước 9: README

Một README tốt là thứ đầu tiên (và đôi khi là duy nhất) nhà tuyển dụng đọc. Mẫu dưới đây dùng bốn dấu nháy ngoài vì bên trong có khối mã.

````markdown
# Sourcia

Trợ lý tìm ứng viên từ JD: AI đề xuất, người xác nhận, mọi điểm đều có bằng chứng.

![Bảng kết quả](docs/img/results.png)  <!-- ảnh chụp màn hình (đã che thông tin nhạy cảm) -->

## Làm được gì
- Dán JD, AI trích yêu cầu (Bắt buộc/Ưu tiên/chưa rõ) bằng Amazon Bedrock, **bạn xác nhận hoặc sửa**.
- Tìm nhóm ứng viên gần nghĩa (pgvector), chấm điểm 0-100 theo 5 tiêu chí, **mỗi điểm kèm bằng chứng**.
- Thiếu dữ liệu thì ghi "chưa xác minh" thay vì đoán; cờ cảnh báo (khoảng trống, nhảy việc, "Senior" nhưng ít năm).
- Shortlist/Loại, xuất CSV.

## Kiến trúc
```mermaid
flowchart LR
  U[Người dùng] -->|HTTPS| CF[CloudFront + Function mật khẩu]
  CF -->|/*| S3[(S3: giao diện)]
  CF -->|/api/*| ALB[ALB HTTPS]
  ALB --> ECS[ECS Fargate: FastAPI + LangGraph]
  ECS --> AUR[(Aurora PostgreSQL + pgvector)]
  ECS --> BR[Amazon Bedrock]
  ECS --> LMB[Lambda: parse_jd]
  LMB --> BR
```

## Chạy thử ở máy bạn
Cần: Docker, Python 3.12+, tài khoản AWS có Bedrock (chỉ để gọi model).
(các lệnh ở Phần A2 của Lab 14)

## Triển khai trên AWS
Tóm tắt các script trong `infra/` và thứ tự (setup, deploy, up/down, domain).

## Quyết định thiết kế
- Chấm điểm bằng quy tắc, không bằng LLM (vì sao).
- pgvector thay OpenSearch (kèm kết quả benchmark của bạn).
- Chỉ một tool là Lambda (vì sao).
- DB tự tạm dừng, ALB bật/tắt theo buổi (chi phí).

## Giới hạn và hướng phát triển
Dữ liệu là dữ liệu giả; chưa có đăng nhập thật, CI/CD, phân tích CV; mật khẩu dùng chung ở cạnh mạng...

## Chi phí
Bảng ba chế độ vận hành và con số bạn đã đo.
````

Gợi ý: đặt ảnh chụp ở `docs/img/` và **che** mọi thứ nhạy cảm (số tài khoản, ARN, mật khẩu, endpoint DB). Chỉ đưa vào README những mục bạn thật sự đã làm.

---

## Bước 10: Đối chiếu CV, từng dòng một

Đây là bước quan trọng nhất về uy tín. Mình đối chiếu năm gạch đầu dòng gốc trong CV của bạn với **những gì đã được xây**.

| Dòng CV gốc | Thực tế | Cần làm |
|---|---|---|
| **1.** *AI Recruiter Agent bằng FastAPI, LangGraph, ECS Fargate để tự động hóa sourcing, evaluation và **pipeline tracking*** | FastAPI ✓, LangGraph ✓ (có human-in-the-loop), ECS Fargate ✓. "Tự động hóa" thì có người xác nhận. **Pipeline tracking đầy đủ thì chưa có**, chỉ có Shortlist/Loại. | Sửa: bỏ "pipeline tracking", thay bằng "shortlisting"; nhấn mạnh human-in-the-loop. |
| **2.** *Scoring Engine 0-100, tích hợp semantic vector search qua **Amazon OpenSearch**, 5 tiêu chí* | Scoring engine ✓ (xác định, có bằng chứng), 5 tiêu chí ✓. **Vector search là pgvector trên Aurora, không phải OpenSearch.** | **Bắt buộc sửa** thành pgvector. |
| **3.** *Tự động hóa phân tích **CV & JD** bằng LLM function calling qua Bedrock: trích xuất kỹ năng, phân biệt Must/Nice, gắn cờ khoảng trống/nhảy việc* | Phân tích **JD** ✓ (Bedrock tool use, Must/Nice/chưa rõ ✓). Cờ khoảng trống/nhảy việc ✓ nhưng **tính bằng quy tắc từ dữ liệu có cấu trúc, không phải do LLM**. **Phân tích CV chưa làm** (ứng viên là dữ liệu có cấu trúc giả). | Sửa: "phân tích JD"; nói đúng cờ do quy tắc tính; **bỏ "CV"**. |
| **4.** *Orchestration chủ động bằng **EventBridge và SQS**: nhắc việc hằng ngày, lên lịch phỏng vấn, tiếp cận ứng viên* | **Chưa làm.** Không có EventBridge, SQS, lên lịch phỏng vấn hay soạn tin tiếp cận. | **Bỏ dòng này**, trừ khi bạn thật sự xây (xem "Tùy chọn" bên dưới). |
| **5.** *Hạ tầng và phân phối: S3, CloudFront, Route 53, Aurora PostgreSQL (Serverless), bảo vệ thông tin bằng Secrets Manager* | **Tất cả đều có thật** ✓ (thêm ACM, ALB, OAC, SSM, CloudFront Function, ECR). "Delivery" thì là script, **chưa có CI/CD**. | Giữ, nhưng đừng ghi CI/CD; có thể thêm chi tiết bảo mật và kiểm soát chi phí. |

### Gợi ý viết lại (chỉnh theo số liệu thật của bạn)

- *Built and deployed an AI-assisted candidate sourcing tool: a FastAPI + LangGraph workflow with human-in-the-loop confirmation of LLM-extracted requirements, running on AWS ECS Fargate behind ALB and CloudFront.*
- *Designed an explainable 0-100 scoring engine across 5 criteria (skills, experience, domain, location, availability) with per-criterion evidence, overlap-aware experience calculation and explicit "unverified" states instead of guessing; covered by **[N]** automated tests and an offline evaluation suite.*
- *Implemented semantic retrieval with pgvector (HNSW) on Aurora PostgreSQL Serverless v2 using Amazon Bedrock embeddings; benchmarked recall and latency before choosing it over OpenSearch.* ← **chỉ ghi câu "benchmarked" nếu bạn đã chạy Thực nghiệm của Lab 13**
- *Used Amazon Bedrock tool use to extract Must-have/Nice-to-have requirements from job descriptions, verifying quoted evidence against the source text; deployed as an AWS Lambda tool.*
- *Provisioned and operated the cloud stack with scripted AWS CLI workflows: S3 + CloudFront (OAC, CSP, edge auth), Route 53 + ACM (HTTPS end to end), Aurora Serverless v2 with auto-pause, Secrets Manager-injected credentials, and cost guardrails (budgets, one-command teardown).*

**Số liệu chỉ ghi khi bạn đã đo:** số test (Bước C3), thời gian bật demo (Thực nghiệm 1), độ trễ/recall của benchmark pgvector, thời gian đánh thức Aurora. Đừng ghi phần trăm hay số nào bạn chưa đo.

### Tùy chọn: nếu muốn có dòng EventBridge/SQS **thật**

Chỉ làm nếu bạn còn thời gian và **chỉ ghi đúng phạm vi bạn xây**. Một phạm vi nhỏ và trung thực: EventBridge Scheduler kích hoạt hằng ngày, đẩy một thông điệp vào SQS (có hàng đợi thư chết), một Lambda đọc hàng đợi và ghi bản tóm tắt "số ứng viên đã Shortlist theo từng JD" vào log hoặc gửi email cho chính bạn. Đó là "nhắc việc hằng ngày", **không phải** "lên lịch phỏng vấn" hay "tiếp cận ứng viên". Nếu không xây, hãy bỏ dòng đó khỏi CV.

---

## Bước 11: Đối chiếu hóa đơn và kết thúc dự án

### 11.1 Đối chiếu chi phí (sau 1-2 ngày)

Mở **Cost Explorer**, nhóm theo **Dịch vụ**, chọn khoảng thời gian bạn làm lab 9-14. Điền bảng:

| Dịch vụ | Chi phí thực tế | Có đúng như bạn dự đoán không? |
|---|---|---|
| ELB (ALB) | | |
| ECS / Fargate | | |
| VPC (địa chỉ IPv4 công khai) | | |
| RDS (Aurora) | | |
| Bedrock | | |
| Secrets Manager | | |
| Route 53 | | |
| CloudFront, S3, CloudWatch, ECR | | |
| **Tổng** | | |

Từ đó tính chi phí của từng chế độ vận hành ở đầu lab (đặc biệt "bật theo buổi" và "bật 24/7"). Đây là câu trả lời có số liệu cho câu hỏi "demo này tốn bao nhiêu để duy trì?".

### 11.2 Quyết định: giữ hay xóa

Chọn một chế độ ở đầu lab. Nếu giữ chế độ 1 hoặc 2, tài nguyên miễn phí/rẻ ở lại (vùng DNS, chứng chỉ, CloudFront, S3, Aurora tạm dừng, Lambda, ECR...), và bạn dùng `demo-up.sh`/`demo-down.sh`.

### 11.3 Xóa hoàn toàn (khi kết thúc dự án)

**Thứ tự quan trọng** (phụ thuộc lẫn nhau):

```bash
# 1. Tắt phần tính tiền theo giờ
./infra/lab9/down.sh

# 2. CloudFront, S3, SSM (xóa distribution mất 10-15 phút)
./infra/lab11/edge-destroy.sh

# 3. Vùng DNS và chứng chỉ (SAU khi đã xóa distribution)
./infra/lab12/dns-destroy.sh
#    Rồi XÓA bản ghi NS "sourcia" ở tên miền cha (rất quan trọng, tránh chiếm quyền subdomain)

# 4. Aurora và bí mật của nó (dữ liệu mất, seed lại được)
./infra/lab10/db-destroy.sh
```

Sau đó dọn các tài nguyên còn lại theo các mục "Xóa hoàn toàn" của Lab 8, Lab 9 và Lab 10: ECR, nhóm log, cluster, target group, security group, IAM role, Lambda `sourcia-*`.

**Kiểm tra không sót gì**, theo thẻ `Project=sourcia` (chạy ở cả hai region liên quan):

```bash
for r in us-east-1 $AWS_REGION; do
  echo "== $r =="
  aws resourcegroupstaggingapi get-resources --region $r \
    --tag-filters Key=Project,Values=sourcia \
    --query 'ResourceTagMappingList[].ResourceARN' --output text | tr '\t' '\n'
done
./infra/lab9/status.sh
```

Danh sách phải trống (hoặc chỉ còn những thứ bạn chủ ý giữ). **Sau 1-2 ngày** kiểm tra lại Cost Explorer để chắc chi phí về mức 0 (hoặc đúng mức của chế độ bạn chọn).

> **Dữ liệu cũng cần dọn:** nếu bạn đã dùng dữ liệu nào ngoài dữ liệu giả, hãy xóa nó khỏi mọi nơi (DB, bản sao lưu, log, bucket).

---

## Checklist hoàn thành Lab 14 (và toàn bộ dự án)

**Phần A (local)**
- [ ] `docker compose up` chạy toàn bộ từ trạng thái sạch (`down -v` rồi làm lại)
- [ ] `smoke_remote http://localhost:8000` toàn PASS

**Phần B (AWS)**
- [ ] `preflight.sh` báo SẴN SÀNG
- [ ] `demo-up.sh` chạy xong, đã ghi thời gian (Thực nghiệm 1)
- [ ] Bảng kiểm tra giao diện (10 mục) đạt
- [ ] `demo-down.sh` đã chạy, `status.sh` sạch, Aurora về ACU = 0

**Phần C (chất lượng)**
- [ ] `python -m pytest -v` pass toàn bộ
- [ ] `python -m scripts.run_eval` TẤT CẢ PASS
- [ ] `try_score --retrieve` đã cập nhật cho pgvector

**Sản phẩm bàn giao**
- [ ] Đã luyện demo ít nhất hai lần và quay video
- [ ] README đủ các mục và có sơ đồ
- [ ] Đã đọc và chuẩn bị trả lời các câu hỏi phỏng vấn bằng số liệu của chính bạn
- [ ] **CV đã sửa khớp thực tế** (dòng OpenSearch, CV, EventBridge/SQS, pipeline tracking, CI/CD)
- [ ] Hóa đơn thật đã được đối chiếu; đã chọn chế độ vận hành
- [ ] Đã quyết định giữ hay xóa; nếu xóa, đã làm đúng thứ tự và kiểm tra thẻ `Project=sourcia`
- [ ] Đã commit trên nhánh riêng (`git checkout -b lab-14-final`, `git add .`, `git commit`), và `git status`/lịch sử không có bí mật nào (khóa, mật khẩu, token, `.env`)

## Lỗi thường gặp

| Triệu chứng | Cách xử lý |
|---|---|
| `docker compose up` báo thiếu biến (`Hãy export ...`) | Chưa `export` các biến ở A2 trong terminal này (hoặc `eval` thông tin đăng nhập đã hết hạn: chạy lại `aws sso login` và `eval`). |
| Container `api` báo `ExpiredToken` | Thông tin đăng nhập tạm hết hạn. `eval "$(aws configure export-credentials ...)"` lại rồi `docker compose up -d api`. |
| `http://localhost:8000` hiện 404 | Chưa gắn thư mục `frontend` (kiểm tra `volumes` của `api`), hoặc thiếu `index.html`. |
| `/api/searches` lỗi vì thiếu embedding | Chưa chạy `index_pgvector` sau `seed_candidates` (seed dùng `TRUNCATE ... CASCADE` nên xóa cả embedding). |
| `preflight.sh` báo CloudFront không `Deployed` | Một thay đổi cấu hình đang triển khai; chờ vài phút và chạy lại. |
| `demo-up.sh` dừng ở `check_domain` | Đọc dòng `[FAIL]` đầu tiên; thường là DNS/chứng chỉ hoặc mật khẩu. Xem bảng lỗi của Lab 12. |
| `run_eval`: `Không thấy ứng viên '...'` | DB local chưa seed, hoặc tên khác (xem `scripts/seed_candidates.py`). |
| `run_eval`: kiểm tra `criterion_min/max` lỗi | File trích xuất JD khác giả định (ví dụ số năm yêu cầu). Chỉnh kỳ vọng theo file, không chỉnh chính sách. |
| `resourcegroupstaggingapi` không liệt kê CloudFront/Route 53 | Các dịch vụ toàn cầu nằm ở us-east-1; vòng lặp đã gồm region đó. Một số tài nguyên không gắn thẻ được; kiểm tra thêm bằng `status.sh` và Console. |
| Chi phí cao hơn dự đoán | Chạy `status.sh` ngay; thường là ALB/task bị quên, hoặc Aurora không về 0 (pool giữ kết nối, hoặc có tiến trình khác đang kết nối). |

## Câu hỏi tự kiểm tra

1. Vì sao có cả `preflight.sh` trước khi bật và `smoke` sau khi bật?
2. Vì sao Compose đọc thông tin đăng nhập AWS từ biến môi trường thay vì ghi vào file?
3. Bộ `run_eval` bảo vệ bạn khỏi điều gì khi sau này sửa quy tắc chấm điểm?
4. Dòng CV nào trong bản gốc không còn đúng và vì sao việc sửa nó quan trọng hơn việc thêm một dịch vụ mới?
5. Ba chế độ vận hành khác nhau thế nào về chi phí, và bạn chọn chế độ nào cho demo của mình?
6. Vì sao thứ tự xóa cuối dự án quan trọng, đặc biệt với bản ghi NS ở tên miền cha?

*(Đáp án: 1. Preflight bắt điều kiện thiếu miễn phí trước khi bắt đầu tính tiền; smoke chứng minh luồng chạy thật từ bên ngoài sau khi bật. 2. Tránh để khóa nằm trong file có thể bị commit hay chia sẻ; thông tin tạm thời trong shell tự hết hạn. 3. Bảo vệ các ca khó (chồng lấn thời gian, khoảng trống, thiếu dữ liệu, "Senior" ít năm) khỏi bị hỏng âm thầm: sửa một quy tắc làm đổi kết quả sẽ báo lỗi ngay. 4. Dòng OpenSearch/CV/EventBridge/pipeline không có thật; một lời nói sai trong CV làm mất uy tín cả những phần đúng, trong khi thêm dịch vụ không sửa được điều đó. 5. Tắt hẳn chỉ còn khoản cố định nhỏ; bật theo buổi tốn vài chục cent đến khoảng 1 USD mỗi buổi; bật 24/7 cỡ vài chục USD mỗi tháng; chọn theo mức bạn cần demo trực tiếp. 6. Chứng chỉ không xóa được khi distribution còn dùng, vùng DNS cần xóa trước khi bỏ ủy quyền, và để bản ghi NS trỏ vào name server không còn của bạn tạo nguy cơ chiếm quyền subdomain.)*

---

## Lời kết

Bạn đã đi từ một ý tưởng ("AI tìm ứng viên") qua một thiết kế biết nghi ngờ chính nó (bằng chứng, "chưa xác minh", người xác nhận), tới một hệ thống chạy thật trên AWS với chi phí được kiểm soát và một câu chuyện kỹ thuật trung thực. Điều đáng giá nhất không phải danh sách dịch vụ, mà là các **quyết định có lý do và có số đo** đứng sau chúng.

**Các hướng đi tiếp theo (nếu muốn):** viết lại hạ tầng bằng Terraform hoặc CDK; thêm CI/CD (ví dụ GitHub Actions); thêm đăng nhập thật bằng Cognito và ghi `user_id` vào các quyết định; xây phân tích CV thật (đọc file từ S3 bằng Lambda); thêm hybrid search; hoặc dựng phiên bản EventBridge/SQS ở phạm vi nhỏ như mô tả ở trên.