import sys
from pathlib import Path

from app.extraction import extract_jd


def main():
    src, out = Path(sys.argv[1]), Path(sys.argv[2])
    result = extract_jd(src.read_text(encoding="utf-8"))
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(result.extraction.model_dump_json(indent=2, ensure_ascii=False),
                   encoding="utf-8")
    print(f"Đã lưu {out}  (token vào/ra: {result.input_tokens}/{result.output_tokens})")


if __name__ == "__main__":
    main()