# Lab 8: Đưa tool lên AWS Lambda

**Dự án:** Sourcia
**Thời gian:** khoảng 3-4 giờ
**Đây là lab đầu tiên tạo tài nguyên AWS.** Hãy đọc kỹ mục chi phí và mục dọn dẹp trước khi gõ lệnh đầu tiên.

**Chi phí:**

| Thành phần | Nhãn | Ghi chú |
|---|---|---|
| Lambda | **[TỐN TIỀN NHẸ]** | Tính theo số lần gọi và thời gian chạy. **Không có chi phí khi nhàn rỗi**, nên không cần "tạm dừng". Ở mức lab thường rất nhỏ; xem trang Pricing và mục Free Tier trong Billing để biết chính xác tài khoản của bạn. |
| Bedrock (gọi từ bên trong Lambda) | **[TỐN TIỀN NHẸ]** | Vẫn tính theo token như Lab 2, không đổi. |
| CloudWatch Logs | **[TỐN TIỀN NHẸ]** | Tính theo dung lượng ghi và lưu. Ta đặt thời gian lưu 7 ngày để không tích lũy mãi. |
| IAM role | **[MIỄN PHÍ]** | |
| Provisioned Concurrency | **[TỐN TIỀN THEO GIỜ]** | **Không bật trong lab này.** Tính tiền theo giờ dù không có ai gọi. |
| Đặt Lambda trong VPC để vào DB/OpenSearch | **[TỐN TIỀN THEO GIỜ]** (gián tiếp) | Cần NAT Gateway hoặc VPC endpoint. Lab này **cố ý tránh**. Xem mục "Vì sao chỉ chọn tool này". |

**Học được:** Lambda hoạt động ra sao (handler, vai trò thực thi, cold start), cấp quyền tối thiểu bằng IAM, đóng gói thư viện cho Lambda, gọi Lambda từ ứng dụng bằng boto3, xử lý lỗi và timeout, và đo xem tool nào **thật sự nên** là Lambda

> **Quy ước chi phí:** **[MIỄN PHÍ]** / **[TỐN TIỀN NHẸ]** / **[TỐN TIỀN THEO GIỜ]**. Chi tiết xem `cost-control-and-pause-guide.md`.

---

## Mục tiêu

Sau lab này bạn có:

- [ ] Hàm Lambda `sourcia-parse-jd` chạy trên AWS: nhận JD, gọi Bedrock, trả về yêu cầu có cấu trúc
- [ ] IAM role chỉ có đúng quyền cần thiết, log lưu 7 ngày
- [ ] Giao diện chung `tools.parse_jd()` chạy được cả **local** (hàm Python) lẫn **Lambda**, đổi bằng một biến môi trường
- [ ] Luồng LangGraph ở Lab 6 chạy qua Lambda mà **kết quả giống trước**
- [ ] Hiểu cold start, timeout, các kiểu lỗi, bằng số đo thật của bạn
- [ ] Test chạy offline, không gọi AWS
- [ ] (Tùy chọn) Lambda thứ hai cho bộ chấm điểm kèm bài đo "local hay Lambda nhanh hơn?"
- [ ] Danh sách tài nguyên đã tạo và lệnh dọn dẹp

## Vì sao chỉ chọn tool này

Kế hoạch ban đầu có 4 tool: `parse_jd`, `search_candidates`, `score_candidate`, `parse_cv`. Lab này làm **`parse_jd`** trước vì nó là ứng viên lý tưởng:

| Đặc điểm của `parse_jd` | Vì sao hợp với Lambda |
|---|---|
| Phần lớn thời gian là **chờ Bedrock trả lời** (I/O) | Không tốn CPU của API trong lúc chờ |
| **Không có trạng thái** và không ghi gì | Gọi lại bao nhiêu lần cũng an toàn |
| **Không cần Postgres hay OpenSearch** | Lambda chạy ngoài VPC, không cần NAT Gateway |
| Tải **không đều** (có lúc không ai dùng, có lúc dồn dập) | Đúng kiểu "trả tiền khi dùng" |

`search_candidates` cần OpenSearch (nằm trong VPC). Đưa Lambda vào VPC để chạm DB đồng nghĩa với việc cần NAT Gateway hoặc VPC endpoint, **tính tiền theo giờ**. Vì vậy tool đó **giữ trong API** cho tới khi có lý do thật sự.

`score_candidate` là hàm thuần chạy rất nhanh. Phần B (tùy chọn) sẽ cho bạn **đo** xem nó có nên là Lambda không, thay vì đoán.

## Khái niệm cần biết

| Thuật ngữ | Hiểu đơn giản |
|---|---|
| **Lambda function** | Một đoạn code AWS chạy khi có yêu cầu, rồi nghỉ. Bạn không quản lý server. |
| **Handler** | Hàm vào cửa của Lambda: `handler(event, context)`. `event` là dữ liệu bạn gửi vào. |
| **Execution role** | IAM role mà Lambda dùng khi chạy. Quyết định Lambda được làm gì với AWS (ví dụ gọi Bedrock). |
| **Trust policy vs permission policy** | Trust: *ai* được mang role này (ở đây là dịch vụ Lambda). Permission: role *được làm gì*. |
| **Cold start** | Lần gọi đầu (hoặc sau một thời gian nhàn rỗi) phải khởi tạo môi trường nên chậm hơn. Lần gọi sau (warm) nhanh hơn. |
| **Timeout / Memory** | Thời gian chạy tối đa và dung lượng RAM. CPU tăng theo RAM. |
| **Gọi đồng bộ** | `RequestResponse`: ứng dụng chờ kết quả. Giới hạn payload khoảng 6 MB. |
| **`FunctionError`** | Cờ Lambda trả về khi hàm ném lỗi chưa xử lý hoặc bị timeout. |
| **Kiến trúc `arm64`** | Chip Graviton, thường rẻ hơn x86 ở cùng hiệu năng. |

---

## Bước 1: Chuẩn bị

Thêm vào `.gitignore` ở thư mục gốc:

```
backend/build/
```

Thêm vào `backend/app/config.py`:

```python
TOOL_MODE = os.getenv("TOOL_MODE", "local")          # "local" hoặc "lambda"
PARSE_JD_FUNCTION = os.getenv("PARSE_JD_FUNCTION", "sourcia-parse-jd")
SCORE_FUNCTION = os.getenv("SCORE_FUNCTION", "sourcia-score")
```

