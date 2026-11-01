# Lab 9: Đưa API lên ECS Fargate (có ALB)

**Dự án:** Sourcia
**Thời gian:** khoảng 3-4 giờ
**Đây là lab đầu tiên có tài nguyên [TỐN TIỀN THEO GIỜ].** Từ lúc chạy `up.sh` cho tới lúc chạy `down.sh`, đồng hồ tiền chạy dù không ai dùng. Hãy dành trọn một buổi làm một mạch, **đặt báo thức nhắc tắt** trước khi bắt đầu, và đừng bỏ qua mục dọn dẹp.

## Trả lời nhanh: Lab 9 có cần Lambda không? Có cần xóa Lambda không?

- **Lab 9 không cần Lambda để chạy.** API trong container dùng `TOOL_MODE=local` (gọi thẳng hàm Python), nên API chạy độc lập.
- **Không cần xóa Lambda.** Lambda không tốn tiền khi nhàn rỗi, và kiến trúc cuối của dự án vẫn dùng nó. Chỉ xóa nếu bạn có **hai hàm trùng nhau ở hai region** (xem Bước 0) hoặc sắp nghỉ nhiều ngày.
- **Có một bước tùy chọn (Bước 9)** để container trên ECS gọi Lambda, và `setup.sh` đã cấp sẵn quyền `lambda:InvokeFunction` cho việc đó. Làm bước đó sau khi phần cơ bản chạy ổn. Làm như vậy mỗi lần chỉ thêm một thứ mới, nên lỗi dễ tìm hơn.

## Chi phí: đọc kỹ trước khi làm

| Thành phần | Nhãn | Dừng được không? | Cách dừng |
|---|---|---|---|
| **ALB** (Application Load Balancer) | **[TỐN TIỀN THEO GIỜ]** | **Không**, chỉ xóa được | `down.sh` xóa ALB |
| **Fargate task** (container đang chạy) | **[TỐN TIỀN THEO GIỜ]** | Có (về 0 task) | `down.sh` xóa service |
| **Địa chỉ IPv4 công khai** (của ALB và của task) | **[TỐN TIỀN THEO GIỜ]** | Mất khi xóa ALB/task | Đi kèm hai mục trên |
| ECR (lưu image) | **[TỐN TIỀN NHẸ]** | Không cần | Giữ 5 image mới nhất (có chính sách tự xóa) |
| CloudWatch Logs | **[TỐN TIỀN NHẸ]** | Không cần | Lưu 7 ngày |
| Bedrock (khi bạn gọi `/jd/extract`) | **[TỐN TIỀN NHẸ]** | Không cần | Tính theo token |
| IAM role, security group, cluster, task definition, target group | **[MIỄN PHÍ]** | Không cần | Giữ lại được |
| **NAT Gateway** | **[TỐN TIỀN THEO GIỜ]** (đắt) | Chỉ xóa được | **Lab này cố ý KHÔNG dùng** |

**Mức tiền tham khảo (ước lượng, hãy kiểm tra bằng AWS Pricing Calculator vì giá đổi theo region và thời điểm):** một buổi lab vài giờ thường chỉ tốn vài chục cent đến khoảng 1 USD; còn **để chạy 24/7 cả tháng thì thành vài chục USD** chỉ cho một demo không ai dùng. Rủi ro lớn nhất là **quên tắt**.

**Cách lab này giữ chi phí thấp:**
- Không dùng NAT Gateway: task chạy ở subnet công khai với IP công khai, nhưng security group **chỉ cho ALB** vào task.
- Task nhỏ (0,5 vCPU, 1 GB), kiến trúc ARM64 (rẻ hơn), một task duy nhất.
- Ba script `up.sh` / `down.sh` / `status.sh`: bật, tắt và **kiểm tra "còn gì đang tính tiền"** chỉ bằng một lệnh.
- Log chỉ lưu 7 ngày, ECR chỉ giữ 5 image.

> **Quy ước chi phí:** **[MIỄN PHÍ]** / **[TỐN TIỀN NHẸ]** / **[TỐN TIỀN THEO GIỜ]**. Chi tiết xem `cost-control-and-pause-guide.md`.

## Cảnh báo bảo mật: ALB chỉ mở cho IP của bạn

API **chưa có đăng nhập**, mà mỗi lần gọi `/jd/extract` đều tốn tiền Bedrock. Vì vậy ALB của lab này **chỉ nhận kết nối từ IP công khai của máy bạn** (`/32`). **Tuyệt đối không mở `0.0.0.0/0`.** Đường truyền cũng chỉ là HTTP (chưa có HTTPS cho tới Lab 11-12), nên **đừng gửi dữ liệu thật hay nhạy cảm** qua nó.

Khi IP của bạn đổi (mạng di động, VPN, nhà mạng đổi địa chỉ), kết nối sẽ bị treo: chạy lại `allow-my-ip.sh`.

---

## Mục tiêu

Sau lab này bạn có:

- [ ] Docker image của API (kiến trúc ARM64) trong ECR
- [ ] Cluster ECS, task definition, security group, target group, các IAM role
- [ ] API chạy trên Fargate sau ALB, trả lời `/health` và `/docs` từ máy bạn
- [ ] Task gọi được Bedrock bằng **task role** (không có khóa truy cập nào trong container)
- [ ] Ba script bật/tắt/kiểm tra, và thói quen chạy `down.sh` + `status.sh` cuối mỗi buổi
- [ ] (Tùy chọn) Task gọi được Lambda
- [ ] Hiểu: vì sao ALB không dừng được, vì sao tránh NAT, rolling deploy là gì

## Khái niệm cần biết

| Thuật ngữ | Hiểu đơn giản |
|---|---|
| **ECR** | Nơi lưu Docker image trên AWS. |
| **ECS** | Dịch vụ điều phối container. |
| **Fargate** | Chạy container mà không phải quản lý server. Bạn chỉ chọn CPU và RAM. |
| **Cluster** | Nhóm logic chứa các service. Bản thân cluster **miễn phí**. |
| **Task definition** | Bản mô tả "container này chạy thế nào": image, CPU/RAM, biến môi trường, log, role. |
| **Service** | Giữ cho N task luôn chạy, thay thế task chết, và gắn task vào ALB. |
| **Execution role** | Role để **ECS** kéo image và ghi log thay bạn. |
| **Task role** | Role để **code của bạn** gọi dịch vụ AWS (Bedrock, Lambda...). Hai role này khác nhau. |
| **ALB + Target group** | ALB nhận request, chuyển cho các task "khỏe" trong target group. Khỏe hay không do đường dẫn kiểm tra sức khỏe (`/health`) quyết định. |
| **Security group** | Tường lửa theo từng tài nguyên: ai được vào cổng nào. |
| **awsvpc** | Mỗi task có card mạng và địa chỉ IP riêng trong VPC. |
| **Rolling deployment** | Bật task mới, đợi khỏe, rồi mới tắt task cũ, để không bị ngắt dịch vụ. |

## Kiến trúc của lab

```
Máy của bạn (IP x.x.x.x/32)
        │  HTTP :80   (security group ALB chỉ cho IP này)
        ▼
   ┌──────────┐        HTTP :8000, chỉ từ security group của ALB
   │   ALB    │ ─────────────────────────────┐
   └──────────┘                              ▼
                                    ┌──────────────────┐
                                    │ Fargate task     │──► Bedrock (task role)
                                    │ container "api"  │──► Lambda  (tùy chọn)
                                    └──────────────────┘
                                    Log ─► CloudWatch Logs (7 ngày)
                                    Image ◄─ ECR
```

**Chưa có trong lab này (cố ý):** Postgres/Aurora (Lab 10), S3/CloudFront/HTTPS/tên miền (Lab 11-12). Vì chưa có DB trên AWS, các endpoint cần DB (`/searches`, `/jobs`, `/candidates`) **sẽ lỗi trong lab này, và đó là bình thường**. Ta kiểm tra bằng `/health`, `/docs` và `/jd/extract` (chỉ cần Bedrock).

---

## Bước 0: Kiểm tra lại Lab 8 (rất nên làm)

Lab 8 có thể đã để lại hai hàm Lambda ở hai region khác nhau. Chọn **một** region duy nhất cho phần còn lại, đó là region của hàm Lambda bạn giữ:

```bash
for r in us-east-1 ap-southeast-1; do
  echo "== $r =="
  aws lambda list-functions --region $r --query "Functions[?starts_with(FunctionName,'sourcia')].FunctionName" --output text
done
```

- Nếu **chỉ có một hàm**: giữ nguyên, region đó là region của bạn cho cả Lab 9.
- Nếu **có hai hàm** (mỗi nơi một cái): xóa cái ở region không dùng (`aws lambda delete-function --function-name sourcia-parse-jd --region <region-thừa>`, và `aws logs delete-log-group --log-group-name /aws/lambda/sourcia-parse-jd --region <region-thừa>`), rồi ghi vào `docs/aws-resources.md`.
- Nếu **không có hàm nào**: Lab 9 vẫn chạy được (không cần Lambda), chọn region chứa model Bedrock của bạn.

Đặt biến cho **cả Lab 9** (dùng terminal bash hoặc zsh):

```bash
export AWS_PROFILE=sourcia
export AWS_REGION=<region bạn đã chọn, ví dụ us-east-1>
export BEDROCK_MODEL_ID=<ID model bạn đã dùng ở Lab 2>
export LAMBDA_REGION=$AWS_REGION        # region của hàm Lambda (nếu khác thì đặt riêng)
aws sso login --profile sourcia
```

Cũng chắc chắn bạn đã áp dụng thay đổi `LAMBDA_REGION` trong `config.py` và `tools.py` (được ghi trong Lab 8), nếu chưa thì làm ngay.

## Bước 1: Chuẩn bị mã nguồn

### 1.1 `.dockerignore`

`backend/.dockerignore` (thay bản của Lab 1):

