# Lab 11: Giao diện trên S3, CloudFront phía trước

**Dự án:** Sourcia
**Thời gian:** khoảng 4-5 giờ (CloudFront mất 5-15 phút để triển khai mỗi lần thay đổi, nên có nhiều chỗ phải chờ)
**Kết quả:** mở một địa chỉ HTTPS dạng `https://dxxxxxxxx.cloudfront.net`, thấy giao diện, dán JD, và toàn bộ luồng chạy trên AWS: CloudFront → S3 (giao diện) và CloudFront → ALB → ECS → Aurora/Bedrock (API).

## Chi phí: đọc kỹ trước khi làm

| Thành phần | Nhãn | Ghi chú |
|---|---|---|
| S3 (vài file nhỏ) | **[TỐN TIỀN NHẸ]** | Gần như bằng 0. |
| CloudFront (distribution, request, dữ liệu) | **[TỐN TIỀN NHẸ]** | Không tốn tiền khi nhàn rỗi; tính theo số request và dung lượng truyền, có hạn mức miễn phí hằng tháng (xem trang Pricing/Free Tier). |
| CloudFront Function (kiểm tra mật khẩu) | **[TỐN TIỀN NHẸ]** | Tính theo số lần chạy, có hạn mức miễn phí. |
| SSM Parameter Store (loại SecureString tiêu chuẩn) | **[MIỄN PHÍ]** | Giữ 2 giá trị bí mật. |
| Origin Access Control, Response Headers Policy | **[MIỄN PHÍ]** | |
| **ALB + task của service** (cần bật để API chạy) | **[TỐN TIỀN THEO GIỜ]** | Như Lab 9-10. Vẫn phải `down.sh` cuối buổi. |
| Aurora | Như Lab 10 | Tự tạm dừng khi không dùng. |
| Bedrock (mỗi lần chạy thật) | **[TỐN TIỀN NHẸ]** | |
| AWS WAF (không dùng ở lab này) | **[TỐN TIỀN THEO THÁNG]** cố định | Chỉ nhắc ở phần mở rộng. |

**Phần "luôn có" của lab này (S3, CloudFront, SSM) gần như miễn phí.** Phần đắt vẫn là ALB và task, vốn do `up.sh` / `down.sh` điều khiển. Giá thay đổi theo region và thời điểm; hãy kiểm tra bằng AWS Pricing Calculator.

> **Quy ước chi phí:** **[MIỄN PHÍ]** / **[TỐN TIỀN NHẸ]** / **[TỐN TIỀN THEO GIỜ]**. Chi tiết xem `cost-control-and-pause-guide.md`.

## Cảnh báo quan trọng: từ lab này, ứng dụng có địa chỉ công khai

Ở Lab 9-10, ALB chỉ mở cho **IP của bạn**, nên không ai khác gọi được API (mà mỗi lần gọi `/searches` tốn tiền Bedrock). Địa chỉ `*.cloudfront.net` thì **ai biết cũng mở được**. Vì vậy lab này thêm **ba lớp bảo vệ trước khi có địa chỉ công khai**:

1. **Mật khẩu ở CloudFront** (HTTP Basic, bằng CloudFront Function): người chưa đăng nhập bị chặn ngay tại cạnh mạng, **không bao giờ chạm tới ALB hay Bedrock** nên không tốn tiền.
2. **ALB chỉ nhận từ CloudFront** (dải IP "origin-facing" của CloudFront trong security group).
3. **Tiêu đề bí mật `X-Origin-Verify`**: ALB chỉ chuyển request cho ứng dụng nếu có đúng tiêu đề mà *distribution của bạn* gắn thêm; nếu không trả 403. Điều này ngăn người dùng CloudFront khác (nếu biết tên miền ALB) gọi vào ALB của bạn.

**Giới hạn thật của thiết kế này (ghi rõ để bạn không ngộ nhận):**
- Đường CloudFront → ALB hiện là **HTTP**, nên tiêu đề bí mật đi qua Internet **không mã hóa**. Lab 12 sửa bằng HTTPS giữa CloudFront và ALB.
- Mật khẩu chung kiểu Basic **không phải quản lý người dùng**: không phân quyền, không chặn đoán mật khẩu, không có nhật ký theo người. Chỉ đủ cho demo. Đăng nhập thật (ví dụ Cognito) là hướng phát triển.
- Chưa có **giới hạn tốc độ** (WAF). Mật khẩu dài ngẫu nhiên làm việc đoán mật khẩu rất khó, nhưng vẫn nên đặt AWS Budget và theo dõi.

**Hãy đặt báo thức** nhắc `down.sh` trước khi bắt đầu.

---

## Mục tiêu

Sau lab này bạn có:

- [ ] Bucket S3 **riêng tư** chứa 3 file giao diện, chỉ CloudFront đọc được (Origin Access Control)
- [ ] Distribution CloudFront với hai nguồn: S3 (giao diện) và ALB (`/api/*`, không lưu đệm)
- [ ] Mật khẩu bảo vệ cả giao diện lẫn API, lưu trong SSM Parameter Store
- [ ] Các tiêu đề bảo mật (CSP, HSTS...) trả về cùng giao diện
- [ ] ALB chỉ truy cập được qua CloudFront; truy cập trực tiếp bị chặn
- [ ] Script triển khai giao diện, đồng bộ nguồn ALB khi ALB được tạo lại, và xóa sạch
- [ ] Test chặn việc làm giao diện vi phạm chính sách CSP
- [ ] Hiểu: vì sao OAC, vì sao `/api/*` không lưu đệm, vì sao địa chỉ ALB đổi mỗi lần là một **nỗi đau thật** (Lab 12 giải quyết)

## Khái niệm cần biết

| Thuật ngữ | Hiểu đơn giản |
|---|---|
| **CloudFront** | Mạng phân phối nội dung: nhận request từ người dùng ở điểm gần nhất, trả từ bộ nhớ đệm hoặc hỏi lại "nguồn" (origin). |
| **Origin** | Nơi CloudFront lấy nội dung. Ở đây có hai: S3 và ALB. |
| **Behavior** | Quy tắc theo đường dẫn: `/api/*` đi về ALB, còn lại đi về S3. |
| **Origin Access Control (OAC)** | Cho phép CloudFront (và chỉ CloudFront của bạn) đọc bucket S3 riêng tư, thay cho việc mở bucket công khai. |
| **Cache policy** | Quy định lưu đệm bao lâu và dựa vào gì. |
| **Origin request policy** | Quy định CloudFront chuyển những gì (tiêu đề, cookie, query) cho origin. |
| **Invalidation** | Yêu cầu CloudFront bỏ bản lưu đệm cũ. |
| **CloudFront Function** | Đoạn JavaScript nhỏ chạy ngay tại cạnh mạng cho từng request (ở đây để kiểm tra mật khẩu). |
| **Response headers policy** | Gắn thêm tiêu đề vào mọi phản hồi (CSP, HSTS...). |
| **Prefix list** | Danh sách địa chỉ IP do AWS duy trì; "CloudFront origin-facing" là dải IP mà CloudFront dùng để gọi origin. |
| **CSP** | Tiêu đề bảo mật bảo trình duyệt chỉ chạy script/CSS từ nguồn bạn cho phép, chặn mã lạ kể cả khi có lỗ hổng XSS. |

## Kiến trúc của lab

