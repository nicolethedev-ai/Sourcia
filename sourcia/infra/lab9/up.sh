#!/usr/bin/env bash
# Bật ALB + service. TỪ ĐÂY TÍNH TIỀN THEO GIỜ cho tới khi chạy down.sh.
set -euo pipefail
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$DIR/common.sh"
ORIGIN_TOKEN="$(origin_token)"
if [ -z "$ORIGIN_TOKEN" ]; then
  echo "!! Chưa có token origin. Hãy chạy ./infra/lab11/edge-setup.sh trước."; exit 1
fi

"$DIR/../lab11/alb-access.sh" 

ALB_SG="$(sg_id "$ALB_SG_NAME")"
TASK_SG="$(sg_id "$TASK_SG_NAME")"
TG="$(tg_arn)"
read -r SUBNET_A SUBNET_B _ <<< "$(default_subnets)"

ALB="$(alb_arn)"
if [ -z "$ALB" ] || [ "$ALB" = "None" ]; then
  echo ">> Tạo ALB (TÍNH TIỀN THEO GIỜ từ đây)"
  ALB="$(aws elbv2 create-load-balancer --name "$ALB_NAME" --type application \
    --scheme internet-facing --subnets "$SUBNET_A" "$SUBNET_B" \
    --security-groups "$ALB_SG" --tags Key=Project,Value=sourcia \
    --query 'LoadBalancers[0].LoadBalancerArn' --output text)"
  aws elbv2 wait load-balancer-available --load-balancer-arns "$ALB"

  LISTENER="$(aws elbv2 create-listener --load-balancer-arn "$ALB" --protocol HTTP --port 80 \
    --default-actions 'Type=fixed-response,FixedResponseConfig={StatusCode=403,ContentType=text/plain,MessageBody=Forbidden}' \
    --query 'Listeners[0].ListenerArn' --output text)"
  aws elbv2 create-rule --listener-arn "$LISTENER" --priority 1 \
    --conditions "Field=http-header,HttpHeaderConfig={HttpHeaderName=X-Origin-Verify,Values=[$ORIGIN_TOKEN]}" \
    --actions "Type=forward,TargetGroupArn=$TG" >/dev/null
  aws elbv2 modify-load-balancer-attributes --load-balancer-arn "$ALB" \
    --attributes Key=idle_timeout.timeout_seconds,Value=120 >/dev/null
  
  # aws elbv2 create-listener --load-balancer-arn "$ALB" --protocol HTTP --port 80 \
  #   --default-actions "Type=forward,TargetGroupArn=$TG" >/dev/null
fi

STATUS="$(service_status)"
if [ "$STATUS" = "DRAINING" ]; then
  echo ">> Đợi service cũ xóa xong..."
  aws ecs wait services-inactive --cluster "$CLUSTER" --services "$SERVICE"
  STATUS="INACTIVE"
fi

if [ "$STATUS" = "ACTIVE" ]; then
  echo ">> Service đã có: đặt số task = ${DESIRED_COUNT:-1}"
  aws ecs update-service --cluster "$CLUSTER" --service "$SERVICE" \
    --desired-count "${DESIRED_COUNT:-1}" >/dev/null
else
  echo ">> Tạo ECS service (task Fargate TÍNH TIỀN THEO GIỜ từ đây)"
  aws ecs create-service --cluster "$CLUSTER" --service-name "$SERVICE" \
    --task-definition "$FAMILY" --desired-count "${DESIRED_COUNT:-1}" --launch-type FARGATE \
    --network-configuration "awsvpcConfiguration={subnets=[$SUBNET_A,$SUBNET_B],securityGroups=[$TASK_SG],assignPublicIp=ENABLED}" \
    --load-balancers "targetGroupArn=$TG,containerName=api,containerPort=8000" \
    --health-check-grace-period-seconds 60 \
    --deployment-configuration "maximumPercent=200,minimumHealthyPercent=100,deploymentCircuitBreaker={enable=true,rollback=true}" \
    --tags key=Project,value=sourcia >/dev/null
fi

echo ">> Đợi service ổn định (có thể mất vài phút)..."
if ! aws ecs wait services-stable --cluster "$CLUSTER" --services "$SERVICE"; then
  echo "!! Service chưa ổn định. 5 sự kiện gần nhất:"
  aws ecs describe-services --cluster "$CLUSTER" --services "$SERVICE" \
    --query 'services[0].events[:5].message' --output text
  exit 1
fi

# DNS="$(aws elbv2 describe-load-balancers --names "$ALB_NAME" \
#   --query 'LoadBalancers[0].DNSName' --output text)"
# echo
# echo "Sẵn sàng: http://$DNS"
# echo "NHỚ chạy down.sh khi xong. Đồng hồ tiền đang chạy."

echo
echo "ALB đã sẵn sàng. Từ giờ ALB chỉ truy cập được qua CloudFront."
if [ -n "$(dist_id)" ]; then
  "$DIR/../lab11/edge-sync.sh"
else
  echo "Chưa có distribution. Chạy ./infra/lab11/edge-sync.sh để tạo."
fi
echo "NHỚ chạy down.sh khi xong. Đồng hồ tiền đang chạy."