Tạo file `docs/aws-resources.md` (ghi lại **mọi tài nguyên AWS** bạn tạo, từ giờ trở đi):

```markdown
# Tài nguyên AWS của Sourcia

| Ngày tạo | Lab | Loại | Tên | Region | Tính tiền | Đã xóa? |
|---|---|---|---|---|---|---|
```

**Quy ước đặt tên:** tiền tố `sourcia-`, gắn tag `Project=sourcia` cho mọi thứ tạo ra.

**Trước khi bắt đầu, kiểm tra:** AWS Budget (Lab 0) đang hoạt động và email cảnh báo đúng. Đừng bỏ qua bước này.

Cấu trúc thêm vào:

```
backend/
├── lambda_functions/
│   ├── __init__.py
│   └── parse_jd.py
├── app/tools.py
├── scripts/build_lambda.py
└── tests/
    ├── test_lambda_handler.py
    └── test_tools.py
```

## Bước 2: Viết handler và kiểm thử offline (chưa đụng AWS)

Luôn viết và test code trước, rồi mới triển khai: sửa lỗi trên máy rẻ và nhanh hơn rất nhiều so với sửa trên AWS.

### `backend/lambda_functions/__init__.py`

File rỗng.

### `backend/lambda_functions/parse_jd.py`

```python
import json
import logging

from app.extraction import ExtractionError, extract_jd

logger = logging.getLogger("sourcia.parse_jd")
logger.setLevel(logging.INFO)

MIN_CHARS = 20
MAX_CHARS = 20000


def _error(code: str, message: str) -> dict:
    return {"ok": False, "error": {"code": code, "message": message}}


def handler(event, context):
    request_id = getattr(context, "aws_request_id", "local")
    correlation_id = (event or {}).get("correlation_id") if isinstance(event, dict) else None

    text = event.get("jd_text") if isinstance(event, dict) else None
    if not isinstance(text, str) or not (MIN_CHARS <= len(text) <= MAX_CHARS):
        logger.warning(json.dumps({"event": "invalid_input", "request_id": request_id,
                                   "correlation_id": correlation_id}))
        return _error("invalid_input",
                      f"jd_text phải là chuỗi dài {MIN_CHARS}-{MAX_CHARS} ký tự")

    try:
        result = extract_jd(text)
    except ExtractionError as exc:
        logger.warning(json.dumps({"event": "extraction_error", "request_id": request_id,
                                   "correlation_id": correlation_id, "error": str(exc)}))
        return _error("extraction_error", str(exc))

    # CHỈ ghi số liệu, KHÔNG ghi nội dung JD vào log.
    logger.info(json.dumps({
        "event": "parse_jd_done", "request_id": request_id, "correlation_id": correlation_id,
        "chars": len(text), "input_tokens": result.input_tokens,
        "output_tokens": result.output_tokens,
        "unverified_evidence": len(result.unverified_evidence),
    }))
    return {"ok": True, "result": result.model_dump()}
```

Những quyết định đáng nhớ:

- **Lỗi nghiệp vụ trả về dạng có cấu trúc** (`ok: false`), còn lỗi bất ngờ (ví dụ Bedrock từ chối quyền) để Lambda tự báo `FunctionError`. Nhờ vậy ứng dụng phân biệt được "dữ liệu sai" và "hạ tầng hỏng".
- **Kiểm tra độ dài đầu vào ngay ở Lambda.** Không tin người gọi: đầu vào quá lớn nghĩa là tốn token Bedrock.
- **Không ghi nội dung JD vào log.** Log nằm ở CloudWatch lâu hơn bạn nghĩ; đó là dữ liệu bạn không muốn rải rác.
- **Log dạng JSON một dòng** để sau này truy vấn được theo `request_id` và `correlation_id`.
- **Hàm vẫn dùng `app.extraction.extract_jd` của Lab 2**: không viết lại logic, chỉ bọc lại.

### `backend/scripts/build_lambda.py`

Script đóng gói: cài thư viện **đúng nền tảng của Lambda** (Linux arm64) dù bạn đang dùng Mac hay Windows, rồi nén cùng code.

```python
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]          # thư mục backend/
BUILD = ROOT / "build"
PYTHON_VERSION = "3.12"                             # phải khớp --runtime của Lambda
PLATFORM = "manylinux2014_aarch64"                  # phải khớp --architectures arm64

APP_FILES = {
    "parse_jd": ["__init__.py", "config.py", "schemas.py", "extraction.py"],
    "score": ["__init__.py", "config.py", "schemas.py", "scoring.py"],
}
REQUIREMENTS = {"parse_jd": ["pydantic"], "score": ["pydantic"]}


def build(name: str) -> Path:
    target = BUILD / name
    if target.exists():
        shutil.rmtree(target)
    target.mkdir(parents=True)

    subprocess.run(
        [sys.executable, "-m", "pip", "install", "--quiet", "--target", str(target),
         "--platform", PLATFORM, "--implementation", "cp", "--python-version", PYTHON_VERSION,
         "--only-binary=:all:", *REQUIREMENTS[name]],
        check=True,
    )

    (target / "app").mkdir()
    for filename in APP_FILES[name]:
        shutil.copy(ROOT / "app" / filename, target / "app" / filename)
    shutil.copy(ROOT / "lambda_functions" / f"{name}.py", target / f"{name}.py")

    zip_path = BUILD / f"{name}.zip"
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for path in sorted(target.rglob("*")):
            if path.is_file() and "__pycache__" not in path.parts:
                zf.write(path, path.relative_to(target))
    print(f"{zip_path}  ({zip_path.stat().st_size / 1e6:.1f} MB)")
    return zip_path


if __name__ == "__main__":
    build(sys.argv[1] if len(sys.argv) > 1 else "parse_jd")
```

Ghi chú:

- `boto3` **không** cần đóng gói vì môi trường Lambda đã có sẵn.
- Chỉ copy đúng các file cần thiết của `app/`, không kéo theo cả dự án.
- Nếu bạn đổi runtime (ví dụ 3.13) hoặc kiến trúc (x86_64), phải đổi `PYTHON_VERSION` và `PLATFORM` cho khớp, nếu không Lambda sẽ báo lỗi import khi chạy.

### Test handler (chạy offline)

`backend/tests/test_lambda_handler.py`:

