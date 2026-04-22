output "input_bucket_name" { value = aws_s3_bucket.input.bucket description = "Bucket where demo documents are uploaded" }
output "output_bucket_name" { value = aws_s3_bucket.output.bucket description = "Bucket containing OCR artifacts and extraction results" }
output "ocr_lambda_name" { value = aws_lambda_function.ocr.function_name description = "OCR Lambda function name" }
output "extractor_lambda_name" { value = aws_lambda_function.extractor.function_name description = "LLM extraction Lambda function name" }
output "extraction_queue_url" { value = aws_sqs_queue.extraction.id description = "SQS queue URL feeding the extraction Lambda" }
output "extraction_dlq_url" { value = aws_sqs_queue.extraction_dlq.id description = "Dead-letter queue URL" }
