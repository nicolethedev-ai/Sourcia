# Lab 7: Giao diện tối thiểu

**Dự án:** Sourcia
**Thời gian:** khoảng 3-4 giờ
**Chi phí:**
- Viết và chạy giao diện: **[MIỄN PHÍ]**, chạy hoàn toàn trên máy bạn.
- Mỗi lần bấm "Phân tích JD" và "Xác nhận" là một lượt chạy thật: **[TỐN TIỀN NHẸ]** (1 lần trích xuất JD bằng Bedrock, thêm 1 lần embedding nếu dùng vector search). Đặt `RETRIEVAL_MODE=all` để bỏ qua embedding và OpenSearch.
- **Cảnh báo quan trọng:** giao diện này chưa có đăng nhập. Nếu bạn đưa lên Internet mà không bảo vệ (Lab 11-12), **bất kỳ ai biết địa chỉ cũng gọi được Bedrock bằng tiền của bạn**. Xem mục "Bảo mật" cuối lab.

**Học được:** dựng giao diện tĩnh bằng HTML/CSS/JavaScript thuần gọi API, hiển thị bằng chứng và trạng thái, ghi nhận quyết định của người dùng (Shortlist/Loại), vì sao không dùng `innerHTML`, kiến trúc `/api` cùng nguồn để sau này đặt sau CloudFront

> **Quy ước chi phí:** **[MIỄN PHÍ]** / **[TỐN TIỀN NHẸ]** / **[TỐN TIỀN THEO GIỜ]**. Chi tiết xem `cost-control-and-pause-guide.md`.

---

## Mục tiêu

Sau lab này bạn có:

- [ ] Trang web 3 màn hình: nhập JD, xác nhận/sửa yêu cầu, bảng kết quả
- [ ] Bảng kết quả hiển thị điểm, độ tin cậy, cổng Must-have, và **bằng chứng của từng tiêu chí** khi bấm mở rộng
- [ ] Nút **Shortlist** và **Loại**, lưu vào Postgres, bấm lại để hoàn tác
- [ ] Tải lại trang vẫn quay về đúng lượt tìm kiếm và đúng quyết định đã chọn
- [ ] Xuất danh sách Shortlist ra CSV
- [ ] Toàn bộ API có thêm tiền tố `/api` (chuẩn bị cho CloudFront ở Lab 11)
- [ ] Test cho phần backend mới

## Vì sao làm lab này (và các quyết định thiết kế)

| Quyết định | Lý do |
|---|---|
| **HTML/CSS/JS thuần, không framework, không bước build** | Học và sửa nhanh; chỉ là 3 file tĩnh nên đưa lên S3 ở Lab 11 không cần gì thêm. |
| **API dưới `/api/...`, giao diện cùng nguồn gốc (same-origin)** | Không cần cấu hình CORS. Ở AWS, CloudFront trỏ `/api/*` về ALB và còn lại về S3, trình duyệt thấy một domain duy nhất. |
| **Màn hình xác nhận yêu cầu cho sửa được** | Lab 5-6 đã cho thấy AI trích yêu cầu ở dạng câu dài, người dùng phải sửa được. |
| **Bấm mở rộng từng ứng viên để xem bằng chứng** | Điểm khác biệt của Sourcia: mọi con số đều truy ngược được lý do. |
| **Địa chỉ trang có `search_id` (`#/s/...`)** | Tải lại trang là tiếp tục đúng chỗ, nhờ trạng thái đã lưu ở Postgres từ Lab 6. |
| **Chỉ dùng `textContent`, không dùng `innerHTML`** | JD và hồ sơ là dữ liệu không đáng tin; chèn thẳng vào HTML cho phép chèn mã độc (XSS). |

**Chưa làm trong lab này (cố ý):** khung chat tinh chỉnh, đăng nhập, phân trang lớn, so sánh song song. Chúng là các việc mở rộng ở phần "Thử thách".

## Bản phác các màn hình

```
┌─ Màn 1: Nhập JD ────────────────────────────────┐
│ Tìm ứng viên từ JD                              │
│ ┌─────────────────────────────────────────────┐ │
│ │ (ô dán JD)                                  │ │
│ └─────────────────────────────────────────────┘ │
│ [Phân tích JD]                                  │
└─────────────────────────────────────────────────┘

┌─ Màn 2: Xác nhận yêu cầu (sửa được) ────────────┐
│ Chức danh [......]  Số năm tối thiểu [..]       │
│ Địa điểm [.......]  Lĩnh vực [.......]          │
│ [Bắt buộc ▾] [Python            ] trích: "..." ✕│
│ [Ưu tiên  ▾] [LangGraph         ] trích: "..." ✕│
│ [+ Thêm yêu cầu]                                │
│ [Xác nhận và tìm ứng viên]  [Huỷ]               │
└─────────────────────────────────────────────────┘

┌─ Màn 3: Kết quả ────────────────────────────────┐
│ Tất cả(40) Chưa xử lý(40) Shortlist(0) Loại(0)  │
│ # Ứng viên        Điểm Tin cậy Gate    Cờ  Quyết định │
│ 1 ▸ Nguyễn Minh Anh 84.6 100%  Đủ MH   0  [Shortlist][Loại] │
│   └ (mở rộng: 5 tiêu chí, bằng chứng, cờ)       │
└─────────────────────────────────────────────────┘
```

---

## Bước 1: Backend, chuẩn bị cho giao diện

### 1.1 Sửa thứ tự xếp hạng trong `get_ranking`

Ở Lab 6 ta đổi luật xếp hạng (đủ Must-have xếp trước), nhưng truy vấn `get_ranking` trong `repo.py` vẫn xếp chỉ theo điểm. Giao diện đọc từ đây nên sẽ **lệch** với kết quả của bộ chấm. Sửa `ORDER BY` của hàm `get_ranking`:

```python
            "WHERE s.job_id = %s "
            "ORDER BY CASE s.gate WHEN 'passed' THEN 0 WHEN 'unknown' THEN 1 ELSE 2 END, "
            "s.total DESC NULLS LAST, c.full_name LIMIT %s",
```

