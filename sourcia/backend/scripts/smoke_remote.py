import os
import base64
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
AUTH = os.environ.get("SMOKE_AUTH")   # dạng user:mật_khẩu

def call(base, method, path, body=None, timeout=120):
    data = json.dumps(body).encode("utf-8") if body is not None else None
    headers = {"Content-Type": "application/json"}
    if AUTH:
        headers["Authorization"] = "Basic " + base64.b64encode(AUTH.encode("utf-8")).decode("ascii")
    request = urllib.request.Request(base + path, data=data, method=method, headers=headers)
    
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
    parser.add_argument("--prefix", default="", help="Tiền tố API, ví dụ /api khi đi qua CloudFront")
    
    args = parser.parse_args()
    base = args.base_url.rstrip("/") + args.prefix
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