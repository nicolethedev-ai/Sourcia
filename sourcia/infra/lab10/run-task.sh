#!/usr/bin/env bash
# Dùng: ./run-task.sh python -m scripts.migrate
# Chạy một container một lần với cùng image, quyền và bí mật như service, rồi in log.
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/../lab9/common.sh"

[ "$#" -ge 1 ] || { echo "Cách dùng: run-task.sh <lệnh...>"; exit 1; }
COMMAND_JSON="$(python3 -c 'import json,sys; print(json.dumps(sys.argv[1:]))' "$@")"
TASK_SG="$(sg_id "$TASK_SG_NAME")"
read -r SUBNET_A SUBNET_B _ <<< "$(default_subnets)"

TASK_ARN="$(aws ecs run-task --cluster "$CLUSTER" --task-definition "$FAMILY" \
  --launch-type FARGATE --count 1 \
  --network-configuration "awsvpcConfiguration={subnets=[$SUBNET_A,$SUBNET_B],securityGroups=[$TASK_SG],assignPublicIp=ENABLED}" \
  --overrides "{\"containerOverrides\":[{\"name\":\"api\",\"command\":$COMMAND_JSON}]}" \
  --query 'tasks[0].taskArn' --output text)"
if [ -z "$TASK_ARN" ] || [ "$TASK_ARN" = "None" ]; then
  echo "!! Không chạy được task. Kiểm tra: đã deploy.sh chưa, cluster có tồn tại không."
  exit 1
fi
TASK_ID="${TASK_ARN##*/}"
echo ">> Task $TASK_ID đang chạy (tính tiền Fargate trong vài chục giây)"
aws ecs wait tasks-stopped --cluster "$CLUSTER" --tasks "$TASK_ARN"
sleep 5   # chờ log kịp đẩy lên CloudWatch

EXIT_CODE="$(aws ecs describe-tasks --cluster "$CLUSTER" --tasks "$TASK_ARN" \
  --query 'tasks[0].containers[0].exitCode' --output text)"
REASON="$(aws ecs describe-tasks --cluster "$CLUSTER" --tasks "$TASK_ARN" \
  --query 'tasks[0].stoppedReason' --output text)"
echo ">> ===== Log ====="
aws logs get-log-events --log-group-name "$LOG_GROUP" --log-stream-name "api/api/$TASK_ID" \
  --query 'events[].message' --output text 2>/dev/null | tr '\t' '\n' || echo "(chưa có log)"
echo ">> Mã thoát: $EXIT_CODE | Lý do dừng: $REASON"
[ "$EXIT_CODE" = "0" ]