# Lab 12: Tên miền riêng (Route 53 và ACM)

**Dự án:** Sourcia
**Thời gian:** khoảng 3-4 giờ (có nhiều chỗ phải chờ: DNS lan truyền, ACM xác thực, CloudFront triển khai)
**Kết quả:** mở `https://sourcia.nicolethedev.top` thấy ứng dụng, với chứng chỉ HTTPS hợp lệ, và đoạn CloudFront → ALB cũng được mã hóa. Nỗi đau "ALB đổi địa chỉ làm CloudFront phải cập nhật" ở Lab 11 biến mất.

## Trước khi làm: hai điều cần biết

1. **Nếu `POST /searches` vẫn lỗi 500 từ Lab 11**, hãy sửa trước (đọc log container như mình đã hướng dẫn). Lab này làm được phần DNS và chứng chỉ độc lập với lỗi đó, nhưng bước kiểm tra cuối (`smoke_remote`) vẫn sẽ đỏ ở `POST /searches`. Đừng để ALB chạy trong lúc gỡ lỗi quá lâu.
2. **Mình chưa biết tên miền `nicolethedev.top` đang được quản lý ở đâu** (Bước 1 sẽ giúp bạn tự kiểm tra). Lab được viết để chạy đúng cho cả ba trường hợp: DNS ở Route 53, ở nhà đăng ký/nhà cung cấp khác, hay ở Cloudflare.

## Chi phí

| Thành phần | Nhãn | Ghi chú |
|---|---|---|
| **Route 53 hosted zone** (vùng `sourcia.nicolethedev.top`) | **[TỐN TIỀN NHẸ]** nhưng **cố định hằng tháng** | Khoảng vài chục cent mỗi tháng cho mỗi vùng, tính dù không có ai truy cập. Chỉ hết khi xóa vùng. Giá cụ thể: xem trang Pricing. |
| Truy vấn DNS | **[TỐN TIỀN NHẸ]** | Truy vấn tới bản ghi **alias** trỏ vào tài nguyên AWS (CloudFront, ALB) thường miễn phí. |
| **Chứng chỉ ACM công khai** (2 cái) | **[MIỄN PHÍ]** | Gia hạn tự động miễn là bản ghi xác thực còn trong DNS. |
| Tên miền `nicolethedev.top` | Ngoài phạm vi | Bạn đã có, lab không đăng ký tên miền mới. |
| ALB + task | **[TỐN TIỀN THEO GIỜ]** | Như Lab 9-11. Vẫn `down.sh` cuối buổi. |
| CloudFront, S3, SSM | **[TỐN TIỀN NHẸ]** | Như Lab 11. |
| Aurora | Như Lab 10 | |

**Điều quan trọng:** các bước 1-4 (vùng DNS, ủy quyền, chứng chỉ) **không cần ALB chạy**, nên gần như không tốn tiền theo giờ. Chỉ bật ALB (`up.sh`) khi tới Bước 5.

> **Quy ước chi phí:** **[MIỄN PHÍ]** / **[TỐN TIỀN NHẸ]** / **[TỐN TIỀN THEO GIỜ]**. Chi tiết xem `cost-control-and-pause-guide.md`.

## Vì sao thiết kế như vậy

| Quyết định | Lý do |
|---|---|
| **Tạo vùng DNS riêng cho `sourcia.nicolethedev.top` và ủy quyền (delegate) từ tên miền cha** | Bạn không phải chuyển cả `nicolethedev.top` sang Route 53. Các subdomain khác (ví dụ `aivi`) không bị đụng tới. |
| **Hai chứng chỉ ACM** | Một ở **us-east-1** cho CloudFront (bắt buộc ở vùng này), một ở **region của ALB** cho tên `api-origin...`. |
| **Xác thực chứng chỉ bằng DNS** | Tự động, cho phép gia hạn tự động; không cần email. |
| **Tên cố định `api-origin.sourcia.nicolethedev.top` trỏ vào ALB** | CloudFront chỉ biết **tên**, không biết địa chỉ ALB thật. ALB tạo lại thì chỉ cần cập nhật bản ghi DNS (khoảng một phút), không phải sửa và chờ CloudFront. |
| **CloudFront → ALB qua HTTPS** | Tiêu đề bí mật `X-Origin-Verify` và dữ liệu không còn đi qua Internet dạng chữ rõ. Điểm yếu mình đã nêu ở Lab 11 được xử lý. |
| **Xóa bản ghi `api-origin` khi `down.sh`** | Không để bản ghi trỏ vào tài nguyên không còn tồn tại. |

## Khái niệm cần biết

| Thuật ngữ | Hiểu đơn giản |
|---|---|
| **DNS** | "Danh bạ" biến tên thành địa chỉ. |
| **Hosted zone** | Nơi chứa mọi bản ghi DNS của một tên miền trên Route 53. |
| **Ủy quyền (delegation)** | Bản ghi **NS** ở tên miền cha nói "mọi thứ dưới `sourcia` do các máy chủ này trả lời". |
| **Bản ghi alias** | Bản ghi đặc biệt của Route 53 trỏ thẳng vào tài nguyên AWS (CloudFront, ALB), dùng được cả ở tên "gốc" của vùng. |
| **ACM** | Dịch vụ cấp và gia hạn chứng chỉ HTTPS miễn phí cho dịch vụ AWS. |
| **Xác thực DNS** | ACM yêu cầu bạn thêm một bản ghi CNAME đặc biệt để chứng minh bạn sở hữu tên miền. |
| **SNI** | Cơ chế cho phép một địa chỉ phục vụ nhiều chứng chỉ theo tên mà trình duyệt yêu cầu. |

## Kiến trúc sau lab này

```
Trình duyệt ──► sourcia.nicolethedev.top
                     │  DNS: bản ghi alias (A/AAAA) trong vùng Route 53
                     ▼
                CloudFront  (chứng chỉ ACM ở us-east-1; mật khẩu; tiêu đề bảo mật)
                     │
                     ├─ /*     ──OAC──► S3 (giao diện)
                     │
                     └─ /api/* ──HTTPS + X-Origin-Verify──► api-origin.sourcia.nicolethedev.top
                                                              │  DNS: alias (do up.sh tạo, down.sh xóa)
                                                              ▼
                                                       ALB :443 (chứng chỉ ACM ở region của ALB)
                                                              ▼
                                                       ECS ──► Aurora / Bedrock
```

---

## Bước 0: Điều kiện trước

- Lab 11 đã chạy được (hoặc ít nhất bạn đã làm xong `edge-setup.sh` và `edge-sync.sh` để có distribution).
- `./infra/lab9/status.sh` không còn ALB (nếu có, `down.sh` trước; `up.sh` bản mới sẽ tạo ALB có HTTPS).
- Biến môi trường như các lab trước: `AWS_PROFILE`, `AWS_REGION`, `BEDROCK_MODEL_ID`, `LAMBDA_REGION`; `aws sso login --profile sourcia` nếu cần.
- **Bạn có quyền chỉnh DNS của `nicolethedev.top`** (ở Route 53 hoặc nơi đang quản lý nó).
- Máy có lệnh `dig` (có sẵn trên macOS; Linux: gói `dnsutils`).

