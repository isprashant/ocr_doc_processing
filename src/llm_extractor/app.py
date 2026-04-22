import json
import os
import time
from typing import Any, Dict, List

import requests
from botocore.exceptions import ClientError

from src.shared.aws_clients import s3, secretsmanager
from src.shared.schema_loader import load_schema
from src.shared.utils import RetryableError, NonRetryableError, backoff_retry, build_response, env, json_dumps, logger, validate_payload

PROVIDER = env('LLM_PROVIDER', 'bedrock').lower()
MODEL_ID = env('LLM_MODEL_ID', 'anthropic.claude-3-haiku-20240307-v1:0')
OUTPUT_BUCKET = env('OUTPUT_BUCKET', required=True)
RESULT_PREFIX = env('RESULT_PREFIX', 'results')
EXTRACTION_SCHEMA_NAME = env('EXTRACTION_SCHEMA_NAME', 'extraction_output.schema.json')
OPENAI_SECRET_NAME = env('OPENAI_SECRET_NAME', '')
ANTHROPIC_SECRET_NAME = env('ANTHROPIC_SECRET_NAME', '')
MAX_TEXT_BYTES = int(env('MAX_TEXT_BYTES', '80000'))

class LLMClient:
    def extract(self, prompt: str) -> Dict[str, Any]:
        raise NotImplementedError

class BedrockClient(LLMClient):
    def __init__(self) -> None:
        import boto3
        from botocore.config import Config
        region = os.getenv('AWS_REGION', os.getenv('AWS_DEFAULT_REGION', 'us-east-1'))
        self.client = boto3.client('bedrock-runtime', region_name=region, config=Config(retries={'max_attempts': 5, 'mode': 'standard'}))

    def extract(self, prompt: str) -> Dict[str, Any]:
        body = {
            'anthropic_version': 'bedrock-2023-05-31',
            'max_tokens': 1200,
            'temperature': 0,
            'messages': [{'role': 'user', 'content': prompt}],
        }
        resp = backoff_retry(
            self.client.invoke_model,
            modelId=MODEL_ID,
            body=json.dumps(body),
            contentType='application/json',
            accept='application/json',
            max_attempts=3,
            retry_exceptions=(ClientError,),
        )
        raw = json.loads(resp['body'].read())
        text = ''.join(item.get('text', '') for item in raw.get('content', []) if item.get('type') == 'text')
        return parse_model_json(text)

class OpenAIClient(LLMClient):
    def __init__(self) -> None:
        self.api_key = get_secret_value(OPENAI_SECRET_NAME, 'OPENAI_API_KEY')
        self.url = 'https://api.openai.com/v1/chat/completions'

    def extract(self, prompt: str) -> Dict[str, Any]:
        headers = {'Authorization': f'Bearer {self.api_key}', 'Content-Type': 'application/json'}
        payload = {
            'model': MODEL_ID,
            'temperature': 0,
            'response_format': {'type': 'json_object'},
            'messages': [
                {'role': 'system', 'content': 'Return only valid JSON. No markdown fences.'},
                {'role': 'user', 'content': prompt},
            ],
        }
        resp = backoff_retry(requests.post, self.url, headers=headers, json=payload, timeout=40, max_attempts=3, retry_exceptions=(requests.RequestException,))
        resp.raise_for_status()
        return parse_model_json(resp.json()['choices'][0]['message']['content'])

class AnthropicClient(LLMClient):
    def __init__(self) -> None:
        self.api_key = get_secret_value(ANTHROPIC_SECRET_NAME, 'ANTHROPIC_API_KEY')
        self.url = 'https://api.anthropic.com/v1/messages'

    def extract(self, prompt: str) -> Dict[str, Any]:
        headers = {'x-api-key': self.api_key, 'anthropic-version': '2023-06-01', 'content-type': 'application/json'}
        payload = {'model': MODEL_ID, 'max_tokens': 1200, 'temperature': 0, 'messages': [{'role': 'user', 'content': prompt}]}
        resp = backoff_retry(requests.post, self.url, headers=headers, json=payload, timeout=40, max_attempts=3, retry_exceptions=(requests.RequestException,))
        resp.raise_for_status()
        text = ''.join(block.get('text', '') for block in resp.json().get('content', []) if block.get('type') == 'text')
        return parse_model_json(text)

def get_secret_value(secret_name: str, field_name: str) -> str:
    response = secretsmanager.get_secret_value(SecretId=secret_name)
    secret = json.loads(response['SecretString'])
    value = secret.get(field_name)
    if not value:
        raise RuntimeError(f'Missing field {field_name} in secret {secret_name}')
    return value

