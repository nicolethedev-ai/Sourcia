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