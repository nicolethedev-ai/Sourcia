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