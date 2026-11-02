import os
from collections.abc import Mapping
from urllib.parse import quote

try:
    from dotenv import load_dotenv
    load_dotenv()          # giữ nguyên tham số nếu bạn đang truyền đường dẫn riêng
except ImportError:
    pass 

LOCAL_DATABASE_URL = "postgresql://sourcia:sourcia_local_only@localhost:5432/sourcia"

def build_database_url(env: Mapping[str, str]) -> str:
    """Local: DATABASE_URL hoặc mặc định. Trên AWS: ghép từ DB_HOST/DB_USER/DB_PASSWORD (từ Secrets Manager)."""
    host = env.get("DB_HOST")
    if not host:
        return env.get("DATABASE_URL", LOCAL_DATABASE_URL)
    try:
        user, password = env["DB_USER"], env["DB_PASSWORD"]
    except KeyError as exc:
        raise RuntimeError(f"Đã đặt DB_HOST thì phải có cả {exc.args[0]}") from exc
    port = env.get("DB_PORT", "5432")
    name = env.get("DB_NAME", "sourcia")
    # quote(): mật khẩu có thể chứa ký tự đặc biệt như @ / : !
    return (f"postgresql://{quote(user, safe='')}:{quote(password, safe='')}"
            f"@{host}:{port}/{name}?sslmode=require")

DATABASE_URL = build_database_url(os.environ)
DB_CONNECT_TIMEOUT = int(os.getenv("DB_CONNECT_TIMEOUT", "3"))

AWS_PROFILE = os.getenv("AWS_PROFILE", "sourcia")
AWS_REGION = os.getenv("AWS_REGION", "ap-southeast-1")
BEDROCK_MODEL_ID = os.getenv("BEDROCK_MODEL_ID", "")
# DATABASE_URL = os.getenv(
#     "DATABASE_URL",
#     "postgresql://sourcia:sourcia_local_only@localhost:5432/sourcia",
# )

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