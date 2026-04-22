#!/usr/bin/env bash
set -euo pipefail
ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
LAYER_DIR="$ROOT_DIR/terraform/lambda_packages/python"
ZIP_PATH="$ROOT_DIR/terraform/lambda_packages/extractor_layer.zip"
rm -rf "$LAYER_DIR" "$ZIP_PATH"
mkdir -p "$LAYER_DIR"
pip install -r "$ROOT_DIR/requirements.txt" -t "$LAYER_DIR"
cd "$ROOT_DIR/terraform/lambda_packages"
zip -r extractor_layer.zip python >/dev/null
printf 'Built %s\n' "$ZIP_PATH"