def make_client() -> LLMClient:
    if PROVIDER == 'bedrock':
        return BedrockClient()
    if PROVIDER == 'openai':
        return OpenAIClient()
    if PROVIDER == 'anthropic':
        return AnthropicClient()
    raise RuntimeError(f'Unsupported provider: {PROVIDER}')

def parse_model_json(raw_text: str) -> Dict[str, Any]:
    cleaned = raw_text.strip().removeprefix('```json').removesuffix('```').strip()
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError as exc:
        raise NonRetryableError(f'LLM did not return valid JSON: {exc} | body={cleaned[:500]}') from exc

def get_text(bucket: str, key: str) -> str:
    obj = s3.get_object(Bucket=bucket, Key=key)
    return obj['Body'].read().decode('utf-8', errors='replace')[:MAX_TEXT_BYTES]

def build_prompt(document_id: str, document_type: str, text: str) -> str:
    fields_map = {
        'invoice': [('invoice_number', 'string', 'Invoice or bill number'), ('vendor', 'string', 'Vendor or supplier name'), ('invoice_date', 'string', 'Invoice date'), ('total_amount', 'number', 'Grand total amount'), ('currency', 'string', 'Currency')],
        'receipt': [('merchant', 'string', 'Merchant or store name'), ('transaction_date', 'string', 'Transaction date'), ('total_amount', 'number', 'Total amount paid'), ('tax_amount', 'number', 'Tax amount if present')],
        'bank_statement': [('account_holder', 'string', 'Name of account holder'), ('statement_period', 'string', 'Statement period'), ('opening_balance', 'number', 'Opening balance'), ('closing_balance', 'number', 'Closing balance')],
        'generic_document': [('document_title', 'string', 'Best title for the document'), ('summary', 'string', 'Brief summary'), ('entities', 'array', 'Key entities')],
    }
    field_lines = '\n'.join(f'- {name} ({kind}): {desc}' for name, kind, desc in fields_map.get(document_type, fields_map['generic_document']))
    return f"""You are an extraction engine. Return ONLY valid JSON with this exact top-level structure:
{{
  "document_type": "{document_type}",
  "extracted_data": {{...}},
  "confidence_scores": {{"field_name": 0.0}},
  "warnings": ["..."]
}}

Rules:
- Never include markdown fences.
- Use null when a field is missing.
- confidence_scores must contain values from 0 to 1.
- extracted_data should include these fields:
{field_lines}

Document ID: {document_id}
Document text:
{text}
""".strip()

def persist_result(document_id: str, payload: Dict[str, Any]) -> str:
    key = f'{RESULT_PREFIX}/{document_id}.json'
    s3.put_object(Bucket=OUTPUT_BUCKET, Key=key, Body=json_dumps(payload).encode('utf-8'), ContentType='application/json')
    return key

def process_message(message: Dict[str, Any]) -> Dict[str, Any]:
    started = time.time()
    document_id = message['document_id']
    raw_text_key = message['raw_text_key']
    document_type = message.get('document_type', 'generic_document')
    text = get_text(message['raw_text_bucket'], raw_text_key)
    prompt = build_prompt(document_id, document_type, text)
    model_json = make_client().extract(prompt)
    response_payload = {
        'status': 'success',
        'document_id': document_id,
        'document_type': model_json.get('document_type', document_type),
        'provider': PROVIDER,
        'model': MODEL_ID,
        'extracted_data': model_json.get('extracted_data', {}),
        'confidence_scores': model_json.get('confidence_scores', {}),
        'warnings': model_json.get('warnings', []),
        'source': {'bucket': message['source_bucket'], 'key': message['source_key']},
        'raw_text_s3_key': raw_text_key,
        'processing_time_ms': int((time.time() - started) * 1000),
    }
    validate_payload(load_schema(EXTRACTION_SCHEMA_NAME), response_payload)
    response_payload['result_s3_key'] = persist_result(document_id, response_payload)
    return response_payload

def lambda_handler(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    logger.info('Extractor event=%s', json_dumps(event))
    records = event.get('Records', [])
    if not records:
        return build_response('success', 'Processed direct extraction invocation', result=process_message(event))
    outputs: List[Dict[str, Any]] = []
    for record in records:
        try:
            outputs.append(process_message(json.loads(record['body'])))
        except requests.RequestException as exc:
            raise RetryableError(str(exc)) from exc
        except ClientError as exc:
            code = exc.response.get('Error', {}).get('Code', '')
            if code in {'ThrottlingException', 'InternalServerError', 'TooManyRequestsException'}:
                raise RetryableError(str(exc)) from exc
            raise
    return build_response('success', 'Processed SQS batch', outputs=outputs)