```
Trình duyệt ──HTTPS──► CloudFront ──(kiểm tra mật khẩu: CloudFront Function)
                          │
                          ├─ /*      ──OAC──► S3 (riêng tư): index.html, app.js, styles.css
                          │
                          └─ /api/*  ──HTTP + X-Origin-Verify──► ALB ──► ECS ──► Aurora / Bedrock
                                       (không lưu đệm)          (SG: chỉ dải IP của CloudFront;
                                                                 listener: 403 nếu thiếu tiêu đề đúng)
```

---

## Bước 0: Điều kiện trước

- Lab 10 đã xong, và bạn đã chạy `./infra/lab9/down.sh` (không còn ALB). Chạy `./infra/lab9/status.sh` để chắc.
- Aurora vẫn còn (đang tạm dừng hoặc chạy) và đã seed.
- Biến môi trường như Lab 9 đã đặt trong terminal này: `AWS_PROFILE`, `AWS_REGION`, `BEDROCK_MODEL_ID`, `LAMBDA_REGION`. `aws sso login --profile sourcia` nếu cần.
- Giao diện (thư mục `frontend/` từ Lab 7) đang hoạt động ở máy local.

> **Vì sao ALB phải bị xóa trước:** `up.sh` sẽ được sửa để tạo ALB với listener có kiểm tra tiêu đề bí mật. ALB đã tồn tại từ trước sẽ không có luật đó.

## Bước 1: Sửa mã nguồn (miễn phí, test trên máy)

### 1.1 `smoke_remote.py` hỗ trợ tiền tố `/api` và mật khẩu

Mở `backend/scripts/smoke_remote.py`:

- Thêm `import base64` và `import os` ở đầu file.
- Ngay sau khai báo `FAILURES`, thêm: `AUTH = os.environ.get("SMOKE_AUTH")   # dạng user:mật_khẩu`
- Trong hàm `call`, thay dòng tạo `request` bằng:

```python
    headers = {"Content-Type": "application/json"}
    if AUTH:
        headers["Authorization"] = "Basic " + base64.b64encode(AUTH.encode("utf-8")).decode("ascii")
    request = urllib.request.Request(base + path, data=data, method=method, headers=headers)
```

- Trong `main`, thêm tham số và đổi cách tính `base`:

```python
    parser.add_argument("--prefix", default="", help="Tiền tố API, ví dụ /api khi đi qua CloudFront")
    ...
    base = args.base_url.rstrip("/") + args.prefix
```

(Xóa dòng `base = args.base_url.rstrip("/")` cũ.) Mật khẩu truyền bằng **biến môi trường** `SMOKE_AUTH`, không bằng tham số dòng lệnh, để nó không nằm trong lịch sử lệnh hay danh sách tiến trình.

### 1.2 Test chặn giao diện vi phạm CSP

Chính sách CSP ở bước sau rất chặt: chỉ cho chạy script và CSS từ chính tên miền. Nếu có ngày bạn thêm `<script>` nội tuyến hay `innerHTML`, giao diện sẽ **hỏng âm thầm trên AWS** dù chạy tốt ở local. Test này phát hiện ngay trên máy.

`backend/tests/test_frontend_csp.py`:

```python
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
```

```bash
cd backend
python -m pytest -v
```

Toàn bộ test từ Lab 1 đến Lab 11 phải pass. Nếu `test_app_js_avoids_csp_unsafe_apis` đỏ ngay lập tức, hãy đọc dòng báo lỗi và sửa `app.js` (không sửa test).

## Bước 2: Viết các script

```bash
cd ..    # về thư mục gốc dự án
mkdir -p infra/lab11
```

### 2.1 Thêm vào `infra/lab9/common.sh` (cuối file)

```bash
# ---- Lab 11: S3 + CloudFront ----
BUCKET=$APP-ui-$ACCOUNT_ID-$AWS_REGION
DIST_COMMENT="Sourcia UI and API"
ORIGIN_PARAM=/sourcia/origin-verify
AUTH_PARAM=/sourcia/basic-auth-password
AUTH_FN=$APP-basic-auth
OAC_NAME=$APP-oac
RHP_NAME=$APP-security-headers

ssm_get() { aws ssm get-parameter --name "$1" --with-decryption --query Parameter.Value --output text 2>/dev/null || true; }
origin_token() { ssm_get "$ORIGIN_PARAM"; }

dist_id() {   # in id của distribution Sourcia, hoặc rỗng nếu chưa có
  local id
  id="$(aws cloudfront list-distributions \
    --query "DistributionList.Items[?Comment=='$DIST_COMMENT'].Id | [0]" --output text 2>/dev/null || true)"
  if [ "$id" = "None" ]; then id=""; fi
  echo "$id"
}

managed_cache_policy() {
  aws cloudfront list-cache-policies --type managed \
    --query "CachePolicyList.Items[?CachePolicy.CachePolicyConfig.Name=='$1'].CachePolicy.Id | [0]" --output text
}
managed_origin_request_policy() {
  aws cloudfront list-origin-request-policies --type managed \
    --query "OriginRequestPolicyList.Items[?OriginRequestPolicy.OriginRequestPolicyConfig.Name=='$1'].OriginRequestPolicy.Id | [0]" --output text
}
```

### 2.2 `infra/lab11/basic-auth.js`: kiểm tra mật khẩu tại cạnh mạng

Đây là mẫu; script sẽ thay `__AUTH__` bằng giá trị thật khi triển khai. File mẫu **không chứa mật khẩu** nên commit được.

```javascript
function handler(event) {
  var request = event.request;
  var headers = request.headers;
  var expected = "__AUTH__";

  if (!headers.authorization || headers.authorization.value !== expected) {
    return {
      statusCode: 401,
      statusDescription: "Unauthorized",
      headers: { "www-authenticate": { value: 'Basic realm="Sourcia", charset="UTF-8"' } },
    };
  }
  return request;
}
```

### 2.3 `infra/lab11/edge-setup.sh`: tạo phần miễn phí/rẻ (chạy một lần)

