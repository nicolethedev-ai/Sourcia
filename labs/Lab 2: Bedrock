# Lab 2: Bedrock trích xuất JD

**Dự án:** Sourcia
**Thời gian:** khoảng 90-120 phút
**Chi phí:** **[TỐN TIỀN NHẸ]** Bedrock tính tiền theo token. Chạy vài JD mẫu thường chỉ tốn rất ít, nhưng không phải miễn phí. Lab này còn dạy bạn đọc số token đã dùng để quen với việc theo dõi chi phí.
**Học được:** gọi Bedrock bằng boto3, ép model trả về JSON đúng schema bằng tool use, kiểm tra kết quả để chống suy đoán, viết test mà không phải gọi AWS thật

> **Quy ước chi phí:** **[MIỄN PHÍ]** / **[TỐN TIỀN NHẸ]** / **[TỐN TIỀN THEO GIỜ]**. Chi tiết xem `cost-control-and-pause-guide.md`.

---

## Mục tiêu

Sau lab này bạn có:

- [ ] Gọi được một model trên Bedrock từ CLI và từ Python
- [ ] Hàm `extract_jd()` biến JD thành JSON có cấu trúc: chức danh, số năm kinh nghiệm, địa điểm, domain, danh sách yêu cầu (Must-have / Nice-to-have / chưa rõ)
- [ ] Mỗi yêu cầu kèm **câu trích nguyên văn** từ JD, và hệ thống tự kiểm tra câu trích đó có thật sự nằm trong JD
- [ ] Endpoint `POST /jd/extract`
- [ ] Test chạy được **không cần gọi AWS**

## Vì sao làm lab này

Đây là bước "người dùng xác nhận yêu cầu" trong luồng chính: AI đọc JD, đề xuất yêu cầu, TA sửa và xác nhận. Nếu AI trích sai hoặc bịa, mọi bước sau đều sai. Vì vậy ngay từ đầu ta thiết kế:

1. **Đầu ra có cấu trúc** (không phải văn bản tự do).
2. **Có bằng chứng** cho từng yêu cầu.
3. **Có trạng thái "chưa rõ"** thay vì ép AI đoán Must-have hay Nice-to-have, để người dùng quyết định.

Đây chính là nguyên tắc "kiểm chứng được, không suy đoán" đã nói từ đầu dự án.

## Khái niệm cần biết

| Thuật ngữ | Hiểu đơn giản |
|---|---|
| **Bedrock** | Dịch vụ AWS cho phép gọi nhiều model AI qua một API, không cần tự chạy model. |
| **Converse API** | Cách gọi chung cho nhiều model, đổi model gần như không phải sửa code. |
| **Tool use (function calling)** | Bạn mô tả một "công cụ" bằng JSON schema, model trả về dữ liệu đúng khuôn đó. Dùng để lấy JSON ổn định thay vì parse văn bản. |
| **Inference profile** | Một số model không gọi trực tiếp bằng model ID thường mà phải qua ID của inference profile (thường có tiền tố vùng như `apac.` hoặc `us.`). |
| **Token** | Đơn vị tính tiền, khoảng vài ký tự mỗi token. Cả đầu vào lẫn đầu ra đều tính. |

---

## Bước 1: Kiểm tra quyền dùng Bedrock

> Giao diện và quy trình bật model của Bedrock thay đổi theo thời gian. Nếu bước nào không khớp với Console của bạn, hãy làm theo hướng dẫn hiện tại trong Console và tài liệu AWS.

1. Đăng nhập bằng user hằng ngày (Lab 0), chọn region `ap-southeast-1` (hoặc region bạn đã chọn).
2. Mở **Amazon Bedrock** trong Console. Vào **Playground** hoặc mục model catalog, chọn một model văn bản.
3. Với model của một số hãng (ví dụ Anthropic), lần đầu có thể phải **điền form mô tả mục đích sử dụng**. Làm theo hướng dẫn trên màn hình.
4. Gửi thử một câu trong Playground để chắc chắn model trả lời.

**Chọn model cho lab:** chọn một model **nhỏ, rẻ, nhanh** (loại "Haiku" hoặc tương đương) vì trích xuất JD không cần model lớn. Đừng chọn model lớn nhất.

### Liệt kê model khả dụng ở region của bạn

