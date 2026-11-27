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
  local tag="$1" db_endpoint db_secret db_env="" secrets_block=""
  : "${BEDROCK_MODEL_ID:=global.anthropic.claude-haiku-4-5-20251001-v1:0}"

  db_endpoint="$(aws rds describe-db-clusters --db-cluster-identifier "$DB_CLUSTER" \
    --query 'DBClusters[0].Endpoint' --output text 2>/dev/null || true)"
  db_secret="$(aws rds describe-db-clusters --db-cluster-identifier "$DB_CLUSTER" \
    --query 'DBClusters[0].MasterUserSecret.SecretArn' --output text 2>/dev/null || true)"

  if [ -n "$db_endpoint" ] && [ "$db_endpoint" != "None" ] && [ -n "$db_secret" ] && [ "$db_secret" != "None" ]; then
    db_env=',
      {"name": "DB_HOST", "value": "'"$db_endpoint"'"},
      {"name": "DB_PORT", "value": "5432"},
      {"name": "DB_NAME", "value": "sourcia"}'
    secrets_block=',
    "secrets": [
      {"name": "DB_USER", "valueFrom": "'"$db_secret"':username::"},
      {"name": "DB_PASSWORD", "valueFrom": "'"$db_secret"':password::"}
    ]'
    echo ">> Task definition nối với Aurora $db_endpoint (mật khẩu lấy từ Secrets Manager)" >&2
  else
    echo ">> Chưa có Aurora: task definition không có thông tin DB" >&2
  fi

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
      {"name": "RETRIEVAL_MODE", "value": "${TASK_RETRIEVAL_MODE:-pgvector}"},
      {"name": "AWS_REGION", "value": "$AWS_REGION"},
      {"name": "LAMBDA_REGION", "value": "$LAMBDA_REGION"},
      {"name": "BEDROCK_MODEL_ID", "value": "$BEDROCK_MODEL_ID"},
      {"name": "DB_CONNECT_TIMEOUT", "value": "30"}${db_env}
    ]${secrets_block},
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

DB_CLUSTER=$APP-db
DB_INSTANCE=$APP-db-1
DB_SG_NAME=$APP-db-sg
DB_SUBNET_GROUP=$APP-db-subnets

ensure_sg() {   # ensure_sg <tên> <mô tả ASCII> → in ra id
  local name="$1" desc="$2" id
  id="$(sg_id "$name")"
  if [ "$id" = "None" ]; then
    id="$(aws ec2 create-security-group --group-name "$name" --description "$desc" \
      --vpc-id "$(vpc_id)" \
      --tag-specifications 'ResourceType=security-group,Tags=[{Key=Project,Value=sourcia}]' \
      --query GroupId --output text)"
  fi
  echo "$id"
}

# Dung lượng tính toán của Aurora trong 15 phút gần nhất (ACU). 0 nghĩa là đang tạm dừng.
db_capacity() {
  local start end
  start="$(python3 -c "from datetime import datetime,timedelta,timezone;print((datetime.now(timezone.utc)-timedelta(minutes=15)).strftime('%Y-%m-%dT%H:%M:%SZ'))")"
  end="$(python3 -c "from datetime import datetime,timezone;print(datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'))")"
  aws cloudwatch get-metric-statistics --namespace AWS/RDS --metric-name ServerlessDatabaseCapacity \
    --dimensions Name=DBClusterIdentifier,Value="$DB_CLUSTER" \
    --start-time "$start" --end-time "$end" --period 300 --statistics Maximum \
    --query 'sort_by(Datapoints,&Timestamp)[].[Timestamp,Maximum]' --output table
}

# ---- Lab 11: S3 + CloudFront ----
BUCKET=$APP-ui-$ACCOUNT_ID-$AWS_REGION
DIST_COMMENT="Sourcia UI and API"
ORIGIN_PARAM=/sourcia/origin-verify
AUTH_PARAM=/sourcia/basic-auth-password
AUTH_FN=$APP-basic-auth
OAC_NAME=$APP-oac
RHP_NAME=$APP-security-headers

ssm_get() { aws ssm get-parameter --name "$1" --with-decryption --query Parameter.Value --output text 2>/dev/null || true; }
origin_token() { ssm_get "$ORIGIN_PARAM"; }

dist_id() {   # in id của distribution Sourcia, hoặc rỗng nếu chưa có
  local id
  id="$(aws cloudfront list-distributions \
    --query "DistributionList.Items[?Comment=='$DIST_COMMENT'].Id | [0]" --output text 2>/dev/null || true)"
  if [ "$id" = "None" ]; then id=""; fi
  echo "$id"
}

managed_cache_policy() {
  aws cloudfront list-cache-policies --type managed \
    --query "CachePolicyList.Items[?CachePolicy.CachePolicyConfig.Name=='$1'].CachePolicy.Id | [0]" --output text
}
managed_origin_request_policy() {
  aws cloudfront list-origin-request-policies --type managed \
    --query "OriginRequestPolicyList.Items[?OriginRequestPolicy.OriginRequestPolicyConfig.Name=='$1'].OriginRequestPolicy.Id | [0]" --output text
}


# ---- Lab 12: tên miền ----
SITE_DOMAIN="${SITE_DOMAIN:-sourcia.nicolethedev.top}"
ORIGIN_DOMAIN="${ORIGIN_DOMAIN:-api-origin.$SITE_DOMAIN}"
CF_HOSTED_ZONE_ID=Z2FDTNDATAQYW2        # hằng số của CloudFront cho bản ghi alias

zone_id() {   # id của hosted zone $SITE_DOMAIN, hoặc rỗng nếu chưa có
  local id
  id="$(aws route53 list-hosted-zones-by-name --dns-name "$SITE_DOMAIN" \
    --query "HostedZones[?Name=='$SITE_DOMAIN.'].Id | [0]" --output text 2>/dev/null || true)"
  id="${id#/hostedzone/}"
  if [ "$id" = "None" ]; then id=""; fi
  echo "$id"
}

cert_arn() {  # cert_arn <region> <tên miền> → ARN, hoặc rỗng
  local id
  id="$(aws acm list-certificates --region "$1" --certificate-statuses PENDING_VALIDATION ISSUED \
    --query "CertificateSummaryList[?DomainName=='$2'].CertificateArn | [0]" --output text 2>/dev/null || true)"
  if [ "$id" = "None" ]; then id=""; fi
  echo "$id"
}