```python
import logging

from app.extraction import ExtractionError
from app.schemas import ExtractionResult, JDExtraction
from lambda_functions import parse_jd as fn

JD = "Senior AI Engineer, 3+ years Python, LLM experience."


def _result():
    return ExtractionResult(extraction=JDExtraction(job_title="AI Engineer"),
                            input_tokens=11, output_tokens=7)


def test_handler_ok(monkeypatch):
    monkeypatch.setattr(fn, "extract_jd", lambda text: _result())
    out = fn.handler({"jd_text": JD}, None)
    assert out["ok"] is True
    assert out["result"]["extraction"]["job_title"] == "AI Engineer"
    assert out["result"]["input_tokens"] == 11


def test_handler_rejects_bad_input():
    for event in ({}, {"jd_text": "hi"}, {"jd_text": 123}, {"jd_text": "x" * 20001}, None):
        out = fn.handler(event, None)
        assert out["ok"] is False
        assert out["error"]["code"] == "invalid_input"


def test_handler_reports_extraction_error(monkeypatch):
    def boom(text):
        raise ExtractionError("model không trả về công cụ")
    monkeypatch.setattr(fn, "extract_jd", boom)
    out = fn.handler({"jd_text": JD}, None)
    assert out["ok"] is False
    assert out["error"]["code"] == "extraction_error"


def test_handler_never_logs_the_jd_text(monkeypatch, caplog):
    monkeypatch.setattr(fn, "extract_jd", lambda text: _result())
    secret = "BÍ MẬT-" + JD
    with caplog.at_level(logging.INFO, logger="sourcia.parse_jd"):
        fn.handler({"jd_text": secret, "correlation_id": "abc"}, None)
    assert "BÍ MẬT" not in caplog.text
    assert "parse_jd_done" in caplog.text
    assert "abc" in caplog.text
```

```bash
cd backend
python -m pytest -v tests/test_lambda_handler.py
```

Cả 4 test phải pass trước khi sang bước sau.

## Bước 3: Tạo IAM role (quyền tối thiểu)

Dùng **cùng một terminal** cho các bước 3-6 và đặt biến:

```bash
export AWS_PROFILE=sourcia
export AWS_REGION=ap-southeast-1      # PHẢI là region có model Bedrock bạn đã dùng ở Lab 2
export ACCOUNT_ID=$(aws sts get-caller-identity --query Account --output text)
export FN_NAME=sourcia-parse-jd
export FN_ROLE=sourcia-lambda-parse-jd
export BEDROCK_MODEL_ID=<ID model bạn đã dùng ở Lab 2>

aws sso login --profile sourcia       # nếu phiên đã hết hạn
```

> Lambda tự đặt biến `AWS_REGION` bằng region nơi hàm chạy, và code `config.py` của ta đọc biến này. Vì vậy **Lambda phải nằm cùng region với model Bedrock** của bạn. Nếu model của bạn ở region khác (ví dụ `us-east-1`), hãy đổi `AWS_REGION` ở trên cho khớp.

**3.1 Tạo role** (trust policy cho phép dịch vụ Lambda mang role này):

```bash
aws iam create-role --role-name $FN_ROLE \
  --assume-role-policy-document '{"Version":"2012-10-17","Statement":[{"Effect":"Allow","Principal":{"Service":"lambda.amazonaws.com"},"Action":"sts:AssumeRole"}]}' \
  --tags Key=Project,Value=sourcia
```

**3.2 Cho phép ghi log** (policy có sẵn của AWS):

```bash
aws iam attach-role-policy --role-name $FN_ROLE \
  --policy-arn arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole
```

**3.3 Cho phép gọi Bedrock, và chỉ gọi model** (không cho các hành động Bedrock khác):

```bash
cat > /tmp/bedrock-policy.json <<EOF
{
  "Version": "2012-10-17",
  "Statement": [{
    "Sid": "InvokeBedrockModels",
    "Effect": "Allow",
    "Action": "bedrock:InvokeModel",
    "Resource": [
      "arn:aws:bedrock:*::foundation-model/*",
      "arn:aws:bedrock:*:${ACCOUNT_ID}:inference-profile/*"
    ]
  }]
}
EOF

aws iam put-role-policy --role-name $FN_ROLE --policy-name bedrock-invoke \
  --policy-document file:///tmp/bedrock-policy.json
```

Điều cần hiểu:

- API `converse` mà code dùng được cấp quyền bởi hành động `bedrock:InvokeModel`.
- Một số model gọi qua **inference profile** (có thể định tuyến sang region khác), nên cần cả hai dạng tài nguyên ở trên. Để dễ học, ta cho phép mọi model và mọi profile trong tài khoản; ở môi trường thật hãy **thu hẹp** xuống đúng ARN model/profile bạn dùng.
- Lambda **không** có quyền truy cập S3, DB hay bất cứ thứ gì khác. Đó là nguyên tắc quyền tối thiểu.

Ghi vào `docs/aws-resources.md`: IAM role `sourcia-lambda-parse-jd` (miễn phí).

## Bước 4: Tạo nhóm log với thời gian lưu 7 ngày

Lambda tự tạo nhóm log nếu chưa có, và mặc định **lưu vĩnh viễn** (tốn tiền tăng dần). Ta tạo trước và đặt hạn:

```bash
aws logs create-log-group --log-group-name /aws/lambda/$FN_NAME
aws logs put-retention-policy --log-group-name /aws/lambda/$FN_NAME --retention-in-days 7
```

## Bước 5: Đóng gói và tạo hàm

```bash
cd backend
python -m scripts.build_lambda parse_jd
```

Kết quả: `build/parse_jd.zip`, kích thước vài MB. Tạo hàm (đợi vài giây sau khi tạo role để IAM kịp cập nhật):

```bash
sleep 10
aws lambda create-function \
  --function-name "$FN_NAME" \
  --runtime python3.12 \
  --architectures arm64 \
  --role "arn:aws:iam::${ACCOUNT_ID}:role/${FN_ROLE}" \
  --handler parse_jd.handler \
  --zip-file fileb://build/parse_jd.zip \
  --timeout 60 \
  --memory-size 512 \
  --environment "Variables={BEDROCK_MODEL_ID=${BEDROCK_MODEL_ID}}" \
  --tags Project=sourcia

aws lambda wait function-active-v2 --function-name $FN_NAME
```

Giải thích các tham số:

- `--handler parse_jd.handler`: file `parse_jd.py` ở gốc zip, hàm `handler`.
- `--timeout 60`: tối đa 60 giây mỗi lần. **Luôn đặt timeout có chủ đích**; mặc định chỉ 3 giây là quá ngắn cho Bedrock, còn đặt quá lớn thì lỗi sẽ tốn tiền lâu hơn.
- `--memory-size 512`: sẽ thử đổi ở phần thực nghiệm.
- `BEDROCK_MODEL_ID` là cấu hình, **không phải bí mật**, nên để ở biến môi trường được. Khi có bí mật thật (mật khẩu DB) ta dùng Secrets Manager ở Lab 10.

Ghi vào `docs/aws-resources.md`: Lambda `sourcia-parse-jd`, nhóm log `/aws/lambda/sourcia-parse-jd`.

## Bước 6: Gọi thử bằng CLI, đọc log, đo cold start

```bash
aws lambda invoke \
  --function-name $FN_NAME \
  --cli-binary-format raw-in-base64-out \
  --payload '{"jd_text":"Senior AI Engineer. Requirements: at least 3 years of ML experience, strong Python. Nice to have: fintech. Location: Ho Chi Minh City."}' \
  --log-type Tail \
  --query 'LogResult' --output text \
  out.json | base64 --decode

python -m json.tool out.json | head -40
```

Bạn sẽ thấy:

1. Phần log: dòng JSON `parse_jd_done` và dòng `REPORT` có `Duration`, `Billed Duration`, `Memory Size`, `Max Memory Used` và (chỉ lần đầu) `Init Duration`.
2. Nội dung `out.json`: `{"ok": true, "result": {...}}` có yêu cầu đã trích xuất.

> Nếu `base64 --decode` báo lỗi trên máy của bạn, dùng `base64 -D` (macOS cũ) hoặc xem log trong CloudWatch Console. Nếu `invoke` báo lỗi về payload, đảm bảo có `--cli-binary-format raw-in-base64-out`.

### Thực nghiệm 1: cold start và bộ nhớ

Gọi **liên tiếp 3 lần** lệnh trên và điền bảng. Lần đầu là lạnh (cold), hai lần sau là ấm (warm).

| Lần | Init Duration (ms) | Duration (ms) | Billed Duration (ms) | Max Memory Used (MB) |
|---|---|---|---|---|
| 1 (cold) | | | | |
| 2 (warm) | | | | |
| 3 (warm) | | | | |

Sau đó đổi bộ nhớ và so sánh `Duration` của một lần gọi ấm:

```bash
aws lambda update-function-configuration --function-name $FN_NAME --memory-size 256
aws lambda wait function-updated-v2 --function-name $FN_NAME
# gọi 2 lần, ghi lại Duration lần thứ hai

aws lambda update-function-configuration --function-name $FN_NAME --memory-size 1024
aws lambda wait function-updated-v2 --function-name $FN_NAME
# gọi 2 lần, ghi lại Duration lần thứ hai
```

| Memory | Duration (warm) | Chi phí tương đối (Duration × Memory) |
|---|---|---|
| 256 MB | | |
| 512 MB | | |
| 1024 MB | | |

Câu hỏi: tăng RAM có làm nhanh hơn nhiều không? Vì sao? (Gợi ý: phần lớn thời gian là chờ Bedrock, không phải CPU.) Cấu hình nào rẻ nhất mà vẫn đủ? Đặt lại giá trị bạn chọn (đừng để 1024 MB nếu không cần).

Cuối cùng xem log trong nhóm log để chắc chắn **không có nội dung JD** trong đó:

```bash
aws logs tail /aws/lambda/$FN_NAME --since 30m
```

## Bước 7: Nối vào ứng dụng

### `backend/app/tools.py`

```python
import json
import logging

import boto3
from botocore.config import Config
from pydantic import ValidationError

from app.config import AWS_REGION, PARSE_JD_FUNCTION, TOOL_MODE
from app.extraction import ExtractionError, extract_jd
from app.schemas import ExtractionResult

logger = logging.getLogger("sourcia.tools")


class ToolError(ExtractionError):
    """Lỗi hạ tầng khi gọi tool (Lambda lỗi, timeout...)."""


def _lambda_client():
    return boto3.client(
        "lambda", region_name=AWS_REGION,
        config=Config(connect_timeout=5, read_timeout=70,
                      retries={"max_attempts": 2, "mode": "standard"}),
    )


def invoke_lambda(function_name: str, payload: dict, client=None) -> dict:
    client = client or _lambda_client()
    response = client.invoke(
        FunctionName=function_name,
        InvocationType="RequestResponse",
        Payload=json.dumps(payload, default=str, ensure_ascii=False).encode("utf-8"),
    )
    request_id = response.get("ResponseMetadata", {}).get("RequestId")
    body = json.loads(response["Payload"].read())
    if response.get("FunctionError"):
        logger.error(json.dumps({"event": "lambda_function_error", "function": function_name,
                                 "request_id": request_id}))
        raise ToolError(f"Lambda {function_name} lỗi: "
                        f"{body.get('errorType')}: {body.get('errorMessage')}")
    logger.info(json.dumps({"event": "lambda_ok", "function": function_name,
                            "request_id": request_id}))
    return body


def parse_jd(jd_text: str, correlation_id: str | None = None, client=None,
             mode: str | None = None) -> ExtractionResult:
    """Trích xuất JD. Cùng một giao diện cho chế độ local và Lambda."""
    if (mode or TOOL_MODE) != "lambda":
        return extract_jd(jd_text)

    body = invoke_lambda(PARSE_JD_FUNCTION,
                         {"jd_text": jd_text, "correlation_id": correlation_id}, client)
    if not body.get("ok"):
        error = body.get("error", {})
        raise ExtractionError(error.get("message", "Lambda trả lỗi không rõ"))
    try:
        return ExtractionResult.model_validate(body["result"])
    except (KeyError, ValidationError) as exc:
        raise ExtractionError(f"Lambda trả dữ liệu sai schema: {exc}") from exc
```

Điểm thiết kế quan trọng:

- **`ToolError` kế thừa `ExtractionError`**, nên endpoint `/searches` của Lab 6 vẫn trả mã 502 mà không phải sửa gì.
- **Kết quả từ Lambda được kiểm tra lại bằng schema** (`model_validate`). Không tin dữ liệu chỉ vì nó đến từ hệ thống của mình.
- **Số lần thử lại là 2 và có giới hạn**. Ở đây gọi lại là an toàn vì `parse_jd` không có tác dụng phụ, nhưng mỗi lần thử lại đều có thể tốn thêm token Bedrock, nên đừng tăng bừa.
- **`read_timeout=70` lớn hơn timeout của Lambda (60)**, để ứng dụng nhận được thông báo timeout của Lambda thay vì tự ngắt trước.
- **Log ở phía ứng dụng cũng ghi `request_id`** của lần gọi Lambda, giúp lần theo từ ứng dụng sang CloudWatch.

