import json
import logging
import os
import random
import time
from datetime import datetime, timezone
from typing import Any, Callable, Dict, Optional, Tuple

import jsonschema

LOG_LEVEL = os.getenv('LOG_LEVEL', 'INFO').upper()
logging.basicConfig(level=LOG_LEVEL, format='%(asctime)s %(levelname)s %(name)s %(message)s')
logger = logging.getLogger('doc-pipeline')


class RetryableError(Exception):
    pass


class NonRetryableError(Exception):
    pass


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def json_dumps(data: Dict[str, Any]) -> str:
    return json.dumps(data, ensure_ascii=False, separators=(',', ':'), default=str)


def load_json_file(path: str) -> Dict[str, Any]:
    with open(path, 'r', encoding='utf-8') as fh:
        return json.load(fh)


def backoff_retry(
    func: Callable[..., Any],
    *args: Any,
    max_attempts: int = 3,
    base_delay: float = 1.0,
    max_delay: float = 10.0,
    retry_exceptions: Tuple[type, ...] = (Exception,),
    **kwargs: Any,
) -> Any:
    attempt = 0
    while True:
        attempt += 1
        try:
            return func(*args, **kwargs)
        except retry_exceptions as exc:
            if attempt >= max_attempts:
                logger.exception('Max retry attempts reached for %s', func.__name__)
                raise
            sleep_for = min(max_delay, base_delay * (2 ** (attempt - 1))) * (0.5 + random.random())
            logger.warning('Retryable error on %s attempt=%s sleep=%.2fs error=%s', func.__name__, attempt, sleep_for, exc)
            time.sleep(sleep_for)


def validate_payload(schema: Dict[str, Any], payload: Dict[str, Any]) -> None:
    jsonschema.validate(instance=payload, schema=schema)


def build_response(status: str, message: str, **extra: Any) -> Dict[str, Any]:
    payload = {'status': status, 'message': message, 'timestamp': utc_now_iso()}
    payload.update(extra)
    return payload


def env(name: str, default: Optional[str] = None, required: bool = False) -> str:
    value = os.getenv(name, default)
    if required and not value:
        raise RuntimeError(f'Missing required environment variable: {name}')
    return value or ''