```
.venv
__pycache__
*.pyc
.pytest_cache
tests
scripts
lambda_functions
build
*.zip
.env
edit_extraction.json
.git
```

### 1.2 `Dockerfile`

Dockerfile của Lab 1 vẫn dùng được: `python:3.12-slim`, cài `requirements.txt`, chạy `uvicorn` bằng user thường, có `HEALTHCHECK`. Chỉ cần kiểm tra hai điều:

- `requirements.txt` có đủ thư viện **chạy thật**: `fastapi`, `uvicorn[standard]`, `boto3`, `psycopg[binary,pool]`, `opensearch-py`, `langgraph`, `langgraph-checkpoint-postgres`.
- Dòng `CMD` vẫn là `uvicorn app.main:app --host 0.0.0.0 --port 8000`.

**Giữ Python 3.12 trong image** dù máy bạn dùng bản mới hơn, vì đó là phiên bản nhiều thư viện hỗ trợ ổn định nhất.

### 1.3 Thư mục script

```bash
mkdir -p infra/lab9
```

Thêm vào `.gitignore` nếu chưa có: `/tmp` không cần. Các script này **an toàn để commit** vì không chứa bí mật (số tài khoản được lấy lúc chạy).

## Bước 2: Viết các script

Mỗi script có một việc rõ ràng. Đọc comment trong code để hiểu từng lệnh. Các script dùng `bash` (dùng được trên macOS và Linux).

### `infra/lab9/common.sh`

Biến và hàm dùng chung. **Không** có `set -e` ở đây vì file này cũng được `source` vào terminal của bạn.

```bash
#!/usr/bin/env bash
# Biến và hàm dùng chung cho Lab 9. Các script khác gọi: source common.sh

: "${AWS_REGION:?Hãy đặt AWS_REGION (region của Lambda/Bedrock bạn đang dùng)}"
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
```

### `infra/lab9/setup.sh`: tạo các tài nguyên miễn phí/rẻ (chạy một lần)

```bash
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
```

### `infra/lab9/deploy.sh`: build, đẩy image, đăng ký task definition

```bash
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
```

### `infra/lab9/allow-my-ip.sh`: chỉ cho IP của bạn vào ALB

```bash
#!/usr/bin/env bash
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/common.sh"

ALB_SG="$(sg_id "$ALB_SG_NAME")"
MY_IP="$(curl -s https://checkip.amazonaws.com | tr -d '[:space:]')"
if ! [[ "$MY_IP" =~ ^[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+$ ]]; then
  echo "!! Không lấy được IP công khai (nhận được: '$MY_IP')"; exit 1
fi

# Xóa mọi quy tắc cũ (IP cũ), rồi chỉ thêm đúng IP hiện tại. KHÔNG BAO GIỜ dùng 0.0.0.0/0.
EXISTING="$(aws ec2 describe-security-groups --group-ids "$ALB_SG" \
  --query 'SecurityGroups[0].IpPermissions' --output json)"
if [ "$EXISTING" != "[]" ]; then
  aws ec2 revoke-security-group-ingress --group-id "$ALB_SG" --ip-permissions "$EXISTING" >/dev/null
fi
aws ec2 authorize-security-group-ingress --group-id "$ALB_SG" \
  --protocol tcp --port 80 --cidr "$MY_IP/32" >/dev/null
echo "ALB chỉ nhận HTTP từ $MY_IP/32"
```

### `infra/lab9/up.sh`: BẬT (bắt đầu tính tiền theo giờ)

```bash
#!/usr/bin/env bash
# Bật ALB + service. TỪ ĐÂY TÍNH TIỀN THEO GIỜ cho tới khi chạy down.sh.
set -euo pipefail
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$DIR/common.sh"

"$DIR/allow-my-ip.sh"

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
  aws elbv2 wait load-balancer-available --load-balancers-arns "$ALB" 2>/dev/null \
    || aws elbv2 wait load-balancer-available --load-balancer-arns "$ALB"
  aws elbv2 create-listener --load-balancer-arn "$ALB" --protocol HTTP --port 80 \
    --default-actions "Type=forward,TargetGroupArn=$TG" >/dev/null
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

DNS="$(aws elbv2 describe-load-balancers --names "$ALB_NAME" \
  --query 'LoadBalancers[0].DNSName' --output text)"
echo
echo "Sẵn sàng: http://$DNS"
echo "NHỚ chạy down.sh khi xong. Đồng hồ tiền đang chạy."
```

> Lệnh `aws elbv2 wait load-balancer-available` nhận tham số `--load-balancer-arns`. Dòng có `--load-balancers-arns` ở trên cố ý sai để rơi vào nhánh `||` phía sau nếu CLI của bạn khác; nếu thấy rối, xóa dòng thừa và chỉ giữ `aws elbv2 wait load-balancer-available --load-balancer-arns "$ALB"`.

### `infra/lab9/down.sh`: TẮT (dừng tiền theo giờ)

