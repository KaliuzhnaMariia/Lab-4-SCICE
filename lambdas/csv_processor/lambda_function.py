import csv
import io
import json
from shared_processor import process_records


def parse_csv_payload(raw_text: str) -> list[dict]:
    reader = csv.DictReader(io.StringIO(raw_text.strip()))
    expected_headers = {"id", "category", "value"}
    if not reader.fieldnames or not expected_headers.issubset(set(reader.fieldnames)):
        raise ValueError(f"Invalid CSV headers: {reader.fieldnames}")
    items = []
    for row in reader:
        items.append(
            {
                "id": row["id"].strip(),
                "category": row["category"].strip(),
                "value": float(row["value"].strip()),
            }
        )
    return items


def lambda_handler(event, context):
    print(json.dumps({"level": "INFO", "raw_event": event}))
    return process_records(event, parse_csv_payload, source_format="csv")