(Thay đúng đoạn `WHERE s.job_id = %s ORDER BY s.total DESC NULLS LAST LIMIT %s` cũ.)

**Bài học:** cùng một luật xếp hạng nằm ở hai nơi (Python và SQL) thì sớm muộn sẽ lệch nhau. Ở dự án thật, nên để một nơi duy nhất quyết định thứ tự (ví dụ lưu `rank` vào bảng khi chấm điểm).

### 1.2 Bảng quyết định (migration 004)

`db/migrations/004_decisions.sql`:

```sql
CREATE TABLE decisions (
    job_id       uuid        NOT NULL REFERENCES jobs (id) ON DELETE CASCADE,
    candidate_id uuid        NOT NULL REFERENCES candidates (id) ON DELETE CASCADE,
    decision     text        NOT NULL CHECK (decision IN ('shortlisted', 'rejected')),
    note         text,
    decided_at   timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (job_id, candidate_id)
);
```

```bash
cd backend
python -m scripts.migrate
```

Quyết định gắn với **cặp (JD, ứng viên)**: cùng một người có thể được Shortlist cho JD này nhưng bị Loại cho JD khác. Bảng chưa có cột "ai quyết định" vì dự án chưa có đăng nhập; khi có người dùng thật, cần thêm cột đó để kiểm toán.

### 1.3 Hàm truy cập dữ liệu

Thêm vào `backend/app/repo.py`:

```python
def set_decision(job_id: str, candidate_id: str, decision: str, note: str | None = None) -> None:
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO decisions (job_id, candidate_id, decision, note) "
            "VALUES (%s, %s, %s, %s) "
            "ON CONFLICT (job_id, candidate_id) DO UPDATE "
            "SET decision = EXCLUDED.decision, note = EXCLUDED.note, decided_at = now()",
            (job_id, candidate_id, decision, note),
        )


def clear_decision(job_id: str, candidate_id: str) -> bool:
    with get_conn() as conn:
        cur = conn.execute(
            "DELETE FROM decisions WHERE job_id = %s AND candidate_id = %s",
            (job_id, candidate_id),
        )
        return cur.rowcount > 0


def list_decisions(job_id: str) -> dict[str, str]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT candidate_id, decision FROM decisions WHERE job_id = %s", (job_id,)
        ).fetchall()
    return {str(r["candidate_id"]): r["decision"] for r in rows}
```

`ON CONFLICT ... DO UPDATE` (upsert) cho phép bấm "Shortlist" rồi đổi thành "Loại" mà không cần kiểm tra trước.

### 1.4 Đổi `main.py`: tiền tố `/api` và phục vụ giao diện

Mở `backend/app/main.py` và làm **4 việc**:

**(a) Thêm import:**

```python
from pathlib import Path
from typing import Literal

from fastapi import APIRouter
from fastapi.staticfiles import StaticFiles
from psycopg.errors import ForeignKeyViolation
from pydantic import Field
```

(Giữ các import sẵn có; `BaseModel`, `UUID`, `HTTPException` đã có từ các lab trước.)

**(b) Ngay sau dòng `app = FastAPI(...)`, thêm:**

```python
router = APIRouter()
```

**(c) Dùng tìm và thay thế toàn bộ trong file:** đổi mọi `@app.get`, `@app.post` thành `@router.get`, `@router.post` (cách nhanh: thay `@app.` bằng `@router.`). Dòng `app = FastAPI(...)` giữ nguyên.

**(d) Thêm các endpoint quyết định** (đặt cùng chỗ với các endpoint khác, trước phần cuối file):

```python
class DecisionRequest(BaseModel):
    decision: Literal["shortlisted", "rejected"]
    note: str | None = Field(default=None, max_length=500)


@router.get("/jobs/{job_id}/decisions")
def read_decisions(job_id: UUID):
    return repo.list_decisions(str(job_id))


@router.put("/jobs/{job_id}/decisions/{candidate_id}")
def put_decision(job_id: UUID, candidate_id: UUID, req: DecisionRequest):
    try:
        repo.set_decision(str(job_id), str(candidate_id), req.decision, req.note)
    except ForeignKeyViolation:
        raise HTTPException(status_code=404, detail="Không tìm thấy JD hoặc ứng viên")
    return {"job_id": str(job_id), "candidate_id": str(candidate_id),
            "decision": req.decision}


@router.delete("/jobs/{job_id}/decisions/{candidate_id}", status_code=204)
def delete_decision(job_id: UUID, candidate_id: UUID):
    repo.clear_decision(str(job_id), str(candidate_id))
```

**Cuối file** (sau mọi endpoint, thứ tự rất quan trọng), thêm:

```python
# Mọi route phải được khai báo xong trước khi include.
app.include_router(router)                                         # /health, /searches, ...
app.include_router(router, prefix="/api", include_in_schema=False)  # /api/health, /api/searches, ...

FRONTEND_DIR = Path(__file__).resolve().parents[2] / "frontend"
if FRONTEND_DIR.is_dir():
    # Phải đặt CUỐI CÙNG: mount ở "/" sẽ nhận mọi đường dẫn chưa khớp route nào.
    app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="ui")
```

Điều cần hiểu:

- Mỗi endpoint có **hai địa chỉ**: `/searches` (cho test và Swagger như cũ) và `/api/searches` (cho giao diện). Các test cũ không phải sửa.
- `include_router` sao chép các route **tại thời điểm gọi**, nên phải gọi sau khi đã khai báo hết.
- Thư mục `frontend/` chỉ được phục vụ nếu tồn tại. Trong Docker image ở Lab 9, ta không copy thư mục này, và lên AWS thì S3 phục vụ nó.

## Bước 2: Viết giao diện

Tạo thư mục ở **gốc dự án** (cùng cấp với `backend/`):

```bash
cd ..
mkdir frontend
```

### `frontend/index.html`

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Sourcia</title>
  <link rel="stylesheet" href="styles.css">