```bash
# Các model nền tảng của một hãng
aws bedrock list-foundation-models --by-provider anthropic \
  --query "modelSummaries[].modelId" --region ap-southeast-1

# Các inference profile (nhiều model cần dùng ID này)
aws bedrock list-inference-profiles \
  --query "inferenceProfileSummaries[].inferenceProfileId" --region ap-southeast-1
```

Ghi lại **một ID** bạn sẽ dùng. Nếu region của bạn không có model phù hợp, thử `us-east-1` hoặc `us-west-2`, rồi đổi `AWS_REGION` ở các bước sau.

> Mình cố ý không ghi sẵn một model ID cụ thể vì danh sách model đổi liên tục. Bạn sẽ đặt ID vào biến môi trường `BEDROCK_MODEL_ID`, đổi model sau này không cần sửa code.

## Bước 2: Gọi thử bằng CLI

Thay `MODEL_ID` bằng ID bạn đã chọn:

```bash
aws bedrock-runtime converse \
  --model-id MODEL_ID \
  --messages '[{"role":"user","content":[{"text":"Xin chào, trả lời một câu ngắn."}]}]' \
  --inference-config '{"maxTokens":100,"temperature":0}' \
  --region ap-southeast-1
```

Kết quả JSON có `output.message.content[0].text` và `usage` (số token vào/ra).

> Trên Windows PowerShell, dấu nháy trong JSON dễ lỗi. Nếu gặp lỗi, lưu JSON vào file và dùng `--messages file://messages.json`.

**Nếu lỗi:** xem bảng "Lỗi thường gặp" ở cuối.

## Bước 3: Chuẩn bị code

Thêm `boto3` vào `backend/requirements.txt`:

```
fastapi
uvicorn[standard]
boto3
```

```bash
cd backend
source .venv/bin/activate     # hoặc .venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
```

Cấu trúc thêm vào:

```
sourcia/
├── data/
│   └── jds/
│       ├── jd_01.txt
│       ├── jd_02.txt
│       └── jd_03.txt
└── backend/
    ├── app/
    │   ├── config.py
    │   ├── schemas.py
    │   └── extraction.py
    ├── scripts/
    │   ├── __init__.py
    │   └── try_extract.py
    └── tests/
        └── test_extraction.py
```

Đặt biến môi trường (mỗi lần mở terminal mới, hoặc đưa vào file `.env` **không commit**):

```bash
# macOS / Linux
export AWS_PROFILE=sourcia
export AWS_REGION=ap-southeast-1
export BEDROCK_MODEL_ID=<ID bạn đã chọn ở bước 1>

# Windows PowerShell
$env:AWS_PROFILE="sourcia"; $env:AWS_REGION="ap-southeast-1"; $env:BEDROCK_MODEL_ID="<ID>"
```

Nhớ chạy `aws sso login --profile sourcia` nếu phiên đã hết hạn.

## Bước 4: Tạo 3 JD mẫu

Mỗi JD kiểm tra một khả năng khác nhau.

**`data/jds/jd_01.txt`** (rõ ràng, tiếng Anh):

```
Senior AI Engineer - Ho Chi Minh City

We are looking for a Senior AI Engineer to build LLM-powered products for the fintech industry.

Requirements:
- At least 3 years of experience in machine learning or AI engineering.
- Strong Python skills.
- Hands-on experience with LLM applications and vector databases.
- Experience deploying services on AWS.

Nice to have:
- Experience with fintech or banking products.
- Knowledge of LangGraph or similar agent frameworks.

Location: Ho Chi Minh City (hybrid).
```

**`data/jds/jd_02.txt`** (tiếng Việt, dùng từ "ưu tiên", "lợi thế"):

```
Kỹ sư dữ liệu (Data Engineer) - Hà Nội hoặc làm việc từ xa

Yêu cầu:
- Tối thiểu 2 năm kinh nghiệm xây dựng data pipeline.
- Thành thạo SQL và Python.
- Có kinh nghiệm với Airflow hoặc công cụ điều phối tương đương.

Ưu tiên:
- Có kinh nghiệm với AWS (S3, Glue, Redshift).
- Biết Spark là một lợi thế.

Lĩnh vực: thương mại điện tử.
```

**`data/jds/jd_03.txt`** (mơ hồ, để kiểm tra việc không suy đoán):

