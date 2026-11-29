import os
import sqlite3
from typing import Any


class EvidenceStore:
    def __init__(self, record_store: Any) -> None:
        self.aws_mode = record_store.aws_mode
        self.table = record_store.table
        self.path = record_store.path
        self.bucket = os.getenv("DATASET_BUCKET")
        if self.aws_mode and not self.bucket:
            raise RuntimeError("DATASET_BUCKET must be configured for evidence storage.")
        if not self.aws_mode:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with self._connect() as connection:
                connection.execute(
                    """
                    CREATE TABLE IF NOT EXISTS evidence (
                        id TEXT PRIMARY KEY,
                        batch_id TEXT NOT NULL,
                        file_name TEXT NOT NULL,
                        media_type TEXT NOT NULL,
                        sha256 TEXT NOT NULL,
                        source_type TEXT NOT NULL,
                        extracted_text TEXT NOT NULL,
                        object_key TEXT,
                        created_at TEXT NOT NULL,
                        content BLOB NOT NULL
                    )
                    """
                )

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path)
        connection.row_factory = sqlite3.Row
        return connection

    def save(self, record: dict[str, Any], content: bytes) -> dict[str, Any]:
        stored = dict(record)
        if self.aws_mode:
            import boto3

            object_key = f"evidence/{record['id']}/{record['file_name']}"
            extracted_key = f"{object_key}.txt"
            s3 = boto3.client("s3")
            s3.put_object(
                Bucket=self.bucket,
                Key=object_key,
                Body=content,
                ContentType=record["media_type"],
                ServerSideEncryption="AES256",
            )
            s3.put_object(
                Bucket=self.bucket,
                Key=extracted_key,
                Body=record["extracted_text"].encode("utf-8"),
                ContentType="text/plain; charset=utf-8",
                ServerSideEncryption="AES256",
            )
            stored.pop("extracted_text")
            stored["object_key"] = object_key
            stored["extracted_key"] = extracted_key
            self.table.put_item(Item={"pk": "EVIDENCE", "sk": record["id"], **stored})
            return record

        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO evidence
                (id, batch_id, file_name, media_type, sha256, source_type,
                 extracted_text, object_key, created_at, content)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    record["id"],
                    record["batch_id"],
                    record["file_name"],
                    record["media_type"],
                    record["sha256"],
                    record["source_type"],
                    record["extracted_text"],
                    record.get("object_key"),
                    record["created_at"],
                    content,
                ),
            )
        return record

    def get(self, evidence_id: str) -> dict[str, Any] | None:
        if self.aws_mode:
            item = self.table.get_item(
                Key={"pk": "EVIDENCE", "sk": evidence_id}
            ).get("Item")
            if not item:
                return None
            import boto3

            response = boto3.client("s3").get_object(
                Bucket=self.bucket, Key=item["extracted_key"]
            )
            item["extracted_text"] = response["Body"].read().decode("utf-8")
            return {key: value for key, value in item.items() if key not in {"pk", "sk"}}

        with self._connect() as connection:
            row = connection.execute(
                "SELECT id, batch_id, file_name, media_type, sha256, source_type, "
                "extracted_text, object_key, created_at FROM evidence WHERE id = ?",
                (evidence_id,),
            ).fetchone()
        return dict(row) if row else None

    def for_batch(self, batch_id: str) -> list[dict[str, Any]]:
        if self.aws_mode:
            from boto3.dynamodb.conditions import Attr

            items: list[dict[str, Any]] = []
            scan_args: dict[str, Any] = {
                "FilterExpression": Attr("pk").eq("EVIDENCE")
                & Attr("batch_id").eq(batch_id)
            }
            while True:
                response = self.table.scan(**scan_args)
                items.extend(response.get("Items", []))
                last_key = response.get("LastEvaluatedKey")
                if not last_key:
                    break
                scan_args["ExclusiveStartKey"] = last_key
            records = [
                self.get(item["sk"])
                for item in items
                if item.get("sk")
            ]
            return sorted(
                (record for record in records if record),
                key=lambda record: record["created_at"],
                reverse=True,
            )

        with self._connect() as connection:
            rows = connection.execute(
                "SELECT id, batch_id, file_name, media_type, sha256, source_type, "
                "extracted_text, object_key, created_at FROM evidence "
                "WHERE batch_id = ? ORDER BY created_at DESC",
                (batch_id,),
            ).fetchall()
        return [dict(row) for row in rows]