</head>
<body>
  <header>
    <a href="#/" class="brand">Sourcia</a>
    <span class="tag">Tìm ứng viên từ JD</span>
  </header>
  <main>
    <div id="error" class="error" role="alert" hidden></div>
    <div id="app"></div>
  </main>
  <script src="app.js"></script>
</body>
</html>
```

### `frontend/styles.css`

```css
:root {
  --bg: #f7f7f5; --fg: #1d1d1b; --muted: #6b6b66; --card: #ffffff; --line: #e2e2dc;
  --accent: #0f766e; --ok: #15803d; --bad: #b91c1c; --warn: #b45309;
}
@media (prefers-color-scheme: dark) {
  :root {
    --bg: #121413; --fg: #ecece8; --muted: #9a9a93; --card: #1b1d1c; --line: #2d302e;
    --accent: #2dd4bf; --ok: #4ade80; --bad: #f87171; --warn: #fbbf24;
  }
}
* { box-sizing: border-box; }
[hidden] { display: none !important; }
body { margin: 0; font: 15px/1.5 system-ui, -apple-system, "Segoe UI", sans-serif;
       background: var(--bg); color: var(--fg); }
header { display: flex; gap: 12px; align-items: baseline; padding: 14px 24px;
         background: var(--card); border-bottom: 1px solid var(--line); }
.brand { font-weight: 700; font-size: 18px; color: var(--accent); text-decoration: none; }
.tag, .muted { color: var(--muted); }
main { max-width: 1100px; margin: 24px auto; padding: 0 16px; }
h1 { font-size: 22px; margin: 0 0 6px; }
textarea, input, select { font: inherit; color: inherit; background: var(--card);
  border: 1px solid var(--line); border-radius: 6px; padding: 8px 10px; }
textarea { width: 100%; resize: vertical; }
button, .button { font: inherit; cursor: pointer; border-radius: 6px; padding: 8px 14px;
  border: 1px solid var(--line); background: var(--card); color: inherit;
  text-decoration: none; display: inline-block; }
button.primary { background: var(--accent); color: #fff; border-color: var(--accent); }
button.ghost { border: none; background: none; color: var(--muted); padding: 4px 8px; }
button.link { border: none; background: none; padding: 0; text-align: left; font-weight: 600; }
.actions { margin-top: 12px; display: flex; gap: 8px; flex-wrap: wrap; }
.error { background: color-mix(in srgb, var(--bad) 12%, var(--card)); color: var(--bad);
  border: 1px solid var(--bad); padding: 10px 14px; border-radius: 6px; margin-bottom: 16px; }
.warn { background: color-mix(in srgb, var(--warn) 12%, var(--card)); color: var(--warn);
  border: 1px solid var(--warn); padding: 10px 14px; border-radius: 6px; margin: 12px 0; }
.busy { padding: 40px 0; text-align: center; color: var(--muted); }
.grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 12px;
  margin: 16px 0; }
.field { display: flex; flex-direction: column; gap: 4px; }
.field span { font-size: 13px; color: var(--muted); }
.req-row { display: grid; grid-template-columns: 130px 1fr 1.4fr 40px; gap: 8px;
  align-items: center; margin-bottom: 8px; }
.evidence { color: var(--muted); }
.table-wrap { overflow-x: auto; background: var(--card); border: 1px solid var(--line);
  border-radius: 8px; }
table { border-collapse: collapse; width: 100%; }
th, td { padding: 8px 10px; text-align: left; vertical-align: top;
  border-bottom: 1px solid var(--line); }
th { font-size: 13px; color: var(--muted); font-weight: 600; }
td.num { text-align: right; font-variant-numeric: tabular-nums; }
.sub { font-size: 13px; color: var(--muted); }
tr.rejected td { opacity: 0.5; }
tr.shortlisted td:first-child { box-shadow: inset 3px 0 0 var(--ok); }
tr.detail td { background: color-mix(in srgb, var(--accent) 5%, var(--card)); }
.badge { font-size: 12px; padding: 2px 8px; border-radius: 99px; border: 1px solid currentColor;
  white-space: nowrap; }
.badge.passed, .badge.scored { color: var(--ok); }
.badge.failed { color: var(--bad); }
.badge.unknown, .badge.unverified { color: var(--warn); }
.badge.not_applicable { color: var(--muted); }
.chips { display: flex; gap: 6px; }
.chip { padding: 3px 10px; font-size: 13px; }
.chip.shortlisted.on { background: var(--ok); color: #fff; border-color: var(--ok); }
.chip.rejected.on { background: var(--bad); color: #fff; border-color: var(--bad); }
.tabs { display: flex; gap: 6px; flex-wrap: wrap; margin: 12px 0; }
.tab.on { background: var(--accent); color: #fff; border-color: var(--accent); }
.crit { margin-bottom: 12px; }
.crit-head { display: flex; gap: 10px; align-items: center; }
.crit ul, .flags ul { margin: 4px 0 0; padding-left: 20px; }
.note { font-size: 13px; color: var(--muted); }
.flags { border-top: 1px dashed var(--line); padding-top: 8px; color: var(--warn); }
@media (max-width: 700px) { .req-row { grid-template-columns: 1fr; } }
```

### `frontend/app.js`

```js
"use strict";

const API = "/api";
const app = document.getElementById("app");
const errorBox = document.getElementById("error");

const CRITERIA = [
  ["technical", "Kỹ năng"], ["experience", "Kinh nghiệm"], ["domain", "Lĩnh vực"],
  ["location", "Địa điểm"], ["availability", "Sẵn sàng"],
];
const STATUS_LABEL = { scored: "đã chấm", unverified: "chưa xác minh", not_applicable: "JD không yêu cầu" };
const GATE_LABEL = { passed: "Đủ Must-have", failed: "Thiếu Must-have", unknown: "Chưa xác minh" };
const KIND_LABEL = { must_have: "Bắt buộc", nice_to_have: "Ưu tiên", unclear: "Chưa rõ" };

const state = { searchId: null, jobId: null, rows: [], decisions: {}, filter: "all", expanded: new Set() };
const ui = {};

/* ---------- Tiện ích ---------- */

// Tạo phần tử DOM. Văn bản luôn đi qua createTextNode, KHÔNG dùng innerHTML (chống XSS).
function el(tag, attrs = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(attrs)) {
    if (value == null || value === false) continue;
    if (key === "class") node.className = value;
    else if (key === "value") node.value = value;
    else if (key.startsWith("on")) node.addEventListener(key.slice(2), value);
    else node.setAttribute(key, value === true ? "" : value);
  }
  for (const child of children.flat()) {
    if (child == null || child === false) continue;
    node.append(child instanceof Node ? child : document.createTextNode(String(child)));
  }
  return node;
}

async function api(path, options = {}) {
  const res = await fetch(API + path, { headers: { "Content-Type": "application/json" }, ...options });
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const body = await res.json();
      detail = typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail);
    } catch { /* không có nội dung JSON */ }
    throw new Error(`${res.status}: ${detail}`);
  }
  return res.status === 204 ? null : res.json();
}

