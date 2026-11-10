#!/usr/bin/env bash
# Security group của ALB: chỉ cho dải IP "origin-facing" của CloudFront vào cổng 80.
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/../lab9/common.sh"

ALB_SG="$(sg_id "$ALB_SG_NAME")"
PL="$(aws ec2 describe-managed-prefix-lists \
  --filters Name=prefix-list-name,Values=com.amazonaws.global.cloudfront.origin-facing \
  --query 'PrefixLists[0].PrefixListId' --output text)"
if [ -z "$PL" ] || [ "$PL" = "None" ]; then
  echo "!! Không tìm thấy prefix list của CloudFront ở region $AWS_REGION"; exit 1
fi

# Xóa mọi quy tắc cũ (ví dụ IP /32 của Lab 9), chỉ giữ đúng quy tắc mới.
EXISTING="$(aws ec2 describe-security-groups --group-ids "$ALB_SG" \
  --query 'SecurityGroups[0].IpPermissions' --output json)"
if [ "$EXISTING" != "[]" ]; then
  aws ec2 revoke-security-group-ingress --group-id "$ALB_SG" --ip-permissions "$EXISTING" >/dev/null
fi
# aws ec2 authorize-security-group-ingress --group-id "$ALB_SG" \
#   --ip-permissions "IpProtocol=tcp,FromPort=80,ToPort=80,PrefixListIds=[{PrefixListId=$PL,Description=CloudFront}]" >/dev/null
# echo "ALB chỉ nhận HTTP:80 từ prefix list CloudFront ($PL)"
# 
aws ec2 authorize-security-group-ingress --group-id "$ALB_SG" \
  --ip-permissions "IpProtocol=tcp,FromPort=443,ToPort=443,PrefixListIds=[{PrefixListId=$PL,Description=CloudFront}]" >/dev/null
echo "ALB chỉ nhận HTTPS:443 từ prefix list CloudFront ($PL)"