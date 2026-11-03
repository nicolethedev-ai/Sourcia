import re
from pathlib import Path

FRONTEND = Path(__file__).resolve().parents[2] / "frontend"


def _strip_js_comments(js: str) -> str:
    js = re.sub(r"/\*.*?\*/", "", js, flags=re.S)
    return re.sub(r"(?m)(^|\s)//[^\n]*", "", js)


def test_index_has_no_inline_scripts_styles_or_handlers():
    html = (FRONTEND / "index.html").read_text(encoding="utf-8")
    assert not re.search(r"<script(?![^>]*\bsrc=)[^>]*>", html, re.I), "script nội tuyến"
    assert "<style" not in html.lower(), "thẻ style nội tuyến"
    assert not re.search(r"\sstyle\s*=", html, re.I), "thuộc tính style nội tuyến"
    assert not re.search(r"\son[a-z]+\s*=", html, re.I), "trình xử lý sự kiện nội tuyến"


def test_app_js_avoids_csp_unsafe_apis():
    js = _strip_js_comments((FRONTEND / "app.js").read_text(encoding="utf-8"))
    unsafe = [r"\binnerHTML\b", r"\bouterHTML\b", r"\binsertAdjacentHTML\b", r"\beval\s*\(",
              r"new\s+Function\s*\(", r"document\.write\s*\(", r"\.style\b",
              r"""setAttribute\(\s*["']style["']"""]
    for pattern in unsafe:
        assert not re.search(pattern, js), f"app.js dùng API không an toàn với CSP: {pattern}"