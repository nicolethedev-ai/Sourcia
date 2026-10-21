import os
try:
    from dotenv import load_dotenv
    load_dotenv()          # giữ nguyên tham số nếu bạn đang truyền đường dẫn riêng
except ImportError:
    pass 

AWS_PROFILE = os.getenv("AWS_PROFILE", "sourcia")
AWS_REGION = os.getenv("AWS_REGION", "ap-southeast-1")
BEDROCK_MODEL_ID = os.getenv("BEDROCK_MODEL_ID", "")
DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql://sourcia:sourcia_local_only@localhost:5432/sourcia",
)

EMBEDDING_AWS_REGION="us-east-1"
OPENSEARCH_URL = os.getenv("OPENSEARCH_URL", "http://localhost:9200")
EMBEDDING_MODEL_ID = os.getenv("EMBEDDING_MODEL_ID", "amazon.titan-embed-text-v2:0")
EMBEDDING_DIM = int(os.getenv("EMBEDDING_DIM", "512"))
INDEX_NAME = os.getenv("OPENSEARCH_INDEX", "candidates_v1")

RETRIEVAL_MODE = os.getenv("RETRIEVAL_MODE", "vector")   # "vector" hoặc "all"
RETRIEVE_K = int(os.getenv("RETRIEVE_K", "50"))

TOOL_MODE = os.getenv("TOOL_MODE","local")          # "local" hoặc "lambda"
PARSE_JD_FUNCTION = os.getenv("PARSE_JD_FUNCTION", "sourcia-parse-jd")
SCORE_FUNCTION = os.getenv("SCORE_FUNCTION", "sourcia-score")