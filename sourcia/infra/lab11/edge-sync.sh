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