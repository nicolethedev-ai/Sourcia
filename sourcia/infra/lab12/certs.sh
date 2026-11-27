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