#!/usr/bin/env bash
# XÓA Aurora và secret của nó. DỮ LIỆU SẼ MẤT (không có bản sao cuối cùng; dữ liệu mẫu seed lại được).
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/../lab9/common.sh"

read -r -p "Gõ '$DB_CLUSTER' để xác nhận XÓA DB: " ANSWER
[ "$ANSWER" = "$DB_CLUSTER" ] || { echo "Đã hủy."; exit 1; }

if aws rds describe-db-instances --db-instance-identifier "$DB_INSTANCE" >/dev/null 2>&1; then
  aws rds delete-db-instance --db-instance-identifier "$DB_INSTANCE" --skip-final-snapshot >/dev/null
  aws rds wait db-instance-deleted --db-instance-identifier "$DB_INSTANCE"
fi
if aws rds describe-db-clusters --db-cluster-identifier "$DB_CLUSTER" >/dev/null 2>&1; then
  aws rds delete-db-cluster --db-cluster-identifier "$DB_CLUSTER" --skip-final-snapshot >/dev/null
  aws rds wait db-cluster-deleted --db-cluster-identifier "$DB_CLUSTER"
fi
aws rds delete-db-subnet-group --db-subnet-group-name "$DB_SUBNET_GROUP" 2>/dev/null || true
aws iam delete-role-policy --role-name "$EXEC_ROLE" --policy-name sourcia-read-db-secret 2>/dev/null || true
DB_SG="$(sg_id "$DB_SG_NAME")"
[ "$DB_SG" != "None" ] && aws ec2 delete-security-group --group-id "$DB_SG" 2>/dev/null || true
echo "Đã xóa Aurora. Chạy status.sh để xác nhận."