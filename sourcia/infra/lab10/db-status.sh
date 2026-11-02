#!/usr/bin/env bash
set -uo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/../lab9/common.sh"
echo "== Cluster =="
aws rds describe-db-clusters --db-cluster-identifier "$DB_CLUSTER" \
  --query 'DBClusters[0].[Status,Endpoint,ServerlessV2ScalingConfiguration]' --output json 2>&1 | head -20
echo "== ACU 15 phút gần nhất (0 = tạm dừng) =="
db_capacity
echo "== Rotation của secret =="
SECRET="$(aws rds describe-db-clusters --db-cluster-identifier "$DB_CLUSTER" \
  --query 'DBClusters[0].MasterUserSecret.SecretArn' --output text 2>/dev/null)"
[ -n "$SECRET" ] && [ "$SECRET" != "None" ] && aws secretsmanager describe-secret --secret-id "$SECRET" \
  --query '[RotationEnabled,NextRotationDate]' --output text