## Bước 1: Xác định DNS của bạn đang ở đâu

```bash
dig +short NS nicolethedev.top
```

| Kết quả có dạng | Nghĩa là | Cách làm ở Bước 3 |
|---|---|---|
| `ns-123.awsdns-45.org.` ... | Đang ở **Route 53** (có thể ở tài khoản này hoặc tài khoản khác) | Thêm bản ghi NS vào vùng `nicolethedev.top` |
| `xxx.ns.cloudflare.com.` | Ở **Cloudflare** | Thêm bản ghi NS ở Cloudflare (chế độ "DNS only") |
| `ns1.<nhà đăng ký>.com`, `dns1.registrar-servers.com` (Namecheap), `ns*.domaincontrol.com` (GoDaddy)... | Ở **nhà đăng ký/nhà cung cấp khác** | Thêm bản ghi NS ở trang quản lý DNS của họ |

Ghi lại kết quả vào `docs/aws-resources.md` để lần sau không phải tìm lại.

**Kiểm tra trước khi tạo gì:** nhìn danh sách bản ghi hiện có của `nicolethedev.top`. Nếu **đã có** một bản ghi (A, CNAME...) tên `sourcia`, bạn phải xóa nó trước, vì một tên không thể vừa có NS vừa có bản ghi khác. Các bản ghi tên khác (như `aivi`) thì **giữ nguyên**.

## Bước 2: Viết mã và script

### 2.1 Công cụ kiểm tra tên miền (có test offline)

`backend/scripts/check_domain.py` kiểm tra DNS, chứng chỉ, chuyển hướng HTTP→HTTPS, mật khẩu và tiêu đề bảo mật từ bên ngoài, giống như một người dùng thật. Phần hàm thuần được test offline.

```python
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
```

`backend/tests/test_check_domain.py`:

```python
from datetime import datetime, timezone

from scripts.check_domain import cert_covers, days_until, host_matches, missing_headers


def test_days_until():
    now = datetime(2029, 12, 1, tzinfo=timezone.utc)
    assert days_until("Jan  1 00:00:00 2030 GMT", now) == 31


def test_missing_headers_is_case_insensitive():
    full = {"Content-Security-Policy": "x", "Strict-Transport-Security": "x",
            "X-Frame-Options": "x", "X-Content-Type-Options": "x", "Referrer-Policy": "x"}
    assert missing_headers(full) == []
    assert missing_headers({"content-security-policy": "x"}) == [
        "strict-transport-security", "x-frame-options", "x-content-type-options", "referrer-policy"]


def test_host_matching_rules():
    assert host_matches("sourcia.nicolethedev.top", "SOURCIA.nicolethedev.top")
    assert host_matches("*.nicolethedev.top", "a.nicolethedev.top")
    assert not host_matches("*.nicolethedev.top", "a.b.nicolethedev.top")
    assert not host_matches("*.nicolethedev.top", "nicolethedev.top")


def test_cert_covers_uses_san_entries():
    cert = {"subjectAltName": (("DNS", "sourcia.nicolethedev.top"),
                               ("DNS", "*.sourcia.nicolethedev.top"))}
    assert cert_covers(cert, "sourcia.nicolethedev.top")
    assert cert_covers(cert, "api-origin.sourcia.nicolethedev.top")
    assert not cert_covers(cert, "evil.example.com")
```

```bash
cd backend
python -m pytest -v
cd ..
```

Toàn bộ test từ Lab 1 đến Lab 12 phải pass.

### 2.2 Thêm vào `infra/lab9/common.sh` (cuối file)

```bash
# ---- Lab 12: tên miền ----
SITE_DOMAIN="${SITE_DOMAIN:-sourcia.nicolethedev.top}"
ORIGIN_DOMAIN="${ORIGIN_DOMAIN:-api-origin.$SITE_DOMAIN}"
CF_HOSTED_ZONE_ID=Z2FDTNDATAQYW2        # hằng số của CloudFront cho bản ghi alias

zone_id() {   # id của hosted zone $SITE_DOMAIN, hoặc rỗng nếu chưa có
  local id
  id="$(aws route53 list-hosted-zones-by-name --dns-name "$SITE_DOMAIN" \
    --query "HostedZones[?Name=='$SITE_DOMAIN.'].Id | [0]" --output text 2>/dev/null || true)"
  id="${id#/hostedzone/}"
  if [ "$id" = "None" ]; then id=""; fi
  echo "$id"
}

cert_arn() {  # cert_arn <region> <tên miền> → ARN, hoặc rỗng
  local id
  id="$(aws acm list-certificates --region "$1" --certificate-statuses PENDING_VALIDATION ISSUED \
    --query "CertificateSummaryList[?DomainName=='$2'].CertificateArn | [0]" --output text 2>/dev/null || true)"
  if [ "$id" = "None" ]; then id=""; fi
  echo "$id"
}
```

Nếu tên miền của bạn khác, đặt `export SITE_DOMAIN=<tên miền con của bạn>` trước khi chạy bất kỳ script nào.

```bash
mkdir -p infra/lab12
```

### 2.3 `infra/lab12/dns-setup.sh`: tạo vùng DNS

```bash
#!/usr/bin/env bash
# Tạo hosted zone riêng cho $SITE_DOMAIN và in ra 4 name server cần ủy quyền. Chạy lại an toàn.
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/../lab9/common.sh"

ZONE="$(zone_id)"
if [ -z "$ZONE" ]; then
  echo ">> Tạo hosted zone $SITE_DOMAIN (phí cố định hằng tháng bắt đầu từ đây)"
  ZONE="$(aws route53 create-hosted-zone --name "$SITE_DOMAIN" \
    --caller-reference "sourcia-$(date +%s)" \
    --hosted-zone-config Comment=sourcia-subdomain,PrivateZone=false \
    --query 'HostedZone.Id' --output text)"
  ZONE="${ZONE#/hostedzone/}"
  aws route53 change-tags-for-resource --resource-type hostedzone --resource-id "$ZONE" \
    --add-tags Key=Project,Value=sourcia
fi

echo
echo "Hosted zone: $ZONE"
echo "Các name server của vùng (cần ủy quyền ở tên miền cha):"
aws route53 get-hosted-zone --id "$ZONE" --query 'DelegationSet.NameServers' --output text | tr '\t' '\n'
echo
echo "Việc cần làm tiếp: thêm bản ghi NS tên 'sourcia' (trong tên miền ${SITE_DOMAIN#*.}) trỏ tới 4 name server trên."
echo "Sau đó chạy ./infra/lab12/dns-check.sh"
```

### 2.4 `infra/lab12/dns-check.sh`: kiểm tra việc ủy quyền

