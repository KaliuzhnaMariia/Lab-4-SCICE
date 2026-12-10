# AWS Serverless Event-Driven Pipeline (Lab 4 — Variant 5)

Подієво-орієнтований безсерверний конвеєр обробки файлів форматів **JSON** та **CSV** у регіоні `eu-north-1` (Stockholm) на базі Amazon S3, AWS Lambda, Lambda Layer, Amazon DynamoDB, Amazon SQS та Amazon CloudWatch.

## Перелік створених ресурсів AWS (`eu-north-1`)
- **Amazon S3 Bucket:** `mariia-lab4-bucket` (префікс `incoming/`, два правила сповіщень `s3:ObjectCreated:*` для суфіксів `.json` та `.csv`)
- **AWS Lambda Layer:** `lab4-shared-processor` (Python 3.15, `arm64`)
- **AWS Lambda Functions:** `Lab4JsonProcessor`, `Lab4CsvProcessor` (512 MB RAM, `arm64`, timeout 30s, `Retry attempts = 0`)
- **Amazon DynamoDB Table:** `Lab4` (`PK: String`, Provisioned `5 RCU / 5 WCU`, TTL увімкнено за атрибутом `ttl`)
- **Amazon SQS Dead-Letter Queue:** `Lab4FailureQueue`
- **AWS IAM Role & Policy:** `Lab4ExecutionRole` із керованою політикою найменших привілеїв `Lab4LeastPrivilegePolicy`
- **Amazon CloudWatch Alarms:** `Lab4JsonProcessorErrorsAlarm`, `Lab4CsvProcessorErrorsAlarm`

## Ключ ідемпотентності та обґрунтування його складових
Ключ формується за шаблоном:
```text
IDEMP#<bucket>/<key>#<versionId_or_eTag>
```
Приклад: `IDEMP#mariia-lab4-bucket/incoming/sample.json#e083afdddb44b558d27280372f076c0c`.
1. **`bucket` + `key`** однозначно ідентифікують шлях до об'єкта у сховищі.
2. **`versionId` (або `eTag`)** фіксує конкретний вміст файлу: якщо файл із тим самим ім'ям перезапишуть новими даними, зміниться `eTag`/`versionId`, і новий вміст буде коректно оброблено; якщо ж S3 надішле дублікат події для того самого завантаження, умовний запис `ConditionExpression="attribute_not_exists(PK)"` відхилить повторну обробку.
3. **`ttl` (7 діб)** забезпечує автоматичне видалення службових маркерів без витрат на WCU, запобігаючи нескінченному зростанню таблиці.

## Оцінка вартості обробки 1 000 000 файлів на місяць (`eu-north-1`)
Припущення: 500 000 JSON + 500 000 CSV, середній розмір 2 КБ, по 2 записи у файлі, Lambda 512 МБ `arm64` (середня тривалість 100 мс), DynamoDB у режимі On-Demand.

| Сервіс AWS | Обсяг операцій (1 млн файлів) | Тариф у `eu-north-1` | Вартість / міс |
| :--- | :--- | :--- | :--- |
| **Amazon S3** | 1M PUT + 1M GET + ~2 ГБ зберігання | $0.005 / 1k PUT; $0.0004 / 1k GET; $0.023 / ГБ | **$5.45** |
| **AWS Lambda** | 1M × 0.1 с × 0.5 ГБ = 50 000 ГБ-с | $0.20 / 1M запитів + $0.0000133334 / ГБ-с (`arm64`) | **$0.87** |
| **Amazon DynamoDB** | Provisioned 5 WCU / 5 RCU (~1.54 WCU сер. для 4M записів), < 1 ГБ | Безкоштовно в межах Always Free Tier (до 25 WCU/RCU та 25 ГБ) | **$0.00** |
| **Amazon SQS** | При 0.1% збоїв (1 000 повідомлень у DLQ) | Перший 1 000 000 запитів безкоштовно | **$0.00** |
| **CloudWatch** | ~0.5 ГБ логів + 2 стандартні алярми | $0.50 / ГБ інгестії + $0.10 / алярм | **$0.45** |
| **РАЗОМ** | З урахуванням Always Free Tier (без Free Tier: ~$6.77) | - | **$6.32** |

## Запуск модульних тестів локально
```bash
python -m unittest discover -s tests -v
```