```bash
#!/usr/bin/env bash
# Xóa service (dừng tiền Fargate) và ALB (dừng tiền ALB). Giữ lại mọi thứ miễn phí để bật lại nhanh.
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/common.sh"

if [ "$(service_status)" = "ACTIVE" ]; then
  echo ">> Xóa ECS service"
  aws ecs delete-service --cluster "$CLUSTER" --service "$SERVICE" --force >/dev/null
  aws ecs wait services-inactive --cluster "$CLUSTER" --services "$SERVICE"
fi

ALB="$(alb_arn)"
if [ -n "$ALB" ] && [ "$ALB" != "None" ]; then
  echo ">> Xóa ALB (kèm listener)"
  aws elbv2 delete-load-balancer --load-balancer-arn "$ALB"
  aws elbv2 wait load-balancers-deleted --load-balancer-arns "$ALB"
fi

echo
echo "Đã tắt. Chạy ./status.sh để xác nhận không còn gì tính tiền theo giờ."
```

### `infra/lab9/status.sh`: "còn gì đang tính tiền?"

```bash
#!/usr/bin/env bash
# Liệt kê các tài nguyên TÍNH TIỀN THEO GIỜ trong region hiện tại.
set -uo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/common.sh"

echo "== Region: $AWS_REGION =="
echo
echo "== ALB (tính tiền theo giờ; không dừng được, chỉ xóa) =="
aws elbv2 describe-load-balancers \
  --query "LoadBalancers[].[LoadBalancerName,State.Code]" --output table 2>/dev/null || true
echo
echo "== ECS service (desired/running > 0 nghĩa là đang tính tiền) =="
aws ecs describe-services --cluster "$CLUSTER" --services "$SERVICE" \
  --query "services[].[serviceName,status,desiredCount,runningCount]" --output table 2>/dev/null \
  || echo "(không có cluster/service)"
echo
echo "== Task đang chạy trong cluster =="
aws ecs list-tasks --cluster "$CLUSTER" --query "taskArns" --output text 2>/dev/null || echo "(không có)"
echo
echo "== NAT Gateway (đắt; lab này không dùng, phải trống) =="
aws ec2 describe-nat-gateways --filter Name=state,Values=available,pending \
  --query "NatGateways[].[NatGatewayId,State]" --output table
echo
echo "== Elastic IP (không gắn vào đâu vẫn bị tính tiền) =="
aws ec2 describe-addresses --query "Addresses[].[PublicIp,AssociationId]" --output table
echo
echo "SẠCH khi: không có ALB, service không tồn tại (hoặc desired=0), không có task, NAT và Elastic IP trống."
```

### Kiểm tra cú pháp (miễn phí)

```bash
chmod +x infra/lab9/*.sh
bash -n infra/lab9/*.sh && echo "Cú pháp OK"
```

Kiểm tra thêm bằng `shellcheck` nếu bạn đã cài. Lệnh này chỉ đọc file, không tạo gì trên AWS.

## Bước 3: Tạo các tài nguyên miễn phí/rẻ

```bash
cd <thư mục gốc sourcia>
./infra/lab9/setup.sh
```

Kết quả: ECR, nhóm log, 2 IAM role, cluster, 2 security group, target group. **Chưa có gì tính tiền theo giờ.** Ghi các tài nguyên này vào `docs/aws-resources.md`.

Đọc lại phần task role trong `setup.sh`: nó chỉ có **hai quyền**, `bedrock:InvokeModel` và `lambda:InvokeFunction` cho các hàm tên `sourcia-*`. Container **không có khóa truy cập nào**; AWS cấp thông tin đăng nhập tạm thời cho task khi chạy.

## Bước 4: Build image và thử trên máy

```bash
./infra/lab9/deploy.sh v1
```

Script sẽ đăng nhập ECR, build image ARM64, đẩy lên ECR và đăng ký task definition. (Nếu máy bạn là Intel, build ARM64 dùng giả lập nên sẽ chậm hơn lần đầu.) Chưa có service nên chưa chạy gì trên AWS.

Thử container **trên máy** trước khi chạy trên AWS (chạy image bạn vừa build):

```bash
docker run --rm -p 8000:8000 --name sourcia-local-test \
  "$ACCOUNT_ID.dkr.ecr.$AWS_REGION.amazonaws.com/sourcia-api:v1"
# terminal khác:
curl -s localhost:8000/health
```

(Nếu `$ACCOUNT_ID` trống trong terminal của bạn, chạy `source infra/lab9/common.sh` trước.) Thấy `{"status":"ok"}` là image tốt. Dừng container bằng `Ctrl+C`. Lỗi ở bước này **miễn phí** để sửa, nên hãy sửa ở đây thay vì sửa trên AWS.

## Bước 5: Bật! (bắt đầu tính tiền theo giờ)

> **Đặt báo thức 2 giờ ngay bây giờ.** Ghi giờ bắt đầu vào `docs/aws-resources.md`.

```bash
time ./infra/lab9/up.sh
```

Script sẽ lần lượt: cập nhật quy tắc IP, tạo ALB, tạo service, đợi ổn định, in địa chỉ. Lần đầu mất khoảng 3-8 phút.

