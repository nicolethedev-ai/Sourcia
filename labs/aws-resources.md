# AWS Resources for Sourcia

Use this file as the project’s AWS resource inventory. Update it immediately after creating, changing, pausing, or deleting a resource.

The values below are the names used by the lab scripts. Replace `<account-id>`, `<region>`, dates, ARNs, endpoints, and status fields with the actual values from your AWS account.

> **Important:** This file is a tracking document, not a source of credentials. Never record access keys, secret values, database passwords, SSO tokens, or other sensitive data here.

## Account and environment

| Item | Value |
|---|---|
| AWS account ID | `<account-id>` |
| Primary application region | `<region>` |
| Bedrock region | `<bedrock-region>` |
| Lambda region | `<lambda-region>` |
| AWS profile | `sourcia` |
| Default VPC ID | `<vpc-id>` |
| Domain/subdomain | `sourcia.nicolethedev.top` or `<your-domain>` |
| Owner | `<name>` |
| Last inventory review | `<YYYY-MM-DD>` |

## Resource inventory

Use one row per resource. Record the ARN, endpoint, ID, or other identifier needed to inspect or delete it.

| Created | Lab | Service | Resource name / identifier | Region | Cost category | Status | Deleted | Notes |
|---|---:|---|---|---|---|---|---|---|
| `<date>` | 0 | IAM Identity Center | `sourcia` permission set/user | Global / `<region>` | No direct charge | Active | No | Daily development access |
| `<date>` | 0 | AWS Budgets | `<budget-name>` | Global | Budget notification | Active | No | Configure a low monthly threshold |
| `<date>` | 2 | Amazon Bedrock | `<model-or-inference-profile-id>` | `<bedrock-region>` | Pay per use | Enabled | N/A | Record model access and region |
| `<date>` | 8 | AWS Lambda | `sourcia-parse-jd` | `<lambda-region>` | Pay per request/runtime | Active | No | JD extraction tool |
| `<date>` | 8 | CloudWatch Logs | `/aws/lambda/sourcia-parse-jd` | `<lambda-region>` | Storage/ingestion | Active | No | Retention: 7 days |
| `<date>` | 8 | IAM role | `sourcia-lambda-parse-jd` | Global | No direct charge | Active | No | Lambda execution role |
| `<date>` | 8 | AWS Lambda | `sourcia-score` | `<lambda-region>` | Pay per request/runtime | Optional | `<yes/no>` | Only create if the optional scoring Lambda is used |
| `<date>` | 8 | CloudWatch Logs | `/aws/lambda/sourcia-score` | `<lambda-region>` | Storage/ingestion | Optional | `<yes/no>` | Retention: 7 days |
| `<date>` | 9 | Amazon ECR | `sourcia-api` | `<region>` | Image storage | Active | No | Lifecycle policy keeps the latest 5 images |
| `<date>` | 9 | Amazon ECS | `sourcia-cluster` | `<region>` | No direct charge | Active | No | Cluster itself is free |
| `<date>` | 9 | ECS task definition | `sourcia-api` | `<region>` | No direct charge | Active | No | Record active revision: `<revision>` |
| `<date>` | 9 | ECS service | `sourcia-api` | `<region>` | **Hourly while running** | Stopped / Running | `<yes/no>` | One ARM64 Fargate task |
| `<date>` | 9 | Application Load Balancer | `sourcia-alb` | `<region>` | **Hourly while present** | Deleted / Active | `<yes/no>` | Must be removed by `down.sh` |
| `<date>` | 9 | Target group | `sourcia-api-tg` | `<region>` | No direct charge | Active | No | Health check: `/health` on port 8000 |
| `<date>` | 9 | Security group | `sourcia-alb-sg` | `<region>` | No direct charge | Active | No | HTTP access should be limited to your `/32` |
| `<date>` | 9 | Security group | `sourcia-task-sg` | `<region>` | No direct charge | Active | No | Allow port 8000 only from the ALB security group |
| `<date>` | 9 | CloudWatch Logs | `/ecs/sourcia-api` | `<region>` | Storage/ingestion | Active | No | Retention: 7 days |
| `<date>` | 9 | IAM role | `sourcia-ecs-exec-role` | Global | No direct charge | Active | No | Pulls ECR image, writes logs, reads injected secret |
| `<date>` | 9 | IAM role | `sourcia-ecs-task-role` | Global | No direct charge | Active | No | Bedrock and optional Lambda permissions |
| `<date>` | 10 | Aurora PostgreSQL | `sourcia-db` | `<region>` | Storage + compute while active | Paused / Available | `<yes/no>` | Serverless v2; can scale to 0 ACU when idle |
| `<date>` | 10 | Aurora DB instance | `<db-instance-id>` | `<region>` | Included with Aurora compute | Paused / Available | `<yes/no>` | Delete instance before cluster |
| `<date>` | 10 | Secrets Manager | `<rds-managed-secret-arn>` | `<region>` | Monthly secret charge | Active | `<yes/no>` | Record ARN only, never the secret value |
| `<date>` | 10 | Security group | `sourcia-db-sg` | `<region>` | No direct charge | Active | `<yes/no>` | PostgreSQL access only from `sourcia-task-sg` |
| `<date>` | 11 | S3 bucket | `sourcia-ui-<account-id>-<region>` | `<region>` | Storage/requests | Active | `<yes/no>` | Frontend assets; private bucket |
| `<date>` | 11 | CloudFront distribution | `<distribution-id>` | Global | Requests/data transfer | Active / Disabled | `<yes/no>` | Origin: ALB and S3; record distribution domain |
| `<date>` | 11 | CloudFront Origin Access Control | `<oac-id>` | Global | No direct charge | Active | `<yes/no>` | Grants CloudFront access to S3 |
| `<date>` | 11 | CloudFront Function | `sourcia-basic-auth` | Global | Requests | Active | `<yes/no>` | Demo-only access protection |
| `<date>` | 11 | CloudFront response headers policy | `<policy-id>` | Global | No direct charge | Active | `<yes/no>` | Security headers/CSP |
| `<date>` | 12 | Route 53 hosted zone | `<hosted-zone-id>` | Global | **Monthly hosted-zone charge** | Active | `<yes/no>` | `sourcia.<parent-domain>` |
| `<date>` | 12 | ACM certificate | `<site-certificate-arn>` | `us-east-1` | No direct charge | Issued | `<yes/no>` | CloudFront certificate |
| `<date>` | 12 | ACM certificate | `<origin-certificate-arn>` | `<region>` | No direct charge | Issued | `<yes/no>` | ALB/origin HTTPS certificate |
| `<date>` | 12 | Route 53 record | `<site-domain>` | Global | Query-based | Active | `<yes/no>` | Alias to CloudFront |
| `<date>` | 12 | Route 53 record | `<origin-domain>` | Global | Query-based | Active | `<yes/no>` | Alias to ALB |
| `<date>` | 13 | Aurora pgvector extension | `vector` in `sourcia-db` | `<region>` | Included with Aurora | Active | N/A | Replaces managed OpenSearch for AWS retrieval |

