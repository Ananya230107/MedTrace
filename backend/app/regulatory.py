import os
import sqlite3
from datetime import datetime, timezone
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen


REGULATORY_SOURCES = (
    {
        "id": "cdsco-opencms",
        "name": "CDSCO Open CMS",
        "url": "https://cdsco.gov.in/opencms/opencms/en/",
        "category": "official_source_index",
        "allowed_host": "cdsco.gov.in",
    },
)


class RegulatoryMonitor:
    def __init__(self, record_store: Any) -> None:
        self.aws_mode = record_store.aws_mode
        self.table = record_store.table
        self.path = record_store.path
        if not self.aws_mode:
            with self._connect() as connection:
                connection.execute(
                    """
                    CREATE TABLE IF NOT EXISTS regulatory_checks (
                        id TEXT PRIMARY KEY,
                        name TEXT NOT NULL,
                        url TEXT NOT NULL,
                        category TEXT NOT NULL,
                        checked_at TEXT NOT NULL,
                        access_status TEXT NOT NULL,
                        http_status INTEGER,
                        content_type TEXT,
                        last_modified TEXT,
                        etag TEXT,
                        error_type TEXT
                    )
                    """
                )

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path)
        connection.row_factory = sqlite3.Row
        return connection

    def _save(self, record: dict[str, Any]) -> None:
        if self.aws_mode:
            self.table.put_item(
                Item={"pk": "REGULATORY", "sk": record["id"], **record}
            )
            return
        with self._connect() as connection:
            connection.execute(
                """
                INSERT OR REPLACE INTO regulatory_checks
                (id, name, url, category, checked_at, access_status, http_status,
                 content_type, last_modified, etag, error_type)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    record["id"],
                    record["name"],
                    record["url"],
                    record["category"],
                    record["checked_at"],
                    record["access_status"],
                    record.get("http_status"),
                    record.get("content_type"),
                    record.get("last_modified"),
                    record.get("etag"),
                    record.get("error_type"),
                ),
            )

    def _latest(self) -> dict[str, dict[str, Any]]:
        if self.aws_mode:
            from boto3.dynamodb.conditions import Key

            response = self.table.query(
                KeyConditionExpression=Key("pk").eq("REGULATORY")
            )
            return {
                item["id"]: {key: value for key, value in item.items() if key not in {"pk", "sk"}}
                for item in response.get("Items", [])
            }
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT * FROM regulatory_checks"
            ).fetchall()
        return {row["id"]: dict(row) for row in rows}

    def sources(self) -> list[dict[str, Any]]:
        latest = self._latest()
        result = []
        for source in REGULATORY_SOURCES:
            current = latest.get(source["id"], {})
            result.append(
                {
                    key: value
                    for key, value in {**source, **current}.items()
                    if key != "allowed_host"
                }
                | {
                    "access_status": current.get("access_status", "not_checked"),
                    "checked_at": current.get("checked_at"),
                }
            )
        return result

    def refresh(self) -> list[dict[str, Any]]:
        checks = []
        for source in REGULATORY_SOURCES:
            checked_at = datetime.now(timezone.utc).isoformat()
            record: dict[str, Any] = {
                key: value
                for key, value in source.items()
                if key != "allowed_host"
            }
            record.update(
                {
                    "checked_at": checked_at,
                    "access_status": "not_reached",
                    "http_status": None,
                    "content_type": None,
                    "last_modified": None,
                    "etag": None,
                    "error_type": None,
                }
            )
            request = Request(
                source["url"],
                headers={"User-Agent": "MedTrace regulatory source monitor"},
            )
            try:
                with urlopen(request, timeout=10) as response:
                    final_host = (urlparse(response.geturl()).hostname or "").lower()
                    if final_host != source["allowed_host"]:
                        record["access_status"] = "rejected_redirect"
                        record["error_type"] = "off_domain_redirect"
                    else:
                        record["access_status"] = (
                            "reachable" if 200 <= response.status < 400 else "http_error"
                        )
                    record["http_status"] = response.status
                    record["content_type"] = response.headers.get("content-type")
                    record["last_modified"] = response.headers.get("last-modified")
                    record["etag"] = response.headers.get("etag")
            except HTTPError as exc:
                record["access_status"] = "http_error"
                record["http_status"] = exc.code
                record["content_type"] = exc.headers.get("content-type")
                record["error_type"] = "HTTPError"
                exc.close()
            except (URLError, TimeoutError, OSError) as exc:
                record["access_status"] = "connection_error"
                record["error_type"] = type(exc).__name__
            self._save(record)
            checks.append(
                {key: value for key, value in record.items() if key != "allowed_host"}
            )
        return checks
