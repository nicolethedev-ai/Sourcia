import argparse

from app import repo
from app.config import EMBEDDING_DIM, EMBEDDING_MODEL_ID
from app.embeddings import embed_text, get_bedrock_client
from app.profiles import candidate_profile_text, profile_hash


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--force", action="store_true", help="Tạo embedding lại cho tất cả")
    args = parser.parse_args()

    bedrock = get_bedrock_client()
    existing = {} if args.force else repo.embedding_hashes()
    calls = unchanged = 0
    skipped: list[str] = []
    total_tokens = 0

    for c in repo.all_candidates_full():
        text = candidate_profile_text(c)
        if not text.strip():
            skipped.append(c["full_name"])
            continue
        digest = profile_hash(text, EMBEDDING_MODEL_ID, EMBEDDING_DIM)
        if existing.get(str(c["id"])) == digest:
            unchanged += 1
            continue
        vector, tokens = embed_text(text, bedrock)
        repo.upsert_embedding(str(c["id"]), EMBEDDING_MODEL_ID, digest, vector)
        calls += 1
        total_tokens += tokens

    print(f"Gọi Bedrock: {calls} lần ({total_tokens} token). Không đổi, bỏ qua: {unchanged}.")
    if skipped:
        print("Bỏ qua (không đủ dữ liệu để tạo embedding):", ", ".join(skipped))


if __name__ == "__main__":
    main()