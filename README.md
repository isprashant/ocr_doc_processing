# AI Document Processing Pipeline

Production-ready demo project for **OCR + LLM extraction + Terraform + AWS Lambda**.

## What it does
1. Upload a document to the input S3 bucket.
2. S3 triggers the OCR Lambda.
3. OCR Lambda calls **AWS Textract**, stores raw OCR output in the output bucket, and sends a normalized job to SQS.
4. Extraction Lambda consumes SQS, calls **Bedrock / OpenAI / Anthropic** to extract structured JSON, validates output against a JSON schema, and stores results in S3.
5. Retries are handled by Lambda + SQS redrive policy. Failed jobs land in the DLQ.

## Architecture
- **S3 input bucket**: raw uploads for PDF/JPG/PNG
- **OCR Lambda**: Textract OCR, OCR artifact persistence
- **SQS queue**: decouples OCR from extraction
- **Extraction Lambda**: LLM structured extraction, schema validation
- **S3 output bucket**: OCR text, raw Textract JSON, final extracted JSON
- **CloudWatch Logs**: centralized runtime logs
- **DLQ**: failed extraction jobs after retry exhaustion

## Prerequisites
- AWS account with access to:
  - S3
  - Lambda
  - SQS
  - Textract
  - Bedrock (if using Bedrock)
  - Secrets Manager (if using OpenAI or Anthropic)
- Terraform >= 1.6
- Python 3.12
- zip
- AWS CLI configured

## Quick start

```bash
git clone <your-repo-url>
cd ai-document-processing-pipeline
cp terraform/terraform.tfvars.example terraform/terraform.tfvars
./scripts/build_lambda_layer.sh
cd terraform
terraform init
terraform apply
```

Terraform prints:
- input bucket name
- output bucket name
- OCR Lambda name
- extractor Lambda name

## Demo flow

### 1) Upload the sample document
```bash
export INPUT_BUCKET=$(terraform -chdir=terraform output -raw input_bucket_name)
aws s3 cp examples/test_document.pdf s3://$INPUT_BUCKET/invoice-demo.pdf
```

### 2) Watch logs
```bash
aws logs tail /aws/lambda/$(terraform -chdir=terraform output -raw ocr_lambda_name) --follow
aws logs tail /aws/lambda/$(terraform -chdir=terraform output -raw extractor_lambda_name) --follow
```

### 3) Inspect results
```bash
export OUTPUT_BUCKET=$(terraform -chdir=terraform output -raw output_bucket_name)
aws s3 ls s3://$OUTPUT_BUCKET/ocr/
aws s3 ls s3://$OUTPUT_BUCKET/results/
aws s3 cp s3://$OUTPUT_BUCKET/results/invoice-demo_pdf.json -
```

## LLM provider configuration

### Option A: Bedrock
Use defaults in `terraform.tfvars`:
```hcl
llm_provider = "bedrock"
llm_model_id = "anthropic.claude-3-haiku-20240307-v1:0"
```

### Option B: OpenAI
Create a secret in Secrets Manager with JSON:
```json
{"OPENAI_API_KEY":"sk-..."}
```

Then set:
```hcl
llm_provider       = "openai"
llm_model_id       = "gpt-4.1-mini"
openai_secret_name = "openai/doc-pipeline"
```

### Option C: Anthropic API
Create a secret in Secrets Manager:
```json
{"ANTHROPIC_API_KEY":"..."}
```

Then set:
```hcl
llm_provider           = "anthropic"
llm_model_id           = "claude-3-5-haiku-latest"
anthropic_secret_name  = "anthropic/doc-pipeline"
```

## Minimal deployment steps
1. Set variables in `terraform/terraform.tfvars`
2. Build the dependency layer:
   ```bash
   ./scripts/build_lambda_layer.sh
   ```
3. Deploy:
   ```bash
   terraform -chdir=terraform init
   terraform -chdir=terraform apply
   ```

## Cleanup
```bash
terraform -chdir=terraform destroy
```

## Notes
- This repo is optimized for demo speed and clarity.
- For large multi-page PDFs in production, switch OCR to async Textract jobs and add Step Functions.
- The default packaging is **zip-based Lambda**.
