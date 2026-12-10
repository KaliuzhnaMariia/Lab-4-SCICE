#!/usr/bin/env bash
set -euo pipefail

BUCKET="mariia-lab4-bucket"
SAMPLES_DIR="test-files"

aws s3 cp "${SAMPLES_DIR}/sample.json" "s3://${BUCKET}/incoming/sample.json"
aws s3 cp "${SAMPLES_DIR}/sample.csv" "s3://${BUCKET}/incoming/sample.csv"
aws s3 cp "${SAMPLES_DIR}/ignore.txt" "s3://${BUCKET}/incoming/ignore.txt"

TMP_DIR=$(mktemp -d)
trap 'rm -rf "$TMP_DIR"' EXIT

for i in 1 2 3 4 5; do
  echo "[{\"id\": \"30${i}\", \"category\": \"batch\", \"value\": 10}]" > "${TMP_DIR}/batch_${i}.json"
done

aws s3 cp "$TMP_DIR" "s3://${BUCKET}/incoming/" --recursive --exclude "*" --include "batch_*.json"

echo "{ broken json without closing bracket" > "${TMP_DIR}/broken.json"
aws s3 cp "${TMP_DIR}/broken.json" "s3://${BUCKET}/incoming/broken.json"

echo "All files is uploaded into s3://${BUCKET}/incoming/"