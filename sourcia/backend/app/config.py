import os
from dotenv import load_dotenv

load_dotenv()

AWS_REGION = os.getenv("AWS_REGION", "ap-southeast-1")
BEDROCK_MODEL_ID = os.getenv("BEDROCK_MODEL_ID", "")
DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql://sourcia:sourcia_local_only@localhost:5432/sourcia",
)