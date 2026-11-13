import argparse
from pathlib import Path

from app import repo
from app.embeddings import embed_text
from app.profiles import query_text_from_extraction


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("query", nargs="?", help="Câu truy vấn tự do")
    parser.add_argument("--jd", help="File JD (gọi Bedrock để trích xuất, tốn thêm một lần)")
    parser.add_argument("--location", help="Lọc theo thành phố, ví dụ 'Hà Nội'")
    parser.add_argument("-k", type=int, default=10)
    parser.add_argument("--ef-search", type=int, help="Mức kỹ lưỡng của HNSW (mặc định 40)")
    parser.add_argument("--compare-opensearch", action="store_true",
                        help="So sánh với OpenSearch local của Lab 4 (cần đang chạy và đã lập chỉ mục)")
    args = parser.parse_args()

    if args.jd:
        from app.extraction import extract_jd
        text = query_text_from_extraction(extract_jd(Path(args.jd).read_text(encoding="utf-8")).extraction)
    elif args.query:
        text = args.query
    else:
        parser.error("Cần một câu truy vấn hoặc --jd")

    print("Truy vấn:", text)
    vector, tokens = embed_text(text)
    hits = repo.search_by_vector(vector, k=args.k, location=args.location, ef_search=args.ef_search)
    print(f"(token embedding: {tokens})\n")
    for i, h in enumerate(hits, 1):
        print(f"{i:>2}. {h['similarity']:.3f}  {h['full_name']:<24} "
              f"{(h['headline'] or '-'):<22} {h['location_city'] or '-'}")

    if args.compare_opensearch:
        from app.search_index import get_os_client, search_candidates
        os_hits = search_candidates(get_os_client(), vector, k=args.k, location=args.location)
        mine = {h["candidate_id"] for h in hits}
        theirs = {h["candidate_id"] for h in os_hits}
        print(f"\nTrùng với OpenSearch: {len(mine & theirs)}/{args.k}")
        print("Chỉ có ở pgvector:", sorted(h["full_name"] for h in hits if h["candidate_id"] not in theirs))
        print("Chỉ có ở OpenSearch:", sorted(h["full_name"] for h in os_hits if h["candidate_id"] not in mine))


if __name__ == "__main__":
    main()