### Sửa `backend/app/deps.py`

Thay `from app.extraction import extract_jd` bằng `from app import tools`, và trong `real_deps()` đổi:

```python
        extract=tools.parse_jd,
```

(Giữ nguyên các dòng còn lại. Hàm `tools.parse_jd(jd_text)` có chữ ký tương thích với `Deps.extract`.)

### Test lớp gọi tool (offline)

`backend/tests/test_tools.py`:

```python
import io
import json

import pytest

from app import tools
from app.extraction import ExtractionError
from app.schemas import ExtractionResult, JDExtraction

JD = "Senior AI Engineer, 3+ years Python, LLM experience."


class FakeLambda:
    def __init__(self, body, function_error=None):
        self.body, self.function_error, self.calls = body, function_error, []

    def invoke(self, **kwargs):
        self.calls.append(kwargs)
        response = {"Payload": io.BytesIO(json.dumps(self.body).encode()),
                    "ResponseMetadata": {"RequestId": "req-1"}}
        if self.function_error:
            response["FunctionError"] = self.function_error
        return response


def _ok_body():
    result = ExtractionResult(extraction=JDExtraction(job_title="AI Engineer"),
                              input_tokens=5, output_tokens=3)
    return {"ok": True, "result": result.model_dump()}


def test_local_mode_calls_extract_jd(monkeypatch):
    expected = ExtractionResult(extraction=JDExtraction(job_title="Local"))
    monkeypatch.setattr(tools, "extract_jd", lambda text: expected)
    assert tools.parse_jd(JD, mode="local").extraction.job_title == "Local"


def test_lambda_mode_returns_validated_result():
    client = FakeLambda(_ok_body())
    result = tools.parse_jd(JD, correlation_id="s-1", client=client, mode="lambda")
    assert result.extraction.job_title == "AI Engineer"
    call = client.calls[0]
    assert call["FunctionName"] == tools.PARSE_JD_FUNCTION
    sent = json.loads(call["Payload"])
    assert sent["jd_text"] == JD and sent["correlation_id"] == "s-1"


def test_lambda_business_error_becomes_extraction_error():
    client = FakeLambda({"ok": False, "error": {"code": "extraction_error", "message": "hỏng"}})
    with pytest.raises(ExtractionError, match="hỏng"):
        tools.parse_jd(JD, client=client, mode="lambda")


def test_lambda_function_error_becomes_tool_error():
    client = FakeLambda({"errorType": "ClientError", "errorMessage": "AccessDenied"},
                        function_error="Unhandled")
    with pytest.raises(tools.ToolError, match="AccessDenied"):
        tools.parse_jd(JD, client=client, mode="lambda")


def test_tool_error_is_an_extraction_error():
    assert issubclass(tools.ToolError, ExtractionError)   # API vẫn trả 502


def test_lambda_malformed_result_is_rejected():
    client = FakeLambda({"ok": True, "result": {"extraction": {"min_years_experience": "abc"}}})
    with pytest.raises(ExtractionError, match="sai schema"):
        tools.parse_jd(JD, client=client, mode="lambda")
```

```bash
python -m pytest -v
```

Toàn bộ test từ Lab 1 đến Lab 8 phải pass. Test `lambda_function_error` kiểm chứng đường lỗi mà ta sẽ gây ra thật ở Thực nghiệm 3.

### Thực nghiệm 2: chạy cả luồng qua Lambda

Từ `backend/` (Postgres đang chạy):

```bash
export RETRIEVAL_MODE=all
export TOOL_MODE=lambda

python -m scripts.run_search ../data/jds/jd_01.txt
```

Làm đúng như ở Lab 6: chấp nhận yêu cầu rồi xem kết quả. Sau đó chạy lại với `TOOL_MODE=local`:

| | `TOOL_MODE=local` | `TOOL_MODE=lambda` |
|---|---|---|
| Thời gian bước "phân tích JD" (đo bằng đồng hồ) | | |
| Top 3 kết quả | | |
| Yêu cầu AI trích ra giống nhau? | | |

Kết quả xếp hạng có khớp không? Chênh lệch thời gian là bao nhiêu? (Lưu ý: `temperature = 0` giúp kết quả ổn định nhưng không đảm bảo giống hệt từng chữ.)

Xem log phía Lambda để đối chiếu `request_id`:

```bash
aws logs tail /aws/lambda/$FN_NAME --since 15m --format short
```

## Bước 8: Tập luyện lỗi

Hệ thống thật sẽ gặp lỗi. Hãy gây lỗi có kiểm soát để xem ứng dụng phản ứng ra sao. Với mỗi tình huống, ghi lại những gì bạn thấy.

**Tình huống A: đầu vào sai**

```bash
aws lambda invoke --function-name $FN_NAME --cli-binary-format raw-in-base64-out \
  --payload '{"jd_text":"hi"}' out.json && cat out.json
```

Kỳ vọng: `{"ok": false, "error": {"code": "invalid_input", ...}}`, **không** tốn token Bedrock.

**Tình huống B: mất quyền gọi Bedrock**

```bash
aws iam delete-role-policy --role-name $FN_ROLE --policy-name bedrock-invoke
sleep 10
# gọi lại như Bước 6, rồi chạy: TOOL_MODE=lambda python -m scripts.run_search ../data/jds/jd_01.txt
```

Kỳ vọng: Lambda trả `FunctionError` (lỗi từ chối truy cập), ứng dụng báo `ToolError`, API sẽ trả 502. **Khôi phục quyền** bằng lệnh `put-role-policy` ở Bước 3.3 và chờ vài giây.

**Tình huống C: timeout**

```bash
aws lambda update-function-configuration --function-name $FN_NAME --timeout 3
aws lambda wait function-updated-v2 --function-name $FN_NAME
# gọi lại như Bước 6
```

Kỳ vọng: thông báo "Task timed out after 3.00 seconds". Nhìn `Billed Duration` trong log: bạn **vẫn bị tính tiền** cho 3 giây đó. **Đặt lại timeout 60:**

```bash
aws lambda update-function-configuration --function-name $FN_NAME --timeout 60
aws lambda wait function-updated-v2 --function-name $FN_NAME
```