function showError(message) { errorBox.textContent = message; errorBox.hidden = false; }
function clearError() { errorBox.textContent = ""; errorBox.hidden = true; }
function setBusy(message) { app.replaceChildren(el("p", { class: "busy" }, message)); }
function renderMessage(text) {
  app.replaceChildren(el("p", {}, text), el("a", { href: "#/", class: "button" }, "Tìm kiếm mới"));
}

/* ---------- Màn 1: nhập JD ---------- */

function renderHome(error = "", text = "") {
  clearError();
  if (error) showError(error);
  const textarea = el("textarea", { rows: 14, placeholder: "Dán nội dung JD vào đây…", value: text });

  async function start() {
    const jd = textarea.value.trim();
    if (jd.length < 20) return renderHome("JD cần có ít nhất 20 ký tự.", textarea.value);
    setBusy("Đang phân tích JD (có thể mất vài giây)…");
    try {
      const view = await api("/searches", { method: "POST", body: JSON.stringify({ text: jd }) });
      location.hash = `#/s/${view.search_id}`;
    } catch (e) {
      renderHome(e.message, jd);
    }
  }

  app.replaceChildren(
    el("h1", {}, "Tìm ứng viên từ JD"),
    el("p", { class: "muted" }, "Dán JD, kiểm tra các yêu cầu AI trích xuất, rồi xem danh sách ứng viên kèm bằng chứng."),
    textarea,
    el("div", { class: "actions" }, el("button", { class: "primary", onclick: start }, "Phân tích JD")),
  );
}

/* ---------- Màn 2: xác nhận yêu cầu ---------- */

function field(label, input) {
  return el("label", { class: "field" }, el("span", {}, label), input);
}

function reqRow(req, onDelete) {
  return el("div", { class: "req-row" },
    el("select", { onchange: (e) => { req.kind = e.target.value; } },
      ...Object.entries(KIND_LABEL).map(([value, label]) =>
        el("option", { value, selected: value === req.kind }, label))),
    el("input", { type: "text", value: req.skill, oninput: (e) => { req.skill = e.target.value; } }),
    el("small", { class: "evidence" }, req.evidence ? `Trích từ JD: “${req.evidence}”` : "Do bạn thêm"),
    el("button", { class: "ghost", title: "Xoá yêu cầu", onclick: onDelete }, "✕"),
  );
}

function renderConfirm(view) {
  clearError();
  const ex = view.extraction;
  const reqs = (ex.requirements || []).map((r) => ({ ...r }));
  const title = el("input", { type: "text", value: ex.job_title ?? "" });
  const years = el("input", { type: "number", min: 0, max: 40, value: ex.min_years_experience ?? "" });
  const locations = el("input", { type: "text", value: (ex.locations || []).join(", ") });
  const domain = el("input", { type: "text", value: ex.domain ?? "" });
  const list = el("div", {});

  const drawReqs = () => list.replaceChildren(...reqs.map((r, i) =>
    reqRow(r, () => { reqs.splice(i, 1); drawReqs(); })));
  drawReqs();

  function collect() {
    const raw = years.value.trim();
    const minYears = raw === "" ? null : Number.parseInt(raw, 10);
    if (minYears !== null && Number.isNaN(minYears)) throw new Error("Số năm kinh nghiệm phải là số nguyên.");
    return {
      job_title: title.value.trim() || null,
      min_years_experience: minYears,
      locations: locations.value.split(",").map((s) => s.trim()).filter(Boolean),
      domain: domain.value.trim() || null,
      requirements: reqs
        .map((r) => ({ skill: r.skill.trim(), kind: r.kind, evidence: r.evidence || "" }))
        .filter((r) => r.skill),
    };
  }

  const page = el("div", {},
    el("h1", {}, "Xác nhận yêu cầu"),
    el("p", { class: "muted" }, "AI đã đề xuất các yêu cầu dưới đây. Hãy sửa cho đúng ý bạn trước khi tìm ứng viên."),
    (view.unverified_evidence || []).length
      ? el("div", { class: "warn" },
          el("strong", {}, "Các câu trích dẫn sau không có nguyên văn trong JD, hãy kiểm tra kỹ:"),
          el("ul", {}, ...view.unverified_evidence.map((e) => el("li", {}, e))))
      : null,
    el("div", { class: "grid" },
      field("Chức danh", title), field("Số năm kinh nghiệm tối thiểu", years),
      field("Địa điểm (cách nhau bằng dấu phẩy)", locations), field("Lĩnh vực", domain)),
    el("h2", {}, "Yêu cầu"),
    list,
    el("button", { onclick: () => { reqs.push({ skill: "", kind: "must_have", evidence: "" }); drawReqs(); } },
      "+ Thêm yêu cầu"),
    el("div", { class: "actions" },
      el("button", { class: "primary", onclick: () => submit(true) }, "Xác nhận và tìm ứng viên"),
      el("button", { onclick: () => submit(false) }, "Huỷ")),
  );
  app.replaceChildren(page);

  async function submit(approve) {
    let body;
    try {
      body = approve ? { approve: true, extraction: collect() } : { approve: false };
    } catch (e) {
      return showError(e.message);
    }
    clearError();
    setBusy(approve ? "Đang truy xuất và chấm điểm ứng viên…" : "Đang huỷ…");
    try {
      const result = await api(`/searches/${state.searchId}/confirm`,
        { method: "POST", body: JSON.stringify(body) });
      if (result.status === "done") await renderResults(result);
      else renderMessage("Đã huỷ lượt tìm kiếm này.");
    } catch (e) {
      app.replaceChildren(page);   // giữ nguyên những gì người dùng đã sửa
      showError(e.message);
    }
  }
}

