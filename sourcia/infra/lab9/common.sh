#!/usr/bin/env bash
# Biến và hàm dùng chung cho Lab 9. Các script khác gọi: source common.sh

: "${AWS_REGION:=us-east-1}"
export AWS_PROFILE="${AWS_PROFILE:-sourcia}"
export AWS_DEFAULT_REGION="$AWS_REGION"

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")/../.." && pwd)"
ACCOUNT_ID="$(aws sts get-caller-identity --query Account --output text)"
LAMBDA_REGION="${LAMBDA_REGION:-$AWS_REGION}"

APP=sourcia
CLUSTER=$APP-cluster
SERVICE=$APP-api
FAMILY=$APP-api
REPO=$APP-api
TG_NAME=$APP-api-tg
ALB_NAME=$APP-alb
ALB_SG_NAME=$APP-alb-sg
TASK_SG_NAME=$APP-task-sg
LOG_GROUP=/ecs/$APP-api
EXEC_ROLE=$APP-ecs-exec-role
TASK_ROLE=$APP-ecs-task-role
IMAGE_URI="$ACCOUNT_ID.dkr.ecr.$AWS_REGION.amazonaws.com/$REPO"

vpc_id() {
  aws ec2 describe-vpcs --filters Name=isDefault,Values=true \
    --query 'Vpcs[0].VpcId' --output text
}

default_subnets() {
  aws ec2 describe-subnets \
    --filters "Name=vpc-id,Values=$(vpc_id)" Name=default-for-az,Values=true \
    --query 'Subnets[].SubnetId' --output text
}

sg_id() {
  aws ec2 describe-security-groups \
    --filters "Name=group-name,Values=$1" "Name=vpc-id,Values=$(vpc_id)" \
    --query 'SecurityGroups[0].GroupId' --output text
}

tg_arn() {
  aws elbv2 describe-target-groups --names "$TG_NAME" \
    --query 'TargetGroups[0].TargetGroupArn' --output text
}

alb_arn() {   # in rỗng nếu ALB không tồn tại
  aws elbv2 describe-load-balancers --names "$ALB_NAME" \
    --query 'LoadBalancers[0].LoadBalancerArn' --output text 2>/dev/null || true
}

service_status() {
  aws ecs describe-services --cluster "$CLUSTER" --services "$SERVICE" \
    --query 'services[0].status' --output text 2>/dev/null || true
}

# Đăng ký một phiên bản task definition mới dùng image có thẻ $1, in ra ARN của nó.
register_taskdef() {
  local tag="$1"
  : "${BEDROCK_MODEL_ID:?Hãy đặt BEDROCK_MODEL_ID}"
  cat > /tmp/sourcia-taskdef.json <<EOF
{
  "family": "$FAMILY",
  "networkMode": "awsvpc",
  "requiresCompatibilities": ["FARGATE"],
  "cpu": "${TASK_CPU:-512}",
  "memory": "${TASK_MEMORY:-1024}",
  "runtimePlatform": {"cpuArchitecture": "ARM64", "operatingSystemFamily": "LINUX"},
  "executionRoleArn": "arn:aws:iam::$ACCOUNT_ID:role/$EXEC_ROLE",
  "taskRoleArn": "arn:aws:iam::$ACCOUNT_ID:role/$TASK_ROLE",
  "containerDefinitions": [{
    "name": "api",
    "image": "$IMAGE_URI:$tag",
    "essential": true,
    "portMappings": [{"containerPort": 8000, "protocol": "tcp"}],
    "environment": [
      {"name": "TOOL_MODE", "value": "${TOOL_MODE:-local}"},
      {"name": "RETRIEVAL_MODE", "value": "all"},
      {"name": "AWS_REGION", "value": "$AWS_REGION"},
      {"name": "LAMBDA_REGION", "value": "$LAMBDA_REGION"},
      {"name": "BEDROCK_MODEL_ID", "value": "$BEDROCK_MODEL_ID"}
    ],
    "logConfiguration": {
      "logDriver": "awslogs",
      "options": {
        "awslogs-group": "$LOG_GROUP",
        "awslogs-region": "$AWS_REGION",
        "awslogs-stream-prefix": "api"
      }
    },
    "healthCheck": {
      "command": ["CMD-SHELL", "python -c \"import urllib.request; urllib.request.urlopen('http://localhost:8000/health')\" || exit 1"],
      "interval": 30, "timeout": 5, "retries": 3, "startPeriod": 30
    }
  }]
}
EOF
  aws ecs register-task-definition --cli-input-json file:///tmp/sourcia-taskdef.json \
    --query 'taskDefinition.taskDefinitionArn' --output text
}