#!/usr/bin/env bash
# Tạo các tài nguyên MIỄN PHÍ hoặc RẺ. Chạy lại nhiều lần vẫn an toàn (bỏ qua cái đã có).
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/common.sh"

echo ">> ECR repository (lưu image) + chính sách chỉ giữ 5 image mới nhất"
if ! aws ecr describe-repositories --repository-names "$REPO" >/dev/null 2>&1; then
  aws ecr create-repository --repository-name "$REPO" \
    --image-scanning-configuration scanOnPush=true \
    --tags Key=Project,Value=sourcia >/dev/null
fi
aws ecr put-lifecycle-policy --repository-name "$REPO" --lifecycle-policy-text '{
  "rules": [{"rulePriority": 1, "description": "Giu 5 image moi nhat",
    "selection": {"tagStatus": "any", "countType": "imageCountMoreThan", "countNumber": 5},
    "action": {"type": "expire"}}]}' >/dev/null

echo ">> Nhóm log, lưu 7 ngày"
aws logs create-log-group --log-group-name "$LOG_GROUP" 2>/dev/null || true
aws logs put-retention-policy --log-group-name "$LOG_GROUP" --retention-in-days 7

echo ">> IAM: execution role (để ECS kéo image và ghi log)"
TRUST='{"Version":"2012-10-17","Statement":[{"Effect":"Allow","Principal":{"Service":"ecs-tasks.amazonaws.com"},"Action":"sts:AssumeRole"}]}'
for role in "$EXEC_ROLE" "$TASK_ROLE"; do
  if ! aws iam get-role --role-name "$role" >/dev/null 2>&1; then
    aws iam create-role --role-name "$role" --assume-role-policy-document "$TRUST" \
      --tags Key=Project,Value=sourcia >/dev/null
  fi
done
aws iam attach-role-policy --role-name "$EXEC_ROLE" \
  --policy-arn arn:aws:iam::aws:policy/service-role/AmazonECSTaskExecutionRolePolicy

echo ">> IAM: task role (quyền của CODE trong container: chỉ Bedrock và Lambda sourcia-*)"
cat > /tmp/sourcia-task-policy.json <<EOF
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "InvokeBedrockModels",
      "Effect": "Allow",
      "Action": "bedrock:InvokeModel",
      "Resource": [
        "arn:aws:bedrock:*:${ACCOUNT_ID}:inference-profile/*",
        "arn:aws:bedrock:*::foundation-model/*",
        "arn:aws:bedrock:::foundation-model/*"
      ]
    },
    {
      "Sid": "InvokeSourciaLambdas",
      "Effect": "Allow",
      "Action": "lambda:InvokeFunction",
      "Resource": "arn:aws:lambda:${LAMBDA_REGION}:${ACCOUNT_ID}:function:sourcia-*"
    }
  ]
}
EOF
# Kiểm tra số tài khoản đã được thay vào (bài học từ Lab 8)
grep -q "$ACCOUNT_ID" /tmp/sourcia-task-policy.json || { echo "!! Policy thiếu số tài khoản"; exit 1; }
aws iam put-role-policy --role-name "$TASK_ROLE" --policy-name sourcia-task-permissions \
  --policy-document file:///tmp/sourcia-task-policy.json

echo ">> ECS cluster (miễn phí)"
if [ "$(aws ecs describe-clusters --clusters "$CLUSTER" --query 'clusters[0].status' --output text)" != "ACTIVE" ]; then
  aws ecs create-cluster --cluster-name "$CLUSTER" --tags key=Project,value=sourcia >/dev/null
fi

echo ">> Security group (miễn phí)"
VPC_ID="$(vpc_id)"
if [ "$VPC_ID" = "None" ]; then
  echo "!! Region $AWS_REGION chưa có default VPC. Tạo bằng: aws ec2 create-default-vpc"
  exit 1
fi
ensure_sg() {
  local name="$1" desc="$2" id
  id="$(sg_id "$name")"
  if [ "$id" = "None" ]; then
    id="$(aws ec2 create-security-group --group-name "$name" --description "$desc" \
      --vpc-id "$VPC_ID" \
      --tag-specifications 'ResourceType=security-group,Tags=[{Key=Project,Value=sourcia}]' \
      --query GroupId --output text)"
  fi
  echo "$id"
}
ALB_SG="$(ensure_sg "$ALB_SG_NAME" "Sourcia ALB - only my IP")"
TASK_SG="$(ensure_sg "$TASK_SG_NAME" "Sourcia tasks - only from ALB")"
# Task chỉ nhận cổng 8000 từ security group của ALB. Đã có thì bỏ qua lỗi trùng.
aws ec2 authorize-security-group-ingress --group-id "$TASK_SG" --protocol tcp --port 8000 \
  --source-group "$ALB_SG" >/dev/null 2>&1 || true

echo ">> Target group (miễn phí), kiểm tra sức khỏe tại /health"
TG="$(aws elbv2 describe-target-groups --names "$TG_NAME" \
  --query 'TargetGroups[0].TargetGroupArn' --output text 2>/dev/null || true)"
if [ -z "$TG" ] || [ "$TG" = "None" ]; then
  TG="$(aws elbv2 create-target-group --name "$TG_NAME" --protocol HTTP --port 8000 \
    --target-type ip --vpc-id "$VPC_ID" --health-check-path /health \
    --health-check-interval-seconds 15 --healthy-threshold-count 2 \
    --unhealthy-threshold-count 3 --tags Key=Project,Value=sourcia \
    --query 'TargetGroups[0].TargetGroupArn' --output text)"
fi
# Mặc định ALB đợi 300 giây trước khi gỡ task; rút xuống 30 giây cho nhanh.
aws elbv2 modify-target-group-attributes --target-group-arn "$TG" \
  --attributes Key=deregistration_delay.timeout_seconds,Value=30 >/dev/null

echo
echo "Xong. Các tài nguyên trên đều MIỄN PHÍ hoặc rất rẻ. CHƯA có gì tính tiền theo giờ."