```
Backend Developer

Chúng tôi cần một bạn backend có kinh nghiệm, làm việc tại văn phòng ở Quận 7 hoặc Đà Nẵng.
Biết Java hoặc Go là tốt. Có hiểu biết về microservices thì càng tốt.
Cần giao tiếp tiếng Anh ổn.
```

**Kết quả mong đợi (để bạn đối chiếu):**

| JD | Điểm cần đúng |
|---|---|
| 01 | Số năm tối thiểu = 3; địa điểm = Ho Chi Minh City; Must-have gồm Python, LLM/vector DB, AWS; Nice-to-have gồm fintech, LangGraph |
| 02 | Số năm tối thiểu = 2; địa điểm gồm Hà Nội và làm từ xa; "Ưu tiên" và "lợi thế" phải thành Nice-to-have; domain = thương mại điện tử |
| 03 | **Số năm = null** (JD không nêu, AI không được bịa); địa điểm gồm Quận 7 và Đà Nẵng; "có kinh nghiệm", "là tốt", "càng tốt" nên ở trạng thái `unclear` hoặc Nice-to-have, không được khẳng định chắc chắn |

## Bước 5: Viết code

### `backend/app/config.py`

```python
import os

AWS_REGION = os.getenv("AWS_REGION", "ap-southeast-1")
BEDROCK_MODEL_ID = os.getenv("BEDROCK_MODEL_ID", "")
```

### `backend/app/schemas.py`

```python
from typing import Literal

from pydantic import BaseModel, Field


class Requirement(BaseModel):
    skill: str = Field(description="Tên kỹ năng hoặc yêu cầu, ngắn gọn")
    kind: Literal["must_have", "nice_to_have", "unclear"] = Field(
        description=(
            "must_have nếu JD nêu rõ là bắt buộc/yêu cầu; "
            "nice_to_have nếu JD nêu rõ là ưu tiên/lợi thế/plus; "
            "unclear nếu JD không đủ rõ để phân biệt"
        )
    )
    evidence: str = Field(
        description="Câu hoặc cụm từ trích NGUYÊN VĂN từ JD làm bằng chứng"
    )


class JDExtraction(BaseModel):
    job_title: str | None = Field(default=None, description="Chức danh nếu JD nêu")
    min_years_experience: int | None = Field(
        default=None,
        description="Số năm kinh nghiệm tối thiểu NẾU JD nêu con số. Không nêu thì để null.",
    )
    locations: list[str] = Field(
        default_factory=list, description="Địa điểm làm việc được nêu trong JD"
    )
    domain: str | None = Field(
        default=None, description="Lĩnh vực/ngành nếu JD nêu rõ"
    )
    requirements: list[Requirement] = Field(default_factory=list)


class ExtractionResult(BaseModel):
    extraction: JDExtraction
    unverified_evidence: list[str] = Field(
        default_factory=list,
        description="Các câu bằng chứng KHÔNG tìm thấy nguyên văn trong JD",
    )
    input_tokens: int = 0
    output_tokens: int = 0
```

### `backend/app/extraction.py`