| Tình huống | Lambda trả về gì | Ứng dụng báo gì | Có tốn tiền Bedrock không? |
|---|---|---|---|
| A: đầu vào sai | | | |
| B: mất quyền | | | |
| C: timeout | | | |

## Bước 9 (tùy chọn): Lambda cho bộ chấm điểm và bài đo

> **Đây là bài đo, không phải lệnh bắt buộc phải theo.** Mục đích là học cách quyết định, vì không phải cái gì cũng nên là Lambda.

Bộ chấm điểm là hàm thuần, không cần DB nên Lambda được. Nhưng liệu nó **có nên** vậy?

### 9.1 Tách hàm sắp xếp

Trong `backend/app/scoring.py`, thay `rank_candidates` bằng hai hàm sau để dùng chung ở nhiều nơi:

```python
def sort_scores(scores: list[CandidateScore]) -> list[CandidateScore]:
    return sorted(scores, key=lambda s: (GATE_ORDER[s.gate], s.total is None,
                                         -(s.total or 0.0)))


def rank_candidates(ex: JDExtraction, candidates: list[dict],
                    today: date | None = None) -> list[CandidateScore]:
    return sort_scores([score_candidate(ex, c, today) for c in candidates])
```

### 9.2 Handler

`backend/lambda_functions/score.py`:

```python
import json
import logging
from datetime import date

from app.schemas import JDExtraction
from app.scoring import score_candidate, sort_scores

logger = logging.getLogger("sourcia.score")
logger.setLevel(logging.INFO)

MAX_CANDIDATES = 500


def _with_dates(candidate: dict) -> dict:
    experiences = []
    for e in candidate.get("experiences", []):
        experiences.append({
            **e,
            "start_date": date.fromisoformat(e["start_date"]),
            "end_date": date.fromisoformat(e["end_date"]) if e.get("end_date") else None,
        })
    return {**candidate, "experiences": experiences}


def handler(event, context):
    try:
        ex = JDExtraction.model_validate(event["extraction"])
        candidates = event["candidates"]
        if not isinstance(candidates, list) or len(candidates) > MAX_CANDIDATES:
            raise ValueError(f"candidates phải là danh sách tối đa {MAX_CANDIDATES} phần tử")
        today = date.fromisoformat(event["today"]) if event.get("today") else None
        scores = [score_candidate(ex, _with_dates(c), today) for c in candidates]
    except (KeyError, TypeError, ValueError) as exc:     # ValidationError là một ValueError
        return {"ok": False, "error": {"code": "invalid_input", "message": str(exc)}}

    logger.info(json.dumps({"event": "score_done", "candidates": len(scores)}))
    return {"ok": True, "scores": [s.model_dump() for s in sort_scores(scores)]}
```

Lambda này **không có quyền gọi Bedrock**, nên cần một role riêng chỉ có `AWSLambdaBasicExecutionRole`:

```bash
export SC_NAME=sourcia-score
export SC_ROLE=sourcia-lambda-score

aws iam create-role --role-name $SC_ROLE \
  --assume-role-policy-document '{"Version":"2012-10-17","Statement":[{"Effect":"Allow","Principal":{"Service":"lambda.amazonaws.com"},"Action":"sts:AssumeRole"}]}' \
  --tags Key=Project,Value=sourcia
aws iam attach-role-policy --role-name $SC_ROLE \
  --policy-arn arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole
aws logs create-log-group --log-group-name /aws/lambda/$SC_NAME
aws logs put-retention-policy --log-group-name /aws/lambda/$SC_NAME --retention-in-days 7

python -m scripts.build_lambda score
sleep 10
aws lambda create-function --function-name $SC_NAME --runtime python3.12 --architectures arm64 \
  --role arn:aws:iam::$ACCOUNT_ID:role/$SC_ROLE --handler score.handler \
  --zip-file fileb://build/score.zip --timeout 30 --memory-size 256 --tags Project=sourcia
aws lambda wait function-active-v2 --function-name $SC_NAME
```

Ghi các tài nguyên mới vào `docs/aws-resources.md`.

### 9.3 Phía ứng dụng

Thêm vào `backend/app/tools.py` (thêm import `from app.config import SCORE_FUNCTION`, `from app.schemas import JDExtraction`, `from app.scoring import CandidateScore, rank_candidates, sort_scores`):

```python
def score_candidates(ex: JDExtraction, candidates: list[dict], mode: str | None = None,
                     client=None, batch_size: int = 100) -> list[CandidateScore]:
    if (mode or TOOL_MODE) != "lambda":
        return rank_candidates(ex, candidates)

    scores: list[CandidateScore] = []
    for i in range(0, len(candidates), batch_size):
        body = invoke_lambda(SCORE_FUNCTION,
                             {"extraction": ex.model_dump(), "candidates": candidates[i:i + batch_size]},
                             client)
        if not body.get("ok"):
            raise ToolError(body.get("error", {}).get("message", "Lambda chấm điểm trả lỗi"))
        scores.extend(CandidateScore.model_validate(s) for s in body["scores"])
    return sort_scores(scores)     # sắp xếp lại SAU KHI gộp các lô
```

Lưu ý hai điều: dữ liệu gửi đi theo **lô** vì giới hạn payload đồng bộ (khoảng 6 MB), và phải **sắp xếp lại sau khi gộp** vì thứ tự chỉ đúng trong từng lô.

### 9.4 Đo

`backend/scripts/bench_score.py`:

```python
import sys
import time
from pathlib import Path

from app import repo, tools
from app.schemas import JDExtraction


def timed(fn):
    start = time.perf_counter()
    fn()
    return (time.perf_counter() - start) * 1000


def main():
    ex = JDExtraction.model_validate_json(Path(sys.argv[1]).read_text(encoding="utf-8"))
    base = repo.all_candidates_full()
    print(f"{'N':>6} {'local (ms)':>12} {'lambda lần 1':>14} {'lambda lần 2':>14}")
    for n in (40, 400, 2000):
        cands = (base * (n // len(base) + 1))[:n]
        local = timed(lambda: tools.score_candidates(ex, cands, mode="local"))
        first = timed(lambda: tools.score_candidates(ex, cands, mode="lambda"))
        second = timed(lambda: tools.score_candidates(ex, cands, mode="lambda"))
        print(f"{n:>6} {local:>12.0f} {first:>14.0f} {second:>14.0f}")


if __name__ == "__main__":
    main()
```