```bash
#!/usr/bin/env bash
# Kiểm tra bản ghi NS của $SITE_DOMAIN (hỏi bộ phân giải công khai 1.1.1.1) có khớp với Route 53 không.
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/../lab9/common.sh"

ZONE="$(zone_id)"
[ -n "$ZONE" ] || { echo "!! Chưa có hosted zone. Chạy dns-setup.sh."; exit 1; }
command -v dig >/dev/null || { echo "!! Cần lệnh dig (macOS có sẵn; Linux: gói dnsutils)."; exit 1; }

EXPECTED="$(aws route53 get-hosted-zone --id "$ZONE" --query 'DelegationSet.NameServers' --output text \
  | tr '\t' '\n' | sed 's/\.$//' | tr 'A-Z' 'a-z' | sort)"
ACTUAL="$(dig +short NS "$SITE_DOMAIN" @1.1.1.1 | sed 's/\.$//' | tr 'A-Z' 'a-z' | sort)"

if [ -z "$ACTUAL" ]; then
  echo "CHƯA ỦY QUYỀN: bộ phân giải công khai chưa thấy bản ghi NS của $SITE_DOMAIN."
  echo "Cần có:"; echo "$EXPECTED"
  exit 1
fi
if [ "$EXPECTED" = "$ACTUAL" ]; then
  echo "OK: $SITE_DOMAIN đã được ủy quyền đúng cho Route 53."
else
  echo "SAI: name server đang thấy khác với Route 53."
  echo "--- Cần có:"; echo "$EXPECTED"
  echo "--- Đang thấy:"; echo "$ACTUAL"
  exit 1
fi
```

### 2.5 `infra/lab12/certs.sh`: xin hai chứng chỉ ACM

```bash
#!/usr/bin/env bash
# Xin 2 chứng chỉ ACM bằng xác thực DNS:
#   - $SITE_DOMAIN   ở us-east-1 (bắt buộc cho CloudFront)
#   - $ORIGIN_DOMAIN ở region của ALB ($AWS_REGION)
# Cần ủy quyền DNS đã xong (dns-check.sh), nếu không ACM sẽ treo ở PENDING_VALIDATION.
set -euo pipefail
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$DIR/../lab9/common.sh"

ZONE="$(zone_id)"
[ -n "$ZONE" ] || { echo "!! Chưa có hosted zone."; exit 1; }
"$DIR/dns-check.sh" || { echo "!! Ủy quyền DNS chưa xong; chưa thể xác thực chứng chỉ."; exit 1; }

ensure_cert() {   # ensure_cert <region> <tên miền>
  local region="$1" domain="$2" arn status name type value
  arn="$(cert_arn "$region" "$domain")"
  if [ -z "$arn" ]; then
    echo ">> Xin chứng chỉ cho $domain ở $region"
    arn="$(aws acm request-certificate --region "$region" --domain-name "$domain" \
      --validation-method DNS --tags Key=Project,Value=sourcia \
      --query CertificateArn --output text)"
  fi
  status="$(aws acm describe-certificate --region "$region" --certificate-arn "$arn" \
    --query Certificate.Status --output text)"
  if [ "$status" != "ISSUED" ]; then
    name="None"
    for _ in $(seq 1 12); do       # đợi ACM sinh bản ghi xác thực
      name="$(aws acm describe-certificate --region "$region" --certificate-arn "$arn" \
        --query 'Certificate.DomainValidationOptions[0].ResourceRecord.Name' --output text)"
      [ "$name" != "None" ] && break
      sleep 5
    done
    [ "$name" != "None" ] || { echo "!! ACM chưa trả bản ghi xác thực cho $domain"; exit 1; }
    type="$(aws acm describe-certificate --region "$region" --certificate-arn "$arn" \
      --query 'Certificate.DomainValidationOptions[0].ResourceRecord.Type' --output text)"
    value="$(aws acm describe-certificate --region "$region" --certificate-arn "$arn" \
      --query 'Certificate.DomainValidationOptions[0].ResourceRecord.Value' --output text)"
    cat > /tmp/sourcia-validation.json <<EOF
{"Changes":[{"Action":"UPSERT","ResourceRecordSet":{"Name":"$name","Type":"$type","TTL":300,"ResourceRecords":[{"Value":"$value"}]}}]}
EOF
    aws route53 change-resource-record-sets --hosted-zone-id "$ZONE" \
      --change-batch file:///tmp/sourcia-validation.json >/dev/null
    echo ">> Đợi ACM xác thực $domain (thường vài phút)..."
    aws acm wait certificate-validated --region "$region" --certificate-arn "$arn"
  fi
  echo "OK: $domain ($region) → $arn"
}

ensure_cert us-east-1 "$SITE_DOMAIN"
ensure_cert "$AWS_REGION" "$ORIGIN_DOMAIN"
echo
echo "LƯU Ý: đừng xóa các bản ghi CNAME bắt đầu bằng '_' trong vùng DNS. ACM cần chúng để GIA HẠN chứng chỉ tự động."
```

### 2.6 `infra/lab12/dns-alias.sh`: bản ghi tên cố định cho ALB

```bash
#!/usr/bin/env bash
# Dùng: dns-alias.sh upsert | delete
#   upsert: trỏ $ORIGIN_DOMAIN vào ALB hiện tại (up.sh gọi sau khi tạo ALB)
#   delete: xóa bản ghi (down.sh gọi trước khi xóa ALB)
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/../lab9/common.sh"

ACTION="${1:?Cách dùng: dns-alias.sh upsert|delete}"
ZONE="$(zone_id)"
[ -n "$ZONE" ] || { echo "!! Chưa có hosted zone. Chạy dns-setup.sh."; exit 1; }

case "$ACTION" in
  upsert)
    read -r ALB_DNS ALB_ZONE <<< "$(aws elbv2 describe-load-balancers --names "$ALB_NAME" \
      --query 'LoadBalancers[0].[DNSName,CanonicalHostedZoneId]' --output text)"
    cat > /tmp/sourcia-origin-alias.json <<EOF
{"Changes":[{"Action":"UPSERT","ResourceRecordSet":{"Name":"$ORIGIN_DOMAIN","Type":"A",
  "AliasTarget":{"HostedZoneId":"$ALB_ZONE","DNSName":"$ALB_DNS","EvaluateTargetHealth":false}}}]}
EOF
    CHANGE="$(aws route53 change-resource-record-sets --hosted-zone-id "$ZONE" \
      --change-batch file:///tmp/sourcia-origin-alias.json --query ChangeInfo.Id --output text)"
    aws route53 wait resource-record-sets-changed --id "$CHANGE"
    echo "Bản ghi $ORIGIN_DOMAIN → $ALB_DNS"
    ;;
  delete)
    RECORD="$(aws route53 list-resource-record-sets --hosted-zone-id "$ZONE" \
      --query "ResourceRecordSets[?Name=='$ORIGIN_DOMAIN.' && Type=='A'] | [0]" --output json)"
    if [ -z "$RECORD" ] || [ "$RECORD" = "null" ]; then echo "Không có bản ghi để xóa."; exit 0; fi
    python3 -c 'import json,sys; print(json.dumps({"Changes":[{"Action":"DELETE","ResourceRecordSet":json.loads(sys.argv[1])}]}))' \
      "$RECORD" > /tmp/sourcia-origin-delete.json
    aws route53 change-resource-record-sets --hosted-zone-id "$ZONE" \
      --change-batch file:///tmp/sourcia-origin-delete.json >/dev/null
    echo "Đã xóa bản ghi $ORIGIN_DOMAIN."
    ;;
  *) echo "Hành động không hợp lệ: $ACTION"; exit 1 ;;
esac
```

