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