```bash
python -m scripts.bench_score ../data/extractions/jd_01.json
```

Lệnh này gọi Lambda khoảng 50 lần, **[TỐN TIỀN NHẸ]**. Điền kết quả:

| N | local (ms) | Lambda lần 1 (ms) | Lambda lần 2 (ms) |
|---|---|---|---|
| 40 | | | |
| 400 | | | |
| 2000 | | | |

**Dự đoán của mình (bạn kiểm tra lại bằng số đo):** chấm điểm local sẽ nhanh hơn Lambda ở cả ba mức, vì phép tính rất nhẹ còn chi phí của Lambda nằm ở mạng, tuần tự hóa JSON và khởi động. Nếu đúng, kết luận là **giữ `score` trong API** cho tới khi có lý do khác (ví dụ chấm hàng chục nghìn ứng viên song song, cần cô lập, hay phải chạy nền). Đây là điều nên nói rõ khi phỏng vấn: bạn **đã đo** và quyết định, không chọn công nghệ vì nó "nghe hay".

Nếu bạn đã làm phần này và quyết định giữ chấm điểm local, hãy để `SCORE_FUNCTION` không dùng và có thể xóa Lambda `sourcia-score` ngay (xem mục dọn dẹp).

## Bước 10: Dọn dẹp và tạm dừng

**Lambda không có nút "tạm dừng" và cũng không cần**: không có ai gọi thì không tốn tiền. Điều cần làm là tránh để rác tích tụ.

**Quy trình cuối buổi:**

- [ ] Đặt lại `--timeout 60` và `--memory-size` bạn đã chọn nếu thử nghiệm làm đổi
- [ ] Không có vòng lặp nào trong code đang gọi Lambda hoặc Bedrock liên tục
- [ ] Đã cập nhật `docs/aws-resources.md`
- [ ] Ngày hôm sau, xem Billing / Cost Explorer, nhóm theo dịch vụ, và nhận ra dòng Lambda, Bedrock, CloudWatch

**Kiểm tra những gì đang tồn tại:**

```bash
aws lambda list-functions --query "Functions[?starts_with(FunctionName,'sourcia')].FunctionName"
aws logs describe-log-groups --log-group-name-prefix /aws/lambda/sourcia --query "logGroups[].[logGroupName,retentionInDays]"
aws iam list-roles --query "Roles[?starts_with(RoleName,'sourcia')].RoleName"
```

**Xóa toàn bộ** (khi không cần nữa, hoặc nếu bạn sẽ nghỉ nhiều ngày). Thay tên hàm/role cho khớp. Lặp lại cho Lambda `sourcia-score` nếu bạn đã tạo:

```bash
aws lambda delete-function --function-name $FN_NAME
aws logs delete-log-group --log-group-name /aws/lambda/$FN_NAME
aws iam delete-role-policy --role-name $FN_ROLE --policy-name bedrock-invoke
aws iam detach-role-policy --role-name $FN_ROLE \
  --policy-arn arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole
aws iam delete-role --role-name $FN_ROLE
```

Chạy lại ba lệnh kiểm tra ở trên, kết quả phải trống. Nếu bạn vẫn tiếp tục Lab 9 ngay, có thể giữ lại Lambda `sourcia-parse-jd` vì nó không tốn tiền khi nhàn rỗi.

Khi xóa hàm, đánh dấu "Đã xóa" trong `docs/aws-resources.md`.

## Bước 11: Commit

```bash
cd ..
git checkout -b lab-08-lambda
git add .
git commit -m "Lab 8: parse_jd as a Lambda tool, tools interface, IAM least privilege, build script"
```

Kiểm tra `git status` không có `backend/build/` và không có file chứa thông tin đăng nhập.

---

## Ghi chú về scale và kiến trúc (đọc để hiểu, chưa cần làm)

- **Nút thắt thật là Bedrock, không phải Lambda.** Bedrock có giới hạn token và số yêu cầu mỗi phút. Khi nhiều người dùng cùng lúc, bạn sẽ gặp `ThrottlingException` trước khi chạm giới hạn của Lambda. Cần hàng đợi, giới hạn song song và lưu đệm kết quả phân tích JD trùng nhau.
- **Giới hạn đồng thời của tài khoản** (concurrency) có thể thấp ở tài khoản mới. Khi cần chặn tối đa số lần chạy song song để bảo vệ chi phí, có thể đặt *reserved concurrency* cho hàm, nhưng chỉ làm được nếu hạn mức tài khoản đủ lớn; hãy kiểm tra trong Service Quotas.
- **Cold start:** với tool gọi qua giao diện người dùng, vài trăm mili giây khởi động có thể chấp nhận được. Đừng bật Provisioned Concurrency (tính tiền theo giờ) chỉ vì thế; chỉ cân nhắc khi có số liệu chứng minh cần.
- **Lambda trong VPC** (để vào Aurora/OpenSearch) kéo theo NAT Gateway hoặc VPC endpoint **tính tiền theo giờ**, và với Aurora còn cần RDS Proxy để không làm cạn kết nối. Vì vậy ta chỉ đưa vào Lambda những tool không cần VPC.
- **Quyền từ phía ứng dụng:** khi API chạy trên ECS (Lab 9), task role của nó cần quyền `lambda:InvokeFunction` trên ARN của hàm. Hãy nhớ khi tới Lab 9.
- **Đóng gói:** dùng file zip phù hợp cho thư viện nhỏ. Nếu sau này cần thư viện lớn (vượt giới hạn kích thước) thì chuyển sang container image cho Lambda.
- **Bất đồng bộ về sau:** khi chấm điểm hàng loạt, mô hình `SQS → Lambda` có thử lại tự động và hàng đợi thư chết (dead-letter queue) phù hợp hơn gọi đồng bộ. Điều đó đòi hỏi tool phải **idempotent** (gọi lại không gây hại), `parse_jd` đã thỏa điều này.
- **Truy vết:** ở lab này `correlation_id` đã đi được tới Lambda nhưng luồng LangGraph chưa truyền `search_id` vào. Cải tiến: cho `Deps.extract` nhận thêm `correlation_id` (cần sửa chữ ký và test giả ở Lab 6), để một request truy ngược được từ giao diện qua API tới Lambda.

## Bảng quyết định: tool nào là Lambda?

Điền sau khi làm xong, dựa trên **số đo của bạn**:

