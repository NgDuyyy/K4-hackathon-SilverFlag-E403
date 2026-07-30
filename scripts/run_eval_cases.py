from __future__ import annotations

import csv
from pathlib import Path

import httpx


CSV_PATH = Path("eval/smart_lecture_eval_cases.csv")
PDF_PATH = Path(r"C:\Users\ADMIN\Downloads\Test.pdf")
NEXT_URL = "http://127.0.0.1:3000"


def main() -> None:
    rows = list(csv.DictReader(CSV_PATH.open("r", encoding="utf-8-sig", newline="")))
    with httpx.Client(timeout=300) as client:
        with PDF_PATH.open("rb") as fh:
            upload = client.post(
                f"{NEXT_URL}/api/upload",
                files={"file": ("Test.pdf", fh, "application/pdf")},
            )
        print("UPLOAD_STATUS", upload.status_code)
        upload.raise_for_status()
        doc_id = upload.json()["docId"]

        for row in rows:
            response = client.post(
                f"{NEXT_URL}/api/chat",
                json={"docId": doc_id, "message": row["input"], "currentPage": 6},
            )
            if response.status_code >= 400:
                row["actual_result"] = f"HTTP {response.status_code}: {response.text[:700]}"
                row["actual_tools_called"] = ""
            else:
                data = response.json()
                calls = data.get("toolCalls") or []
                row["actual_tools_called"] = " -> ".join(
                    f"{call.get('actor')}.{call.get('tool')}[{call.get('status')}]" for call in calls
                )
                reply = (data.get("reply") or "").replace("\r", " ").replace("\n", " ")
                row["actual_result"] = (
                    f"cited={data.get('citedPages') or []}; "
                    f"cache_hit={data.get('cacheHit')}; "
                    f"reply={reply[:900]}"
                )
            row["pass_fail"] = "TBD"
            print("CASE", row["id"], "HTTP", response.status_code)

    with CSV_PATH.open("w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    print("WROTE", CSV_PATH)


if __name__ == "__main__":
    main()
