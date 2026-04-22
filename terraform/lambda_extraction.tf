data "archive_file" "extractor_zip" {
  type        = "zip"
  output_path = "${path.module}/build/llm_extractor.zip"

  source { content = file("${path.root}/../src/llm_extractor/app.py") filename = "src/llm_extractor/app.py" }
  source { content = file("${path.root}/../src/shared/utils.py") filename = "src/shared/utils.py" }
  source { content = file("${path.root}/../src/shared/aws_clients.py") filename = "src/shared/aws_clients.py" }
  source { content = file("${path.root}/../src/shared/schema_loader.py") filename = "src/shared/schema_loader.py" }
  source { content = file("${path.root}/../schemas/extraction_output.schema.json") filename = "schemas/extraction_output.schema.json" }
  source { content = "" filename = "src/__init__.py" }
  source { content = "" filename = "src/shared/__init__.py" }
  source { content = "" filename = "src/llm_extractor/__init__.py" }
}

resource "aws_lambda_layer_version" "extractor_deps" {
  filename            = "${path.module}/lambda_packages/extractor_layer.zip"
  source_code_hash    = filebase64sha256("${path.module}/lambda_packages/extractor_layer.zip")
  layer_name          = "${local.name_prefix}-extractor-deps"
  compatible_runtimes = ["python3.12"]
}

resource "aws_lambda_function" "extractor" {
  function_name    = "${local.name_prefix}-extractor"
  role             = aws_iam_role.extractor_lambda.arn
  runtime          = "python3.12"
  handler          = "src.llm_extractor.app.lambda_handler"
  filename         = data.archive_file.extractor_zip.output_path
  source_code_hash = data.archive_file.extractor_zip.output_base64sha256
  timeout          = var.lambda_timeout_seconds
  memory_size      = var.lambda_memory_mb
  layers           = [aws_lambda_layer_version.extractor_deps.arn]

  environment {
    variables = {
      LOG_LEVEL              = "INFO"
      OUTPUT_BUCKET          = aws_s3_bucket.output.bucket
      RESULT_PREFIX          = "results"
      LLM_PROVIDER           = var.llm_provider
      LLM_MODEL_ID           = var.llm_model_id
      OPENAI_SECRET_NAME     = var.openai_secret_name
      ANTHROPIC_SECRET_NAME  = var.anthropic_secret_name
      EXTRACTION_SCHEMA_NAME = "extraction_output.schema.json"
    }
  }

  depends_on = [aws_cloudwatch_log_group.extractor]
}

resource "aws_lambda_event_source_mapping" "extractor_sqs" {
  event_source_arn                   = aws_sqs_queue.extraction.arn
  function_name                      = aws_lambda_function.extractor.arn
  batch_size                         = 5
  maximum_batching_window_in_seconds = 5
  function_response_types            = ["ReportBatchItemFailures"]
}
