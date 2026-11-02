#!/usr/bin/env bash
# Liệt kê các tài nguyên TÍNH TIỀN THEO GIỜ trong region hiện tại.
set -uo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/common.sh"

echo "== Region: $AWS_REGION =="
echo
echo "== ALB (tính tiền theo giờ; không dừng được, chỉ xóa) =="
aws elbv2 describe-load-balancers \
  --query "LoadBalancers[].[LoadBalancerName,State.Code]" --output table 2>/dev/null || true
echo
echo "== ECS service (desired/running > 0 nghĩa là đang tính tiền) =="
aws ecs describe-services --cluster "$CLUSTER" --services "$SERVICE" \
  --query "services[].[serviceName,status,desiredCount,runningCount]" --output table 2>/dev/null \
  || echo "(không có cluster/service)"
echo
echo "== Task đang chạy trong cluster =="
aws ecs list-tasks --cluster "$CLUSTER" --query "taskArns" --output text 2>/dev/null || echo "(không có)"
echo
echo "== NAT Gateway (đắt; lab này không dùng, phải trống) =="
aws ec2 describe-nat-gateways --filter Name=state,Values=available,pending \
  --query "NatGateways[].[NatGatewayId,State]" --output table
echo
echo "== Elastic IP (không gắn vào đâu vẫn bị tính tiền) =="
aws ec2 describe-addresses --query "Addresses[].[PublicIp,AssociationId]" --output table
echo
echo "SẠCH khi: không có ALB, service không tồn tại (hoặc desired=0), không có task, NAT và Elastic IP trống."