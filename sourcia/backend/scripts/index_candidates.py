import argparse

from app import repo
from app.embeddings import embed_text, get_bedrock_client
from app.search_index import (bulk_index, candidate_doc, 
    # candidate_profile_text,
    ensure_index, get_os_client)

from app.profiles import candidate_profile_text


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--recreate", action="store_true", help="Xóa và tạo lại chỉ mục")
    args = parser.parse_args()

    client = get_os_client()
    ensure_index(client, recreate=args.recreate)
    bedrock = get_bedrock_client()

    docs, skipped, total_tokens = [], [], 0
    for c in repo.all_candidates_full():
        text = candidate_profile_text(c)
        if not text.strip():
            skipped.append(c["full_name"])
            continue
        vector, tokens = embed_text(text, bedrock)
        total_tokens += tokens
        docs.append(candidate_doc(c, vector, text))

    ok = bulk_index(client, docs)
    print(f"Đã lập chỉ mục {ok} ứng viên. Tổng token embedding: {total_tokens}")
    if skipped:
        print("Bỏ qua (không đủ dữ liệu để tạo embedding):", ", ".join(skipped))


if __name__ == "__main__":
    main()