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