```bash
#!/usr/bin/env bash
# Tạo các tài nguyên MIỄN PHÍ hoặc rất rẻ: bí mật, bucket, OAC, chính sách tiêu đề, CloudFront Function.
# Chạy lại an toàn. KHÔNG tạo distribution (cần ALB đang chạy, xem edge-sync.sh).
set -euo pipefail
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$DIR/../lab9/common.sh"

echo ">> Bí mật trong SSM Parameter Store (SecureString, miễn phí)"
if [ -z "$(origin_token)" ]; then
  aws ssm put-parameter --name "$ORIGIN_PARAM" --type SecureString \
    --value "$(python3 -c 'import secrets; print(secrets.token_hex(32))')" \
    --tags Key=Project,Value=sourcia >/dev/null
fi
if [ -z "$(ssm_get "$AUTH_PARAM")" ]; then
  aws ssm put-parameter --name "$AUTH_PARAM" --type SecureString \
    --value "$(python3 -c 'import secrets; print(secrets.token_urlsafe(18))')" \
    --tags Key=Project,Value=sourcia >/dev/null
fi

echo ">> Bucket S3 riêng tư: $BUCKET"
if ! aws s3api head-bucket --bucket "$BUCKET" 2>/dev/null; then
  if [ "$AWS_REGION" = "us-east-1" ]; then
    aws s3api create-bucket --bucket "$BUCKET" >/dev/null
  else
    aws s3api create-bucket --bucket "$BUCKET" \
      --create-bucket-configuration "LocationConstraint=$AWS_REGION" >/dev/null
  fi
fi
aws s3api put-public-access-block --bucket "$BUCKET" --public-access-block-configuration \
  BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true
aws s3api put-bucket-tagging --bucket "$BUCKET" \
  --tagging 'TagSet=[{Key=Project,Value=sourcia}]'

echo ">> Origin Access Control"
OAC_ID="$(aws cloudfront list-origin-access-controls \
  --query "OriginAccessControlList.Items[?Name=='$OAC_NAME'].Id | [0]" --output text)"
if [ -z "$OAC_ID" ] || [ "$OAC_ID" = "None" ]; then
  cat > /tmp/sourcia-oac.json <<EOF
{"Name":"$OAC_NAME","Description":"Sourcia UI bucket","SigningProtocol":"sigv4","SigningBehavior":"always","OriginAccessControlOriginType":"s3"}
EOF
  aws cloudfront create-origin-access-control \
    --origin-access-control-config file:///tmp/sourcia-oac.json >/dev/null
fi

echo ">> Chính sách tiêu đề bảo mật (CSP, HSTS...)"
RHP_ID="$(aws cloudfront list-response-headers-policies --type custom \
  --query "ResponseHeadersPolicyList.Items[?ResponseHeadersPolicy.ResponseHeadersPolicyConfig.Name=='$RHP_NAME'].ResponseHeadersPolicy.Id | [0]" --output text)"
if [ -z "$RHP_ID" ] || [ "$RHP_ID" = "None" ]; then
  cat > /tmp/sourcia-rhp.json <<EOF
{
  "Name": "$RHP_NAME",
  "Comment": "Sourcia security headers",
  "SecurityHeadersConfig": {
    "ContentSecurityPolicy": {"Override": true,
      "ContentSecurityPolicy": "default-src 'self'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'"},
    "ContentTypeOptions": {"Override": true},
    "FrameOptions": {"Override": true, "FrameOption": "DENY"},
    "ReferrerPolicy": {"Override": true, "ReferrerPolicy": "no-referrer"},
    "StrictTransportSecurity": {"Override": true, "AccessControlMaxAgeSec": 31536000, "IncludeSubdomains": false, "Preload": false}
  }
}
EOF
  aws cloudfront create-response-headers-policy \
    --response-headers-policy-config file:///tmp/sourcia-rhp.json >/dev/null
fi

echo ">> CloudFront Function kiểm tra mật khẩu"
PASSWORD="$(ssm_get "$AUTH_PARAM")"
AUTH="Basic $(printf 'sourcia:%s' "$PASSWORD" | base64 | tr -d '\n')"
sed "s|__AUTH__|$AUTH|" "$DIR/basic-auth.js" > /tmp/sourcia-basic-auth.js
if aws cloudfront describe-function --name "$AUTH_FN" --stage DEVELOPMENT >/dev/null 2>&1; then
  ETAG="$(aws cloudfront describe-function --name "$AUTH_FN" --stage DEVELOPMENT --query ETag --output text)"
  aws cloudfront update-function --name "$AUTH_FN" --if-match "$ETAG" \
    --function-config Comment=sourcia-basic-auth,Runtime=cloudfront-js-2.0 \
    --function-code fileb:///tmp/sourcia-basic-auth.js >/dev/null
else
  aws cloudfront create-function --name "$AUTH_FN" \
    --function-config Comment=sourcia-basic-auth,Runtime=cloudfront-js-2.0 \
    --function-code fileb:///tmp/sourcia-basic-auth.js >/dev/null
fi
ETAG="$(aws cloudfront describe-function --name "$AUTH_FN" --stage DEVELOPMENT --query ETag --output text)"
aws cloudfront publish-function --name "$AUTH_FN" --if-match "$ETAG" >/dev/null
rm -f /tmp/sourcia-basic-auth.js

echo
echo "Xong. Tài khoản đăng nhập giao diện: sourcia"
echo "Mật khẩu: lấy bằng lệnh dưới đây (đừng dán vào chat hay ghi vào file):"
echo "  aws ssm get-parameter --name $AUTH_PARAM --with-decryption --query Parameter.Value --output text"
```

Lưu ý: `/tmp/sourcia-basic-auth.js` chứa mật khẩu đã mã hóa base64 trong thời gian ngắn nên script xóa nó sau khi xong. Nội dung hàm sau đó nằm trong CloudFront, ai có quyền xem cấu hình CloudFront trong tài khoản của bạn đều thấy được, một lý do nữa để coi đây chỉ là bảo vệ cho demo.

### 2.4 `infra/lab11/alb-access.sh`: ALB chỉ nhận từ CloudFront

```bash
#!/usr/bin/env bash
# Security group của ALB: chỉ cho dải IP "origin-facing" của CloudFront vào cổng 80.
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/../lab9/common.sh"

ALB_SG="$(sg_id "$ALB_SG_NAME")"
PL="$(aws ec2 describe-managed-prefix-lists \
  --filters Name=prefix-list-name,Values=com.amazonaws.global.cloudfront.origin-facing \
  --query 'PrefixLists[0].PrefixListId' --output text)"
if [ -z "$PL" ] || [ "$PL" = "None" ]; then
  echo "!! Không tìm thấy prefix list của CloudFront ở region $AWS_REGION"; exit 1
fi

# Xóa mọi quy tắc cũ (ví dụ IP /32 của Lab 9), chỉ giữ đúng quy tắc mới.
EXISTING="$(aws ec2 describe-security-groups --group-ids "$ALB_SG" \
  --query 'SecurityGroups[0].IpPermissions' --output json)"
if [ "$EXISTING" != "[]" ]; then
  aws ec2 revoke-security-group-ingress --group-id "$ALB_SG" --ip-permissions "$EXISTING" >/dev/null
fi
aws ec2 authorize-security-group-ingress --group-id "$ALB_SG" \
  --ip-permissions "IpProtocol=tcp,FromPort=80,ToPort=80,PrefixListIds=[{PrefixListId=$PL,Description=CloudFront}]" >/dev/null
echo "ALB chỉ nhận HTTP:80 từ prefix list CloudFront ($PL)"
```

> **Lưu ý hạn mức:** prefix list của CloudFront được tính bằng **số mục tối đa của nó** (khoảng vài chục) vào hạn mức quy tắc của security group (mặc định 60 quy tắc vào). Vì vậy đừng thêm nhiều quy tắc khác vào security group của ALB.

### 2.5 `infra/lab11/edge-sync.sh`: tạo distribution, hoặc trỏ nó vào ALB hiện tại

