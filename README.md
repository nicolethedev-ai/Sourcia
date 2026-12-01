# Sourcia

Sourcia is a recruitment assistant that turns a job description into an explainable, reviewable candidate shortlist.

The project is developed as a sequence of hands-on labs. It starts with a local FastAPI service and finishes with an AWS deployment using Amazon Bedrock, Aurora PostgreSQL with pgvector, Lambda, ECS Fargate, S3, CloudFront, Route 53, ACM, and Secrets Manager.

## What it does

The main workflow is:

1. A recruiter submits a job description.
2. Amazon Bedrock extracts structured requirements from the text.
3. Each extracted requirement includes evidence copied from the original job description.
4. A human reviews or edits the extraction before it is accepted.
5. Candidate profiles are retrieved using PostgreSQL/pgvector.
6. Candidates are scored using must-have gates, skills, experience, location, domain, and career-history signals.
7. The recruiter reviews the ranked results and records shortlist or rejection decisions.

The design intentionally keeps a human in the loop. The model is not allowed to silently turn uncertain information into a hard requirement, and downstream ranking does not start until the extraction has been confirmed.

## Screenshots

| Step | Screen |
|---|---|
| Submit a job description | ![Insert job description](images/1.InsertJD.png) |
| Review extracted keywords | ![Extract keywords](images/2.ExtractKeywords.png) |
| Review ranked candidates | ![Rank candidates](images/3.RankingCandidates.png) |
| Record shortlist decisions | ![Shortlinks](images/4.Shortlinks.png) |

## Architecture

### Local development

```text
Browser
   |
   v
FastAPI application :8000
   |-----------------------> Amazon Bedrock
   |
   +-----------------------> PostgreSQL + pgvector
   |
   +-----------------------> Optional local OpenSearch
```

The checked-in `sourcia/docker-compose.yml` currently provides the local PostgreSQL/pgvector and OpenSearch services. The API is run from the Python environment during development. OpenSearch is retained for the local comparison experiments from Labs 4 and 13; the target AWS architecture uses pgvector on Aurora instead of managed OpenSearch.

### AWS target architecture

The AWS deployment architecture is documented in the following diagram:

![Sourcia AWS production architecture](images/sourcia-AWS%20Production%20Architecture.drawio.svg)


```text
User
  |
  v
Route 53 -> CloudFront + HTTPS + basic access protection
  |
  +-----------------------> S3 static frontend
  |
  v
ALB -> ECS Fargate API task
          |                 |
          |                 +--> Lambda tools (optional)
          |                 +--> Amazon Bedrock
          |                 +--> Aurora PostgreSQL Serverless v2
          |                         +--> pgvector candidate search
          |                         +--> Secrets Manager credentials
          |
          +--> CloudWatch Logs
```

The deployment deliberately avoids a NAT Gateway and Amazon OpenSearch Service to reduce cost. ECS tasks run in public subnets with restrictive security groups, and Aurora is configured to scale down when idle.

## Repository layout

```text
.
├── README.md
├── images/                     # UI screenshots and AWS architecture diagram
├── labs/                       # Guided implementation and deployment labs
└── sourcia/
    ├── backend/
    │   ├── app/                # FastAPI routes and application logic
    │   ├── data/               # Sample job descriptions and extracted data
    │   ├── db/migrations/       # PostgreSQL schema migrations
    │   ├── lambda_functions/   # Lambda handlers
    │   ├── scripts/             # Migrations, seed, indexing, smoke tests
    │   └── tests/              # Unit and API tests
    ├── frontend/               # Static browser UI
    ├── infra/
    │   ├── lab9/               # ECS, ECR, ALB, security groups
    │   ├── lab10/              # Aurora and database one-off tasks
    │   ├── lab11/              # S3 and CloudFront
    │   └── lab12/              # Route 53, ACM, and custom domain
    └── docker-compose.yml      # Local PostgreSQL/pgvector and OpenSearch
```

## Prerequisites

For local work:

- Python 3.11 or newer
- Docker Desktop or Docker Engine with Compose
- Git
- An AWS account and AWS CLI v2 for Bedrock-backed features
- Bedrock model access in the region used by `BEDROCK_MODEL_ID`

