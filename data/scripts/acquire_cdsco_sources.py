import json
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen


SOURCES = [
    {
        "id": "cdsco-opencms",
        "name": "CDSCO Open CMS",
        "url": "https://cdsco.gov.in/opencms/opencms/en/",
        "category": "official_source_index",
        "access_method": "public HTTPS",
    },
]


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    output = root / "data" / "processed" / "cdsco_source_metadata.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    records = []
    for source in SOURCES:
        record = dict(source)
        record["retrieved_at"] = datetime.now(timezone.utc).isoformat()
        try:
            request = Request(source["url"], headers={"User-Agent": "MedTrace public source index"})
            with urlopen(request, timeout=30) as response:
                record["http_status"] = response.status
                record["content_type"] = response.headers.get("content-type")
                record["access_status"] = "reachable"
        except Exception as exc:
            record["http_status"] = None
            record["access_status"] = "not_reached"
            record["access_error"] = type(exc).__name__
        records.append(record)
    output.write_text(json.dumps(records, indent=2), encoding="utf-8")
    print(output)


if __name__ == "__main__":
    main()