/* ---------- Màn 3: kết quả ---------- */

async function renderResults(view) {
  setBusy("Đang tải kết quả…");
  const [rows, decisions] = await Promise.all([
    api(`/jobs/${view.job_id}/ranking?limit=100`),
    api(`/jobs/${view.job_id}/decisions`),
  ]);
  Object.assign(state, { jobId: view.job_id, rows, decisions, filter: "all", expanded: new Set() });

  ui.summary = el("p", { class: "muted" });
  ui.tabs = el("div", { class: "tabs" });
  ui.tbody = el("tbody", {});
  app.replaceChildren(
    el("h1", {}, "Kết quả"),
    ui.summary,
    el("div", { class: "actions" }, el("button", { onclick: downloadShortlist }, "Tải CSV Shortlist")),
    ui.tabs,
    el("div", { class: "table-wrap" },
      el("table", {},
        el("thead", {}, el("tr", {},
          ...["#", "Ứng viên", "Điểm", "Tin cậy", "Cổng Must-have", "Cờ", "Quyết định"]
            .map((h) => el("th", {}, h)))),
        ui.tbody)),
  );
  refreshTable();
}

function counts() {
  const values = Object.values(state.decisions);
  const shortlisted = values.filter((v) => v === "shortlisted").length;
  const rejected = values.filter((v) => v === "rejected").length;
  return { all: state.rows.length, pending: state.rows.length - shortlisted - rejected, shortlisted, rejected };
}

function visibleRows() {
  return state.rows.filter((r) => {
    const d = state.decisions[r.candidate_id];
    if (state.filter === "shortlisted") return d === "shortlisted";
    if (state.filter === "rejected") return d === "rejected";
    if (state.filter === "pending") return !d;
    return true;
  });
}

function refreshTable() {
  const c = counts();
  ui.summary.textContent = `${c.all} ứng viên đã chấm. Điểm chỉ để tham khảo, quyết định cuối cùng là của bạn.`;
  ui.tabs.replaceChildren(...[
    ["all", "Tất cả"], ["pending", "Chưa xử lý"], ["shortlisted", "Shortlist"], ["rejected", "Đã loại"],
  ].map(([key, label]) =>
    el("button", { class: `tab ${state.filter === key ? "on" : ""}`,
      onclick: () => { state.filter = key; refreshTable(); } }, `${label} (${c[key]})`)));
  ui.tbody.replaceChildren(...visibleRows().flatMap(candidateRows));
}

function toggle(id) {
  if (state.expanded.has(id)) state.expanded.delete(id); else state.expanded.add(id);
  refreshTable();
}

function candidateRows(r) {
  const rank = state.rows.indexOf(r) + 1;
  const decision = state.decisions[r.candidate_id];
  const open = state.expanded.has(r.candidate_id);
  const total = r.total == null ? "n/a" : Number(r.total).toFixed(1);
  const rows = [el("tr", { class: `cand ${decision || ""}` },
    el("td", {}, rank),
    el("td", {},
      el("button", { class: "link", onclick: () => toggle(r.candidate_id) }, `${open ? "▾" : "▸"} ${r.full_name}`),
      el("div", { class: "sub" }, r.headline || "—")),
    el("td", { class: "num" }, total),
    el("td", { class: "num" }, `${Math.round(Number(r.coverage) * 100)}%`),
    el("td", {}, el("span", { class: `badge ${r.gate}` }, GATE_LABEL[r.gate])),
    el("td", { class: "num" }, (r.flags || []).length || ""),
    el("td", {}, decisionButtons(r)),
  )];
  if (open) rows.push(el("tr", { class: "detail" }, el("td", { colspan: 7 }, detailPanel(r))));
  return rows;
}

function detailPanel(r) {
  const box = el("div", {});
  for (const [key, label] of CRITERIA) {
    const c = (r.criteria || {})[key];
    if (!c) continue;
    box.append(el("div", { class: "crit" },
      el("div", { class: "crit-head" },
        el("strong", {}, label),
        el("span", { class: `badge ${c.status}` }, STATUS_LABEL[c.status]),
        c.score == null ? null : el("span", {}, `${Math.round(c.score)}/100`)),
      c.note ? el("div", { class: "note" }, c.note) : null,
      el("ul", {}, ...(c.evidence || []).map((line) => el("li", {}, line)))));
  }
  if ((r.flags || []).length) {
    box.append(el("div", { class: "flags" }, el("strong", {}, "Cờ cảnh báo"),
      el("ul", {}, ...r.flags.map((f) => el("li", {}, f)))));
  }
  return box;
}

function decisionButtons(r) {
  const current = state.decisions[r.candidate_id];
  const make = (value, label) => el("button", {
    class: `chip ${value} ${current === value ? "on" : ""}`,
    onclick: () => decide(r.candidate_id, current === value ? null : value),
  }, label);
  return el("div", { class: "chips" }, make("shortlisted", "Shortlist"), make("rejected", "Loại"));
}

async function decide(candidateId, value) {
  clearError();
  const path = `/jobs/${state.jobId}/decisions/${candidateId}`;
  try {
    if (value === null) {
      await api(path, { method: "DELETE" });
      delete state.decisions[candidateId];
    } else {
      await api(path, { method: "PUT", body: JSON.stringify({ decision: value }) });
      state.decisions[candidateId] = value;
    }
    refreshTable();
  } catch (e) {
    showError(e.message);
  }
}

/* ---------- Xuất CSV ---------- */