For AWS deployment, also prepare:

- IAM Identity Center/SSO access with permission to create the resources in the labs
- A domain or delegated subdomain for Labs 11–12
- A region for the application infrastructure and a Bedrock-supported region/model
- A cost budget and billing alert before creating paid resources

## Quick start: local API

From the repository root:

```bash
cd sourcia

python3 -m venv backend/.venv
source backend/.venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r backend/requirements-dev.txt

docker compose up -d postgres

cd backend
python -m scripts.migrate
python -m scripts.seed_candidates
```

Set AWS credentials and Bedrock configuration before running model-backed commands. For an SSO profile:

```bash
aws sso login --profile sourcia

export AWS_PROFILE=sourcia
export AWS_REGION=us-east-1
export BEDROCK_REGION=us-east-1
export BEDROCK_MODEL_ID=<bedrock-model-or-inference-profile-id>
```

Start the API from `sourcia/backend`:

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Open `http://localhost:8000` for the UI or `http://localhost:8000/docs` for the FastAPI documentation. The basic health check is:

```bash
curl http://localhost:8000/health
```

Expected response:

```json
{"status":"ok"}
```

### Initialize candidate embeddings

The pgvector index uses Amazon Titan Text Embeddings by default. The first indexing run calls Bedrock for each candidate profile; unchanged profiles are skipped on later runs.

```bash
cd sourcia/backend
python -m scripts.index_pgvector
```

Useful local commands include:

```bash
python -m scripts.try_extract
python -m scripts.try_pgsearch "Python LLM vector search AWS"
python -m scripts.run_search data/jds/jd_01.txt
python -m scripts.smoke_remote http://localhost:8000
```

To stop local services while keeping volumes:

```bash
cd sourcia
docker compose down
```

To remove local database and search data as well:

```bash
docker compose down -v
```

## Configuration

The application reads configuration from environment variables. Common settings are:

| Variable | Purpose | Example |
|---|---|---|
| `AWS_PROFILE` | AWS CLI/SDK profile for local use | `sourcia` |
| `AWS_REGION` | Main AWS region | `us-east-1` |
| `BEDROCK_REGION` | Region containing the selected Bedrock model | `us-east-1` |
| `BEDROCK_MODEL_ID` | Model or inference profile used for extraction | `...` |
| `EMBEDDING_MODEL_ID` | Embedding model | `amazon.titan-embed-text-v2:0` |
| `EMBEDDING_DIM` | Embedding vector size | `512` |
| `DATABASE_URL` | Local PostgreSQL connection string | `postgresql://...` |
| `RETRIEVAL_MODE` | Retrieval strategy | `pgvector` or `all` |
| `RETRIEVE_K` | Number of candidates to retrieve | `50` |
| `TOOL_MODE` | Local or Lambda tool execution | `local` or `lambda` |
| `PARSE_JD_FUNCTION` | Parse-JD Lambda name | `sourcia-parse-jd` |
| `SCORE_FUNCTION` | Optional scoring Lambda name | `sourcia-score` |

Do not commit credentials, access keys, database passwords, or session tokens. Local secrets belong in an ignored `.env` file or an SSO session. AWS deployments use task roles, Lambda execution roles, and Secrets Manager rather than embedding credentials in images or task definitions.

## Testing

Run the test suite from `sourcia/backend`:

```bash
python -m pytest -v
```

Most unit and API tests run without AWS. Tests that require a live PostgreSQL, pgvector, or OpenSearch service are skipped when that dependency is unavailable. For the complete local validation flow, use the smoke test after migrations, seed data, indexing, and API startup:

```bash
python -m scripts.smoke_remote http://localhost:8000
```

## Lab roadmap

The `labs/` directory is the project’s complete build and operations guide. Read the labs in order:

