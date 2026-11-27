import sqlite3
import os
from pathlib import Path
from typing import Any


class RecordStore:
    def __init__(self, path: str | None = None) -> None:
        root = Path(__file__).resolve().parents[2]
        self.aws_mode = os.getenv("MEDTRACE_ENV") == "aws"
        self.table = None
        if self.aws_mode:
            import boto3
            self.table = boto3.resource(
                "dynamodb",
                region_name=os.getenv("AWS_REGION"),
            ).Table(os.getenv("DYNAMODB_TABLE", "medtrace-records"))
        self.path = Path(path or (root / "data" / "medtrace.db"))
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path)
        connection.row_factory = sqlite3.Row
        return connection

    def _initialize(self) -> None:
        if self.aws_mode:
            return
        with self._connect() as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS cabinet (
                    id TEXT PRIMARY KEY,
                    batch_id TEXT NOT NULL,
                    medicine_id TEXT,
                    medicine_name TEXT,
                    batch_number TEXT,
                    manufacturer TEXT,
                    saved_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS petitions (
                    id TEXT PRIMARY KEY,
                    batch_id TEXT,
                    title TEXT NOT NULL,
                    description TEXT,
                    signatures INTEGER NOT NULL DEFAULT 1,
                    status TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS complaints (
                    id TEXT PRIMARY KEY,
                    batch_id TEXT,
                    text TEXT NOT NULL,
                    source TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                """
            )

    def add_cabinet(self, record: dict[str, Any]) -> dict[str, Any]:
        if self.aws_mode and self.table:
            self.table.put_item(Item={"pk": "CABINET", "sk": record["id"], **record})
            return record
        with self._connect() as connection:
            connection.execute(
                "INSERT OR IGNORE INTO cabinet VALUES (?, ?, ?, ?, ?, ?, ?)",
                (
                    record["id"],
                    record["id"],
                    record["medicine_id"],
                    record.get("medicine_name"),
                    record["batch_number"],
                    record["manufacturer"],
                    record["saved_at"],
                ),
            )
        return record

    def cabinet(self) -> list[dict[str, Any]]:
        if self.aws_mode and self.table:
            response = self.table.query(KeyConditionExpression="pk = :pk", ExpressionAttributeValues={":pk": "CABINET"})
            return response.get("Items", [])
        with self._connect() as connection:
            rows = connection.execute("SELECT * FROM cabinet ORDER BY saved_at DESC").fetchall()
        return [dict(row) for row in rows]

    def remove_cabinet(self, cabinet_id: str) -> bool:
        if self.aws_mode and self.table:
            existing = self.table.get_item(Key={"pk": "CABINET", "sk": cabinet_id}).get("Item")
            if not existing:
                return False
            self.table.delete_item(Key={"pk": "CABINET", "sk": cabinet_id})
            return True
        with self._connect() as connection:
            result = connection.execute("DELETE FROM cabinet WHERE id = ?", (cabinet_id,))
        return result.rowcount > 0

    def add_petition(self, record: dict[str, Any]) -> dict[str, Any]:
        if self.aws_mode and self.table:
            self.table.put_item(Item={"pk": "PETITION", "sk": record["id"], **record})
            return record
        with self._connect() as connection:
            connection.execute(
                "INSERT INTO petitions VALUES (?, ?, ?, ?, ?, ?, ?)",
                (
                    record["id"],
                    record["batch_id"],
                    record["title"],
                    record["description"],
                    record["signatures"],
                    record["status"],
                    record["created_at"],
                ),
            )
        return record

    def petitions(self) -> list[dict[str, Any]]:
        if self.aws_mode and self.table:
            response = self.table.query(KeyConditionExpression="pk = :pk", ExpressionAttributeValues={":pk": "PETITION"})
            return response.get("Items", [])
        with self._connect() as connection:
            rows = connection.execute("SELECT id, batch_id, title, description, signatures, status FROM petitions ORDER BY created_at DESC").fetchall()
        return [dict(row) for row in rows]

    def sign_petition(self, petition_id: str) -> dict[str, Any] | None:
        if self.aws_mode and self.table:
            response = self.table.get_item(Key={"pk": "PETITION", "sk": petition_id})
            record = response.get("Item")
            if not record:
                return None
            record["signatures"] = int(record.get("signatures", 0)) + 1
            self.table.put_item(Item=record)
            return record
        with self._connect() as connection:
            connection.execute("UPDATE petitions SET signatures = signatures + 1 WHERE id = ?", (petition_id,))
            row = connection.execute(
                "SELECT id, batch_id, title, description, signatures, status FROM petitions WHERE id = ?",
                (petition_id,),
            ).fetchone()
        return dict(row) if row else None

    def add_complaint(self, record: dict[str, Any]) -> dict[str, Any]:
        if self.aws_mode and self.table:
            self.table.put_item(Item={"pk": "COMPLAINT", "sk": record["id"], **record})
            return record
        with self._connect() as connection:
            connection.execute(
                "INSERT INTO complaints VALUES (?, ?, ?, ?, ?)",
                (record["id"], record["batch_id"], record["text"], record["source"], record["created_at"]),
            )
        return record

    def complaints(self) -> list[dict[str, Any]]:
        if self.aws_mode and self.table:
            response = self.table.query(KeyConditionExpression="pk = :pk", ExpressionAttributeValues={":pk": "COMPLAINT"})
            return response.get("Items", [])
        with self._connect() as connection:
            rows = connection.execute("SELECT id, batch_id, text, source FROM complaints ORDER BY created_at DESC").fetchall()
        return [dict(row) for row in rows]
