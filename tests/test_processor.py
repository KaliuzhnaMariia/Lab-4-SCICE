import os
import sys
import unittest
from unittest.mock import MagicMock
from botocore.exceptions import ClientError

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../layer/python")))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../lambdas/json_processor")))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../lambdas/csv_processor")))

import shared_processor
from lambdas.json_processor.lambda_function import parse_json_payload
from lambdas.csv_processor.lambda_function import parse_csv_payload


class TestServerlessPipeline(unittest.TestCase):
    def test_parse_multiple_s3_records(self):
        event = {
            "Records": [
                {
                    "eventTime": "2026-12-10T04:06:37.143Z",
                    "s3": {
                        "bucket": {"name": "mariia-lab4-bucket"},
                        "object": {"key": "incoming/file1.json", "size": 100, "eTag": "etag1"},
                    },
                },
                {
                    "eventTime": "2026-12-10T04:06:38.000Z",
                    "s3": {
                        "bucket": {"name": "mariia-lab4-bucket"},
                        "object": {"key": "incoming/file%202.csv", "size": 120, "versionId": "v2"},
                    },
                },
            ]
        }
        parsed = shared_processor.parse_s3_event(event)
        self.assertEqual(len(parsed), 2)
        self.assertEqual(parsed[0]["version"], "etag1")
        self.assertEqual(parsed[1]["key"], "incoming/file 2.csv")
        self.assertEqual(parsed[1]["version"], "v2")

    def test_idempotency_duplicate_skipped(self):
        mock_table = MagicMock()
        mock_table.put_item.side_effect = ClientError(
            {"Error": {"Code": "ConditionalCheckFailedException", "Message": "Exists"}},
            "PutItem",
        )
        mock_s3 = MagicMock()

        event = {
            "Records": [
                {
                    "eventTime": "2026-12-10T04:06:37.143Z",
                    "s3": {
                        "bucket": {"name": "mariia-lab4-bucket"},
                        "object": {"key": "incoming/sample.json", "size": 107, "eTag": "e083af"},
                    },
                }
            ]
        }

        res = shared_processor.process_records(
            event, parse_json_payload, source_format="json", s3_client=mock_s3, table=mock_table
        )
        self.assertEqual(res["results"][0]["status"], "duplicate_skipped")
        mock_s3.get_object.assert_not_called()

    def test_json_and_csv_parsers(self):
        json_raw = '[{"id": "101", "category": "books", "value": 25}]'
        csv_raw = "id,category,value\n201,books,30\n202,games,15\n"

        j_items = parse_json_payload(json_raw)
        c_items = parse_csv_payload(csv_raw)

        self.assertEqual(len(j_items), 1)
        self.assertEqual(j_items[0]["id"], "101")
        self.assertEqual(len(c_items), 2)
        self.assertEqual(c_items[1]["value"], 15.0)

    def test_broken_json_raises(self):
        with self.assertRaises(Exception):
            parse_json_payload("{ broken json")


if __name__ == "__main__":
    unittest.main()