```bash
#!/usr/bin/env bash
# Tạo distribution (nếu chưa có) hoặc cập nhật nguồn ALB (nếu ALB đã được tạo lại với địa chỉ mới).
# CẦN ALB ĐANG CHẠY. Sau khi thay đổi, CloudFront cần 5-15 phút để triển khai.
set -euo pipefail
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$DIR/../lab9/common.sh"

ALB_DNS="$(aws elbv2 describe-load-balancers --names "$ALB_NAME" \
  --query 'LoadBalancers[0].DNSName' --output text 2>/dev/null || true)"
if [ -z "$ALB_DNS" ] || [ "$ALB_DNS" = "None" ]; then
  echo "!! ALB chưa chạy. Hãy chạy ./infra/lab9/up.sh trước."; exit 1
fi
TOKEN="$(origin_token)"
[ -n "$TOKEN" ] || { echo "!! Chưa có token. Hãy chạy edge-setup.sh trước."; exit 1; }

DIST="$(dist_id)"
if [ -z "$DIST" ]; then
  echo ">> Tạo distribution mới"
  OAC_ID="$(aws cloudfront list-origin-access-controls \
    --query "OriginAccessControlList.Items[?Name=='$OAC_NAME'].Id | [0]" --output text)"
  RHP_ID="$(aws cloudfront list-response-headers-policies --type custom \
    --query "ResponseHeadersPolicyList.Items[?ResponseHeadersPolicy.ResponseHeadersPolicyConfig.Name=='$RHP_NAME'].ResponseHeadersPolicy.Id | [0]" --output text)"
  FN_ARN="$(aws cloudfront describe-function --name "$AUTH_FN" --stage LIVE \
    --query 'FunctionSummary.FunctionMetadata.FunctionARN' --output text)"
  CACHE_OPT="$(managed_cache_policy Managed-CachingOptimized)"
  CACHE_OFF="$(managed_cache_policy Managed-CachingDisabled)"
  ORP_ID="$(managed_origin_request_policy Managed-AllViewerExceptHostHeader)"

  cat > /tmp/sourcia-cf-create.json <<EOF
{
  "CallerReference": "sourcia-$(date +%s)",
  "Comment": "$DIST_COMMENT",
  "Enabled": true,
  "DefaultRootObject": "index.html",
  "PriceClass": "PriceClass_200",
  "HttpVersion": "http2",
  "IsIPV6Enabled": true,
  "Origins": {"Quantity": 2, "Items": [
    {"Id": "s3-ui", "DomainName": "$BUCKET.s3.$AWS_REGION.amazonaws.com",
     "OriginAccessControlId": "$OAC_ID", "S3OriginConfig": {"OriginAccessIdentity": ""}},
    {"Id": "alb-api", "DomainName": "$ALB_DNS",
     "CustomOriginConfig": {"HTTPPort": 80, "HTTPSPort": 443, "OriginProtocolPolicy": "http-only",
       "OriginSslProtocols": {"Quantity": 1, "Items": ["TLSv1.2"]},
       "OriginReadTimeout": 60, "OriginKeepaliveTimeout": 5},
     "CustomHeaders": {"Quantity": 1, "Items": [{"HeaderName": "X-Origin-Verify", "HeaderValue": "$TOKEN"}]}}
  ]},
  "DefaultCacheBehavior": {
    "TargetOriginId": "s3-ui",
    "ViewerProtocolPolicy": "redirect-to-https",
    "Compress": true,
    "AllowedMethods": {"Quantity": 2, "Items": ["GET", "HEAD"],
      "CachedMethods": {"Quantity": 2, "Items": ["GET", "HEAD"]}},
    "CachePolicyId": "$CACHE_OPT",
    "ResponseHeadersPolicyId": "$RHP_ID",
    "FunctionAssociations": {"Quantity": 1,
      "Items": [{"EventType": "viewer-request", "FunctionARN": "$FN_ARN"}]}
  },
  "CacheBehaviors": {"Quantity": 1, "Items": [{
    "PathPattern": "/api/*",
    "TargetOriginId": "alb-api",
    "ViewerProtocolPolicy": "redirect-to-https",
    "Compress": true,
    "AllowedMethods": {"Quantity": 7, "Items": ["GET", "HEAD", "OPTIONS", "PUT", "POST", "PATCH", "DELETE"],
      "CachedMethods": {"Quantity": 2, "Items": ["GET", "HEAD"]}},
    "CachePolicyId": "$CACHE_OFF",
    "OriginRequestPolicyId": "$ORP_ID",
    "FunctionAssociations": {"Quantity": 1,
      "Items": [{"EventType": "viewer-request", "FunctionARN": "$FN_ARN"}]}
  }]}
}
EOF
  DIST="$(aws cloudfront create-distribution --distribution-config file:///tmp/sourcia-cf-create.json \
    --query 'Distribution.Id' --output text)"
  CHANGED=yes
else
  echo ">> Distribution $DIST đã có: kiểm tra nguồn ALB"
  aws cloudfront get-distribution-config --id "$DIST" > /tmp/sourcia-cf-get.json
  ETAG="$(python3 -c "import json;print(json.load(open('/tmp/sourcia-cf-get.json'))['ETag'])")"
  CHANGED="$(python3 - "$ALB_DNS" "$TOKEN" <<'PY'
import json, sys
alb_dns, token = sys.argv[1], sys.argv[2]
cfg = json.load(open('/tmp/sourcia-cf-get.json'))['DistributionConfig']
changed = False
for origin in cfg['Origins']['Items']:
    if origin['Id'] != 'alb-api':
        continue
    if origin['DomainName'] != alb_dns:
        origin['DomainName'] = alb_dns
        changed = True
    header = origin['CustomHeaders']['Items'][0]
    if header['HeaderValue'] != token:
        header['HeaderValue'] = token
        changed = True
json.dump(cfg, open('/tmp/sourcia-cf-new.json', 'w'))
print('yes' if changed else 'no')
PY
)"
  if [ "$CHANGED" = "yes" ]; then
    echo ">> ALB đã đổi địa chỉ (hoặc token đổi): cập nhật nguồn trong CloudFront"
    aws cloudfront update-distribution --id "$DIST" --if-match "$ETAG" \
      --distribution-config file:///tmp/sourcia-cf-new.json >/dev/null
  else
    echo ">> Nguồn ALB đã đúng, không cần cập nhật."
  fi
fi

# Chính sách bucket: chỉ distribution này được đọc.
cat > /tmp/sourcia-bucket-policy.json <<EOF
{"Version":"2012-10-17","Statement":[{"Sid":"AllowCloudFrontRead","Effect":"Allow",
 "Principal":{"Service":"cloudfront.amazonaws.com"},"Action":"s3:GetObject",
 "Resource":"arn:aws:s3:::$BUCKET/*",
 "Condition":{"StringEquals":{"AWS:SourceArn":"arn:aws:cloudfront::$ACCOUNT_ID:distribution/$DIST"}}}]}
EOF
aws s3api put-bucket-policy --bucket "$BUCKET" --policy file:///tmp/sourcia-bucket-policy.json

if [ "$CHANGED" = "yes" ] && [ "${EDGE_WAIT:-1}" = "1" ]; then
  echo ">> Đợi CloudFront triển khai (5-15 phút). Đây là thời gian chờ bình thường."
  aws cloudfront wait distribution-deployed --id "$DIST"
fi

DOMAIN="$(aws cloudfront get-distribution --id "$DIST" --query 'Distribution.DomainName' --output text)"
echo
echo "Địa chỉ: https://$DOMAIN/"
echo "Đăng nhập: sourcia / (mật khẩu trong SSM, xem edge-setup.sh)"
```

### 2.6 `infra/lab11/deploy-ui.sh`: đưa giao diện lên và làm mới bộ nhớ đệm