### 2.7 `infra/lab12/edge-domain.sh`: cho CloudFront dùng tên miền và nguồn HTTPS

```bash
#!/usr/bin/env bash
# Đưa distribution về trạng thái mong muốn: tên miền riêng, chứng chỉ, nguồn API qua HTTPS bằng tên cố định.
# Chạy lại an toàn (không đổi gì thì không triển khai lại). CloudFront cần 5-15 phút khi có thay đổi.
set -euo pipefail
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$DIR/../lab9/common.sh"

DIST="$(dist_id)"
[ -n "$DIST" ] || { echo "!! Chưa có distribution. Hãy làm Lab 11 (edge-sync.sh) trước."; exit 1; }
ZONE="$(zone_id)"
[ -n "$ZONE" ] || { echo "!! Chưa có hosted zone."; exit 1; }
TOKEN="$(origin_token)"

CF_CERT="$(cert_arn us-east-1 "$SITE_DOMAIN")"
[ -n "$CF_CERT" ] || { echo "!! Chưa có chứng chỉ cho $SITE_DOMAIN. Chạy certs.sh."; exit 1; }
STATUS="$(aws acm describe-certificate --region us-east-1 --certificate-arn "$CF_CERT" \
  --query Certificate.Status --output text)"
[ "$STATUS" = "ISSUED" ] || { echo "!! Chứng chỉ chưa ISSUED (đang $STATUS)."; exit 1; }

aws cloudfront get-distribution-config --id "$DIST" > /tmp/sourcia-cf-get.json
ETAG="$(python3 -c "import json;print(json.load(open('/tmp/sourcia-cf-get.json'))['ETag'])")"

CHANGED="$(python3 - "$SITE_DOMAIN" "$ORIGIN_DOMAIN" "$CF_CERT" "$TOKEN" <<'PY'
import json, sys
site, origin_domain, cert, token = sys.argv[1:5]
cfg = json.load(open('/tmp/sourcia-cf-get.json'))['DistributionConfig']
before = json.dumps(cfg, sort_keys=True)
cfg['Aliases'] = {'Quantity': 1, 'Items': [site]}
cfg['ViewerCertificate'] = {
    'ACMCertificateArn': cert, 'SSLSupportMethod': 'sni-only',
    'MinimumProtocolVersion': 'TLSv1.2_2021', 'CloudFrontDefaultCertificate': False,
}
for origin in cfg['Origins']['Items']:
    if origin['Id'] == 'alb-api':
        origin['DomainName'] = origin_domain
        origin['CustomOriginConfig']['OriginProtocolPolicy'] = 'https-only'
        origin['CustomHeaders']['Items'][0]['HeaderValue'] = token
after = json.dumps(cfg, sort_keys=True)
json.dump(cfg, open('/tmp/sourcia-cf-new.json', 'w'))
print('yes' if before != after else 'no')
PY
)"

if [ "$CHANGED" = "yes" ]; then
  echo ">> Cập nhật distribution (tên miền, chứng chỉ, nguồn HTTPS)"
  aws cloudfront update-distribution --id "$DIST" --if-match "$ETAG" \
    --distribution-config file:///tmp/sourcia-cf-new.json >/dev/null
  echo ">> Đợi CloudFront triển khai (5-15 phút)..."
  aws cloudfront wait distribution-deployed --id "$DIST"
else
  echo ">> Distribution đã đúng cấu hình."
fi

CF_DOMAIN="$(aws cloudfront get-distribution --id "$DIST" --query 'Distribution.DomainName' --output text)"
cat > /tmp/sourcia-site-alias.json <<EOF
{"Changes":[
 {"Action":"UPSERT","ResourceRecordSet":{"Name":"$SITE_DOMAIN","Type":"A",
   "AliasTarget":{"HostedZoneId":"$CF_HOSTED_ZONE_ID","DNSName":"$CF_DOMAIN","EvaluateTargetHealth":false}}},
 {"Action":"UPSERT","ResourceRecordSet":{"Name":"$SITE_DOMAIN","Type":"AAAA",
   "AliasTarget":{"HostedZoneId":"$CF_HOSTED_ZONE_ID","DNSName":"$CF_DOMAIN","EvaluateTargetHealth":false}}}
]}
EOF
CHANGE="$(aws route53 change-resource-record-sets --hosted-zone-id "$ZONE" \
  --change-batch file:///tmp/sourcia-site-alias.json --query ChangeInfo.Id --output text)"
aws route53 wait resource-record-sets-changed --id "$CHANGE"

echo
echo "Xong: https://$SITE_DOMAIN/"
```

### 2.8 `infra/lab12/dns-destroy.sh`: xóa sạch (khi kết thúc dự án)

```bash
#!/usr/bin/env bash
# Xóa các bản ghi, hosted zone và chứng chỉ. Chạy SAU khi đã xóa distribution (edge-destroy.sh),
# vì chứng chỉ đang được distribution dùng thì không xóa được.
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/../lab9/common.sh"

read -r -p "Gõ 'xoa-dns' để xác nhận: " ANSWER
[ "$ANSWER" = "xoa-dns" ] || { echo "Đã hủy."; exit 1; }

ZONE="$(zone_id)"
if [ -n "$ZONE" ]; then
  aws route53 list-resource-record-sets --hosted-zone-id "$ZONE" --output json > /tmp/sourcia-rrsets.json
  python3 - <<'PY' > /tmp/sourcia-rrsets-delete.json
import json
records = json.load(open('/tmp/sourcia-rrsets.json'))['ResourceRecordSets']
changes = [{'Action': 'DELETE', 'ResourceRecordSet': r} for r in records if r['Type'] not in ('NS', 'SOA')]
print(json.dumps({'Changes': changes}))
PY
  if [ "$(python3 -c "import json;print(len(json.load(open('/tmp/sourcia-rrsets-delete.json'))['Changes']))")" != "0" ]; then
    aws route53 change-resource-record-sets --hosted-zone-id "$ZONE" \
      --change-batch file:///tmp/sourcia-rrsets-delete.json >/dev/null
  fi
  aws route53 delete-hosted-zone --id "$ZONE" >/dev/null
fi

for pair in "us-east-1 $SITE_DOMAIN" "$AWS_REGION $ORIGIN_DOMAIN"; do
  set -- $pair
  ARN="$(cert_arn "$1" "$2")"
  if [ -n "$ARN" ]; then aws acm delete-certificate --region "$1" --certificate-arn "$ARN" || true; fi
done
echo "Đã xóa. Nhớ xóa cả bản ghi NS 'sourcia' ở tên miền cha."
```

