data "archive_file" "ocr_zip" {
  type        = "zip"
  output_path = "${path.module}/build/ocr_processor.zip"

  source { content = file("${path.root}/../src/ocr_processor/app.py") filename = "src/ocr_processor/app.py" }
  source { content = file("${path.root}/../src/shared/utils.py") filename = "src/shared/utils.py" }
  source { content = file("${path.root}/../src/shared/aws_clients.py") filename = "src/shared/aws_clients.py" }
  source { content = "" filename = "src/__init__.py" }
  source { content = "" filename = "src/shared/__init__.py" }
  source { content = "" filename = "src/ocr_processor/__init__.py" }
}

resource "aws_lambda_function" "ocr" {
  function_name    = "${local.name_prefix}-ocr"
  role             = aws_iam_role.ocr_lambda.arn
  runtime          = "python3.12"
  handler          = "src.ocr_processor.app.lambda_handler"
  filename         = data.archive_file.ocr_zip.output_path
  source_code_hash = data.archive_file.ocr_zip.output_base64sha256
  timeout          = var.lambda_timeout_seconds
  memory_size      = var.lambda_memory_mb

  environment {
    variables = {
      LOG_LEVEL            = "INFO"
      OUTPUT_BUCKET        = aws_s3_bucket.output.bucket
      EXTRACTION_QUEUE_URL = aws_sqs_queue.extraction.id
      TEXTRACT_FEATURE     = var.textract_feature
      MAX_TEXT_CHARS       = "50000"
    }
  }

  depends_on = [aws_cloudwatch_log_group.ocr]
}

resource "aws_lambda_permission" "allow_s3_to_invoke_ocr" {
  statement_id  = "AllowS3InvokeOCR"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.ocr.function_name
  principal     = "s3.amazonaws.com"
  source_arn    = aws_s3_bucket.input.arn
}

resource "aws_s3_bucket_notification" "input_events" {
  bucket = aws_s3_bucket.input.id

  lambda_function { lambda_function_arn = aws_lambda_function.ocr.arn events = ["s3:ObjectCreated:*"] filter_suffix = ".pdf" }
  lambda_function { lambda_function_arn = aws_lambda_function.ocr.arn events = ["s3:ObjectCreated:*"] filter_suffix = ".png" }
  lambda_function { lambda_function_arn = aws_lambda_function.ocr.arn events = ["s3:ObjectCreated:*"] filter_suffix = ".jpg" }

  depends_on = [aws_lambda_permission.allow_s3_to_invoke_ocr]
}
