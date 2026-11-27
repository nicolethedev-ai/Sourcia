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