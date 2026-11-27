import argparse
import sys
from pathlib import Path
from uuid import uuid4

from langgraph.types import Command
from pydantic import ValidationError

from app.deps import get_graph, real_deps
from app.graph import build_graph, describe
from app.schemas import JDExtraction

EDIT_FILE = Path("edit_extraction.json")


def build(persist: bool):
    if persist:
        return get_graph()
    from langgraph.checkpoint.memory import InMemorySaver
    return build_graph(real_deps(), InMemorySaver())


def show_extraction(ex: dict, unverified: list[str]):
    print(f"\nChức danh: {ex.get('job_title')}")
    print(f"Số năm tối thiểu: {ex.get('min_years_experience')}")
    print(f"Địa điểm: {ex.get('locations')}   Lĩnh vực: {ex.get('domain')}")
    print("Yêu cầu:")
    for i, r in enumerate(ex.get("requirements", []), 1):
        print(f"  {i:>2}. [{r['kind']}] {r['skill']}")
    if unverified:
        print("\nCẢNH BÁO, bằng chứng không có nguyên văn trong JD:")
        for e in unverified:
            print(f"  - {e}")


def ask_confirmation(ex: dict) -> dict:
    answer = input("\nEnter = chấp nhận | e = sửa bằng file JSON | n = huỷ: ").strip().lower()
    if answer == "n":
        return {"approve": False}
    if answer != "e":
        return {"approve": True}
    EDIT_FILE.write_text(JDExtraction.model_validate(ex).model_dump_json(indent=2),
                         encoding="utf-8")
    while True:
        input(f"Sửa file {EDIT_FILE} rồi nhấn Enter...")
        try:
            edited = JDExtraction.model_validate_json(EDIT_FILE.read_text(encoding="utf-8"))
            return {"approve": True, "extraction": edited.model_dump()}
        except ValidationError as exc:
            print("File chưa hợp lệ:", exc)


def print_result(view: dict):
    if view["status"] == "cancelled":
        print("\nĐã huỷ.")
        return
    print(f"\nKết quả (job {view['job_id']}):")
    for i, r in enumerate(view.get("ranking", [])[:10], 1):
        total = f"{r['total']:5.1f}" if r["total"] is not None else "  n/a"
        print(f"{i:>2}. {total}  tin cậy {r['coverage']:>4.0%}  "
              f"gate={r['gate']:<7} {r['full_name']}")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("jd", nargs="?", help="File JD, ví dụ ../data/jds/jd_01.txt")
    p.add_argument("--persist", action="store_true", help="Lưu trạng thái vào Postgres")
    p.add_argument("--pause-only", action="store_true", help="Dừng ở bước xác nhận rồi thoát")
    p.add_argument("--resume", help="search_id cần chạy tiếp (cần --persist)")
    a = p.parse_args()

    if a.pause_only and not a.persist:
        sys.exit("--pause-only cần --persist, nếu không trạng thái sẽ mất khi thoát.")

    graph = build(a.persist)
    if a.resume:
        search_id = a.resume
        config = {"configurable": {"thread_id": search_id}}
        if describe(graph, config) is None:
            sys.exit("Không tìm thấy search_id này (bạn đã dùng --persist chưa?).")
    else:
        if not a.jd:
            p.error("Cần file JD hoặc --resume")
        search_id = str(uuid4())
        config = {"configurable": {"thread_id": search_id}}
        graph.invoke({"jd_text": Path(a.jd).read_text(encoding="utf-8")}, config)

    print("search_id:", search_id)
    view = describe(graph, config)
    if view["status"] == "awaiting_confirmation":
        show_extraction(view["extraction"], view["unverified_evidence"])
        if a.pause_only:
            print(f"\nĐã dừng chờ xác nhận. Chạy tiếp bằng:\n"
                  f"  python -m scripts.run_search --resume {search_id} --persist")
            return
        graph.invoke(Command(resume=ask_confirmation(view["extraction"])), config)
        view = describe(graph, config)
    print_result(view)


if __name__ == "__main__":
    main()