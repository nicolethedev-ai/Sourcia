# Lab 1: FastAPI + Docker

**Dự án:** Sourcia
**Thời gian:** khoảng 60-90 phút
**Chi phí:** **[MIỄN PHÍ]** Lab này chạy hoàn toàn trên máy của bạn, không dùng AWS nên không phát sinh tiền.
**Học được:** viết API bằng FastAPI, kiểm tra dữ liệu đầu vào, viết test, đóng gói bằng Docker

> **Quy ước chi phí trong toàn bộ series lab**
> - **[MIỄN PHÍ]**: chạy trên máy bạn hoặc dịch vụ không tính tiền ở mức dùng lab.
> - **[TỐN TIỀN NHẸ]**: vài cent đến vài đô nếu dùng ít và nhớ xóa.
> - **[TỐN TIỀN THEO GIỜ]**: tính tiền mỗi giờ dù bạn không dùng. Phải tạm dừng hoặc xóa sau khi làm xong.
> Chi tiết cách tạm dừng nằm trong file `cost-control-and-pause-guide.md`.

---

## Mục tiêu

Sau lab này bạn có:

- [ ] Repo `sourcia` với cấu trúc rõ ràng
- [ ] API FastAPI có 2 endpoint: `GET /health` và `POST /jd`
- [ ] Bộ test tự động chạy qua
- [ ] Docker image chạy được và gọi API từ trình duyệt

## Vì sao làm lab này trước

- `/health` sẽ được ALB dùng để kiểm tra container còn sống (Lab 9).
- `POST /jd` là cửa vào của tính năng chính: nhận JD từ người dùng.
- Docker image này sẽ được đưa lên ECS Fargate ở Lab 9 mà không cần sửa gì.

## Chuẩn bị

| Công cụ | Ghi chú |
|---|---|
| Python 3.11 trở lên | Kiểm tra: `python --version` |
| Docker Desktop (hoặc Docker Engine) | Kiểm tra: `docker --version`. Docker Desktop miễn phí cho cá nhân học tập, hãy kiểm tra điều khoản hiện tại. |
| Git | Kiểm tra: `git --version` |
| VS Code (hoặc editor bạn quen) | Tùy chọn |

## Bước 1: Tạo repo và cấu trúc thư mục

```bash
mkdir sourcia && cd sourcia
git init
mkdir -p backend/app backend/tests
touch backend/app/__init__.py
```

Cấu trúc sau khi xong lab:

```
sourcia/
├── .gitignore
├── README.md
└── backend/
    ├── Dockerfile
    ├── .dockerignore
    ├── requirements.txt
    ├── requirements-dev.txt
    ├── app/
    │   ├── __init__.py
    │   └── main.py
    └── tests/
        └── test_api.py
```

Tạo file `.gitignore` ở thư mục gốc **ngay bây giờ** để không lỡ commit bí mật sau này:

```
.venv/
__pycache__/
*.pyc
.env
*.pem
.aws/
.pytest_cache/
```

## Bước 2: Tạo môi trường ảo và cài thư viện

```bash
cd backend
python -m venv .venv

# macOS / Linux
source .venv/bin/activate
# Windows PowerShell
.venv\Scripts\Activate.ps1
```

Tạo `requirements.txt` (thư viện chạy thật):

```
fastapi
uvicorn[standard]
```

Tạo `requirements-dev.txt` (thư viện chỉ dùng khi phát triển):

```
-r requirements.txt
pytest
httpx
```

Cài đặt:

```bash
pip install -r requirements-dev.txt
```

> Tạm thời chưa ghim phiên bản cho đơn giản. Khi dự án ổn định, hãy chạy `pip freeze` và ghim version để build lặp lại được.

## Bước 3: Viết API

Tạo `backend/app/main.py`:

```python
from uuid import uuid4

from fastapi import FastAPI
from pydantic import BaseModel, Field

app = FastAPI(title="Sourcia API", version="0.1.0")


class JDRequest(BaseModel):
    text: str = Field(min_length=20, max_length=20000)


class JDResponse(BaseModel):
    id: str
    chars: int
    preview: str


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/jd", response_model=JDResponse, status_code=201)
def submit_jd(req: JDRequest):
    # Tạm thời chỉ nhận JD và trả lại thông tin cơ bản.
    # Các lab sau sẽ gọi Bedrock để phân tích và lưu vào DB.
    return JDResponse(
        id=str(uuid4()),
        chars=len(req.text),
        preview=req.text[:80],
    )
```

Giải thích ngắn:

- `FastAPI()` tạo ứng dụng.
- `BaseModel` + `Field` (Pydantic) tự kiểm tra dữ liệu: JD ngắn hơn 20 ký tự hoặc dài hơn 20.000 ký tự sẽ bị từ chối với lỗi 422, bạn không phải tự viết `if`.
- `response_model` đảm bảo API chỉ trả đúng các trường đã khai báo.

## Bước 4: Chạy thử

Từ thư mục `backend/`:

```bash
uvicorn app.main:app --reload
```

Mở trình duyệt:

- http://localhost:8000/health thấy `{"status":"ok"}`
- http://localhost:8000/docs thấy giao diện Swagger, bấm **Try it out** để thử `POST /jd`

Thử bằng dòng lệnh (terminal khác):

```bash
curl -X POST http://localhost:8000/jd \
  -H "Content-Type: application/json" \
  -d '{"text": "Senior AI Engineer, 3+ years Python, experience with LLM and vector search."}'
```

Kết quả mong đợi: mã 201 và JSON có `id`, `chars`, `preview`.