### Thực nghiệm 1: các mốc thời gian

Ghi lại:

| Việc | Thời gian |
|---|---|
| Tạo ALB xong | |
| Task chuyển sang RUNNING | |
| Target chuyển sang healthy | |
| Tổng (từ lúc chạy `up.sh`) | |

Trong lúc đợi, ở terminal khác theo dõi:

```bash
aws ecs describe-services --cluster sourcia-cluster --services sourcia-api \
  --query 'services[0].events[:5].message' --output text
aws logs tail /ecs/sourcia-api --follow
```

## Bước 6: Thử API trên AWS

Lấy địa chỉ (script đã in; hoặc):

```bash
DNS=$(aws elbv2 describe-load-balancers --names sourcia-alb --query 'LoadBalancers[0].DNSName' --output text)
curl -s http://$DNS/health
curl -s http://$DNS/api/health
```

Mở trình duyệt `http://<DNS>/docs` để thấy Swagger. Thử chức năng chỉ cần Bedrock (**[TỐN TIỀN NHẸ]**, một lần gọi):

```bash
curl -s -X POST http://$DNS/jd/extract \
  -H 'Content-Type: application/json' \
  -d '{"text": "Senior AI Engineer. Requirements: at least 3 years of ML experience, strong Python. Nice to have: fintech. Location: Ho Chi Minh City."}'
```

Kết quả mong đợi: JSON có các yêu cầu đã trích xuất. Đây là bằng chứng **task role hoạt động**: container gọi Bedrock mà không có khóa nào được đặt trong code hay biến môi trường.

Thử một endpoint cần DB để thấy lỗi đúng như dự kiến:

```bash
curl -s -i http://$DNS/candidates | head -5
```

Kết quả mong đợi: lỗi 500 (không kết nối được Postgres). Đó là bình thường vì Aurora sẽ được thêm ở Lab 10. Xem lỗi trong log: `aws logs tail /ecs/sourcia-api --since 5m`.

**Điền bảng kiểm tra:**

| # | Kiểm tra | Kết quả mong đợi | Đạt |
|---|---|---|---|
| 1 | `GET /health` qua ALB | `{"status":"ok"}` | [ ] |
| 2 | `GET /api/health` | `{"status":"ok"}` | [ ] |
| 3 | `/docs` mở được | Thấy Swagger | [ ] |
| 4 | `POST /jd/extract` | Có kết quả trích xuất | [ ] |
| 5 | `GET /candidates` | Lỗi 500 (chưa có DB) | [ ] |
| 6 | `aws logs tail` | Thấy log của container | [ ] |

## Bước 7: Thực nghiệm

### Thực nghiệm 2: khóa bảo mật hoạt động

Từ **một mạng khác** (điện thoại dùng 4G/5G, không dùng Wi-Fi nhà), mở `http://<DNS>/health`.

Kết quả mong đợi: **treo rồi hết thời gian chờ** (không phải lỗi 403). Đây chính xác là việc security group làm: gói tin của IP lạ bị bỏ, không trả lời. Ghi lại bạn thấy gì. Sau đó thử từ máy của bạn để chắc chắn vẫn vào được.

Thử thêm: truy cập thẳng IP công khai của task (xem trong Console, ECS, tab Networking của task) ở cổng 8000. Phải thất bại vì security group của task chỉ chấp nhận ALB.

### Thực nghiệm 3: hai task

```bash
DESIRED_COUNT=2 ./infra/lab9/up.sh
aws elbv2 describe-target-health --target-group-arn $(aws elbv2 describe-target-groups --names sourcia-api-tg --query 'TargetGroups[0].TargetGroupArn' --output text) --query 'TargetHealthDescriptions[].[Target.Id,TargetHealth.State]' --output table
for i in $(seq 1 10); do curl -s http://$DNS/health; echo; done
```

Bạn thấy 2 target `healthy`. Task thứ hai làm phát sinh thêm một task và một IP công khai nữa, nên **chỉ giữ trong vài phút** rồi đưa về một task:

```bash
DESIRED_COUNT=1 ./infra/lab9/up.sh
```

Câu hỏi: vì sao API chạy được trên hai task cùng lúc mà không lỗi? (Gợi ý: Lab 6, trạng thái không nằm trong bộ nhớ của tiến trình. Nhưng DB hiện chưa có, nên câu trả lời đầy đủ sẽ rõ ở Lab 10.)

### Thực nghiệm 4: triển khai cuốn chiếu (rolling deployment)

Ở một terminal, liên tục gọi API:

```bash
while true; do curl -s -o /dev/null -w "%{http_code} " http://$DNS/health; sleep 1; done
```

Ở terminal khác, triển khai bản mới (code không đổi cũng được):

```bash
./infra/lab9/deploy.sh v2
```

Quan sát: dãy mã trả về có bị gián đoạn không? ECS bật task mới, đợi khỏe, rồi mới tắt task cũ. Trong lúc đó có 2 task cùng chạy nên chi phí tăng ngắn hạn. Xem các lần triển khai:

