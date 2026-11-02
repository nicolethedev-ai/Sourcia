#!/usr/bin/env bash
# Tạo Aurora Serverless v2 (riêng tư, mã hóa, tự tạm dừng). Chạy lại an toàn.
# BẮT ĐẦU TÍNH TIỀN: lưu trữ (luôn luôn) + tính toán (khi đang hoạt động).
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/../lab9/common.sh"

MIN_ACU="${MIN_ACU:-0}"      # 0 = tự tạm dừng. Nếu không hỗ trợ, dùng MIN_ACU=0.5 và NHỚ db-destroy.sh
MAX_ACU="${MAX_ACU:-2}"

if [ -z "${ENGINE_VERSION:-}" ]; then
  ENGINE_VERSION="$(aws rds describe-db-engine-versions --engine aurora-postgresql \
    --query 'DBEngineVersions[?starts_with(EngineVersion, `16.`) && ServerlessV2FeaturesSupport.MinCapacity==`0`].EngineVersion' \
    --output text | tr '\t' '\n' | sort -V | tail -1)"
fi
if [ -z "$ENGINE_VERSION" ] && [ "$MIN_ACU" = "0" ]; then
  echo "!! Không tìm thấy bản Aurora PostgreSQL 16 hỗ trợ MinCapacity=0 ở $AWS_REGION."
  echo "   Thử: ENGINE_VERSION=<phiên bản> ./db-up.sh, hoặc MIN_ACU=0.5 (khi đó phải db-destroy.sh cuối buổi)."
  exit 1
fi
if [ -z "$ENGINE_VERSION" ]; then
  ENGINE_VERSION="$(aws rds describe-db-engine-versions --engine aurora-postgresql \
    --query 'DBEngineVersions[?starts_with(EngineVersion, `16.`)].EngineVersion' \
    --output text | tr '\t' '\n' | sort -V | tail -1)"
fi
echo ">> Engine: aurora-postgresql $ENGINE_VERSION | ACU: $MIN_ACU - $MAX_ACU"

TASK_SG="$(sg_id "$TASK_SG_NAME")"
if [ "$TASK_SG" = "None" ]; then echo "!! Chưa có task SG, hãy chạy infra/lab9/setup.sh trước."; exit 1; fi

echo ">> Security group của DB: chỉ nhận cổng 5432 từ task"
DB_SG="$(ensure_sg "$DB_SG_NAME" "Sourcia Aurora - only from tasks")"
aws ec2 authorize-security-group-ingress --group-id "$DB_SG" --protocol tcp --port 5432 \
  --source-group "$TASK_SG" >/dev/null 2>&1 || true

echo ">> DB subnet group"
if ! aws rds describe-db-subnet-groups --db-subnet-group-name "$DB_SUBNET_GROUP" >/dev/null 2>&1; then
  aws rds create-db-subnet-group --db-subnet-group-name "$DB_SUBNET_GROUP" \
    --db-subnet-group-description "Sourcia DB subnets" \
    --subnet-ids $(default_subnets) --tags Key=Project,Value=sourcia >/dev/null
fi

if ! aws rds describe-db-clusters --db-cluster-identifier "$DB_CLUSTER" >/dev/null 2>&1; then
  echo ">> Tạo cluster (mật khẩu do RDS tạo và lưu trong Secrets Manager)"
  aws rds create-db-cluster \
    --db-cluster-identifier "$DB_CLUSTER" \
    --engine aurora-postgresql --engine-version "$ENGINE_VERSION" \
    --master-username sourcia_admin --manage-master-user-password \
    --database-name sourcia \
    --db-subnet-group-name "$DB_SUBNET_GROUP" --vpc-security-group-ids "$DB_SG" \
    --serverless-v2-scaling-configuration "MinCapacity=$MIN_ACU,MaxCapacity=$MAX_ACU,SecondsUntilAutoPause=300" \
    --storage-encrypted --backup-retention-period 1 \
    --tags Key=Project,Value=sourcia >/dev/null
fi

if ! aws rds describe-db-instances --db-instance-identifier "$DB_INSTANCE" >/dev/null 2>&1; then
  echo ">> Tạo instance (db.serverless, không địa chỉ công khai)"
  aws rds create-db-instance --db-instance-identifier "$DB_INSTANCE" \
    --db-cluster-identifier "$DB_CLUSTER" --engine aurora-postgresql \
    --db-instance-class db.serverless --no-publicly-accessible \
    --tags Key=Project,Value=sourcia >/dev/null
fi

echo ">> Đợi instance sẵn sàng (khoảng 10-15 phút)..."
aws rds wait db-instance-available --db-instance-identifier "$DB_INSTANCE"

SECRET_ARN="$(aws rds describe-db-clusters --db-cluster-identifier "$DB_CLUSTER" \
  --query 'DBClusters[0].MasterUserSecret.SecretArn' --output text)"
ENDPOINT="$(aws rds describe-db-clusters --db-cluster-identifier "$DB_CLUSTER" \
  --query 'DBClusters[0].Endpoint' --output text)"

echo ">> Cho execution role quyền đọc ĐÚNG secret này (không phải mọi secret)"
cat > /tmp/sourcia-exec-secret-policy.json <<EOF
{"Version":"2012-10-17","Statement":[{"Sid":"ReadDbSecret","Effect":"Allow","Action":"secretsmanager:GetSecretValue","Resource":"$SECRET_ARN"}]}
EOF
aws iam put-role-policy --role-name "$EXEC_ROLE" --policy-name sourcia-read-db-secret \
  --policy-document file:///tmp/sourcia-exec-secret-policy.json

echo
echo "Aurora sẵn sàng."
echo "  Endpoint: $ENDPOINT"
echo "  Secret:   $SECRET_ARN"
echo "Bước tiếp: ./infra/lab9/deploy.sh v5   (để task definition có thông tin DB)"