```bash
#!/usr/bin/env bash
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/../lab9/common.sh"

aws s3api head-bucket --bucket "$BUCKET" 2>/dev/null || { echo "!! Chưa có bucket. Chạy edge-setup.sh."; exit 1; }

# HTML luôn kiểm tra lại; CSS/JS lưu đệm 5 phút (không có tên băm nên không nên lưu lâu).
aws s3 sync "$ROOT/frontend/" "s3://$BUCKET/" --delete --exclude "*.html" \
  --cache-control "max-age=300"
aws s3 sync "$ROOT/frontend/" "s3://$BUCKET/" --exclude "*" --include "*.html" \
  --cache-control "no-cache"

DIST="$(dist_id)"
if [ -n "$DIST" ]; then
  echo ">> Làm mới bộ nhớ đệm CloudFront"
  aws cloudfront create-invalidation --distribution-id "$DIST" \
    --paths /index.html /app.js /styles.css >/dev/null
fi
echo "Đã triển khai giao diện."
```

### 2.7 `infra/lab11/edge-destroy.sh`: xóa sạch phần CloudFront/S3 (khi kết thúc dự án)

```bash
#!/usr/bin/env bash
# Xóa distribution, function, chính sách, OAC, bucket và bí mật. KHÔNG xóa ALB/ECS/Aurora.
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/../lab9/common.sh"

read -r -p "Gõ 'xoa-edge' để xác nhận: " ANSWER
[ "$ANSWER" = "xoa-edge" ] || { echo "Đã hủy."; exit 1; }

DIST="$(dist_id)"
if [ -n "$DIST" ]; then
  echo ">> Tắt distribution rồi xóa (mất vài phút)"
  aws cloudfront get-distribution-config --id "$DIST" > /tmp/sourcia-cf-get.json
  ETAG="$(python3 -c "import json;print(json.load(open('/tmp/sourcia-cf-get.json'))['ETag'])")"
  python3 - <<'PY'
import json
cfg = json.load(open('/tmp/sourcia-cf-get.json'))['DistributionConfig']
cfg['Enabled'] = False
json.dump(cfg, open('/tmp/sourcia-cf-disable.json', 'w'))
PY
  aws cloudfront update-distribution --id "$DIST" --if-match "$ETAG" \
    --distribution-config file:///tmp/sourcia-cf-disable.json >/dev/null
  aws cloudfront wait distribution-deployed --id "$DIST"
  ETAG="$(aws cloudfront get-distribution --id "$DIST" --query ETag --output text)"
  aws cloudfront delete-distribution --id "$DIST" --if-match "$ETAG"
fi

if aws cloudfront describe-function --name "$AUTH_FN" --stage DEVELOPMENT >/dev/null 2>&1; then
  ETAG="$(aws cloudfront describe-function --name "$AUTH_FN" --stage DEVELOPMENT --query ETag --output text)"
  aws cloudfront delete-function --name "$AUTH_FN" --if-match "$ETAG"
fi

RHP_ID="$(aws cloudfront list-response-headers-policies --type custom \
  --query "ResponseHeadersPolicyList.Items[?ResponseHeadersPolicy.ResponseHeadersPolicyConfig.Name=='$RHP_NAME'].ResponseHeadersPolicy.Id | [0]" --output text)"
if [ -n "$RHP_ID" ] && [ "$RHP_ID" != "None" ]; then
  ETAG="$(aws cloudfront get-response-headers-policy --id "$RHP_ID" --query ETag --output text)"
  aws cloudfront delete-response-headers-policy --id "$RHP_ID" --if-match "$ETAG"
fi

OAC_ID="$(aws cloudfront list-origin-access-controls \
  --query "OriginAccessControlList.Items[?Name=='$OAC_NAME'].Id | [0]" --output text)"
if [ -n "$OAC_ID" ] && [ "$OAC_ID" != "None" ]; then
  ETAG="$(aws cloudfront get-origin-access-control --id "$OAC_ID" --query ETag --output text)"
  aws cloudfront delete-origin-access-control --id "$OAC_ID" --if-match "$ETAG"
fi

aws s3 rb "s3://$BUCKET" --force 2>/dev/null || true
aws ssm delete-parameter --name "$ORIGIN_PARAM" 2>/dev/null || true
aws ssm delete-parameter --name "$AUTH_PARAM" 2>/dev/null || true
echo "Đã xóa phần CloudFront/S3/SSM."
```

### 2.8 Sửa `infra/lab9/up.sh`

`up.sh` cần ba thay đổi để ALB chỉ nhận từ CloudFront và kiểm tra tiêu đề bí mật.

**(a)** Ngay sau dòng `source "$DIR/common.sh"`, thêm:

```bash
ORIGIN_TOKEN="$(origin_token)"
if [ -z "$ORIGIN_TOKEN" ]; then
  echo "!! Chưa có token origin. Hãy chạy ./infra/lab11/edge-setup.sh trước."; exit 1
fi
```

**(b)** Thay dòng `"$DIR/allow-my-ip.sh"` bằng:

```bash
"$DIR/../lab11/alb-access.sh"      # ALB chỉ nhận từ CloudFront (thay cho allow-my-ip.sh)
```

**(c)** Trong khối tạo ALB, thay lệnh `aws elbv2 create-listener ...` (loại chuyển tiếp thẳng) bằng:

```bash
  LISTENER="$(aws elbv2 create-listener --load-balancer-arn "$ALB" --protocol HTTP --port 80 \
    --default-actions 'Type=fixed-response,FixedResponseConfig={StatusCode=403,ContentType=text/plain,MessageBody=Forbidden}' \
    --query 'Listeners[0].ListenerArn' --output text)"
  aws elbv2 create-rule --listener-arn "$LISTENER" --priority 1 \
    --conditions "Field=http-header,HttpHeaderConfig={HttpHeaderName=X-Origin-Verify,Values=[$ORIGIN_TOKEN]}" \
    --actions "Type=forward,TargetGroupArn=$TG" >/dev/null
  aws elbv2 modify-load-balancer-attributes --load-balancer-arn "$ALB" \
    --attributes Key=idle_timeout.timeout_seconds,Value=120 >/dev/null
```

**(d)** Thay các dòng cuối của file (từ `DNS="$(...` đến hết) bằng:

```bash
echo
echo "ALB đã sẵn sàng. Từ giờ ALB chỉ truy cập được qua CloudFront."
if [ -n "$(dist_id)" ]; then
  "$DIR/../lab11/edge-sync.sh"
else
  echo "Chưa có distribution. Chạy ./infra/lab11/edge-sync.sh để tạo."
fi
echo "NHỚ chạy down.sh khi xong. Đồng hồ tiền đang chạy."
```

Giải thích:

- Listener mặc định trả **403**; chỉ request mang **đúng tiêu đề bí mật** mới được chuyển tới ứng dụng (luật ưu tiên 1).
- `idle_timeout=120` giây lớn hơn thời gian chờ origin của CloudFront (60 giây), để ALB không ngắt kết nối trước CloudFront trong lúc request dài (ví dụ DB đang thức dậy).
- Nếu distribution đã có, `up.sh` tự gọi `edge-sync.sh` để trỏ CloudFront sang ALB mới. Đặt `EDGE_WAIT=0` nếu không muốn chờ triển khai xong.

### 2.9 Thêm vào `infra/lab9/status.sh` (trước dòng cuối "SẠCH khi...")

```bash
echo
echo "== CloudFront (không tốn tiền khi nhàn rỗi) =="
aws cloudfront list-distributions \
  --query "DistributionList.Items[].[Id,DomainName,Status,Enabled,Comment]" --output table 2>/dev/null || true
```

