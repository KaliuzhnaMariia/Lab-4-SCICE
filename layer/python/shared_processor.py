import json
import os
import time
import urllib.parse
from datetime import datetime, timezone
from decimal import Decimal
import boto3
from botocore.exceptions import ClientError

IDEMPOTENCY_TTL_DAYS = 7


def get_clients():
    s3 = boto3.client("s3")
    dynamodb = boto3.resource("dynamodb")
    table_name = os.environ.get("TABLE_NAME", "Lab4")
    return s3, dynamodb.Table(table_name)


def parse_s3_event(event: dict) -> list[dict]:
    """Extract normalized S3 object descriptors from all Records in an S3 event."""
    records = event.get("Records", [])
    parsed = []
    for record in records:
        s3_info = record.get("s3", {})
        bucket = s3_info.get("bucket", {}).get("name")
        obj = s3_info.get("object", {})
        raw_key = obj.get("key", "")
        key = urllib.parse.unquote_plus(raw_key)
        version = obj.get("versionId") or obj.get("eTag") or "no-etag"
        parsed.append(
            {
                "bucket": bucket,
                "key": key,
                "version": version,
                "size": obj.get("size", 0),
                "event_time": record.get("eventTime"),
            }
        )
    return parsed


def build_idempotency_key(bucket: str, key: str, version: str) -> str:
    return f"{bucket}/{key}#{version}"


def try_acquire_idempotency(table, idem_key: str, source_format: str) -> bool:
    """Atomically claim event processing via conditional PutItem with TTL."""
    now_ts = int(time.time())
    expires_ts = now_ts + IDEMPOTENCY_TTL_DAYS * 86400
    try:
        table.put_item(
            Item={
                "PK": f"IDEMP#{idem_key}",
                "processedAt": now_ts,
                "sourceFormat": source_format,
                "ttl": expires_ts,
            },
            ConditionExpression="attribute_not_exists(PK)",
        )
        return True
    except ClientError as exc:
        if exc.response["Error"]["Code"] == "ConditionalCheckFailedException":
            return False
        raise


def update_statistics(table, count_delta: int, value_delta: Decimal, atomic_mode: bool = True, stat_pk: str = "STAT#total_processed"):
    now_iso = datetime.now(timezone.utc).isoformat()
    if atomic_mode:
        table.update_item(
            Key={"PK": stat_pk},
            UpdateExpression="ADD totalCount :c, totalValue :v SET updatedAt = :u",
            ExpressionAttributeValues={
                ":c": count_delta,
                ":v": value_delta,
                ":u": now_iso,
            },
        )
    else:
        resp = table.get_item(Key={"PK": stat_pk})
        existing = resp.get("Item", {})
        cur_count = int(existing.get("totalCount", 0))
        cur_value = Decimal(str(existing.get("totalValue", 0)))
        time.sleep(0.05)
        table.put_item(
            Item={
                "PK": stat_pk,
                "totalCount": cur_count + count_delta,
                "totalValue": cur_value + value_delta,
                "updatedAt": now_iso,
            }
        )


def process_records(event: dict, parser_fn, source_format: str, s3_client=None, table=None) -> dict:
    if s3_client is None or table is None:
        s3_client, table = get_clients()

    atomic_mode = os.environ.get("ATOMIC_MODE", "true").lower() != "false"
    parsed_records = parse_s3_event(event)
    results = []

    for rec in parsed_records:
        bucket = rec["bucket"]
        key = rec["key"]
        version = rec["version"]
        idem_key = build_idempotency_key(bucket, key, version)

        if not try_acquire_idempotency(table, idem_key, source_format):
            print(json.dumps({"level": "INFO", "msg": "duplicate, skipped", "key": idem_key}))
            results.append({"status": "duplicate_skipped", "key": idem_key})
            continue

        obj_resp = s3_client.get_object(Bucket=bucket, Key=key)
        raw_text = obj_resp["Body"].read().decode("utf-8")
        items = parser_fn(raw_text)

        now_iso = datetime.now(timezone.utc).isoformat()
        total_value = Decimal("0")

        for item in items:
            item_id = str(item["id"])
            category = str(item["category"])
            val = Decimal(str(item["value"]))
            total_value += val

            table.put_item(
                Item={
                    "PK": f"ITEM#{item_id}",
                    "category": category,
                    "value": val,
                    "sourceFile": key,
                    "sourceFormat": source_format,
                    "processedAt": now_iso,
                }
            )

        stat_pk = "STAT#total_processed" if atomic_mode else "STAT#naive_processed"
        update_statistics(table, len(items), total_value, atomic_mode=atomic_mode, stat_pk=stat_pk)

        print(
            json.dumps(
                {
                    "level": "INFO",
                    "msg": "processed successfully",
                    "key": idem_key,
                    "format": source_format,
                    "items_written": len(items),
                }
            )
        )
        results.append({"status": "processed", "key": idem_key, "items_written": len(items)})

    return {"statusCode": 200, "results": results}
