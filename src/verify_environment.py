"""Check setup without reading datasets or writing project files.

Run with the same Python interpreter used to install requirements.txt.
Exit status is 0 when all checks pass, otherwise 1.
"""

import importlib
import sys
from importlib.metadata import version
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
PACKAGES = (
    ("pandas", "pandas"),
    ("duckdb", "duckdb"),
    ("scikit-learn", "sklearn"),
    ("streamlit", "streamlit"),
    ("pytest", "pytest"),
    ("pyarrow", "pyarrow"),
    ("numpy", "numpy"),
    ("matplotlib", "matplotlib"),
    ("lightgbm", "lightgbm"),
    ("plotly", "plotly"),
)
REQUIRED_FOLDERS = (
    "data/raw",
    "data/processed",
    "data/exports",
    "src",
    "sql",
    "notebooks",
    "app",
    "tests",
    "docs",
    "models",
)


def main() -> int:
    """Report every check so one failure does not hide other setup issues."""
    print(f"Python executable: {sys.executable}")
    print(f"Python version: {sys.version.split()[0]}")
    print(f"Project root: {PROJECT_ROOT}")
    failures = 0

    if sys.version_info >= (3, 11):
        print("[PASS] Python version is 3.11 or newer")
    else:
        print("[FAIL] Python 3.11 or newer is required; Python 3.12 is recommended")
        failures += 1

    for distribution_name, module_name in PACKAGES:
        try:
            importlib.import_module(module_name)
            installed_version = version(distribution_name)
        except Exception as error:
            # Import failures can include incompatible compiled libraries, not
            # just missing modules. Continue so the user sees every failure.
            print(f"[FAIL] {distribution_name}: {type(error).__name__}: {error}")
            failures += 1
        else:
            print(f"[PASS] {distribution_name} ({installed_version})")

    for folder in REQUIRED_FOLDERS:
        if (PROJECT_ROOT / folder).is_dir():
            print(f"[PASS] folder: {folder}")
        else:
            print(f"[FAIL] folder: {folder} (missing)")
            failures += 1

    if failures:
        print(f"\nEnvironment verification failed: {failures} check(s) failed.")
        print("Install requirements.txt with this interpreter and restore any missing folders.")
        return 1

    print("\nEnvironment verification passed. No data was changed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
