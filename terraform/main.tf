locals {
  name_prefix = "${var.project_name}-${var.environment}"
}

data "aws_caller_identity" "current" {}

resource "aws_s3_bucket" "input" {
  bucket        = "${local.name_prefix}-input-${data.aws_caller_identity.current.account_id}"
  force_destroy = var.input_bucket_force_destroy
}

resource "aws_s3_bucket" "output" {
  bucket        = "${local.name_prefix}-output-${data.aws_caller_identity.current.account_id}"
  force_destroy = var.output_bucket_force_destroy
}

resource "aws_s3_bucket_versioning" "input" {
  bucket = aws_s3_bucket.input.id
  versioning_configuration { status = "Enabled" }
}

resource "aws_s3_bucket_versioning" "output" {
  bucket = aws_s3_bucket.output.id
  versioning_configuration { status = "Enabled" }
}

resource "aws_s3_bucket_server_side_encryption_configuration" "input" {
  bucket = aws_s3_bucket.input.id
  rule { apply_server_side_encryption_by_default { sse_algorithm = "AES256" } }
}

resource "aws_s3_bucket_server_side_encryption_configuration" "output" {
  bucket = aws_s3_bucket.output.id
  rule { apply_server_side_encryption_by_default { sse_algorithm = "AES256" } }
}

resource "aws_s3_bucket_public_access_block" "input" {
  bucket = aws_s3_bucket.input.id
  block_public_acls = true
  block_public_policy = true
  ignore_public_acls = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_public_access_block" "output" {
  bucket = aws_s3_bucket.output.id
  block_public_acls = true
  block_public_policy = true
  ignore_public_acls = true
  restrict_public_buckets = true
}

resource "aws_cloudwatch_log_group" "ocr" {
  name              = "/aws/lambda/${local.name_prefix}-ocr"
  retention_in_days = 14
}

resource "aws_cloudwatch_log_group" "extractor" {
  name              = "/aws/lambda/${local.name_prefix}-extractor"
  retention_in_days = 14
}

resource "aws_sqs_queue" "extraction_dlq" {
  name                      = "${local.name_prefix}-extraction-dlq"
  message_retention_seconds = 1209600
}

resource "aws_sqs_queue" "extraction" {
  name                       = "${local.name_prefix}-extraction"
  visibility_timeout_seconds = max(180, var.lambda_timeout_seconds * 2)
  redrive_policy = jsonencode({
    deadLetterTargetArn = aws_sqs_queue.extraction_dlq.arn
    maxReceiveCount     = 3
  })
}