### 2.10 Kiểm tra cú pháp

```bash
chmod +x infra/lab9/*.sh infra/lab10/*.sh infra/lab11/*.sh
bash -n infra/lab9/*.sh infra/lab10/*.sh infra/lab11/*.sh && echo "Cú pháp OK"
```

Các script này **an toàn để commit** vì không chứa bí mật (token và mật khẩu chỉ nằm trong SSM).

## Bước 3: Tạo phần luôn có (miễn phí/rẻ)

```bash
./infra/lab11/edge-setup.sh
```

Kết quả: bí mật trong SSM, bucket riêng tư, OAC, chính sách tiêu đề, CloudFront Function đã xuất bản. **Chưa có gì tính tiền theo giờ.** Ghi các tài nguyên vào `docs/aws-resources.md`.

Kiểm tra bucket **không công khai**:

```bash
aws s3api get-public-access-block --bucket sourcia-ui-$(aws sts get-caller-identity --query Account --output text)-$AWS_REGION
```

Cả bốn cờ phải là `true`.

## Bước 4: Bật backend (bắt đầu tính tiền theo giờ)

> **Đặt báo thức.** Ghi giờ bắt đầu vào `docs/aws-resources.md`.

```bash
./infra/lab9/up.sh
```

`up.sh` đã sửa sẽ: đặt security group chỉ cho CloudFront, tạo ALB với listener 403 + luật tiêu đề, tạo service, đợi ổn định. Cuối cùng nó báo chưa có distribution.

Kiểm tra luật của listener:

```bash
ALB=$(aws elbv2 describe-load-balancers --names sourcia-alb --query 'LoadBalancers[0].LoadBalancerArn' --output text)
LISTENER=$(aws elbv2 describe-listeners --load-balancer-arn $ALB --query 'Listeners[0].ListenerArn' --output text)
aws elbv2 describe-rules --listener-arn $LISTENER \
  --query 'Rules[].[Priority,Conditions[0].Field,Actions[0].Type]' --output table
```

Phải thấy luật ưu tiên `1` với điều kiện `http-header` chuyển tiếp (`forward`), và luật mặc định trả lời cố định (`fixed-response`).

## Bước 5: Tạo CloudFront và đưa giao diện lên

```bash
time ./infra/lab11/edge-sync.sh        # tạo distribution, đợi 5-15 phút
./infra/lab11/deploy-ui.sh             # upload giao diện
```

**Thực nghiệm 1: các mốc thời gian.** Ghi lại:

| Việc | Thời gian |
|---|---|
| `edge-sync.sh` (tạo distribution, chờ triển khai) | |
| `deploy-ui.sh` | |

Lấy địa chỉ và mật khẩu:

```bash
CF=$(aws cloudfront list-distributions --query "DistributionList.Items[?Comment=='Sourcia UI and API'].DomainName | [0]" --output text)
echo "https://$CF/"
aws ssm get-parameter --name /sourcia/basic-auth-password --with-decryption --query Parameter.Value --output text
```

Mở địa chỉ trong trình duyệt, đăng nhập với tên `sourcia` và mật khẩu vừa lấy. **Bạn đang xem Sourcia chạy hoàn toàn trên AWS.**

## Bước 6: Kiểm tra luồng đầu-cuối

### 6.1 Bằng giao diện

Làm lại các mục chính của danh sách kiểm tra ở Lab 7, lần này trên địa chỉ CloudFront:

| # | Thao tác | Kết quả mong đợi | Đạt |
|---|---|---|---|
| 1 | Mở địa chỉ khi chưa đăng nhập | Trình duyệt hỏi mật khẩu | [ ] |
| 2 | Đăng nhập, dán JD, bấm "Phân tích JD" | Sang màn xác nhận (có thể chậm nếu DB đang ngủ) | [ ] |
| 3 | Sửa một yêu cầu rồi "Xác nhận" | Hiện bảng kết quả có 40 ứng viên | [ ] |
| 4 | Mở rộng một ứng viên | Thấy 5 tiêu chí kèm bằng chứng | [ ] |
| 5 | Shortlist 2 người, Loại 1 người | Hàng đổi màu, số đếm đúng | [ ] |
| 6 | **Tải lại trang** | Vẫn ở bảng kết quả, quyết định còn nguyên | [ ] |
| 7 | Tải CSV Shortlist | Tải được, tiếng Việt đúng | [ ] |

### 6.2 Bằng script (không cần trình duyệt)

```bash
cd backend
PASS=$(aws ssm get-parameter --name /sourcia/basic-auth-password --with-decryption --query Parameter.Value --output text)
SMOKE_AUTH="sourcia:$PASS" python -m scripts.smoke_remote https://$CF --prefix /api
cd ..
```

Gọi Bedrock một lần, **[TỐN TIỀN NHẸ]**. Kỳ vọng: tất cả `[PASS]`.

## Bước 7: Thực nghiệm

### Thực nghiệm 2: bộ nhớ đệm hoạt động ra sao

```bash
PASS=$(aws ssm get-parameter --name /sourcia/basic-auth-password --with-decryption --query Parameter.Value --output text)
for i in 1 2; do curl -sI -u "sourcia:$PASS" https://$CF/app.js | grep -i -E "x-cache|^age|cache-control|content-type"; echo ---; done
```

Lần 1 thường là `Miss from cloudfront` (hoặc `Hit` nếu đã có sẵn), lần 2 là `Hit from cloudfront` kèm `age`. Sau đó:

1. Sửa nhẹ `frontend/app.js` (thêm một dấu cách ở chú thích).
2. Chạy `./infra/lab11/deploy-ui.sh` (có làm mới bộ nhớ đệm).
3. Gọi lại lệnh trên và xem `x-cache`/`age`.

| | Kết quả |
|---|---|
| Lần 1 `x-cache` | |
| Lần 2 `x-cache` và `age` | |
| Sau invalidation | |
| Vì sao `index.html` dùng `no-cache` còn `app.js` dùng `max-age=300`? | |

Hãy thử đo thời gian: `curl -s -o /dev/null -u "sourcia:$PASS" -w "%{time_total}\n" https://$CF/app.js` so với một lần gọi `POST` tới API. Static file nhanh hơn nhiều vì không phải qua ALB, ECS, DB.

Kiểm tra API **không** được lưu đệm:

```bash
curl -sI -u "sourcia:$PASS" https://$CF/api/health | grep -i -E "x-cache|cache-control"
```

Phải thấy `Miss from cloudfront` (hoặc `Miss` mọi lần), vì dùng chính sách `CachingDisabled`. Nếu API bị lưu đệm, người dùng sẽ thấy kết quả của người khác. Đây là lý do `/api/*` nhất định không lưu đệm.

### Thực nghiệm 3: kiểm tra các lớp bảo vệ

Làm từng việc và ghi kết quả:

