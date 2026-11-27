#!/usr/bin/env bash
# Xóa service (dừng tiền Fargate) và ALB (dừng tiền ALB). Giữ lại mọi thứ miễn phí để bật lại nhanh.
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/common.sh"

if [ "$(service_status)" = "ACTIVE" ]; then
  echo ">> Xóa ECS service"
  aws ecs delete-service --cluster "$CLUSTER" --service "$SERVICE" --force >/dev/null
  aws ecs wait services-inactive --cluster "$CLUSTER" --services "$SERVICE"
fi

"$(dirname "${BASH_SOURCE[0]}")/../lab12/dns-alias.sh" delete || true

ALB="$(alb_arn)"
if [ -n "$ALB" ] && [ "$ALB" != "None" ]; then
  echo ">> Xóa ALB (kèm listener)"
  aws elbv2 delete-load-balancer --load-balancer-arn "$ALB"
  aws elbv2 wait load-balancers-deleted --load-balancer-arns "$ALB"
fi

echo
echo "Đã tắt. Chạy ./status.sh để xác nhận không còn gì tính tiền theo giờ."