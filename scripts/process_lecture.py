from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.database import init_db
from app.services.dependency_service import build_dependency_map
from app.services.embedding_service import build_slide_embeddings
from app.services.parser_service import process_lecture_file


def main() -> None:
    parser = argparse.ArgumentParser(description="Process a lecture PDF/PPTX into slide records.")
    parser.add_argument("source", type=Path)
    parser.add_argument("--lecture-id", default=None)
    parser.add_argument("--skip-embeddings", action="store_true")
    parser.add_argument("--skip-dependencies", action="store_true")
    args = parser.parse_args()

    init_db()
    result = process_lecture_file(args.source, lecture_id=args.lecture_id)
    if not args.skip_embeddings:
        build_slide_embeddings(result.lecture_id)
    if not args.skip_dependencies:
        dependencies = build_dependency_map(result.lecture_id)
        result.dependency_count = len(dependencies)
    print(result.model_dump_json(indent=2))


if __name__ == "__main__":
    main()