| # | Thử | Cách làm | Kỳ vọng | Thực tế |
|---|---|---|---|---|
| 1 | Giao diện không mật khẩu | `curl -s -o /dev/null -w "%{http_code}\n" https://$CF/` | `401` | |
| 2 | API không mật khẩu | `curl -s -o /dev/null -w "%{http_code}\n" https://$CF/api/health` | `401` (chặn tại cạnh mạng, **không chạm ALB, không tốn tiền Bedrock**) | |
| 3 | API có mật khẩu | `curl -s -u "sourcia:$PASS" https://$CF/api/health` | `{"status":"ok"}` | |
| 4 | S3 trực tiếp | `curl -s -o /dev/null -w "%{http_code}\n" https://sourcia-ui-<account>-$AWS_REGION.s3.$AWS_REGION.amazonaws.com/index.html` | `403` (bucket riêng tư) | |
| 5 | ALB trực tiếp | `curl -m 10 -s -o /dev/null -w "%{http_code}\n" http://<DNS của ALB>/health` | Treo rồi hết hạn (security group chặn) | |
| 6 | Tiêu đề bảo mật | Lệnh `curl -sI` ngay dưới bảng | Thấy đủ CSP, HSTS, X-Frame-Options, X-Content-Type-Options, Referrer-Policy | |

Lệnh cho mục 6:

```bash
curl -sI -u "sourcia:$PASS" https://$CF/ | grep -i -E "content-security|strict-transport|x-frame|x-content-type|referrer"
```

Mục 2 là mục quan trọng nhất về chi phí: kẻ lạ gọi API liên tục cũng chỉ nhận 401 từ CloudFront.

### Thực nghiệm 4: CSP thật sự chặn mã lạ

Mở giao diện trong trình duyệt, mở Developer Tools (F12), tab Console, dán:

```javascript
document.body.append(Object.assign(document.createElement("script"), { textContent: "alert('XSS')" }));
```

Kỳ vọng: **không** có hộp thoại `alert`; Console báo `Refused to execute inline script because it violates the following Content Security Policy directive...`. Đây là lớp bảo vệ thứ hai sau việc Lab 7 chỉ dùng `textContent`: ngay cả khi sau này có lỗ hổng chèn mã, trình duyệt cũng từ chối chạy.

Ghi lại thông báo bạn thấy.

### Thực nghiệm 5: nỗi đau của việc ALB đổi địa chỉ

Đây là thực nghiệm **tùy chọn** (mất khoảng 25-35 phút chờ) nhưng rất đáng giá.

```bash
./infra/lab9/down.sh
time ./infra/lab9/up.sh      # tạo ALB mới (địa chỉ mới), tự gọi edge-sync và đợi CloudFront
```

Ghi lại: tổng thời gian từ lúc `up.sh` đến khi giao diện chạy lại được; ALB mới có địa chỉ khác địa chỉ cũ không (xem `aws elbv2 describe-load-balancers`); trong lúc chờ CloudFront triển khai, API trả mã gì?

| | Kết quả |
|---|---|
| Thời gian `up.sh` tổng cộng | |
| Phần chờ CloudFront | |
| API trả mã gì trong lúc chờ? | |

**Kết luận cần rút ra:** mỗi lần tạo lại ALB là một lần phải sửa và chờ CloudFront. Giải pháp thật là cho ALB **một tên cố định** (bản ghi Route 53 trỏ vào nó) để CloudFront không bao giờ phải biết địa chỉ ALB thật. Đó là Lab 12.

## Bước 8: Tắt và dọn dẹp (bắt buộc)

```bash
./infra/lab9/down.sh          # xóa ALB và service (dừng tiền theo giờ)
./infra/lab9/status.sh
```

**Phần luôn có** (S3, CloudFront, SSM, function, OAC) gần như miễn phí và có thể để lại. Khi `down.sh` xong, địa chỉ CloudFront vẫn mở được (có mật khẩu) và giao diện vẫn hiện, nhưng gọi API sẽ lỗi vì ALB không còn. Đó là bình thường.

**Quy trình cuối buổi:**

- [ ] `down.sh` đã chạy, `status.sh` không còn ALB/task
- [ ] Aurora ở trạng thái ACU = 0 (xem Lab 10)
- [ ] `docs/aws-resources.md` đã cập nhật (distribution, bucket, SSM, function...)
- [ ] Mật khẩu **không** nằm trong file nào, tin nhắn nào hay lịch sử lệnh
- [ ] Tắt báo thức
- [ ] Ngày hôm sau xem Cost Explorer: dòng CloudFront, S3, SSM gần bằng 0; dòng ELB/ECS/RDS như Lab 9-10

**Xóa hoàn toàn phần CloudFront** (chỉ khi kết thúc dự án): `./infra/lab11/edge-destroy.sh`. Việc xóa distribution mất khoảng 10-15 phút vì phải tắt trước.

## Bước 9: Commit

```bash
git checkout -b lab-11-cloudfront
git add .
git commit -m "Lab 11: S3 + CloudFront (OAC), /api via ALB, origin-verify header, basic auth, CSP"
```

Kiểm tra `git status` không có mật khẩu hay token nào.

---

## Ghi chú về scale và kiến trúc (đọc để hiểu, chưa cần làm)

- **Vì sao OAC thay cho bucket công khai hay "website hosting":** bucket luôn riêng tư; chỉ distribution của bạn đọc được (điều kiện `AWS:SourceArn`). Chế độ "website hosting" của S3 buộc bucket phải công khai.
- **Vì sao `/api/*` không lưu đệm nhưng giao diện thì có:** giao diện giống nhau cho mọi người; API trả dữ liệu theo từng yêu cầu và (sau này) theo từng người dùng. Lưu đệm nhầm có thể làm lộ dữ liệu của người này cho người khác.
- **Tên file có băm:** ở lab dùng `max-age=300` kèm invalidation vì giao diện không có bước build. Khi thêm công cụ build, đặt tên file kèm mã băm (`app.3f9a1c.js`) và cho lưu đệm một năm: nhanh hơn và không cần invalidation.
- **Giới hạn thời gian của CloudFront:** mặc định 30 giây, lab nâng lên 60 giây (mức tối đa không cần xin thêm). Request dài hơn thế cần thiết kế bất đồng bộ (tạo việc rồi hỏi trạng thái) chứ không nên cố tăng.
- **WAF (tùy chọn, tính tiền cố định hằng tháng):** thêm luật giới hạn tốc độ theo IP và luật quản lý sẵn của AWS tại CloudFront. Hợp lý khi mở cho nhiều người; tại lab này mật khẩu và Budget đã đủ cho demo.
- **Đăng nhập thật:** thay Basic bằng Amazon Cognito (hoặc nhà cung cấp OAuth), kiểm tra token tại cạnh mạng hoặc ở API, và ghi `user_id` vào bảng `decisions` (đã nhắc ở Lab 7).
- **Nhật ký:** bật CloudFront standard logging (ghi vào một bucket S3 riêng) khi cần điều tra. Chú ý chính nhật ký cũng là dữ liệu cần chính sách lưu trữ.
- **Mã hóa đoạn CloudFront → ALB:** hiện là HTTP. Cách chuẩn: tên miền riêng cho origin + chứng chỉ ACM trên ALB + `OriginProtocolPolicy: https-only`. Cần có tên miền, nên làm ở Lab 12.
- **Một vùng:** distribution là dịch vụ toàn cầu; còn ALB/ECS/Aurora nằm một region. Người dùng ở xa vẫn có độ trễ khi gọi API (không lưu đệm) dù tải giao diện nhanh.
- **Chi phí duy trì demo cho CV:** nếu muốn demo luôn sẵn sàng, ALB + địa chỉ IPv4 + task chạy 24/7 là khoản đáng kể (cỡ vài chục USD mỗi tháng, ước lượng). Có thể bật theo lịch hoặc bật khi có buổi phỏng vấn. Ghi lại bạn chọn gì ở Lab 14.