```bash
aws ecs describe-services --cluster sourcia-cluster --services sourcia-api \
  --query 'services[0].deployments[].[status,taskDefinition,runningCount]' --output table
```

| | Kết quả |
|---|---|
| Có mã lỗi nào xuất hiện khi triển khai không? | |
| Thời gian triển khai | |
| Task definition revision trước/sau | |

Dừng vòng lặp bằng `Ctrl+C`.

## Bước 8: Test cho phần mã mới (nếu bạn làm Bước 9)

Nếu bạn làm bước tùy chọn dưới đây, thêm test (chạy offline, không cần AWS):

`backend/tests/test_parse_endpoint.py`:

```python
from fastapi.testclient import TestClient

from app import tools
from app.main import app
from app.schemas import ExtractionResult, JDExtraction

client = TestClient(app)
JD = "Senior AI Engineer, 3+ years Python, LLM experience."


def test_parse_endpoint_uses_the_tools_layer(monkeypatch):
    expected = ExtractionResult(extraction=JDExtraction(job_title="X"))
    monkeypatch.setattr("app.main.tools.parse_jd", lambda text: expected)
    r = client.post("/jd/parse", json={"text": JD})
    assert r.status_code == 200
    assert r.json()["extraction"]["job_title"] == "X"


def test_parse_endpoint_maps_tool_errors_to_502(monkeypatch):
    def boom(text):
        raise tools.ToolError("lambda hỏng")
    monkeypatch.setattr("app.main.tools.parse_jd", boom)
    assert client.post("/jd/parse", json={"text": JD}).status_code == 502
```

## Bước 9 (tùy chọn): Container gọi Lambda

Phần này chỉ làm nếu Lambda của Lab 8 đang chạy ổn ở region bạn chọn.

**9.1 Thêm endpoint kiểm tra đường gọi Lambda** vào `backend/app/main.py` (thêm `from app import tools` ở phần import, và đặt endpoint cùng chỗ với các endpoint khác, **trước** phần `include_router` ở cuối file):

```python
@router.post("/jd/parse", response_model=ExtractionResult)
def parse_with_tools(req: JDRequest):
    """Giống /jd/extract nhưng đi qua tầng tools (TOOL_MODE=local hoặc lambda). Không cần DB."""
    try:
        return tools.parse_jd(req.text)
    except ExtractionError as exc:
        raise HTTPException(status_code=502, detail=str(exc))
```

Chạy `python -m pytest -v` ở máy local để chắc test mới pass.

**9.2 Triển khai với `TOOL_MODE=lambda`:**

```bash
TOOL_MODE=lambda ./infra/lab9/deploy.sh v3
```

(Biến `TOOL_MODE` được ghi vào task definition. Quyền `lambda:InvokeFunction` đã có sẵn trong task role từ `setup.sh`.)

**9.3 Thử:**

```bash
curl -s -X POST http://$DNS/jd/parse -H 'Content-Type: application/json' \
  -d '{"text": "Senior AI Engineer. Requirements: at least 3 years of ML experience, strong Python."}'
```

Xem log của **cả hai phía** để thấy một request đi qua hai nơi:

```bash
aws logs tail /ecs/sourcia-api --since 5m
aws logs tail /aws/lambda/sourcia-parse-jd --since 5m --region $LAMBDA_REGION
```

Điều bạn cần thấy: request đi từ ALB → task → Lambda → Bedrock, và task dùng **task role** (không phải user SSO của bạn) để gọi Lambda.

**Thử lỗi (tùy chọn):** đổi tên hàm trong task definition (biến `PARSE_JD_FUNCTION`) thành một tên không tồn tại, triển khai và xem lỗi `ResourceNotFoundException` được báo qua `ToolError` thành mã 502. Khôi phục tên đúng sau đó. Cũng thử `TOOL_MODE=local ./infra/lab9/deploy.sh v4` để quay lại chế độ gọi hàm trực tiếp.

## Bước 10: Tắt và dọn dẹp (bắt buộc)

```bash
./infra/lab9/down.sh
./infra/lab9/status.sh
```

`status.sh` phải cho thấy: **không có ALB**, service không tồn tại, không có task, NAT Gateway và Elastic IP trống. Nếu còn gì, xử lý ngay.

**Quy trình cuối buổi:**

- [ ] Đã chạy `down.sh` và `status.sh` sạch
- [ ] Đã tắt báo thức
- [ ] Đã cập nhật `docs/aws-resources.md` (giờ bật, giờ tắt, tài nguyên còn lại)
- [ ] Ngày hôm sau xem Cost Explorer (nhóm theo dịch vụ): bạn sẽ thấy dòng ELB, ECS/Fargate, VPC (địa chỉ IPv4 công khai), CloudWatch, ECR

**Tài nguyên còn lại sau khi tắt (đều miễn phí hoặc rất rẻ):** ECR (tối đa 5 image), nhóm log, hai IAM role, cluster, hai security group, target group, các task definition, và Lambda (nếu có). Lần sau chỉ cần `./infra/lab9/up.sh` (khoảng vài phút) là có lại môi trường.

