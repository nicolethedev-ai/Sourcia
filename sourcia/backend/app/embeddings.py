import json

import boto3
from botocore.config import Config

from app.config import EMBEDDING_AWS_REGION, EMBEDDING_DIM, EMBEDDING_MODEL_ID, AWS_PROFILE


class EmbeddingError(Exception):
    pass


def get_bedrock_client():
    return boto3.client(
        "bedrock-runtime",
        region_name=EMBEDDING_AWS_REGION,
        config=Config(retries={"max_attempts": 3, "mode": "standard"}, read_timeout=60),
    )


def embed_text(text: str, client=None) -> tuple[list[float], int]:
    """Trả về (vector, số token đầu vào)."""
    if not text.strip():
        raise EmbeddingError("Văn bản rỗng, không thể tạo embedding")
    client = client or get_bedrock_client()
    response = client.invoke_model(
        modelId=EMBEDDING_MODEL_ID,
        contentType="application/json",
        accept="application/json",
        body=json.dumps({"inputText": text, "dimensions": EMBEDDING_DIM, "normalize": True}),
    )
    payload = json.loads(response["body"].read())
    vector = payload.get("embedding")
    if not vector or len(vector) != EMBEDDING_DIM:
        raise EmbeddingError(
            f"Embedding có {len(vector) if vector else 0} chiều, cần {EMBEDDING_DIM}"
        )
    return vector, payload.get("inputTextTokenCount", 0)