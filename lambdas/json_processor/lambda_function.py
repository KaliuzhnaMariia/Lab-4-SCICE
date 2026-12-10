import json
from shared_processor import process_records


def parse_json_payload(raw_text: str) -> list[dict]:
    data = json.loads(raw_text)
    if isinstance(data, dict):
        data = [data]
    if not isinstance(data, list):
        raise ValueError("JSON root must be a list of objects or a single object")
    for row in data:
        if not all(k in row for k in ("id", "category", "value")):
            raise ValueError(f"Missing required fields in JSON item: {row}")
    return data


def lambda_handler(event, context):
    print(json.dumps({"level": "INFO", "raw_event": event}))
    return process_records(event, parse_json_payload, source_format="json")
