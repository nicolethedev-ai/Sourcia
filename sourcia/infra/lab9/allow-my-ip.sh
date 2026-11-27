#!/usr/bin/env bash
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/common.sh"

ALB_SG="$(sg_id "$ALB_SG_NAME")"
MY_IP="$(curl -s https://checkip.amazonaws.com | tr -d '[:space:]')"
if ! [[ "$MY_IP" =~ ^[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+$ ]]; then
  echo "!! Không lấy được IP công khai (nhận được: '$MY_IP')"; exit 1
fi

# Xóa mọi quy tắc cũ (IP cũ), rồi chỉ thêm đúng IP hiện tại. KHÔNG BAO GIỜ dùng 0.0.0.0/0.
EXISTING="$(aws ec2 describe-security-groups --group-ids "$ALB_SG" \
  --query 'SecurityGroups[0].IpPermissions' --output json)"
if [ "$EXISTING" != "[]" ]; then
  aws ec2 revoke-security-group-ingress --group-id "$ALB_SG" --ip-permissions "$EXISTING" >/dev/null
fi
aws ec2 authorize-security-group-ingress --group-id "$ALB_SG" \
  --protocol tcp --port 80 --cidr "$MY_IP/32" >/dev/null
echo "ALB chỉ nhận HTTP từ $MY_IP/32"