| Tool | Đặc điểm | Cần VPC? | Quyết định (Lambda/ECS) | Lý do |
|---|---|---|---|---|
| `parse_jd` | I/O chờ Bedrock, không trạng thái | Không | Lambda | |
| `score_candidates` | CPU nhẹ, hàm thuần | Không | | (theo bài đo ở Bước 9) |
| `search_candidates` | Cần OpenSearch | Có | ECS (hiện tại) | Tránh NAT/VPC endpoint tốn tiền theo giờ |
| `parse_cv` | (chưa làm) Đọc file từ S3, I/O | Không | Dự kiến Lambda | Có thể kích hoạt bằng sự kiện S3 |

## Checklist hoàn thành Lab 8

- [ ] 4 test handler pass, 6 test tools pass, toàn bộ pytest pass
- [ ] Role `sourcia-lambda-parse-jd` có đúng 2 quyền (ghi log và `bedrock:InvokeModel`)
- [ ] Nhóm log có thời gian lưu 7 ngày
- [ ] Hàm `sourcia-parse-jd` gọi được bằng CLI và trả `ok: true`
- [ ] Đã điền bảng cold/warm và bảng bộ nhớ (Thực nghiệm 1)
- [ ] `TOOL_MODE=lambda` chạy trọn luồng `run_search`, kết quả khớp chế độ local (Thực nghiệm 2)
- [ ] Đã gây và ghi lại 3 tình huống lỗi, và đã khôi phục quyền cùng timeout (Bước 8)
- [ ] Log trong CloudWatch không chứa nội dung JD
- [ ] `docs/aws-resources.md` đã cập nhật
- [ ] Đã chạy các lệnh kiểm tra tài nguyên cuối buổi
- [ ] Đã commit trên nhánh `lab-08-lambda`
- [ ] (Tùy chọn) Bảng đo local vs Lambda và bảng quyết định đã điền

## Lỗi thường gặp

| Triệu chứng | Cách xử lý |
|---|---|
| `InvalidParameterValueException: The role defined for the function cannot be assumed by Lambda` | IAM chưa kịp cập nhật. Đợi 10-20 giây rồi chạy lại `create-function`. Kiểm tra trust policy đúng `lambda.amazonaws.com`. |
| `Runtime.ImportModuleError: No module named 'pydantic_core._pydantic_core'` | Gói thư viện sai nền tảng. Kiểm tra `PYTHON_VERSION` khớp `--runtime` và `PLATFORM` khớp `--architectures`, chạy lại `build_lambda` rồi `update-function-code`. |
| `Unable to import module 'parse_jd'` | File `parse_jd.py` không nằm ở gốc file zip, hoặc `--handler` sai. |
| `AccessDeniedException ... bedrock:InvokeModel` (trong `errorMessage`) | Role thiếu quyền hoặc ARN không khớp (đặc biệt với inference profile). Kiểm tra Bước 3.3 và chờ vài giây cho IAM cập nhật. |
| `ValidationException ... on-demand throughput isn't supported` | `BEDROCK_MODEL_ID` phải là ID của inference profile như ở Lab 2. |
| `Chưa đặt biến môi trường BEDROCK_MODEL_ID` | Quên `--environment` khi tạo hàm. Dùng `update-function-configuration --environment ...`. |
| Model/region không khớp (`ResourceNotFoundException`) | Lambda đang ở region khác với model Bedrock. Tạo lại Lambda ở đúng region (đặt lại `AWS_REGION`). |
| `Task timed out after 60.00 seconds` | Bedrock chậm hoặc bị throttle. Xem log; không tăng timeout bừa bãi. |
| `Invalid base64` khi `invoke` | Thiếu `--cli-binary-format raw-in-base64-out`. |
| `ResourceNotFoundException` khi gọi hàm từ ứng dụng | Sai tên hàm (`PARSE_JD_FUNCTION`) hoặc sai region trong `AWS_REGION` của ứng dụng. |
| `AccessDeniedException ... lambda:InvokeFunction` | User SSO của bạn thiếu quyền (hiếm khi dùng `AdministratorAccess`). Với ECS ở Lab 9, cần thêm quyền cho task role. |
| `base64: invalid option -- d` hoặc `--decode` | Dùng `base64 -D` (macOS cũ) hoặc xem log bằng `aws logs tail`. |
| Cảnh báo chi phí từ Budget | Xem Cost Explorer theo dịch vụ. Với lab này, nguyên nhân thường là Bedrock (vòng lặp gọi) hoặc CloudWatch Logs. |

## Câu hỏi tự kiểm tra

1. Vì sao `parse_jd` hợp với Lambda hơn `search_candidates`?
2. Role của Lambda khác user SSO của bạn ở chỗ nào, và vì sao role chỉ nên có đúng quyền cần thiết?
3. Cold start là gì và vì sao nó không đáng lo ở tool này?
4. Vì sao tăng bộ nhớ cho Lambda này không làm nó nhanh lên đáng kể?
5. Vì sao handler không ghi nội dung JD vào log?
6. Nếu số đo cho thấy chấm điểm local nhanh hơn Lambda, bạn sẽ làm gì?

*(Đáp án: 1. `parse_jd` chủ yếu chờ Bedrock và không cần VPC; `search_candidates` cần OpenSearch trong VPC, kéo theo NAT/VPC endpoint tính tiền theo giờ. 2. Role là danh tính của chính Lambda khi chạy và chỉ có quyền được cấp; quyền thừa nghĩa là nếu hàm bị lợi dụng thì thiệt hại lớn hơn. 3. Lần gọi đầu phải khởi tạo môi trường nên chậm hơn; tool này gọi qua giao diện và đã mất vài giây chờ Bedrock nên vài trăm ms thêm là chấp nhận được. 4. Phần lớn thời gian là chờ Bedrock, không phải CPU. 5. Log tồn tại lâu và rải rác; nội dung JD có thể nhạy cảm, chỉ nên ghi số liệu và mã truy vết. 6. Giữ chấm điểm trong API, ghi lại số đo làm lý do, và chỉ xem xét Lambda lại khi có yêu cầu mới như chấm số lượng rất lớn, cô lập hay chạy nền.)*

---

**Tiếp theo:** Lab 9, đưa API lên ECS Fargate (có ALB). Đây là lab có tài nguyên **[TỐN TIỀN THEO GIỜ]** đầu tiên (ALB, Fargate task, có thể cả NAT Gateway), nên hãy đọc lại `cost-control-and-pause-guide.md` và đặt báo thức nhắc tắt trước khi bắt đầu.
