#!/usr/bin/env bash
# Đưa distribution về trạng thái mong muốn: tên miền riêng, chứng chỉ, nguồn API qua HTTPS bằng tên cố định.
# Chạy lại an toàn (không đổi gì thì không triển khai lại). CloudFront cần 5-15 phút khi có thay đổi.
set -euo pipefail
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$DIR/../lab9/common.sh"

DIST="$(dist_id)"
[ -n "$DIST" ] || { echo "!! Chưa có distribution. Hãy làm Lab 11 (edge-sync.sh) trước."; exit 1; }
ZONE="$(zone_id)"
[ -n "$ZONE" ] || { echo "!! Chưa có hosted zone."; exit 1; }
TOKEN="$(origin_token)"

CF_CERT="$(cert_arn us-east-1 "$SITE_DOMAIN")"
[ -n "$CF_CERT" ] || { echo "!! Chưa có chứng chỉ cho $SITE_DOMAIN. Chạy certs.sh."; exit 1; }
STATUS="$(aws acm describe-certificate --region us-east-1 --certificate-arn "$CF_CERT" \
  --query Certificate.Status --output text)"
[ "$STATUS" = "ISSUED" ] || { echo "!! Chứng chỉ chưa ISSUED (đang $STATUS)."; exit 1; }

aws cloudfront get-distribution-config --id "$DIST" > /tmp/sourcia-cf-get.json
ETAG="$(python3 -c "import json;print(json.load(open('/tmp/sourcia-cf-get.json'))['ETag'])")"

CHANGED="$(python3 - "$SITE_DOMAIN" "$ORIGIN_DOMAIN" "$CF_CERT" "$TOKEN" <<'PY'
import json, sys
site, origin_domain, cert, token = sys.argv[1:5]
cfg = json.load(open('/tmp/sourcia-cf-get.json'))['DistributionConfig']
before = json.dumps(cfg, sort_keys=True)
cfg['Aliases'] = {'Quantity': 1, 'Items': [site]}
cfg['ViewerCertificate'] = {
    'ACMCertificateArn': cert, 'SSLSupportMethod': 'sni-only',
    'MinimumProtocolVersion': 'TLSv1.2_2021', 'CloudFrontDefaultCertificate': False,
}
for origin in cfg['Origins']['Items']:
    if origin['Id'] == 'alb-api':
        origin['DomainName'] = origin_domain
        origin['CustomOriginConfig']['OriginProtocolPolicy'] = 'https-only'
        origin['CustomHeaders']['Items'][0]['HeaderValue'] = token
after = json.dumps(cfg, sort_keys=True)
json.dump(cfg, open('/tmp/sourcia-cf-new.json', 'w'))
print('yes' if before != after else 'no')
PY
)"

if [ "$CHANGED" = "yes" ]; then
  echo ">> Cập nhật distribution (tên miền, chứng chỉ, nguồn HTTPS)"
  aws cloudfront update-distribution --id "$DIST" --if-match "$ETAG" \
    --distribution-config file:///tmp/sourcia-cf-new.json >/dev/null
  echo ">> Đợi CloudFront triển khai (5-15 phút)..."
  aws cloudfront wait distribution-deployed --id "$DIST"
else
  echo ">> Distribution đã đúng cấu hình."
fi

CF_DOMAIN="$(aws cloudfront get-distribution --id "$DIST" --query 'Distribution.DomainName' --output text)"
cat > /tmp/sourcia-site-alias.json <<EOF
{"Changes":[
 {"Action":"UPSERT","ResourceRecordSet":{"Name":"$SITE_DOMAIN","Type":"A",
   "AliasTarget":{"HostedZoneId":"$CF_HOSTED_ZONE_ID","DNSName":"$CF_DOMAIN","EvaluateTargetHealth":false}}},
 {"Action":"UPSERT","ResourceRecordSet":{"Name":"$SITE_DOMAIN","Type":"AAAA",
   "AliasTarget":{"HostedZoneId":"$CF_HOSTED_ZONE_ID","DNSName":"$CF_DOMAIN","EvaluateTargetHealth":false}}}
]}
EOF
CHANGE="$(aws route53 change-resource-record-sets --hosted-zone-id "$ZONE" \
  --change-batch file:///tmp/sourcia-site-alias.json --query ChangeInfo.Id --output text)"
aws route53 wait resource-record-sets-changed --id "$CHANGE"

echo
echo "Xong: https://$SITE_DOMAIN/"