```python
import re

import boto3
from botocore.config import Config

from app.config import AWS_REGION, BEDROCK_MODEL_ID
from app.schemas import ExtractionResult, JDExtraction

SYSTEM_PROMPT = """Bạn trích xuất thông tin có cấu trúc từ Job Description (JD).

Quy tắc bắt buộc:
1. CHỈ dùng thông tin có trong JD. Không suy đoán, không bịa.
2. Thông tin không được nêu thì để null hoặc danh sách rỗng. Đặc biệt: không suy ra số năm kinh nghiệm từ chức danh như "Senior".
3. Mỗi yêu cầu phải có "evidence" là câu trích NGUYÊN VĂN từ JD, không diễn đạt lại.
4. Phân loại: must_have khi JD nêu rõ bắt buộc/yêu cầu/tối thiểu; nice_to_have khi JD nêu rõ ưu tiên/lợi thế/plus/nice to have; unclear khi chỉ nói chung chung (ví dụ "là tốt", "có kinh nghiệm"). Khi phân vân, chọn unclear.
5. Giữ nguyên ngôn ngữ của JD trong các trường văn bản.
Luôn trả kết quả bằng công cụ record_jd."""

TOOL_NAME = "record_jd"


class ExtractionError(Exception):
    pass


def get_client():
    if not BEDROCK_MODEL_ID:
        raise ExtractionError("Chưa đặt biến môi trường BEDROCK_MODEL_ID")
    return boto3.client(
        "bedrock-runtime",
        region_name=AWS_REGION,
        config=Config(
            retries={"max_attempts": 3, "mode": "standard"},
            read_timeout=60,
        ),
    )


def _tool_config() -> dict:
    return {
        "tools": [
            {
                "toolSpec": {
                    "name": TOOL_NAME,
                    "description": "Ghi lại thông tin đã trích xuất từ JD",
                    "inputSchema": {"json": JDExtraction.model_json_schema()},
                }
            }
        ],
        "toolChoice": {"tool": {"name": TOOL_NAME}},
    }


def _find_tool_input(response: dict) -> dict:
    content = response.get("output", {}).get("message", {}).get("content", [])
    for block in content:
        tool_use = block.get("toolUse")
        if tool_use and tool_use.get("name") == TOOL_NAME:
            return tool_use["input"]
    raise ExtractionError("Model không trả về kết quả theo công cụ record_jd")


def _normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().casefold()


def check_evidence(jd_text: str, data: JDExtraction) -> list[str]:
    """Trả về các câu bằng chứng KHÔNG nằm nguyên văn trong JD."""
    haystack = _normalize(jd_text)
    return [
        r.evidence
        for r in data.requirements
        if _normalize(r.evidence) not in haystack
    ]


def extract_jd(jd_text: str, client=None) -> ExtractionResult:
    client = client or get_client()
    response = client.converse(
        modelId=BEDROCK_MODEL_ID,
        system=[{"text": SYSTEM_PROMPT}],
        messages=[{"role": "user", "content": [{"text": jd_text}]}],
        inferenceConfig={"maxTokens": 1500, "temperature": 0},
        toolConfig=_tool_config(),
    )

    try:
        data = JDExtraction.model_validate(_find_tool_input(response))
    except ExtractionError:
        raise
    except Exception as exc:  # lỗi validate schema
        raise ExtractionError(f"Kết quả không đúng schema: {exc}") from exc

    usage = response.get("usage", {})
    return ExtractionResult(
        extraction=data,
        unverified_evidence=check_evidence(jd_text, data),
        input_tokens=usage.get("inputTokens", 0),
        output_tokens=usage.get("outputTokens", 0),
    )
```

Điểm đáng chú ý:

- `temperature: 0` để kết quả ổn định giữa các lần chạy.
- `maxTokens: 1500` là **giới hạn chi phí**: một lần gọi không thể tốn quá mức này ở đầu ra.
- `toolChoice` ép model phải trả về qua công cụ `record_jd`, nên bạn nhận JSON thay vì văn bản.
- `check_evidence` là lớp bảo vệ: nếu AI "trích dẫn" một câu không có trong JD thì câu đó bị gắn cờ `unverified_evidence`. Đây là cách làm cụ thể cho nguyên tắc chống suy đoán.
- Retry `standard` của botocore đã xử lý được phần lớn lỗi bị giới hạn tốc độ (throttling). Không tự viết vòng lặp retry vô hạn.

> `toolChoice` chỉ hỗ trợ ở một số model. Nếu model của bạn báo lỗi về `toolChoice`, bỏ dòng đó và dựa vào System prompt (đã yêu cầu dùng công cụ), hoặc đổi sang model hỗ trợ.

### `backend/scripts/try_extract.py`

```python
import sys
from pathlib import Path

from app.extraction import extract_jd


def main():
    path = Path(sys.argv[1])
    result = extract_jd(path.read_text(encoding="utf-8"))
    print(result.model_dump_json(indent=2, ensure_ascii=False))
    print(f"\nTokens: vào={result.input_tokens}, ra={result.output_tokens}")
    if result.unverified_evidence:
        print("\nCẢNH BÁO: bằng chứng không có trong JD:")
        for e in result.unverified_evidence:
            print(f"  - {e}")


if __name__ == "__main__":
    main()
```

## Bước 6: Chạy thử với 3 JD

Từ thư mục `backend/`:

```bash
python -m scripts.try_extract ../data/jds/jd_01.txt
python -m scripts.try_extract ../data/jds/jd_02.txt
python -m scripts.try_extract ../data/jds/jd_03.txt
```

Với mỗi JD, đối chiếu với bảng "Kết quả mong đợi" ở bước 4 và điền bảng tự đánh giá:

| JD | Số năm đúng? | Địa điểm đúng? | Phân loại Must/Nice đúng? | Có bằng chứng bị gắn cờ? | Token vào/ra |
|---|---|---|---|---|---|
| 01 | | | | | |
| 02 | | | | | |
| 03 | | | | | |

**JD 03 là bài kiểm tra quan trọng nhất.** Nếu model trả `min_years_experience` khác `null`, hãy siết lại System prompt (ví dụ thêm ví dụ minh họa) rồi chạy lại. Ghi lại bạn đã sửa gì và kết quả thay đổi thế nào, đây là nội dung rất tốt để kể khi phỏng vấn.

## Bước 7: Viết test không cần AWS

Test không được gọi Bedrock thật (chậm, tốn tiền, không ổn định). Ta tạo một client giả trả về dữ liệu có sẵn.

`backend/tests/test_extraction.py`:

```python
import pytest

from app.extraction import ExtractionError, check_evidence, extract_jd
from app.schemas import JDExtraction

JD = """Senior AI Engineer
Requirements:
- At least 3 years of experience in machine learning.
- Strong Python skills.
Nice to have:
- Experience with fintech.
Location: Ho Chi Minh City"""


class FakeClient:
    def __init__(self, tool_input=None, no_tool=False):
        self.tool_input = tool_input
        self.no_tool = no_tool

    def converse(self, **kwargs):
        if self.no_tool:
            content = [{"text": "xin chào"}]
        else:
            content = [{"toolUse": {"name": "record_jd", "input": self.tool_input}}]
        return {
            "output": {"message": {"content": content}},
            "usage": {"inputTokens": 100, "outputTokens": 50},
        }


GOOD = {
    "job_title": "Senior AI Engineer",
    "min_years_experience": 3,
    "locations": ["Ho Chi Minh City"],
    "domain": None,
    "requirements": [
        {
            "skill": "Python",
            "kind": "must_have",
            "evidence": "Strong Python skills.",
        },
        {
            "skill": "Fintech",
            "kind": "nice_to_have",
            "evidence": "Experience with fintech.",
        },
    ],
}


def test_extract_ok():
    result = extract_jd(JD, client=FakeClient(GOOD))
    assert result.extraction.min_years_experience == 3
    assert result.unverified_evidence == []
    assert result.input_tokens == 100


def test_evidence_not_in_jd_is_flagged():
    bad = dict(GOOD)
    bad["requirements"] = [
        {
            "skill": "Kubernetes",
            "kind": "must_have",
            "evidence": "Must know Kubernetes in production.",
        }
    ]
    result = extract_jd(JD, client=FakeClient(bad))
    assert result.unverified_evidence == ["Must know Kubernetes in production."]


def test_evidence_check_ignores_case_and_whitespace():
    data = JDExtraction.model_validate(
        {
            "requirements": [
                {
                    "skill": "Python",
                    "kind": "must_have",
                    "evidence": "strong   python\nskills.",
                }
            ]
        }
    )
    assert check_evidence(JD, data) == []


def test_missing_tool_use_raises():
    with pytest.raises(ExtractionError):
        extract_jd(JD, client=FakeClient(no_tool=True))


def test_invalid_schema_raises():
    with pytest.raises(ExtractionError):
        extract_jd(JD, client=FakeClient({"requirements": [{"skill": "x"}]}))
```

Chạy:

```bash
python -m pytest -v
```

Các test của Lab 1 và Lab 2 đều phải pass, và bạn có thể chạy chúng khi không có mạng hoặc hết hạn đăng nhập AWS.

## Bước 8: Thêm endpoint `POST /jd/extract`

Mở `backend/app/main.py`, thêm import và endpoint (giữ nguyên `/health` và `/jd` của Lab 1):

```python
from fastapi import FastAPI, HTTPException

from app.extraction import ExtractionError, extract_jd
from app.schemas import ExtractionResult
```

```python
@app.post("/jd/extract", response_model=ExtractionResult)
def extract(req: JDRequest):
    try:
        return extract_jd(req.text)
    except ExtractionError as exc:
        raise HTTPException(status_code=502, detail=str(exc))
```

Chạy API **trực tiếp trên máy** (không dùng Docker ở lab này, vì container chưa có thông tin đăng nhập AWS; Lab 14 sẽ xử lý phần này):

```bash
uvicorn app.main:app --reload
```

Thử trong `http://localhost:8000/docs` hoặc bằng curl:

