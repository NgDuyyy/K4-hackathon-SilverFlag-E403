from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.database import init_db
from app.services.dependency_service import build_dependency_map, export_dependency_map, import_dependency_map


def main() -> None:
    parser = argparse.ArgumentParser(description="Build or import lecture dependency map.")
    parser.add_argument("lecture_id")
    parser.add_argument("--import-json", action="store_true")
    args = parser.parse_args()

    init_db()
    dependencies = import_dependency_map(args.lecture_id) if args.import_json else build_dependency_map(args.lecture_id)
    path = export_dependency_map(args.lecture_id)
    print(f"Saved {len(dependencies)} dependencies to {path}")


if __name__ == "__main__":
    main()
