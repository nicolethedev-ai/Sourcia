import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]          # thư mục backend/
BUILD = ROOT / "build"
PYTHON_VERSION = "3.12"                             # phải khớp --runtime của Lambda
PLATFORM = "manylinux2014_aarch64"                  # phải khớp --architectures arm64

APP_FILES = {
    "parse_jd": ["__init__.py", "config.py", "schemas.py", "extraction.py"],
    "score": ["__init__.py", "config.py", "schemas.py", "scoring.py"],
}
REQUIREMENTS = {"parse_jd": ["pydantic"], "score": ["pydantic"]}


def build(name: str) -> Path:
    target = BUILD / name
    if target.exists():
        shutil.rmtree(target)
    target.mkdir(parents=True)

    subprocess.run(
        [sys.executable, "-m", "pip", "install", "--quiet", "--target", str(target),
         "--platform", PLATFORM, "--implementation", "cp", "--python-version", PYTHON_VERSION,
         "--only-binary=:all:", *REQUIREMENTS[name]],
        check=True,
    )

    (target / "app").mkdir()
    for filename in APP_FILES[name]:
        shutil.copy(ROOT / "app" / filename, target / "app" / filename)
    shutil.copy(ROOT / "lambda_functions" / f"{name}.py", target / f"{name}.py")

    zip_path = BUILD / f"{name}.zip"
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for path in sorted(target.rglob("*")):
            if path.is_file() and "__pycache__" not in path.parts:
                zf.write(path, path.relative_to(target))
    print(f"{zip_path}  ({zip_path.stat().st_size / 1e6:.1f} MB)")
    return zip_path


if __name__ == "__main__":
    build(sys.argv[1] if len(sys.argv) > 1 else "parse_jd")