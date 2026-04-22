# API Examples

## Direct OCR Lambda invocation
```json
{
  "bucket": "document-bucket",
  "key": "invoice.pdf",
  "job_id": "12345"
}
```

## Direct OCR Lambda response
```json
{
  "status": "success",
  "message": "Processed direct invocation",
  "result": {
    "document_id": "12345",
    "source_bucket": "document-bucket",
    "source_key": "invoice.pdf",
    "raw_text_bucket": "output-bucket",
    "raw_text_key": "ocr/12345.txt",
    "raw_json_key": "ocr/12345.json",
    "document_type": "invoice"
  }
}
```

## Extraction queue message
```json
{
  "document_id": "12345",
  "source_bucket": "document-bucket",
  "source_key": "invoice.pdf",
  "raw_text_bucket": "output-bucket",
  "raw_text_key": "ocr/12345.txt",
  "raw_json_key": "ocr/12345.json",
  "document_type": "invoice"
}
```

## Example extraction output
```json
{
  "status": "success",
  "document_id": "12345",
  "document_type": "invoice",
  "provider": "bedrock",
  "model": "anthropic.claude-3-haiku-20240307-v1:0",
  "extracted_data": {
    "invoice_number": "INV-2024-001",
    "vendor": "Acme Corp",
    "invoice_date": "2024-03-22",
    "total_amount": 1500.0,
    "currency": "USD"
  },
  "confidence_scores": {
    "invoice_number": 0.98,
    "vendor": 0.95,
    "invoice_date": 0.94,
    "total_amount": 0.97,
    "currency": 0.93
  },
  "source": {
    "bucket": "document-bucket",
    "key": "invoice.pdf"
  },
  "raw_text_s3_key": "ocr/12345.txt",
  "processing_time_ms": 2340,
  "warnings": []
}
```
