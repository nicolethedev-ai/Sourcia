import argparse
from pathlib import Path

from app.embeddings import embed_text
from app.search_index import get_os_client, search_candidates
from app.profiles import query_text_from_extraction  # noqa: F401


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("query", nargs="?", help="Câu truy vấn tự do")
    parser.add_argument("--jd", help="Đường dẫn file JD (sẽ gọi Bedrock để trích xuất)")
    parser.add_argument("--location", help="Lọc theo thành phố, ví dụ 'Hà Nội'")
    parser.add_argument("-k", type=int, default=10)
    args = parser.parse_args()

    if args.jd:
        from app.extraction import extract_jd
        result = extract_jd(Path(args.jd).read_text(encoding="utf-8"))
        text = query_text_from_extraction(result.extraction)
    elif args.query:
        text = args.query
    else:
        parser.error("Cần một câu truy vấn hoặc --jd")

    print("Truy vấn:", text)
    vector, tokens = embed_text(text)
    hits = search_candidates(get_os_client(), vector, k=args.k, location=args.location)
    print(f"(token embedding: {tokens})\n")
    for i, h in enumerate(hits, 1):
        print(f"{i:>2}. {h['score']:.3f}  {h['full_name']:<24} "
              f"{(h['headline'] or '-'):<22} {h['location_city'] or '-'}")


if __name__ == "__main__":
    main()