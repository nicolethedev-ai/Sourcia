import argparse
from pathlib import Path

from app import repo
from app.schemas import JDExtraction
from app.scoring import CandidateScore, rank_candidates


def show_row(rank: int, s: CandidateScore):
    total = f"{s.total:5.1f}" if s.total is not None else "  n/a"
    # flag = s.flags[0] if s.flags else ""
    flag = (s.flags[0][:90] if s.flags else "")
    print(f"{rank:>2}. {total}  tin cậy {s.coverage:>4.0%}  gate={s.gate:<7} "
          f"{s.full_name:<24} {flag}")


def show_detail(s: CandidateScore):
    print(f"\n=== {s.full_name} (tổng {s.total}, tin cậy {s.coverage:.0%}, gate {s.gate}) ===")
    for name, c in s.criteria.items():
        score = f"{c.score:.0f}" if c.score is not None else "-"
        print(f"- {name:<12} [{c.status}] {score:>3}  {c.note}")
        for line in c.evidence:
            print(f"      · {line}")
    for f in s.flags:
        print(f"  CỜ: {f}")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("extraction", help="File JSON trích xuất, ví dụ ../data/extractions/jd_01.json")
    p.add_argument("--top", type=int, default=10)
    p.add_argument("--detail", type=int, default=3, help="In chi tiết N ứng viên đầu")
    p.add_argument("--name", help="In chi tiết ứng viên có tên chứa chuỗi này")
    p.add_argument("--retrieve", action="store_true",
                   help="Chỉ chấm ứng viên lấy từ vector search (cần OpenSearch và Bedrock)")
    args = p.parse_args()

    ex = JDExtraction.model_validate_json(Path(args.extraction).read_text(encoding="utf-8"))
    candidates = repo.all_candidates_full()

    if args.retrieve:
        from app.embeddings import embed_text
        from app.search_index import get_os_client, search_candidates
        from app.profiles import query_text_from_extraction  # noqa: F401
        vector, _ = embed_text(query_text_from_extraction(ex))
        ids = {h["candidate_id"] for h in search_candidates(get_os_client(), vector, k=50)}
        candidates = [c for c in candidates if str(c["id"]) in ids]
        print(f"(Truy xuất {len(candidates)} ứng viên từ vector search)\n")

    ranked = rank_candidates(ex, candidates)
    for i, s in enumerate(ranked[:args.top], 1):
        show_row(i, s)
    for s in ranked[:args.detail]:
        show_detail(s)
    if args.name:
        for s in ranked:
            if args.name.lower() in s.full_name.lower():
                show_detail(s)


if __name__ == "__main__":
    main()