function csvCell(value) {
  let s = String(value ?? "");
  if (/^[=+\-@\t\r]/.test(s)) s = "'" + s;   // chặn "công thức" độc hại khi mở bằng Excel
  return `"${s.replaceAll('"', '""')}"`;
}

function downloadShortlist() {
  const picked = state.rows.filter((r) => state.decisions[r.candidate_id] === "shortlisted");
  if (!picked.length) return showError("Chưa có ứng viên nào được Shortlist.");
  const lines = [["Hạng", "Tên", "Chức danh", "Tổng điểm", "Độ tin cậy", "Cổng Must-have"].map(csvCell).join(",")];
  for (const r of picked) {
    lines.push([state.rows.indexOf(r) + 1, r.full_name, r.headline, r.total, r.coverage, r.gate]
      .map(csvCell).join(","));
  }
  const blob = new Blob(["\ufeff" + lines.join("\r\n")], { type: "text/csv;charset=utf-8" });
  const link = el("a", { href: URL.createObjectURL(blob), download: "shortlist.csv" });
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
}

/* ---------- Định tuyến theo địa chỉ ---------- */

async function route() {
  clearError();
  const match = location.hash.match(/^#\/s\/([0-9a-fA-F-]{36})$/);
  if (!match) return renderHome();
  state.searchId = match[1];
  setBusy("Đang tải…");
  try {
    const view = await api(`/searches/${state.searchId}`);
    if (view.status === "awaiting_confirmation") renderConfirm(view);
    else if (view.status === "done") await renderResults(view);
    else if (view.status === "cancelled") renderMessage("Lượt tìm kiếm này đã bị huỷ.");
    else renderMessage("Lượt tìm kiếm đang được xử lý, hãy tải lại trang sau ít giây.");
  } catch (e) {
    renderMessage(e.message.startsWith("404") ? "Không tìm thấy lượt tìm kiếm này." : `Lỗi: ${e.message}`);
  }
}

window.addEventListener("hashchange", route);
route();
```

Những điểm đáng dừng lại đọc:

- **Hàm `el()`** là nơi duy nhất tạo phần tử, và mọi văn bản đi qua `createTextNode`. Vì vậy một JD chứa `<img src=x onerror=alert(1)>` chỉ hiện ra như chữ chứ không chạy mã.
- **Trạng thái nằm ở server.** Tải lại trang gọi `GET /api/searches/{id}` và `GET /api/jobs/{id}/decisions`, nên không mất gì. Biến `state` ở trình duyệt chỉ là bộ nhớ đệm.
- **Khi xác nhận bị lỗi**, trang giữ nguyên `page` (các ô nhập vẫn còn giá trị bạn vừa sửa) thay vì dựng lại từ đầu.
- **`csvCell`** thêm dấu `'` trước các ký tự `= + - @`, vì Excel có thể thực thi một ô bắt đầu bằng `=` như một công thức (CSV injection). Dữ liệu ứng viên cũng là dữ liệu không đáng tin.
- **Điểm tổng được ghi kèm "chỉ để tham khảo"** trên màn hình. Đây là lựa chọn thiết kế có chủ đích: công cụ đề xuất, TA quyết định.

## Bước 3: Chạy và thử

Bật Postgres (và OpenSearch nếu muốn dùng vector search), đặt biến môi trường như Lab 2 và Lab 6, rồi chạy từ `backend/`:

```bash
docker compose up -d postgres
aws sso login --profile sourcia
export AWS_PROFILE=sourcia AWS_REGION=ap-southeast-1 BEDROCK_MODEL_ID=<ID của bạn>
export RETRIEVAL_MODE=all
uvicorn app.main:app --reload
```

Mở `http://localhost:8000/` trong trình duyệt. (Swagger vẫn ở `http://localhost:8000/docs`.)

### Danh sách kiểm tra thủ công

Làm lần lượt và đánh dấu:

| # | Thao tác | Kết quả mong đợi | Đạt |
|---|---|---|---|
| 1 | Bấm "Phân tích JD" khi ô trống | Báo lỗi "ít nhất 20 ký tự", không gọi API | [ ] |
| 2 | Dán JD 01, bấm "Phân tích JD" | Hiện "Đang phân tích…", rồi sang màn xác nhận; địa chỉ có dạng `#/s/<uuid>` | [ ] |
| 3 | Trên màn xác nhận, đổi một yêu cầu từ "Bắt buộc" sang "Ưu tiên", rút gọn một tên kỹ năng, thêm một yêu cầu mới | Các thay đổi hiện đúng; yêu cầu thêm có ghi "Do bạn thêm" | [ ] |
| 4 | Xoá hết số năm tối thiểu rồi xác nhận | Chạy được; tiêu chí Experience là "JD không yêu cầu" | [ ] |
| 5 | Bấm "Xác nhận" | Hiện bảng kết quả, hạng 1 có cổng "Đủ Must-have" | [ ] |
| 6 | Bấm vào tên Nguyễn Minh Anh | Mở rộng, thấy 5 tiêu chí kèm bằng chứng | [ ] |
| 7 | Mở Phạm Gia Huy (nếu có trong danh sách) | Mọi tiêu chí "chưa xác minh", điểm `n/a`, không có điểm 0 | [ ] |
| 8 | Bấm Shortlist cho 2 người, Loại cho 1 người | Hàng đổi màu, các tab cập nhật số lượng | [ ] |
| 9 | Bấm lại nút đang bật | Hoàn tác, trở về "Chưa xử lý" | [ ] |
| 10 | **Tải lại trang** (F5) | Vẫn ở bảng kết quả, quyết định còn nguyên | [ ] |
| 11 | Tải CSV Shortlist, mở bằng Excel/Numbers | Tiếng Việt hiển thị đúng, đủ người đã chọn | [ ] |
| 12 | Dán JD có chứa `<img src=x onerror=alert(1)>` và `<script>alert(1)</script>` | **Không** hiện hộp thoại; nội dung xuất hiện như chữ thường | [ ] |
| 13 | Mở cùng địa chỉ ở hai tab, xác nhận ở tab 1, rồi xác nhận ở tab 2 | Tab 2 báo lỗi 409 (đã xác nhận), không chạy lại | [ ] |
| 14 | Tắt Postgres (`docker compose stop postgres`) rồi bấm một nút | Hiện khung lỗi đỏ, trang không trắng xoá | [ ] |

Mở tab Network của trình duyệt (F12) và quan sát: các lời gọi nào được gửi, `POST /api/searches` mất bao lâu, `POST .../confirm` mất bao lâu?

## Bước 4: Viết test backend

`backend/tests/test_ui.py`:

```python
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_ui_is_served():
    r = client.get("/")
    assert r.status_code == 200
    assert "Sourcia" in r.text


def test_static_assets_are_served():
    assert client.get("/app.js").status_code == 200
    assert client.get("/styles.css").status_code == 200


def test_api_prefix_mirrors_root_routes():
    assert client.get("/health").status_code == 200
    assert client.get("/api/health").status_code == 200
```

`backend/tests/test_decisions.py`:

```python
from uuid import uuid4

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


def _new_job() -> str:
    return repo.save_job("JD thử nghiệm quyết định", ExtractionResult(extraction=JDExtraction()))


def _delete_job(job_id: str):
    with get_conn() as conn:
        conn.execute("DELETE FROM jobs WHERE id = %s", (job_id,))


def test_decision_roundtrip_via_api_prefix():
    job_id = _new_job()
    cand_id = str(repo.list_candidates(limit=1)[0]["id"])
    base = f"/api/jobs/{job_id}/decisions"
    try:
        assert client.put(f"{base}/{cand_id}", json={"decision": "shortlisted"}).status_code == 200
        assert client.get(base).json() == {cand_id: "shortlisted"}

        client.put(f"{base}/{cand_id}", json={"decision": "rejected"})   # đổi ý
        assert client.get(base).json() == {cand_id: "rejected"}

        assert client.delete(f"{base}/{cand_id}").status_code == 204
        assert client.get(base).json() == {}
        assert client.delete(f"{base}/{cand_id}").status_code == 204    # xoá lại vẫn ổn
    finally:
        _delete_job(job_id)


def test_decision_for_unknown_candidate_is_404():
    job_id = _new_job()
    try:
        r = client.put(f"/jobs/{job_id}/decisions/{uuid4()}", json={"decision": "shortlisted"})
        assert r.status_code == 404
    finally:
        _delete_job(job_id)


def test_invalid_decision_is_rejected():
    job_id = _new_job()
    cand_id = str(repo.list_candidates(limit=1)[0]["id"])
    try:
        r = client.put(f"/jobs/{job_id}/decisions/{cand_id}", json={"decision": "hired"})
        assert r.status_code == 422
    finally:
        _delete_job(job_id)


def test_ranking_orders_passed_gate_first():
    job_id = _new_job()
    cands = repo.all_candidates_full()[:3]
    try:
        with get_conn() as conn:
            rows = [(job_id, str(cands[0]["id"]), 90.0, 1.0, "failed"),
                    (job_id, str(cands[1]["id"]), 40.0, 1.0, "passed"),
                    (job_id, str(cands[2]["id"]), None, 0.0, "unknown")]
            for job, cid, total, cov, gate in rows:
                conn.execute(
                    "INSERT INTO scores (job_id, candidate_id, total, coverage, gate, criteria) "
                    "VALUES (%s, %s, %s, %s, %s, '{}'::jsonb)", (job, cid, total, cov, gate))
        gates = [r["gate"] for r in repo.get_ranking(job_id)]
        assert gates == ["passed", "unknown", "failed"]
    finally:
        _delete_job(job_id)
```

Chạy:

```bash
cd backend
python -m pytest -v
```

Toàn bộ test từ Lab 1 đến Lab 7 phải pass (có thể `SKIPPED` test OpenSearch nếu đang tắt). Test cuối cùng là lưới an toàn cho lỗi lệch thứ tự ở Bước 1.1.

## Bước 5: Commit

```bash
cd ..
git checkout -b lab-07-ui
git add .
git commit -m "Lab 7: minimal UI, decisions API, /api prefix, ranking order fix"
```

---

## Bảo mật (đọc kỹ trước khi đưa lên Internet)

| Rủi ro | Hiện trạng | Cách xử lý sau này |
|---|---|---|
| **Không có đăng nhập** | Ai có địa chỉ cũng gọi được API, **mỗi lần gọi tốn tiền Bedrock** | Trước Lab 12: đăng nhập (ví dụ Cognito) hoặc tối thiểu chặn bằng xác thực cơ bản ở CloudFront/ALB; giới hạn tốc độ bằng WAF; dùng đặt chặn chi phí (AWS Budget) |
| **XSS** | Đã tránh nhờ `textContent`/`createTextNode` | Ở Lab 11 thêm header `Content-Security-Policy` ở CloudFront |
| **CSV injection** | Đã chặn các ký tự đầu `= + - @` | Giữ thói quen khi thêm tính năng xuất dữ liệu |
| **Dữ liệu cá nhân** | Dữ liệu ứng viên đang là dữ liệu giả | Khi dùng dữ liệu thật: cơ sở pháp lý, phân quyền, xoá/hết hạn dữ liệu, ghi log truy cập |
| **Không biết ai quyết định** | Bảng `decisions` chưa có cột người dùng | Thêm `user_id` khi có đăng nhập |

**Quy tắc đơn giản cho tới khi có đăng nhập:** chỉ chạy trên máy local (`localhost`), đừng mở cổng ra ngoài.

## Ghi chú về scale và kiến trúc (đọc để hiểu, chưa cần làm)

- **Giao diện là 3 file tĩnh**, nên ở Lab 11 chỉ cần upload lên S3 và đặt CloudFront phía trước. API ở `/api/*` được CloudFront chuyển về ALB, trình duyệt thấy một domain duy nhất nên không cần CORS.
- **Cache của file tĩnh:** không có bước build nên `app.js` không có tên băm. Khi sửa code, trình duyệt có thể giữ bản cũ. Ở Lab 11 hãy đặt thời gian cache ngắn cho 3 file này và dùng `invalidation` của CloudFront sau mỗi lần triển khai.
- **`POST /searches` và `/confirm` đang đồng bộ:** trình duyệt chờ vài giây. Khi dữ liệu và người dùng nhiều hơn, chuyển sang job bất đồng bộ và để giao diện hỏi trạng thái định kỳ (polling) hoặc nhận luồng sự kiện (SSE).
- **Phân trang:** giao diện đang lấy tối đa 100 dòng. Với hàng nghìn kết quả, cần phân trang phía server; thực tế TA hiếm khi đọc quá vài chục người đầu.
- **Thứ tự xếp hạng một nơi:** như đã nói ở Bước 1.1, nên lưu `rank` khi chấm để Python và SQL không phải lặp lại luật.

## Thử thách (tùy chọn)

1. **Khung chat tinh chỉnh:** thêm ô nhập "ưu tiên người từng làm fintech", "bỏ ứng viên số 3". Gợi ý: chuyển câu lệnh thành thay đổi có cấu trúc (đổi trọng số, thêm yêu cầu, thêm quyết định Loại) rồi gọi lại phần chấm điểm, **không để AI tự sửa điểm**.
2. **Sắp xếp theo cột** (bấm vào tiêu đề cột) mà vẫn giữ cổng Must-have làm nhóm.
3. **Ghi chú cho từng quyết định:** API đã nhận `note`, hãy thêm một ô nhập trong giao diện.
4. **Danh sách "hồ sơ chưa đủ dữ liệu":** hiển thị riêng những người không thể chấm (như Phạm Gia Huy), thay vì để họ lẫn trong bảng với điểm `n/a`.
5. **Kiểm tra truy cập bàn phím:** thử dùng toàn bộ giao diện chỉ bằng phím Tab và Enter, sửa chỗ nào không dùng được.

## Checklist hoàn thành Lab 7

- [ ] Đã sửa `get_ranking` (xếp theo cổng Must-have trước)
- [ ] Migration 004 đã chạy, bảng `decisions` tồn tại
- [ ] `main.py` có `router`, hai lần `include_router` và phần `mount` ở cuối file
- [ ] Mở `http://localhost:8000/` thấy trang, đi hết 3 màn hình
- [ ] Hoàn thành danh sách kiểm tra thủ công (14 mục), đặc biệt mục 10 (tải lại trang) và mục 12 (thử XSS)
- [ ] `python -m pytest -v` pass toàn bộ
- [ ] Đã commit trên nhánh `lab-07-ui`
- [ ] Đã tắt Postgres/OpenSearch khi không dùng

## Lỗi thường gặp

| Triệu chứng | Cách xử lý |
|---|---|
| Trang trắng, Console báo 404 cho `app.js` | Thư mục `frontend/` phải nằm ở gốc dự án, cùng cấp `backend/`; khởi động lại uvicorn. |
| `GET /` trả `{"detail":"Not Found"}` | Phần `mount` chưa có, hoặc `FRONTEND_DIR` sai đường dẫn. |
| Gọi `/api/...` ra 404 nhưng `/...` chạy được | `include_router(router, prefix="/api")` đặt **trước** các endpoint mới, hoặc thiếu. Phải ở cuối file. |
| Các endpoint mới không xuất hiện trong `/docs` | Bạn vẫn dùng `@app.` cho endpoint mới thay vì `@router.`, hoặc đặt `include_router` trước khi khai báo. |
| Test cũ báo 404 | Vẫn còn endpoint dùng `@app.` lẫn lộn với `@router.`. Tìm thay thế đồng loạt. |
| `ForeignKeyViolation` hiện thành lỗi 500 | Quên import `ForeignKeyViolation` từ `psycopg.errors` hoặc quên bắt lỗi trong endpoint PUT. |
| Bảng kết quả trống | Lượt tìm kiếm chưa ở trạng thái `done`, hoặc `scores` chưa có dữ liệu cho `job_id` này. Xem `GET /api/searches/{id}`. |
| Hạng trên giao diện khác với `try_score` | Chưa sửa `ORDER BY` của `get_ranking` (Bước 1.1). |
| Sửa `app.js` nhưng không thấy đổi | Trình duyệt giữ bản cũ. Tải lại cứng (Ctrl/Cmd + Shift + R) hoặc tắt cache trong tab Network. |
| CSV mở ra lỗi font | Mở bằng chức năng nhập dữ liệu và chọn UTF-8; file có dấu BOM để Excel nhận ra UTF-8. |

## Câu hỏi tự kiểm tra

1. Vì sao mọi văn bản hiển thị đều đi qua `createTextNode` thay vì `innerHTML`?
2. Vì sao địa chỉ có `search_id` và tải lại trang vẫn đúng trạng thái?
3. Vì sao API nằm dưới `/api` còn giao diện ở `/`, và điều đó giúp gì ở Lab 11?
4. Vì sao màn hình xác nhận yêu cầu nằm **trước** bước tìm kiếm thay vì cho sửa sau khi có kết quả?
5. Vì sao phải đặt cảnh báo về đăng nhập trước khi mở dự án ra Internet, nhất là với dự án gọi Bedrock?

*(Đáp án: 1. Dữ liệu từ JD và hồ sơ không đáng tin; `innerHTML` cho phép chèn mã chạy trong trình duyệt (XSS). 2. Trạng thái nằm ở server (checkpoint và bảng `decisions`), địa chỉ chỉ giữ `search_id`. 3. Cùng một domain nên không cần CORS; CloudFront chỉ cần định tuyến `/api/*` về ALB, phần còn lại về S3. 4. Sửa yêu cầu sớm chặn lỗi ngay từ đầu, rẻ hơn nhiều so với sửa kết quả sai ở cuối. 5. Không có đăng nhập thì ai cũng gọi được và mỗi lần gọi tốn tiền thật.)*

---

**Tiếp theo:** Lab 8, chuyển tool sang AWS Lambda. Từ lab này trở đi bắt đầu có tài nguyên AWS tính tiền, hãy đọc lại `cost-control-and-pause-guide.md` trước khi bắt đầu.