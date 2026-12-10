#!/usr/bin/env bash
set -euo pipefail

REGION="eu-north-1"
BUCKET_NAME="mariia-lab4-bucket"
TABLE_NAME="Lab4"
QUEUE_NAME="Lab4FailureQueue"
ROLE_NAME="Lab4ExecutionRole"
POLICY_NAME="Lab4LeastPrivilegePolicy"
LAYER_NAME="lab4-shared-processor"
FUNCTIONS=("Lab4JsonProcessor" "Lab4CsvProcessor")
ALARMS=("Lab4JsonProcessorErrorsAlarm" "Lab4CsvProcessorErrorsAlarm")

echo "=== 1. Видалення CloudWatch Alarms ==="
aws cloudwatch delete-alarms --alarm-names "${ALARMS[@]}" --region "$REGION" || true

echo "=== 2. Видалення функцій AWS Lambda ==="
for fn in "${FUNCTIONS[@]}"; do
  aws lambda delete-function --function-name "$fn" --region "$REGION" || true
done

echo "=== 3. Видалення версій Lambda Layer ==="
VERSIONS=$(aws lambda list-layer-versions --layer-name "$LAYER_NAME" --region "$REGION" --query 'LayerVersions[].Version' --output text || true)
for v in $VERSIONS; do
  aws lambda delete-layer-version --layer-name "$LAYER_NAME" --version-number "$v" --region "$REGION" || true
done

echo "=== 4. Очищення та видалення S3-бакета ==="
aws s3 rm "s3://${BUCKET_NAME}" --recursive --region "$REGION" || true
aws s3api delete-bucket --bucket "$BUCKET_NAME" --region "$REGION" || true

echo "=== 5. Видалення таблиці DynamoDB ==="
aws dynamodb delete-table --table-name "$TABLE_NAME" --region "$REGION" || true

echo "=== 6. Видалення черги SQS ==="
QUEUE_URL=$(aws sqs get-queue-url --queue-name "$QUEUE_NAME" --region "$REGION" --query 'QueueUrl' --output text 2>/dev/null || true)
if [ -n "$QUEUE_URL" ]; then
  aws sqs delete-queue --queue-url "$QUEUE_URL" --region "$REGION" || true
fi

echo "=== 7. Видалення IAM-політик та ролі ==="
aws iam delete-role-policy --role-name "$ROLE_NAME" --policy-name "$POLICY_NAME" || true
aws iam detach-role-policy --role-name "$ROLE_NAME" --policy-arn "arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole" || true
aws iam delete-role --role-name "$ROLE_NAME" || true

echo "=== 8. Видалення CloudWatch Log Groups ==="
for fn in "${FUNCTIONS[@]}"; do
  aws logs delete-log-group --log-group-name "/aws/lambda/${fn}" --region "$REGION" || true
done

echo "Усі ресурси лабораторної роботи № 4 успішно видалено!"
