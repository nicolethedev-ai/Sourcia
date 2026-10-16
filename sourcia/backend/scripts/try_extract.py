import sys
from pathlib import Path

from app.extraction import extract_jd


def main():
    path = Path(sys.argv[1])
    result = extract_jd(path.read_text(encoding="utf-8"))
    print(result.model_dump_json(indent=2, ensure_ascii=False))
    print(f"\nTokens: vào={result.input_tokens}, ra={result.output_tokens}")
    if result.unverified_evidence:
        print("\nCẢNH BÁO: bằng chứng không có trong JD:")
        for e in result.unverified_evidence:
            print(f"  - {e}")


if __name__ == "__main__":
    main()