| Lab | Topic | Result |
|---:|---|---|
| 0 | Safe AWS setup | MFA, budget alerts, IAM Identity Center, AWS CLI/SSO |
| 1 | FastAPI and Docker | Health endpoint, JD submission, tests, container image |
| 2 | Amazon Bedrock | Structured JD extraction with evidence and schema validation |
| 3 | PostgreSQL | Persistent jobs and candidate data |
| 4 | Local vector search | Embeddings and OpenSearch-based local experiments |
| 5 | Scoring engine | Explainable candidate scoring and ranking |
| 6 | LangGraph human-in-the-loop | Pause for extraction confirmation before ranking |
| 7 | Simple UI | Browser workflow for extraction, review, ranking, and decisions |
| 8 | AWS Lambda | Package and run selected tools as Lambda functions |
| 9 | ECS Fargate | Container API behind an ALB with ECR and CloudWatch Logs |
| 10 | Aurora and Secrets Manager | Managed PostgreSQL, migrations, one-off tasks, secret injection |
| 11 | S3 and CloudFront | Static frontend delivery and protected edge routing |
| 12 | Route 53 and ACM | Custom domain, DNS delegation, and HTTPS |
| 13 | pgvector | Move AWS retrieval from OpenSearch to Aurora pgvector |
| 14 | Final runbook | Reproducible local demo, AWS demo lifecycle, evaluation, and handoff |

Supporting documents:

- `labs/Cost Control and Pause Guide.md` explains what costs money, how to pause the environment, and how to delete it safely.
- `labs/aws-resources.md` is the resource inventory for the project.
- `sourcia/NOTE` contains useful AWS CLI and Lambda troubleshooting snippets.

## AWS deployment lifecycle

The AWS scripts are intentionally split into setup, deployment, start, stop, and status operations. Run them from `sourcia` after completing the prerequisite labs.

Typical ECS/API operations:

```bash
cd sourcia

./infra/lab9/setup.sh
./infra/lab9/deploy.sh v1
./infra/lab9/allow-my-ip.sh
./infra/lab9/up.sh
./infra/lab9/status.sh
```

Aurora operations:

```bash
./infra/lab10/db-up.sh
./infra/lab10/run-task.sh python -m scripts.migrate
./infra/lab10/run-task.sh python -m scripts.seed_candidates
./infra/lab10/run-task.sh python -m scripts.index_pgvector
./infra/lab10/db-status.sh
```

When the demo is finished, stop hourly resources first:

```bash
./infra/lab9/down.sh
```

`down.sh` stops the Fargate service and removes the ALB while leaving reusable low-cost resources in place. Destroy Aurora only when its data is no longer needed:

```bash
./infra/lab10/db-destroy.sh
```

Labs 11 and 12 add the frontend edge, custom domain, and HTTPS. Their cleanup scripts must be run in the documented order; deleting a hosted zone also requires removing the delegated `sourcia` NS record from the parent domain.

## Cost and security rules

- Complete Lab 0 before creating AWS resources.
- Treat Bedrock and embedding calls as billable. Use sample data and inspect token usage.
- Never expose the ALB to `0.0.0.0/0` during the HTTP-only lab; use `allow-my-ip.sh`.
- Run `./infra/lab9/down.sh` at the end of every AWS session.
- Check `./infra/lab9/status.sh` and AWS Cost Explorer after a lab.
- Keep CloudWatch log retention short for the demo environment.
- Do not put AWS keys or database passwords in source code, Docker images, task definitions, or frontend files.
- The CloudFront/basic-auth setup is a demo protection layer, not a complete production identity system.
- Do not send real personal or confidential recruitment data through the demo environment without adding appropriate privacy, access-control, logging, and retention controls.

The largest avoidable cost traps documented by the labs are forgotten ALBs/Fargate tasks, always-on Aurora capacity, NAT Gateway usage, managed OpenSearch, and uncontrolled Bedrock calls.

## Known limitations

- Bedrock model IDs, inference profiles, quotas, and pricing vary by region and change over time. Confirm the selected model and permissions in your AWS account.
- The application is a learning/demo system, not a finished multi-tenant recruiting platform.
- Local OpenSearch support exists for comparison labs, but the target AWS design is Aurora PostgreSQL plus pgvector.
- The AWS deployment scripts assume a default VPC/subnet setup unless adapted.
- The demo frontend’s access protection is intentionally simple.
- Candidate data is synthetic and should be replaced only after privacy and security requirements are addressed.

## License

MIT License