Thử gửi JD quá ngắn (`{"text": "hi"}`) để thấy lỗi 422.

Dừng server bằng `Ctrl+C`.

## Bước 5: Viết test tự động

Tạo `backend/tests/test_api.py`:

```python
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)

SAMPLE_JD = "Senior AI Engineer, 3+ years Python, experience with LLM and vector search."


def test_health():
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


def test_submit_jd_ok():
    r = client.post("/jd", json={"text": SAMPLE_JD})
    assert r.status_code == 201
    body = r.json()
    assert body["chars"] == len(SAMPLE_JD)
    assert body["preview"] == SAMPLE_JD[:80]
    assert body["id"]


def test_submit_jd_too_short():
    r = client.post("/jd", json={"text": "hi"})
    assert r.status_code == 422
```

Chạy test (từ thư mục `backend/`):

```bash
python -m pytest -v
```

Cả 3 test phải pass.

## Bước 6: Đóng gói bằng Docker

Tạo `backend/.dockerignore`:

```
.venv
__pycache__
*.pyc
.pytest_cache
tests
.env
.git
```

Tạo `backend/Dockerfile`:

```dockerfile
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /srv

# Cài thư viện trước để Docker cache lại khi code đổi nhưng thư viện không đổi
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app

# Không chạy bằng root trong container
RUN useradd --create-home appuser
USER appuser

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=3s --start-period=5s \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health')" || exit 1

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

Điểm đáng nhớ:

- `--host 0.0.0.0` để API nhận kết nối từ bên ngoài container. Nếu để `127.0.0.1`, bạn sẽ không gọi được từ máy mình.
- Copy `requirements.txt` và cài thư viện **trước** khi copy code giúp build lại rất nhanh.
- Chạy bằng user thường (`appuser`) thay vì root là thói quen bảo mật tốt.

Build và chạy (từ thư mục `backend/`):

```bash
docker build -t sourcia-api:dev .
docker run --rm -p 8000:8000 --name sourcia-api sourcia-api:dev
```

Mở lại http://localhost:8000/health và http://localhost:8000/docs. Dừng bằng `Ctrl+C`.

Xem trạng thái health của container (chạy ở nền):

```bash
docker run -d --rm -p 8000:8000 --name sourcia-api sourcia-api:dev
docker ps          # cột STATUS sẽ hiện (healthy) sau vài giây
docker stop sourcia-api
```

## Bước 7: Commit

```bash
cd ..   # về thư mục gốc sourcia/
git add .
git commit -m "Lab 1: FastAPI skeleton, tests, Dockerfile"
```

---

## Checklist hoàn thành Lab 1

- [ ] `uvicorn` chạy và `/docs` mở được
- [ ] `python -m pytest -v` pass cả 3 test
- [ ] `docker build` thành công
- [ ] `docker run` rồi gọi được `/health` từ trình duyệt
- [ ] `docker ps` hiện `(healthy)`
- [ ] Đã commit, `.gitignore` đã có `.env`

## Lỗi thường gặp

| Triệu chứng | Cách xử lý |
|---|---|
| `ModuleNotFoundError: No module named 'app'` khi chạy pytest | Chạy bằng `python -m pytest` từ thư mục `backend/`, và kiểm tra có file `app/__init__.py`. |
| Docker chạy được nhưng trình duyệt không vào được | Kiểm tra có `-p 8000:8000` và CMD dùng `--host 0.0.0.0`. |
| `port is already allocated` | Cổng 8000 đang bận. Dừng uvicorn hoặc dùng `-p 8001:8000`. |
| `Cannot connect to the Docker daemon` | Mở Docker Desktop và đợi nó khởi động xong. |
| Lỗi 422 khi gọi `/jd` | JD ngắn hơn 20 ký tự hoặc body không đúng dạng JSON `{"text": "..."}`. |

## Câu hỏi tự kiểm tra

1. Vì sao CMD dùng `--host 0.0.0.0` thay vì `127.0.0.1`?
2. Vì sao copy `requirements.txt` riêng trước khi copy code?
3. Endpoint `/health` sẽ được dùng để làm gì ở các lab sau?

*(Đáp án: 1. Để nhận kết nối từ ngoài container. 2. Để tận dụng cache, đổi code không phải cài lại thư viện. 3. ALB gọi định kỳ để biết container còn sống hay không, nếu không trả lời thì thay container mới.)*

## Nhìn trước: lab nào bắt đầu tốn tiền

| Lab | Chi phí |
|---|---|
| 0, 1, 3, 4, 5, 6, 7 (chạy local) | **[MIỄN PHÍ]** |
| 2 (Bedrock) | **[TỐN TIỀN NHẸ]** tính theo lượng token, chạy vài JD mẫu thường rất ít |
| 8 (Lambda) | **[TỐN TIỀN NHẸ]** gần như 0 ở mức lab |
| 9 (ECS Fargate + ALB) | **[TỐN TIỀN THEO GIỜ]** |
| 10 (Aurora) | **[TỐN TIỀN THEO GIỜ]** |
| 11-12 (S3, CloudFront, Route 53) | **[TỐN TIỀN NHẸ]**, hosted zone tính phí cố định hằng tháng |
| 13 (OpenSearch trên AWS) | **[TỐN TIỀN THEO GIỜ]**, đắt nhất, làm xong phải xóa ngay |

Trước khi bước vào Lab 8, hãy đọc kỹ `cost-control-and-pause-guide.md`.

---

**Tiếp theo:** Lab 2, Bedrock trích xuất JD.