## Checklist hoàn thành Lab 11

- [ ] `python -m pytest -v` pass, gồm 2 test CSP
- [ ] `smoke_remote.py` đã có `--prefix` và `SMOKE_AUTH`
- [ ] `bash -n infra/lab9/*.sh infra/lab10/*.sh infra/lab11/*.sh` không báo lỗi
- [ ] `edge-setup.sh` xong, bucket có đủ 4 cờ chặn truy cập công khai
- [ ] `up.sh` (đã sửa) tạo ALB với luật tiêu đề; `describe-rules` cho thấy luật 1 và mặc định 403
- [ ] `edge-sync.sh` tạo xong distribution; mở được `https://<...>.cloudfront.net/` và đăng nhập
- [ ] Bảng kiểm tra giao diện (7 mục) và `smoke_remote` đều đạt
- [ ] Thực nghiệm 2 (bộ nhớ đệm), 3 (6 lớp bảo vệ), 4 (CSP) đã điền
- [ ] `down.sh` đã chạy và `status.sh` sạch
- [ ] `docs/aws-resources.md` đã cập nhật
- [ ] Đã commit trên nhánh `lab-11-cloudfront`

## Lỗi thường gặp

| Triệu chứng | Cách xử lý |
|---|---|
| `create-distribution`: `AccessDenied ... account must be verified` | Tài khoản AWS mới đôi khi cần xác minh trước khi dùng CloudFront. Mở một case hỗ trợ (hỗ trợ cơ bản miễn phí cho vấn đề tài khoản/thanh toán). |
| `403` khi mở `/` dù đã đăng nhập | File chưa được upload (`deploy-ui.sh`), hoặc chính sách bucket sai ID distribution (chạy lại `edge-sync.sh` để ghi lại chính sách). |
| Hộp mật khẩu hiện lặp lại | Sai mật khẩu; lấy lại từ SSM. Hoặc trình duyệt giữ mật khẩu cũ: dùng cửa sổ ẩn danh. |
| `/api/...` trả `403 Forbidden` (chữ "Forbidden") | Tiêu đề `X-Origin-Verify` không khớp với luật ALB. Xem `describe-rules`; chạy `edge-sync.sh` để đồng bộ token. Nếu ALB cũ vẫn còn từ trước khi sửa `up.sh`, `down.sh` rồi `up.sh` lại. |
| `/api/...` trả `502` hoặc `504` | ALB chưa chạy hoặc CloudFront chưa trỏ đúng địa chỉ ALB hiện tại (chạy `edge-sync.sh` và đợi triển khai); hoặc task chưa khỏe (xem log); hoặc request quá 60 giây. |
| `/api/...` trả `401` dù đã đăng nhập ở giao diện | Công cụ gọi API (curl, script) chưa gửi mật khẩu: dùng `-u` hoặc `SMOKE_AUTH`. |
| Sửa `app.js` nhưng không thấy đổi | Bộ nhớ đệm trình duyệt hoặc CloudFront. Chạy `deploy-ui.sh` (có invalidation) rồi tải lại cứng (Ctrl/Cmd + Shift + R). |
| Console báo `Refused to ... violates Content Security Policy` | Giao diện dùng thứ CSP cấm (script nội tuyến, `style=`, tải từ miền khác). Sửa mã giao diện thay vì nới CSP. Test `test_frontend_csp.py` giúp phát hiện sớm. |
| `RulesPerSecurityGroupLimitExceeded` khi chạy `alb-access.sh` | Prefix list của CloudFront chiếm nhiều chỗ trong hạn mức. Xóa quy tắc thừa khác trong security group của ALB. |
| `aws cloudfront wait distribution-deployed` rất lâu | Bình thường: 5-15 phút, đôi khi lâu hơn. Không hủy giữa chừng. |
| `update-distribution`: `PreconditionFailed` | ETag cũ. Chạy lại script (nó lấy ETag mới). |
| `delete-distribution`: `DistributionNotDisabled` | Chưa đợi triển khai sau khi tắt. Chạy lại `edge-destroy.sh` hoặc `aws cloudfront wait distribution-deployed`. |
| `describe-function` / `publish-function` lỗi ETag | Dùng ETag của stage `DEVELOPMENT` ngay trước khi xuất bản (script đã làm vậy). |
| `NoSuchBucket` / `BucketAlreadyOwnedByYou` | Tên bucket gồm số tài khoản và region nên hiếm khi trùng; nếu gặp lỗi thứ hai, kiểm tra đang dùng đúng `AWS_REGION`. |
| Bấm nút trong giao diện không phản hồi | Mở Console xem lỗi (CSP, 401, 5xx). Giao diện báo lỗi đỏ ở đầu trang nếu API lỗi. |

## Câu hỏi tự kiểm tra

1. Vì sao dùng Origin Access Control thay vì mở bucket S3 công khai?
2. Vì sao `/api/*` không được lưu đệm, còn giao diện thì có?
3. Ba lớp bảo vệ trước địa chỉ công khai là gì, và lớp nào bảo vệ chi phí Bedrock tốt nhất?
4. Điểm yếu của tiêu đề `X-Origin-Verify` trong lab này là gì, và Lab 12 sẽ sửa thế nào?
5. Vì sao mỗi lần tạo lại ALB lại phải cập nhật CloudFront, và giải pháp lâu dài là gì?
6. CSP giúp gì khi giao diện đã chỉ dùng `textContent`?

*(Đáp án: 1. Bucket luôn riêng tư; chỉ distribution của bạn đọc được nhờ điều kiện `SourceArn`, nên không có đường truy cập công khai nào tới file gốc. 2. Giao diện giống nhau cho mọi người nên lưu đệm an toàn và nhanh; API trả dữ liệu theo từng yêu cầu/người dùng, lưu đệm nhầm có thể lộ dữ liệu người này cho người khác. 3. Mật khẩu ở CloudFront, ALB chỉ nhận dải IP CloudFront, tiêu đề bí mật; mật khẩu ở CloudFront bảo vệ chi phí tốt nhất vì kẻ lạ bị chặn trước khi tới ALB, ECS hay Bedrock. 4. Đoạn CloudFront tới ALB là HTTP nên tiêu đề có thể bị đọc trên đường truyền; Lab 12 dùng tên miền riêng và chứng chỉ để chuyển sang HTTPS giữa CloudFront và ALB. 5. Địa chỉ ALB do AWS đặt và đổi mỗi lần tạo lại, còn CloudFront trỏ thẳng vào địa chỉ đó; giải pháp là một tên cố định (bản ghi Route 53) trỏ vào ALB để CloudFront chỉ biết tên đó. 6. Đó là lớp phòng thủ thứ hai: dù sau này có lỗ hổng cho phép chèn mã, trình duyệt vẫn từ chối chạy script không nằm trong nguồn được cho phép.)*

---

**Tiếp theo:** Lab 12, Route 53 và ACM: đặt tên `sourcia.nicolethedev.top` cho CloudFront, thêm một tên cố định cho ALB để hết nỗi đau "đổi địa chỉ", và chuyển đoạn CloudFront → ALB sang HTTPS. Lab đó cũng cần bạn cho biết tên miền `nicolethedev.top` hiện đang được quản lý ở đâu.