### 2.9 Sửa các script của Lab 9 và Lab 11

**`infra/lab11/alb-access.sh`:** ALB giờ nghe cổng 443. Đổi phần cấp quyền:

```bash
aws ec2 authorize-security-group-ingress --group-id "$ALB_SG" \
  --ip-permissions "IpProtocol=tcp,FromPort=443,ToPort=443,PrefixListIds=[{PrefixListId=$PL,Description=CloudFront}]" >/dev/null
echo "ALB chỉ nhận HTTPS:443 từ prefix list CloudFront ($PL)"
```

(Thay `FromPort=80,ToPort=80` bằng `FromPort=443,ToPort=443` và sửa dòng `echo` tương ứng.)

**`infra/lab9/up.sh`:** bốn thay đổi.

(a) Ngay sau khối kiểm tra `ORIGIN_TOKEN`, thêm:

```bash
ORIGIN_CERT="$(cert_arn "$AWS_REGION" "$ORIGIN_DOMAIN")"
if [ -z "$ORIGIN_CERT" ]; then
  echo "!! Chưa có chứng chỉ cho $ORIGIN_DOMAIN ở $AWS_REGION. Chạy ./infra/lab12/certs.sh trước."; exit 1
fi
```

(b) **Thay toàn bộ** khối từ dòng `LISTENER="$(aws elbv2 create-listener ...` đến lệnh `aws elbv2 modify-load-balancer-attributes ...` (khối bạn thêm ở Lab 11) bằng:

```bash
  LISTENER="$(aws elbv2 create-listener --load-balancer-arn "$ALB" --protocol HTTPS --port 443 \
    --certificates "CertificateArn=$ORIGIN_CERT" --ssl-policy ELBSecurityPolicy-TLS13-1-2-2021-06 \
    --default-actions 'Type=fixed-response,FixedResponseConfig={StatusCode=403,ContentType=text/plain,MessageBody=Forbidden}' \
    --query 'Listeners[0].ListenerArn' --output text)"
  aws elbv2 create-rule --listener-arn "$LISTENER" --priority 1 \
    --conditions "Field=http-header,HttpHeaderConfig={HttpHeaderName=X-Origin-Verify,Values=[$ORIGIN_TOKEN]}" \
    --actions "Type=forward,TargetGroupArn=$TG" >/dev/null
  aws elbv2 modify-load-balancer-attributes --load-balancer-arn "$ALB" \
    --attributes Key=idle_timeout.timeout_seconds,Value=120 >/dev/null
```

(c) **Thay** đoạn cuối file (khối `if [ -n "$(dist_id)" ]; then ... edge-sync.sh ... fi` mà Lab 11 thêm) bằng:

```bash
"$DIR/../lab12/dns-alias.sh" upsert
echo
echo "ALB sẵn sàng tại https://$ORIGIN_DOMAIN (chỉ CloudFront gọi được)."
echo "Trang web: https://$SITE_DOMAIN/"
```

Từ đây `up.sh` **không còn gọi `edge-sync.sh`**: CloudFront chỉ biết tên cố định, nên ALB tạo lại không cần chờ CloudFront triển khai.

(d) Trong `infra/lab9/down.sh`, **ngay trước** khối xóa ALB, thêm:

```bash
"$(dirname "${BASH_SOURCE[0]}")/../lab12/dns-alias.sh" delete || true
```

**`infra/lab9/status.sh`:** thêm trước dòng cuối "SẠCH khi...":

```bash
echo
echo "== Route 53 (vùng DNS tính phí cố định hằng tháng) =="
aws route53 list-hosted-zones --query "HostedZones[].[Name,Id,ResourceRecordSetCount]" --output table
echo "== Chứng chỉ ACM (miễn phí) =="
aws acm list-certificates --region us-east-1 --query "CertificateSummaryList[].[DomainName,Status]" --output table
aws acm list-certificates --query "CertificateSummaryList[].[DomainName,Status]" --output table
```

### 2.10 Kiểm tra cú pháp

```bash
chmod +x infra/lab12/*.sh
bash -n infra/lab9/*.sh infra/lab10/*.sh infra/lab11/*.sh infra/lab12/*.sh && echo "Cú pháp OK"
```

## Bước 3: Tạo vùng DNS và ủy quyền

```bash
./infra/lab12/dns-setup.sh
```

Script tạo hosted zone và in ra **4 name server**, dạng `ns-123.awsdns-45.org`. Ghi vào `docs/aws-resources.md` (phí cố định hằng tháng bắt đầu từ đây).

**Thêm bản ghi NS ở tên miền cha** theo kết quả Bước 1:

| Nơi quản lý DNS | Cách làm |
|---|---|
| **Cloudflare** | Vào DNS của `nicolethedev.top`, Add record: Type `NS`, Name `sourcia`, Value là name server thứ nhất. Lặp lại cho cả 4. Đảm bảo không bật proxy (bản ghi NS không dùng proxy). |
| **Nhà đăng ký khác** (Namecheap, GoDaddy, Google/Squarespace Domains...) | Tìm "Advanced DNS" hoặc "DNS records", thêm 4 bản ghi `NS`, Host/Name là `sourcia`, Value là từng name server. Một số nơi yêu cầu bỏ dấu chấm cuối, một số cho phép giữ. |
| **Route 53 (cùng tài khoản)** | Dùng lệnh ở dưới. |
| **Route 53 (tài khoản khác)** | Thêm bản ghi NS thủ công trong vùng `nicolethedev.top` ở tài khoản đó. |

**Nếu `nicolethedev.top` nằm ở Route 53 trong chính tài khoản này**, bạn có thể làm bằng lệnh (thay tên name server cho khớp):

```bash
PARENT=$(aws route53 list-hosted-zones-by-name --dns-name nicolethedev.top \
  --query "HostedZones[?Name=='nicolethedev.top.'].Id | [0]" --output text | sed 's|/hostedzone/||')
ZONE=$(source infra/lab9/common.sh; zone_id)
NS=$(aws route53 get-hosted-zone --id "$ZONE" --query 'DelegationSet.NameServers' --output json)
python3 - "$NS" <<'PY' > /tmp/sourcia-delegate.json
import json, sys
names = json.loads(sys.argv[1])
print(json.dumps({"Changes": [{"Action": "UPSERT", "ResourceRecordSet": {
    "Name": "sourcia.nicolethedev.top", "Type": "NS", "TTL": 300,
    "ResourceRecords": [{"Value": n} for n in names]}}]}))
PY
aws route53 change-resource-record-sets --hosted-zone-id "$PARENT" --change-batch file:///tmp/sourcia-delegate.json
```

**Kiểm tra ủy quyền** (lặp lại cho tới khi OK; thường vài phút, đôi khi lâu hơn tùy TTL ở nhà cung cấp):

```bash
./infra/lab12/dns-check.sh
```