## Deliberately not created

These are architectural decisions, not missing inventory entries:

| Resource | Decision | Reason |
|---|---|---|
| NAT Gateway | Not created | Avoid a high hourly and data-processing cost for this demo |
| Amazon OpenSearch Service | Not created on AWS | Aurora PostgreSQL with pgvector is the AWS retrieval backend |
| Provisioned Lambda concurrency | Not enabled | Avoid idle hourly charges |
| Public Aurora endpoint | Not created | Database is reachable only from the ECS task security group |

OpenSearch may still be used locally for the comparison exercises in Labs 4 and 13. That local container is not an AWS resource.

## Required tags

Tag every taggable resource with:

```text
Project=sourcia
Environment=demo
Owner=<name>
```

Add more tags when useful, for example `Lab=9`, `CostCenter=personal`, or `ManagedBy=script`.

## Useful inventory commands

Set the account and region first:

```bash
export AWS_PROFILE=sourcia
export AWS_REGION=<region>
aws sso login --profile "$AWS_PROFILE"
aws sts get-caller-identity
```

List the main named resources:

```bash
aws ecr describe-repositories \
  --repository-names sourcia-api \
  --query 'repositories[].[repositoryName,repositoryUri]' \
  --output table

aws ecs describe-clusters \
  --clusters sourcia-cluster \
  --query 'clusters[].[clusterName,status]' \
  --output table

aws ecs describe-services \
  --cluster sourcia-cluster \
  --services sourcia-api \
  --query 'services[].[serviceName,runningCount,desiredCount,status]' \
  --output table

aws elbv2 describe-load-balancers \
  --names sourcia-alb \
  --query 'LoadBalancers[].[LoadBalancerName,DNSName,State.Code]' \
  --output table

aws rds describe-db-clusters \
  --db-cluster-identifier sourcia-db \
  --query 'DBClusters[].[DBClusterIdentifier,Status,Endpoint,ReaderEndpoint]' \
  --output table

aws lambda list-functions \
  --query "Functions[?starts_with(FunctionName, 'sourcia-')].[FunctionName,Runtime,LastUpdateStatus]" \
  --output table
```

Find resources tagged for this project:

```bash
aws resourcegroupstaggingapi get-resources \
  --tag-filters Key=Project,Values=sourcia \
  --resources-per-page 100 \
  --query 'ResourceTagMappingList[].[ResourceARN,Tags]' \
  --output table
```

Run the project status check as well:

```bash
cd sourcia
./infra/lab9/status.sh
./infra/lab10/db-status.sh
```

Repeat the inventory in every region used by the project, especially the application, Lambda, Bedrock, and `us-east-1` CloudFront/ACM regions.

## Pause after a demo

The default operating mode is stopped. At the end of every session:

```bash
cd sourcia
./infra/lab9/down.sh
./infra/lab9/status.sh
./infra/lab10/db-status.sh
```

`down.sh` removes the ECS service and ALB, which are the main hourly resources in the demo. Aurora should be allowed to scale to 0 ACU when idle, but storage and the Secrets Manager secret remain. Route 53 hosted zones and stored data also continue to incur their applicable charges.

## Delete everything

Do not delete resources in an arbitrary order. Use the cleanup sections of the labs and confirm each deletion in this file.

Recommended order:

1. Stop the ECS service and remove the ALB with `infra/lab9/down.sh`.
2. Remove CloudFront/S3 resources with `infra/lab11/edge-destroy.sh` if the edge layer is no longer needed.
3. Remove Route 53 records, the hosted zone, and certificates with the Lab 12 scripts. Remove the delegated `sourcia` NS record from the parent domain.
4. Delete Aurora and its managed secret with `infra/lab10/db-destroy.sh` if the data is disposable.
5. Delete Lambda functions and their log groups if they are no longer needed.
6. Delete the ECR repository, ECS cluster, target group, security groups, log groups, IAM policies, and IAM roles using the Lab 9 cleanup procedure.
7. Re-run the tagged-resource inventory in every relevant region.
8. Check Cost Explorer and confirm that no unexpected resource remains.

Before deleting Aurora, remember that `db-destroy.sh` deletes the sample database and its secret. There is no final snapshot in the lab cleanup flow.

## Change log

| Date | Change | Owner |
|---|---|---|
| `<YYYY-MM-DD>` | Initial inventory created | `<name>` |
