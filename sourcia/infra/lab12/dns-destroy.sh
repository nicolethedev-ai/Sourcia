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