Chỉ khi thấy `OK: ... đã được ủy quyền đúng cho Route 53` mới sang bước sau. Nếu chưa OK, xem bảng lỗi ở cuối lab.

## Bước 4: Xin chứng chỉ

```bash
time ./infra/lab12/certs.sh
```

Script xin hai chứng chỉ (một ở us-east-1 cho CloudFront, một ở region của ALB), tự thêm bản ghi CNAME xác thực vào vùng DNS, rồi đợi ACM xác nhận. Thường mất vài phút.

Kiểm tra:

```bash
aws acm list-certificates --region us-east-1 --query "CertificateSummaryList[].[DomainName,Status]" --output table
aws acm list-certificates --query "CertificateSummaryList[].[DomainName,Status]" --output table
```

Cả hai phải ở trạng thái `ISSUED`. **Không xóa** các bản ghi CNAME bắt đầu bằng `_` trong vùng DNS, nếu không chứng chỉ sẽ không gia hạn được.

## Bước 5: Bật ALB (HTTPS) và kiểm tra

> **Đặt báo thức.** Từ đây ALB và task tính tiền theo giờ.

```bash
./infra/lab9/up.sh
```

Script dùng chứng chỉ ACM để tạo listener HTTPS, và tạo bản ghi alias `api-origin.sourcia.nicolethedev.top` trỏ vào ALB. Kiểm tra:

```bash
dig +short api-origin.sourcia.nicolethedev.top @1.1.1.1
ALB=$(aws elbv2 describe-load-balancers --names sourcia-alb --query 'LoadBalancers[0].LoadBalancerArn' --output text)
aws elbv2 describe-listeners --load-balancer-arn $ALB --query 'Listeners[].[Port,Protocol,SslPolicy]' --output table
```

Phải thấy tên phân giải ra địa chỉ IP, và listener `443 HTTPS` với chính sách TLS đã chọn (không còn listener 80).

## Bước 6: Chuyển CloudFront sang tên miền và nguồn HTTPS

```bash
time ./infra/lab12/edge-domain.sh
```

Script cập nhật distribution (tên miền `sourcia.nicolethedev.top`, chứng chỉ, nguồn `api-origin...` qua HTTPS), đợi triển khai 5-15 phút, rồi tạo bản ghi alias `sourcia.nicolethedev.top` trỏ vào CloudFront.

**Thực nghiệm 1: các mốc thời gian.** Ghi lại:

| Việc | Thời gian |
|---|---|
| Ủy quyền DNS có hiệu lực (từ lúc thêm NS) | |
| `certs.sh` | |
| `edge-domain.sh` | |

## Bước 7: Kiểm tra

### 7.1 Bằng script (gọi Bedrock nên **[TỐN TIỀN NHẸ]** ở phần smoke)

```bash
cd backend
PASS=$(aws ssm get-parameter --name /sourcia/basic-auth-password --with-decryption --query Parameter.Value --output text)

CHECK_AUTH="sourcia:$PASS" python -m scripts.check_domain sourcia.nicolethedev.top
SMOKE_AUTH="sourcia:$PASS" python -m scripts.smoke_remote https://sourcia.nicolethedev.top --prefix /api
cd ..
```

`check_domain` phải cho tất cả `PASS`. `smoke_remote` xanh hết nếu phần ứng dụng ổn (nếu `POST /searches` vẫn lỗi 500 từ Lab 11, nó sẽ đỏ ở đúng bước đó và đó là việc cần sửa riêng).

### 7.2 Bằng trình duyệt

Mở `https://sourcia.nicolethedev.top`. Kiểm tra:

- [ ] Ổ khóa hợp lệ, bấm vào xem chứng chỉ cấp cho `sourcia.nicolethedev.top` bởi Amazon
- [ ] Gõ `http://sourcia.nicolethedev.top` tự chuyển sang `https://`
- [ ] Hỏi mật khẩu, đăng nhập được
- [ ] Chạy trọn luồng: dán JD, xác nhận yêu cầu, xem kết quả, Shortlist/Loại, tải lại trang

## Bước 8: Thực nghiệm

### Thực nghiệm 2: chu trình tắt/bật ngắn lại thế nào

Đây là thực nghiệm đáng giá nhất của lab. Ở Lab 11 bạn (có thể) đã đo chu trình `down.sh` rồi `up.sh` mất vài chục phút vì phải đợi CloudFront. Giờ đo lại:

```bash
./infra/lab9/down.sh
time ./infra/lab9/up.sh
```

Sau khi xong, gọi `https://sourcia.nicolethedev.top/api/health` (bằng `curl -u`).

| | Lab 11 (nếu bạn đã đo) | Lab 12 |
|---|---|---|
| Thời gian `up.sh` tổng | | |
| Phần chờ CloudFront | | |
| Phần chờ DNS | (không có) | |

Kết luận cần rút ra: ALB có địa chỉ mới mỗi lần, nhưng CloudFront chỉ biết **tên** `api-origin...`, nên chỉ cần cập nhật một bản ghi DNS (cỡ một phút) thay vì chờ CloudFront triển khai lại.

### Thực nghiệm 3: bằng chứng đường truyền được mã hóa

```bash
dig +short api-origin.sourcia.nicolethedev.top @1.1.1.1
dig +short sourcia.nicolethedev.top @1.1.1.1
dig +short AAAA sourcia.nicolethedev.top @1.1.1.1
```

Ghi lại: tên nào phân giải ra IP của ALB, tên nào ra IP của CloudFront. Gọi API qua tên miền và xem phản hồi:

```bash
curl -sI -u "sourcia:$PASS" https://sourcia.nicolethedev.top/api/health | head -12
```

Câu hỏi: ai nhìn thấy tiêu đề `X-Origin-Verify` ở mỗi đoạn đường (trình duyệt → CloudFront; CloudFront → ALB)? Ở Lab 11 đoạn thứ hai là HTTP; bây giờ thì sao?

### Thực nghiệm 4: tập luyện lỗi

**A. Mất bản ghi `api-origin`** (mô phỏng ALB bị tắt hoặc DNS hỏng):

```bash
./infra/lab12/dns-alias.sh delete
curl -s -o /dev/null -w "%{http_code}\n" -m 30 -u "sourcia:$PASS" https://sourcia.nicolethedev.top/api/health
```

Kỳ vọng: lỗi `502` (hoặc `504`): CloudFront không phân giải được nguồn. Giao diện tĩnh vẫn hiện được. Khôi phục: `./infra/lab12/dns-alias.sh upsert`, đợi khoảng một phút (bộ nhớ đệm DNS), gọi lại.

**B. Gỡ quy tắc cổng 443 của security group ALB** (mô phỏng cấu hình sai): chạy `aws ec2 revoke-security-group-ingress` cho quy tắc prefix list, gọi API, quan sát lỗi, rồi chạy `./infra/lab11/alb-access.sh` để khôi phục.

| Tình huống | Mã bạn thấy | Vì sao |
|---|---|---|
| A | | |
| B | | |

