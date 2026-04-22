# Deployment Guide

## 1. Clone
```bash
git clone <your-repo-url>
cd ai-document-processing-pipeline
```

## 2. Configure Terraform variables
```bash
cp terraform/terraform.tfvars.example terraform/terraform.tfvars
```

Edit values as needed.

## 3. Build the Lambda dependency layer
```bash
./scripts/build_lambda_layer.sh
```

## 4. Initialize Terraform
```bash
terraform -chdir=terraform init
```

## 5. Review plan
```bash
terraform -chdir=terraform plan
```

## 6. Apply
```bash
terraform -chdir=terraform apply
```

## 7. Upload a test file
```bash
INPUT_BUCKET=$(terraform -chdir=terraform output -raw input_bucket_name)
aws s3 cp examples/test_document.pdf s3://$INPUT_BUCKET/invoice-demo.pdf
```

## 8. Read output
```bash
OUTPUT_BUCKET=$(terraform -chdir=terraform output -raw output_bucket_name)
aws s3 cp s3://$OUTPUT_BUCKET/results/invoice-demo_pdf.json -
```

## Common issues
### Layer zip missing
Run:
```bash
./scripts/build_lambda_layer.sh
```

### Bedrock access denied
Enable model access for the selected foundation model in AWS Bedrock console.

### OpenAI or Anthropic secret not found
Create the secret in AWS Secrets Manager and set the Terraform variable to the exact secret name.

### Textract throttling
The OCR Lambda already retries transient errors. For heavier volume, reduce upload concurrency or move to async Textract.
