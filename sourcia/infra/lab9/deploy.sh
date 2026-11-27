#!/usr/bin/env bash
# Dùng: ./deploy.sh <tag>   ví dụ: ./deploy.sh v1
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/common.sh"

TAG="${1:?Cách dùng: deploy.sh <tag>, ví dụ v1}"

aws ecr get-login-password | docker login --username AWS --password-stdin \
  "$ACCOUNT_ID.dkr.ecr.$AWS_REGION.amazonaws.com"

# Build cho ARM64 (khớp với task definition), kể cả khi máy bạn là Intel.
docker build --platform linux/arm64 -t "$IMAGE_URI:$TAG" "$ROOT/backend"
docker push "$IMAGE_URI:$TAG"

TASKDEF="$(register_taskdef "$TAG")"
echo ">> Task definition mới: $TASKDEF"

if [ "$(service_status)" = "ACTIVE" ]; then
  echo ">> Service đang chạy: triển khai cuốn chiếu (rolling) sang bản mới"
  aws ecs update-service --cluster "$CLUSTER" --service "$SERVICE" \
    --task-definition "$TASKDEF" >/dev/null
  aws ecs wait services-stable --cluster "$CLUSTER" --services "$SERVICE"
  echo ">> Triển khai xong."
else
  echo ">> Chưa có service. Chạy up.sh để bật (bắt đầu tính tiền theo giờ)."
fi