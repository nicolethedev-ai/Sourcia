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

echo
echo "== Route 53 (vùng DNS tính phí cố định hằng tháng) =="
aws route53 list-hosted-zones --query "HostedZones[].[Name,Id,ResourceRecordSetCount]" --output table
echo "== Chứng chỉ ACM (miễn phí) =="
aws acm list-certificates --region us-east-1 --query "CertificateSummaryList[].[DomainName,Status]" --output table
aws acm list-certificates --query "CertificateSummaryList[].[DomainName,Status]" --output table

echo "SẠCH khi: không ALB, service không tồn tại, không task, không NAT/Elastic IP. Aurora: ACU = 0 (tạm dừng); xóa hẳn bằng infra/lab10/db-destroy.sh."

echo
echo "== CloudFront (không tốn tiền khi nhàn rỗi) =="
aws cloudfront list-distributions \
  --query "DistributionList.Items[].[Id,DomainName,Status,Enabled,Comment]" --output table 2>/dev/null || true

echo
echo "== Aurora (lưu trữ luôn tính tiền; tính toán chỉ khi ACU > 0) =="
aws rds describe-db-clusters \
  --query "DBClusters[?starts_with(DBClusterIdentifier,'sourcia')].[DBClusterIdentifier,Status,ServerlessV2ScalingConfiguration.MinCapacity,ServerlessV2ScalingConfiguration.MaxCapacity]" \
  --output table
echo "-- ACU trong 15 phút gần nhất (0 = đang tạm dừng) --"
db_capacity 2>/dev/null || echo "(chưa có số liệu)"