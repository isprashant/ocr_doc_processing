import json
from pathlib import Path
from typing import Any, Dict

BASE_DIR = Path(__file__).resolve().parents[2]
SCHEMA_DIR = BASE_DIR / 'schemas'

def load_schema(name: str) -> Dict[str, Any]:
    with open(SCHEMA_DIR / name, 'r', encoding='utf-8') as fh:
        return json.load(fh)