**Xóa hoàn toàn** (nếu sẽ nghỉ lâu, hoặc kết thúc dự án): chạy `down.sh`, rồi:

```bash
source infra/lab9/common.sh
aws ecr delete-repository --repository-name $REPO --force
aws logs delete-log-group --log-group-name $LOG_GROUP
aws ecs delete-cluster --cluster $CLUSTER
aws elbv2 delete-target-group --target-group-arn $(tg_arn)
aws ec2 delete-security-group --group-id $(sg_id $TASK_SG_NAME)
aws ec2 delete-security-group --group-id $(sg_id $ALB_SG_NAME)
aws iam delete-role-policy --role-name $TASK_ROLE --policy-name sourcia-task-permissions
aws iam delete-role --role-name $TASK_ROLE
aws iam detach-role-policy --role-name $EXEC_ROLE --policy-arn arn:aws:iam::aws:policy/service-role/AmazonECSTaskExecutionRolePolicy
aws iam delete-role --role-name $EXEC_ROLE
```

(Nếu xóa security group báo đang được dùng, đợi 1-2 phút để card mạng của ALB/task được giải phóng rồi chạy lại. Task definition không xóa được hoàn toàn nhưng chỉ cần chuyển sang trạng thái không hoạt động và không tốn tiền.)

## Bước 11: Commit

```bash
git checkout -b lab-09-ecs
git add .
git commit -m "Lab 9: ECS Fargate behind ALB with up/down/status scripts, IP-locked security group"
```

Kiểm tra `git status`: không có file chứa khóa truy cập hay `.env`.

---

## Ghi chú về scale và kiến trúc (đọc để hiểu, chưa cần làm)

- **Vì sao không dùng NAT Gateway:** task ở subnet riêng muốn ra Internet (kéo image, gọi Bedrock) cần NAT Gateway, tính tiền theo giờ và theo dữ liệu. Ta chọn subnet công khai + IP công khai + security group chặn truy cập vào. Ở môi trường thật, kiến trúc chuẩn là **subnet riêng + VPC endpoint** (cho ECR, Logs, Bedrock...) hoặc NAT, vì không gán IP công khai cho task an toàn hơn.
- **Số task và autoscaling:** hiện cố định 1 task. Sau này gắn Application Auto Scaling theo CPU hoặc số request mỗi target; mỗi lần tăng task cũng tăng chi phí.
- **Kích thước task (0,5 vCPU, 1 GB)** là mức khởi đầu an toàn. Hãy đo mức dùng thực tế (CloudWatch metrics) rồi hạ xuống nếu thừa. Fargate Spot rẻ hơn nhưng task có thể bị thu hồi, chỉ hợp tải chịu được gián đoạn.
- **Thời gian chờ của ALB:** mặc định 60 giây không hoạt động. `POST /searches` đồng bộ mất vài giây nên vẫn ổn. Ở Lab 11, CloudFront cũng có thời gian chờ riêng với origin (mặc định 30 giây), cần để ý.
- **HTTPS:** ALB trong lab chỉ có HTTP. Ở Lab 11-12, CloudFront đứng trước và kết thúc HTTPS bằng chứng chỉ ACM.
- **Lab 11 sẽ phải đổi security group của ALB:** CloudFront không phải IP của bạn. Khi đó cần cho phép *prefix list* của CloudFront (`com.amazonaws.global.cloudfront.origin-facing`) và nên thêm một header bí mật để chỉ CloudFront được gọi ALB, vì nếu không, bất kỳ ai tìm ra DNS của ALB cũng gọi thẳng được.
- **Vòng đời image:** dùng thẻ cố định (`v1`, `v2`) thay vì `latest` để biết chính xác đang chạy bản nào và quay lui được. Có thể thêm quét lỗ hổng (đã bật `scanOnPush`).
- **Circuit breaker:** `deploymentCircuitBreaker` tự quay về bản trước nếu bản mới liên tục lỗi, tránh vòng lặp khởi động lại vô hạn (vừa tốn tiền vừa làm đầy log).
- **IaC:** bạn vừa viết khoảng 200 dòng bash để có "bật/tắt bằng một lệnh". Terraform/CDK làm việc này tốt hơn (có trạng thái, xem trước thay đổi, xóa sạch có kiểm soát). Đây là lý do nên chuyển sang IaC sau Lab 13.

## Checklist hoàn thành Lab 9

- [ ] Bước 0: chỉ còn **một** hàm Lambda (hoặc không có), và đã chọn một region duy nhất
- [ ] `bash -n infra/lab9/*.sh` không báo lỗi
- [ ] `setup.sh` chạy xong, chưa có gì tính tiền theo giờ
- [ ] `deploy.sh v1` đẩy được image, container chạy ổn trên máy
- [ ] `up.sh` chạy xong, `/health` và `/docs` mở được qua ALB
- [ ] `POST /jd/extract` trả kết quả (task role gọi Bedrock thành công)
- [ ] Đã thử từ mạng khác và thấy kết nối bị treo (khóa IP hoạt động)
- [ ] Đã điền bảng thời gian (Thực nghiệm 1) và bảng rolling deploy (Thực nghiệm 4)
- [ ] **Đã chạy `down.sh` và `status.sh` sạch**
- [ ] `docs/aws-resources.md` đã cập nhật
- [ ] (Tùy chọn) `/jd/parse` đi qua Lambda thành công
- [ ] Đã commit trên nhánh `lab-09-ecs`