### Thực nghiệm 5: bản ghi xác thực chứng chỉ

```bash
ZONE=$(source infra/lab9/common.sh; zone_id)
aws route53 list-resource-record-sets --hosted-zone-id $ZONE \
  --query "ResourceRecordSets[].[Name,Type]" --output table
aws acm describe-certificate --region us-east-1 \
  --certificate-arn $(source infra/lab9/common.sh; cert_arn us-east-1 $SITE_DOMAIN) \
  --query 'Certificate.[Status,RenewalEligibility,NotAfter]' --output text
```

Ghi lại: các bản ghi có trong vùng (NS, SOA, A, AAAA, CNAME xác thực), hạn của chứng chỉ, và trạng thái đủ điều kiện gia hạn. Vì sao bản ghi CNAME bắt đầu bằng `_` quan trọng?

## Bước 9: Tắt và dọn dẹp (bắt buộc)

```bash
./infra/lab9/down.sh          # xóa bản ghi api-origin, ALB, service
./infra/lab9/status.sh
```

**Phần luôn có (để lại được):** vùng DNS (phí cố định hằng tháng), chứng chỉ ACM (miễn phí), CloudFront, S3, SSM. Sau `down.sh`, trang `https://sourcia.nicolethedev.top` vẫn hiện giao diện (sau mật khẩu), còn API sẽ lỗi 502 cho tới lần `up.sh` kế tiếp. Đó là hành vi bình thường.

**Quy trình cuối buổi:**

- [ ] `down.sh` đã chạy, `status.sh` không còn ALB/task
- [ ] Aurora ACU = 0 (hoặc đã xử lý theo Lab 10)
- [ ] `docs/aws-resources.md` cập nhật: hosted zone, 2 chứng chỉ, nơi quản lý DNS cha, bản ghi NS đã thêm
- [ ] Tắt báo thức
- [ ] Ngày hôm sau xem Cost Explorer: dòng Route 53 là khoản cố định nhỏ

**Xóa hoàn toàn (khi kết thúc dự án):** thứ tự quan trọng: `./infra/lab11/edge-destroy.sh` (xóa distribution), rồi `./infra/lab12/dns-destroy.sh`, rồi xóa bản ghi NS `sourcia` ở tên miền cha. Nếu để bản ghi NS mà xóa vùng Route 53, tên `sourcia.nicolethedev.top` sẽ trỏ vào name server không còn ai quản lý, một rủi ro chiếm quyền subdomain (subdomain takeover) cần tránh.

## Bước 10: Cập nhật CV và các liên kết cũ

- [ ] Đổi liên kết demo trong CV, GitHub README, LinkedIn thành `https://sourcia.nicolethedev.top`
- [ ] Quyết định với liên kết cũ `aivi.nicolethedev.top`: giữ chạy song song, chuyển hướng, hay gỡ. **Đừng để CV trỏ tới liên kết chết.** (Việc này nằm ngoài Route 53 của lab này vì `aivi` không thuộc vùng bạn vừa tạo.)
- [ ] Nhớ rằng demo đang yêu cầu mật khẩu; chuẩn bị cách cung cấp tạm thời cho người xem (mật khẩu riêng, thời hạn ngắn) và **không dán mật khẩu vào CV hay README công khai**

## Bước 11: Commit

```bash
git checkout -b lab-12-domain
git add .
git commit -m "Lab 12: Route 53 delegated zone, ACM certs, HTTPS origin via stable name, custom domain"
```

Kiểm tra `git status`: không có mật khẩu hay token.

---

## Ghi chú về scale và kiến trúc (đọc để hiểu, chưa cần làm)

- **Ủy quyền vùng con so với chuyển cả tên miền:** ủy quyền `sourcia` giữ nguyên mọi thứ khác của `nicolethedev.top`. Nếu sau này muốn quản lý hết bằng Route 53 (và IaC), có thể chuyển cả tên miền.
- **TTL của DNS:** bản ghi alias có TTL ngắn nên đổi nhanh, nhưng mỗi lần đổi vẫn cần chờ bộ nhớ đệm DNS hết hạn. Đừng kỳ vọng tức thì.
- **Kiểm tra sức khỏe và failover của Route 53:** có thể thêm, nhưng tính tiền theo từng kiểm tra; không cần cho một demo.
- **CAA:** bản ghi CAA cho biết tổ chức nào được cấp chứng chỉ cho tên miền của bạn (ví dụ chỉ `amazon.com`). Một lớp bảo vệ nhỏ, miễn phí, đáng thêm ở mức thực hành tốt.
- **Gia hạn chứng chỉ:** ACM tự gia hạn nếu bản ghi xác thực còn nguyên và chứng chỉ đang được dịch vụ dùng. Nên đặt cảnh báo (CloudWatch/EventBridge) cho sự kiện "sắp hết hạn" ở dự án thật.
- **Bí mật ở tiêu đề:** giờ đã đi qua HTTPS, nhưng vẫn là bí mật dùng chung. Hướng tốt hơn khi lên môi trường thật: hạn chế truy cập ALB chỉ cho CloudFront bằng VPC origin (nếu dùng ALB nội bộ) hoặc giữ cơ chế này kèm xoay vòng token.
- **IaC:** bạn đã viết khoảng nửa nghìn dòng bash cho Lab 9-12. Đây là lúc Terraform/CDK đáng giá: mô tả một lần, tạo/xóa một lệnh, xem trước thay đổi, và không còn phụ thuộc thứ tự thủ công (ủy quyền → chứng chỉ → ALB → CloudFront → alias).
- **Nhiều môi trường:** tên miền con theo môi trường (`dev.sourcia...`, `staging.sourcia...`) dễ thêm vì vùng `sourcia.nicolethedev.top` đã là của bạn; mỗi môi trường cần chứng chỉ và bản ghi riêng.

## Checklist hoàn thành Lab 12

- [ ] Đã xác định DNS cha ở đâu (Bước 1) và ghi lại
- [ ] `python -m pytest -v` pass, gồm 4 test của `check_domain`
- [ ] `bash -n` cho mọi script không báo lỗi
- [ ] `dns-check.sh` báo OK (đã ủy quyền)
- [ ] Hai chứng chỉ ACM ở trạng thái `ISSUED`
- [ ] `up.sh` (đã sửa) tạo listener HTTPS và bản ghi `api-origin`
- [ ] `edge-domain.sh` chạy xong, `https://sourcia.nicolethedev.top` mở được
- [ ] `check_domain.py` tất cả PASS; `smoke_remote.py` xanh (hoặc đỏ đúng chỗ bạn đang sửa riêng)
- [ ] Đã đo Thực nghiệm 2 (chu trình tắt/bật) và điền bảng
- [ ] Đã tập luyện hai tình huống lỗi và khôi phục
- [ ] `down.sh` đã chạy, `status.sh` sạch (trừ các thứ miễn phí/rẻ)
- [ ] `docs/aws-resources.md` đã cập nhật; CV và liên kết cũ đã xử lý
- [ ] Đã commit trên nhánh `lab-12-domain`

