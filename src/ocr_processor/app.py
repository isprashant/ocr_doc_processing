import time
from typing import Any, Dict, List

from botocore.exceptions import ClientError

from src.shared.aws_clients import s3, sqs, textract
from src.shared.utils import backoff_retry, build_response, env, json_dumps, logger, RetryableError, NonRetryableError

OUTPUT_BUCKET = env('OUTPUT_BUCKET', required=True)
EXTRACTION_QUEUE_URL = env('EXTRACTION_QUEUE_URL', required=True)
TEXTRACT_FEATURE = env('TEXTRACT_FEATURE', 'detect_document_text')
MAX_TEXT_CHARS = int(env('MAX_TEXT_CHARS', '50000'))

def extract_text(bucket: str, key: str) -> Dict[str, Any]:
    document = {'S3Object': {'Bucket': bucket, 'Name': key}}
    try:
        if TEXTRACT_FEATURE == 'analyze_document':
            return backoff_retry(
                textract.analyze_document,
                Document=document,
                FeatureTypes=['FORMS', 'TABLES'],
                max_attempts=3,
                retry_exceptions=(ClientError,),
            )
        return backoff_retry(
            textract.detect_document_text,
            Document=document,
            max_attempts=3,
            retry_exceptions=(ClientError,),
        )
    except ClientError as exc:
        code = exc.response.get('Error', {}).get('Code', '')
        if code in {'ProvisionedThroughputExceededException', 'ThrottlingException', 'InternalServerError'}:
            raise RetryableError(str(exc)) from exc
        raise NonRetryableError(str(exc)) from exc

def blocks_to_text(blocks: List[Dict[str, Any]]) -> str:
    lines = [b['Text'].strip() for b in blocks if b.get('BlockType') == 'LINE' and b.get('Text')]
    return '\n'.join(lines)[:MAX_TEXT_CHARS]

def persist_text(document_id: str, text: str, textract_response: Dict[str, Any]) -> Dict[str, str]:
    raw_text_key = f'ocr/{document_id}.txt'
    raw_json_key = f'ocr/{document_id}.json'
    s3.put_object(Bucket=OUTPUT_BUCKET, Key=raw_text_key, Body=text.encode('utf-8'), ContentType='text/plain; charset=utf-8')
    s3.put_object(Bucket=OUTPUT_BUCKET, Key=raw_json_key, Body=json_dumps(textract_response).encode('utf-8'), ContentType='application/json')
    logger.info('Persisted OCR artifacts output_bucket=%s text_key=%s', OUTPUT_BUCKET, raw_text_key)
    return {'raw_text_key': raw_text_key, 'raw_json_key': raw_json_key}

def enqueue_extraction(message: Dict[str, Any]) -> None:
    sqs.send_message(QueueUrl=EXTRACTION_QUEUE_URL, MessageBody=json_dumps(message))

def infer_document_type(key: str, text: str) -> str:
    lowered = f'{key} {text[:2000]}'.lower()
    if 'invoice' in lowered:
        return 'invoice'
    if 'receipt' in lowered:
        return 'receipt'
    if 'bank statement' in lowered:
        return 'bank_statement'
    return 'generic_document'

def process_document(bucket: str, key: str, job_id: str = '') -> Dict[str, Any]:
    document_id = (job_id or key.replace('/', '_').replace('.', '_'))[:120]
    textract_response = extract_text(bucket, key)
    text = blocks_to_text(textract_response.get('Blocks', []))
    if not text.strip():
        raise NonRetryableError(f'No OCR text extracted from s3://{bucket}/{key}')
    artifacts = persist_text(document_id, text, textract_response)
    message = {
        'document_id': document_id,
        'source_bucket': bucket,
        'source_key': key,
        'raw_text_bucket': OUTPUT_BUCKET,
        'raw_text_key': artifacts['raw_text_key'],
        'raw_json_key': artifacts['raw_json_key'],
        'document_type': infer_document_type(key, text),
    }
    enqueue_extraction(message)
    return message

def lambda_handler(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    start = time.time()
    logger.info('OCR event=%s', json_dumps(event))
    records = event.get('Records')
    if records and records[0].get('eventSource') == 'aws:s3':
        processed = []
        for record in records:
            processed.append(process_document(record['s3']['bucket']['name'], record['s3']['object']['key']))
        return build_response('success', 'Processed S3 event records', records=processed, processing_time_ms=int((time.time() - start) * 1000))
    result = process_document(event['bucket'], event['key'], event.get('job_id', ''))
    return build_response('success', 'Processed direct invocation', result=result, processing_time_ms=int((time.time() - start) * 1000))