## Lỗi thường gặp

| Triệu chứng | Cách xử lý |
|---|---|
| `AWS_REGION: Hãy đặt AWS_REGION` | Chưa `export AWS_REGION=...` trong terminal này (xem Bước 0). |
| `exec format error` trong log container | Image và task definition lệch kiến trúc. Image phải build `--platform linux/arm64` (script `deploy.sh` đã làm) và task definition có `ARM64`. |
| `CannotPullContainerError` / `ResourceInitializationError: unable to pull ...` | Task không ra được Internet để kéo image: kiểm tra `assignPublicIp=ENABLED` và subnet là subnet công khai (default VPC). Hoặc tag image không tồn tại trong ECR. |
| Target không bao giờ `healthy` | Kiểm tra: security group của task có cho cổng 8000 từ security group của ALB không; `/health` có trả 200 không; xem log container. Dùng `aws ecs describe-services ... events` để đọc lý do. |
| `503 Service Temporarily Unavailable` | ALB không có target khỏe. Đợi task khởi động hoặc xem mục trên. |
| `504 Gateway Time-out` | ALB không nói chuyện được với task (sai security group/cổng). |
| Treo khi gọi từ máy bạn | IP công khai của bạn đã đổi. Chạy `./infra/lab9/allow-my-ip.sh`. |
| `AccessDeniedException ... bedrock:InvokeModel` từ container | Policy của task role sai số tài khoản hoặc ARN. Xem lại `/tmp/sourcia-task-policy.json` và chạy lại `setup.sh`; chờ vài giây cho IAM cập nhật. |
| `ResourceNotFoundException` khi gọi Lambda từ container | Sai `LAMBDA_REGION` hoặc tên hàm trong task definition. Xem log và `register_taskdef`. |
| Lỗi 500 ở `/candidates`, `/searches`, `/jobs` | **Đúng dự kiến**: chưa có DB trên AWS. Sẽ có ở Lab 10. |
| `up.sh` báo service chưa ổn định | Xem 5 sự kiện in ra; xem `aws logs tail /ecs/sourcia-api`; kiểm tra task đã dừng: `aws ecs list-tasks --cluster sourcia-cluster --desired-status STOPPED`, rồi `describe-tasks` để đọc `stoppedReason`. |
| `delete-security-group` báo `DependencyViolation` | Card mạng của ALB/task chưa được giải phóng. Đợi 1-2 phút rồi thử lại. |
| `create-service` báo service đang DRAINING | Script đã xử lý bằng cách đợi. Nếu chạy tay, dùng `aws ecs wait services-inactive`. |
| Hóa đơn/cảnh báo chi phí bất ngờ | Chạy `status.sh` ngay. Phần lớn do ALB hoặc task bị quên. |

## Câu hỏi tự kiểm tra

1. Vì sao ALB không có nút "tạm dừng" và ta phải xóa nó?
2. Task role khác execution role ở điểm nào?
3. Vì sao ALB chỉ cho IP của bạn vào, và security group của task chỉ cho security group của ALB vào?
4. Vì sao ta tránh NAT Gateway trong lab này, và điều đó đổi lấy rủi ro gì?
5. Rolling deployment giúp gì so với tắt bản cũ rồi bật bản mới?
6. `status.sh` giúp bạn tránh lỗi nào?

*(Đáp án: 1. ALB là dịch vụ tính theo giờ không có trạng thái "dừng"; chỉ xóa mới hết tiền, nên ta tự động hóa việc tạo lại bằng script. 2. Execution role dành cho ECS (kéo image, ghi log); task role dành cho code trong container (gọi Bedrock, Lambda). 3. Ứng dụng chưa có đăng nhập và mỗi lần gọi tốn tiền; giới hạn theo IP và theo security group là lớp bảo vệ mạng duy nhất hiện có. 4. NAT Gateway tính tiền theo giờ; thay vào đó task có IP công khai, rủi ro là bề mặt tấn công lớn hơn nếu security group cấu hình sai, nên môi trường thật dùng subnet riêng và VPC endpoint. 5. Bản mới được bật và kiểm tra sức khỏe trước khi bản cũ tắt, nên không bị gián đoạn, và nếu bản mới lỗi thì circuit breaker quay lại bản cũ. 6. Quên tắt tài nguyên tính tiền theo giờ.)*

---

**Tiếp theo:** Lab 10, Aurora PostgreSQL Serverless và Secrets Manager. Đây cũng là lab có tài nguyên tính tiền theo giờ (Aurora) và là lần đầu API trên AWS đọc được DB thật. Hãy dùng lại thói quen bật/tắt và `status.sh` của lab này.