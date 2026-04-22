# Architecture

## End-to-end data flow
1. A user uploads `invoice.pdf` into the **input bucket**.
2. S3 sends an `ObjectCreated` event to the **OCR Lambda**.
3. OCR Lambda:
   - calls Textract
   - composes normalized plain text
   - writes `ocr/<document_id>.txt`
   - writes `ocr/<document_id>.json`
   - publishes a JSON message to SQS
4. The **Extraction Lambda** receives the SQS message.
5. Extraction Lambda:
   - reads OCR text from the output bucket
   - builds a provider-agnostic extraction prompt
   - calls Bedrock/OpenAI/Anthropic
   - validates the returned JSON with `schemas/extraction_output.schema.json`
   - stores `results/<document_id>.json`
6. If extraction fails repeatedly, SQS moves the message to the DLQ.

## Why SQS in the middle
- isolates OCR latency from extraction latency
- gives built-in retry behavior
- supports back-pressure during provider throttling
- makes failure modes visible via the DLQ

## Components
### OCR Lambda
Stateless Lambda that uses environment variables only. No local persistence is assumed beyond `/tmp`.

### Extraction Lambda
Stateless Lambda. Provider switch is controlled by env vars.

### S3 Buckets
- input: raw files
- output: OCR artifacts + final outputs

### Observability
- CloudWatch log groups created explicitly
- JSON-friendly log payloads
- DLQ for operational debugging

## Production hardening ideas
- Step Functions for async Textract jobs
- EventBridge alerts for DLQ activity
- KMS-managed encryption
- schema versioning
- prompt templates in SSM Parameter Store
- per-document routing by type