```bash
curl -X POST http://localhost:8000/jd/extract \
  -H "Content-Type: application/json" \
  -d '{"text": "Senior AI Engineer. Requirements: at least 3 years of ML experience, strong Python. Nice to have: fintech. Location: Ho Chi Minh City."}'
```

## Bước 9: Giữ chi phí trong tầm kiểm soát

**[TỐN TIỀN NHẸ]** Những thói quen cần có ngay từ lab này:

- Luôn đặt `maxTokens` (đã làm).
- Không viết vòng lặp gọi Bedrock tự động khi chưa có giới hạn số lần.
- In ra số token mỗi lần gọi (đã làm) và nhân với bảng giá của model để biết một lần trích xuất tốn khoảng bao nhiêu. Xem giá hiện tại ở trang Bedrock Pricing.
- Test dùng client giả, không gọi AWS thật.
- Đừng ghi toàn văn JD/CV vào log. Chỉ ghi id và số token.
- Cuối ngày, xem Cost Explorer (độ trễ khoảng 1 ngày) để thấy dòng Bedrock.

## Bước 10: Commit

```bash
cd ..
git checkout -b lab-02-bedrock
git add .
git commit -m "Lab 2: JD extraction with Bedrock tool use and evidence check"
```

---

## Checklist hoàn thành Lab 2

- [ ] Gọi được model từ CLI (`aws bedrock-runtime converse ...`)
- [ ] Chạy `try_extract` thành công trên cả 3 JD
- [ ] JD 03 trả `min_years_experience` là `null`
- [ ] JD 02 phân loại "ưu tiên"/"lợi thế" thành Nice-to-have
- [ ] `unverified_evidence` hoạt động (test pass)
- [ ] `python -m pytest -v` pass toàn bộ, không gọi AWS thật
- [ ] `POST /jd/extract` trả kết quả qua Swagger
- [ ] Biết một lần trích xuất tốn khoảng bao nhiêu token
- [ ] Đã commit trên nhánh `lab-02-bedrock`

## Lỗi thường gặp

| Triệu chứng | Cách xử lý |
|---|---|
| `AccessDeniedException` | Chưa được cấp quyền dùng model (điền form mục đích sử dụng, kiểm tra quyền model trong Bedrock), hoặc user thiếu quyền Bedrock. |
| `ValidationException ... on-demand throughput isn't supported` | Model cần gọi qua **inference profile**. Dùng ID từ `list-inference-profiles` thay cho model ID thường. |
| `ResourceNotFoundException` hoặc model không tồn tại | Sai region hoặc model không có ở region đó. Kiểm tra lại bước 1. |
| `ValidationException` nhắc đến `toolChoice` | Model không hỗ trợ ép công cụ. Bỏ `toolChoice` hoặc đổi model. |
| `ValidationException` về JSON schema | Một số model không thích `$defs` trong schema. Viết schema tay (không dùng `$ref`) rồi truyền vào `inputSchema`. |
| `ThrottlingException` | Gọi quá nhanh. Retry của botocore đã xử lý nhẹ; nếu vẫn bị, giảm tần suất gọi. |
| `The SSO session ... has expired` | `aws sso login --profile sourcia`. |
| `Chưa đặt biến môi trường BEDROCK_MODEL_ID` | Đặt biến ở bước 3 trong **cùng terminal** chạy uvicorn/pytest. |
| Kết quả có số năm dù JD không nêu | Siết System prompt, thêm ví dụ "không nêu thì null", chạy lại và ghi lại kết quả. |

## Câu hỏi tự kiểm tra

1. Vì sao dùng tool use thay vì bảo model "trả về JSON"?
2. `check_evidence` giải quyết rủi ro gì?
3. Vì sao có trạng thái `unclear` thay vì chỉ có Must-have/Nice-to-have?
4. Vì sao test dùng `FakeClient`?

*(Đáp án: 1. Tool use ép đầu ra đúng schema, ổn định hơn parse văn bản tự do. 2. Phát hiện khi AI bịa bằng chứng không có trong JD. 3. Để người dùng quyết định những chỗ JD mơ hồ thay vì AI đoán, khớp với bước xác nhận của TA. 4. Nhanh, miễn phí, ổn định và chạy được khi không có AWS.)*

---

**Tiếp theo:** Lab 3, PostgreSQL local (lưu JD và ứng viên mẫu).