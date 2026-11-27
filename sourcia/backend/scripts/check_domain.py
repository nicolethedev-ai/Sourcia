import argparse
import base64
import http.client
import os
import socket
import ssl
import sys
from datetime import datetime, timezone

REQUIRED_HEADERS = ["content-security-policy", "strict-transport-security",
                    "x-frame-options", "x-content-type-options", "referrer-policy"]
FAILURES: list[str] = []


def days_until(not_after: str, now: datetime | None = None) -> int:
    """Số ngày còn lại của chứng chỉ. not_after có dạng 'Jan  1 00:00:00 2030 GMT' (từ ssl.getpeercert())."""
    expires = datetime.fromtimestamp(ssl.cert_time_to_seconds(not_after), tz=timezone.utc)
    return (expires - (now or datetime.now(timezone.utc))).days


def missing_headers(headers) -> list[str]:
    present = {str(k).lower() for k in headers}
    return [h for h in REQUIRED_HEADERS if h not in present]


def host_matches(pattern: str, host: str) -> bool:
    pattern, host = pattern.lower(), host.lower()
    if pattern.startswith("*."):
        return host.count(".") == pattern.count(".") and host.endswith(pattern[1:])
    return pattern == host


def cert_covers(cert: dict, host: str) -> bool:
    return any(host_matches(value, host)
               for kind, value in cert.get("subjectAltName", ()) if kind == "DNS")


def check(name: str, ok: bool, detail: str = "") -> bool:
    print(f"[{'PASS' if ok else 'FAIL'}] {name} {detail}")
    if not ok:
        FAILURES.append(name)
    return ok


def https_get(host: str, path: str, auth: str | None = None):
    conn = http.client.HTTPSConnection(host, 443, timeout=15, context=ssl.create_default_context())
    headers = {}
    if auth:
        headers["Authorization"] = "Basic " + base64.b64encode(auth.encode()).decode()
    conn.request("GET", path, headers=headers)
    response = conn.getresponse()
    response.read(200)
    return response.status, dict(response.getheaders())


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("host", help="Ví dụ: sourcia.nicolethedev.top")
    host = parser.parse_args().host
    auth = os.environ.get("CHECK_AUTH")        # dạng user:mật_khẩu (tùy chọn)

    try:
        addrs = {info[4][0] for info in socket.getaddrinfo(host, 443, proto=socket.IPPROTO_TCP)}
    except socket.gaierror as exc:
        check("DNS phân giải", False, f"({exc})")
        return 1
    check("DNS phân giải", bool(addrs), f"({len(addrs)} địa chỉ)")

    try:
        context = ssl.create_default_context()
        with socket.create_connection((host, 443), timeout=10) as sock:
            with context.wrap_socket(sock, server_hostname=host) as tls:
                cert, version = tls.getpeercert(), tls.version()
    except (ssl.SSLError, OSError) as exc:
        check("TLS hợp lệ (chuỗi tin cậy + tên khớp)", False, f"({exc})")
        return 1
    check("TLS hợp lệ (chuỗi tin cậy + tên khớp)", True, f"({version})")
    check("Chứng chỉ phủ tên miền", cert_covers(cert, host))
    left = days_until(cert["notAfter"])
    check("Chứng chỉ còn hạn trên 14 ngày", left > 14, f"({left} ngày)")

    conn = http.client.HTTPConnection(host, 80, timeout=10)
    conn.request("GET", "/")
    response = conn.getresponse()
    location = response.getheader("Location", "")
    check("HTTP chuyển hướng sang HTTPS", response.status in (301, 302, 307, 308)
          and location.startswith("https://"), f"(HTTP {response.status} → {location})")

    status, _ = https_get(host, "/")
    check("Giao diện chưa đăng nhập bị chặn (401)", status == 401, f"(HTTP {status})")
    status, _ = https_get(host, "/api/health")
    check("API chưa đăng nhập bị chặn (401)", status == 401, f"(HTTP {status})")

    if auth:
        status, headers = https_get(host, "/", auth)
        check("Giao diện có đăng nhập (200)", status == 200, f"(HTTP {status})")
        check("Có đủ tiêu đề bảo mật", not missing_headers(headers),
              f"(thiếu: {missing_headers(headers)})" if missing_headers(headers) else "")
        status, _ = https_get(host, "/api/health", auth)
        check("API có đăng nhập (200)", status == 200, f"(HTTP {status})")
    else:
        print("(Bỏ qua kiểm tra có đăng nhập: chưa đặt biến CHECK_AUTH=user:mật_khẩu)")

    print("\nKẾT QUẢ:", "TẤT CẢ PASS" if not FAILURES else f"{len(FAILURES)} MỤC LỖI: {FAILURES}")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())