## Lỗi thường gặp

| Triệu chứng | Cách xử lý |
|---|---|
| `dns-check.sh` báo chưa ủy quyền sau nhiều phút | Kiểm tra đã thêm **đủ 4** bản ghi NS, tên là `sourcia` (không phải `sourcia.nicolethedev.top` lặp lại nếu nhà cung cấp tự thêm đuôi miền). Xem có bản ghi khác tên `sourcia` (A/CNAME) đang xung đột không. Đợi theo TTL của nhà cung cấp. Thử `dig NS sourcia.nicolethedev.top @8.8.8.8`. |
| Cloudflare: bản ghi NS không có tùy chọn proxy | Đúng, NS không đi qua proxy. Chỉ cần giữ nguyên. |
| `certs.sh` treo ở "Đợi ACM xác thực" | Ủy quyền chưa lan truyền hoặc bản ghi CNAME xác thực chưa vào vùng. Xem `list-resource-record-sets`; chạy lại `dns-check.sh`. ACM sẽ chờ tối đa vài chục phút rồi mới bỏ. |
| `InvalidViewerCertificate` khi `edge-domain.sh` | Chứng chỉ không ở **us-east-1**, chưa `ISSUED`, hoặc không phủ tên `sourcia.nicolethedev.top`. |
| `CNAMEAlreadyExists` | Tên miền đã gắn vào một distribution khác (có thể một distribution cũ của bạn). Gỡ khỏi distribution đó trước. |
| `up.sh`: `CertificateNotFound` hoặc không tạo được listener 443 | Chứng chỉ của `api-origin...` phải ở **cùng region với ALB** và đã `ISSUED`. Chạy lại `certs.sh` với đúng `AWS_REGION`. |
| `ELBSecurityPolicy-TLS13-1-2-2021-06` không hợp lệ | Xem chính sách có sẵn: `aws elbv2 describe-ssl-policies --query 'SslPolicies[].Name'` và chọn một chính sách TLS 1.2 trở lên. |
| `/api/*` qua tên miền trả `502` | CloudFront không bắt tay TLS được với origin: kiểm tra listener 443, chứng chỉ khớp `api-origin...`, security group đã mở **443** cho prefix list (đã sửa `alb-access.sh` chưa?), bản ghi `api-origin` có trỏ đúng ALB không. |
| `/api/*` trả `403 Forbidden` (chữ "Forbidden") | Tiêu đề bí mật không khớp luật listener. Chạy `edge-domain.sh` (đồng bộ token) và kiểm tra luật bằng `describe-rules`. |
| `NET::ERR_CERT_COMMON_NAME_INVALID` ở trình duyệt | Bản ghi DNS đang trỏ vào đâu đó không phải CloudFront, hoặc distribution chưa gắn chứng chỉ/alias. Chạy `check_domain.py` và `dig`. |
| Trang mở bằng địa chỉ `*.cloudfront.net` được nhưng tên miền thì không | Bản ghi alias chưa lan truyền hoặc chưa tạo (chạy lại `edge-domain.sh`); hoặc DNS cha chưa ủy quyền. |
| `InvalidChangeBatch` khi đổi bản ghi | Bản ghi đã tồn tại với giá trị khác (dùng UPSERT), hoặc HostedZoneId của alias sai. ID của CloudFront cố định là `Z2FDTNDATAQYW2`; của ALB lấy từ `CanonicalHostedZoneId`. |
| Cần thử ALB trực tiếp để gỡ lỗi | Security group chỉ mở cho CloudFront. Tạm thời thêm IP của bạn vào cổng 443 (`aws ec2 authorize-security-group-ingress ... --cidr <IP>/32`), thử, rồi **xóa quy tắc đó** hoặc chạy lại `alb-access.sh`. |
| `dig: command not found` | macOS có sẵn; Linux cài `dnsutils`; Windows dùng `nslookup -type=NS sourcia.nicolethedev.top 1.1.1.1`. |
| `check_domain.py`: mục "HTTP chuyển hướng sang HTTPS" báo `401` thay vì `301` | Trên cấu hình của bạn, hàm mật khẩu chạy trước khi CloudFront chuyển hướng, nên người gõ `http://` bị hỏi mật khẩu qua HTTP (mật khẩu Basic đi dạng chữ rõ). Đây là điều cần biết. Hãy gửi kết quả cho mình, cách sửa là cho hàm tự chuyển hướng HTTP sang HTTPS trước khi kiểm tra mật khẩu. |
| Xóa vùng DNS báo còn bản ghi | Xóa mọi bản ghi trừ NS và SOA ở gốc vùng (script `dns-destroy.sh` làm việc này). |

## Câu hỏi tự kiểm tra

1. Vì sao ta ủy quyền riêng `sourcia.nicolethedev.top` thay vì chuyển cả `nicolethedev.top` sang Route 53?
2. Vì sao chứng chỉ cho CloudFront phải ở us-east-1, còn chứng chỉ cho ALB lại ở region của ALB?
3. Tên cố định `api-origin...` giải quyết vấn đề gì so với Lab 11?
4. Vì sao `down.sh` phải xóa bản ghi `api-origin`, và xóa trước khi xóa ALB?
5. Vì sao không được xóa bản ghi CNAME bắt đầu bằng `_` sau khi chứng chỉ đã cấp xong?
6. Nếu xóa hosted zone mà quên xóa bản ghi NS ở tên miền cha thì rủi ro là gì?

*(Đáp án: 1. Để không đụng tới các bản ghi khác của tên miền cha (ví dụ `aivi`) và vì chỉ cần quản lý một nhánh. 2. CloudFront là dịch vụ toàn cầu và chỉ đọc chứng chỉ từ us-east-1; ALB là dịch vụ theo region và chỉ dùng chứng chỉ ở cùng region. 3. CloudFront chỉ biết một tên không đổi, nên khi ALB tạo lại với địa chỉ mới thì chỉ cần cập nhật một bản ghi DNS (khoảng một phút) thay vì sửa và chờ CloudFront triển khai lại. 4. Để không để lại bản ghi trỏ vào tài nguyên không còn tồn tại; xóa bản ghi cần biết giá trị hiện tại của nó, nên làm trước khi ALB biến mất cho chắc chắn. 5. ACM dùng chính bản ghi đó để xác thực lại khi gia hạn tự động; thiếu nó chứng chỉ sẽ không gia hạn được và hết hạn. 6. Tên `sourcia...` trỏ tới name server không còn do bạn quản lý; kẻ khác có thể tạo vùng trùng tên và chiếm quyền subdomain.)*

---

**Tiếp theo:** Lab 13 (tùy chọn): OpenSearch trên AWS, tài nguyên **đắt nhất** của dự án, kèm câu hỏi thiết kế "có thật sự cần không" (vì Aurora hỗ trợ `pgvector`). Sau đó là Lab 14: chạy toàn bộ dự án, demo 5 phút và đối chiếu CV.