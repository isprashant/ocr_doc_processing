variable "aws_region" { type = string default = "us-east-1" description = "AWS region for deployment" }
variable "project_name" { type = string default = "ai-doc-pipeline" description = "Base project name" }
variable "environment" { type = string default = "dev" description = "Deployment environment name" }
variable "llm_provider" {
  type = string
  default = "bedrock"
  description = "LLM backend: bedrock | openai | anthropic"
  validation {
    condition = contains(["bedrock", "openai", "anthropic"], var.llm_provider)
    error_message = "llm_provider must be one of: bedrock, openai, anthropic"
  }
}
variable "llm_model_id" { type = string default = "anthropic.claude-3-haiku-20240307-v1:0" description = "Model identifier" }
variable "openai_secret_name" { type = string default = "" description = "Secrets Manager secret name containing OPENAI_API_KEY" }
variable "anthropic_secret_name" { type = string default = "" description = "Secrets Manager secret name containing ANTHROPIC_API_KEY" }
variable "input_bucket_force_destroy" { type = bool default = true description = "Allow demo bucket deletion with objects" }
variable "output_bucket_force_destroy" { type = bool default = true description = "Allow demo bucket deletion with objects" }
variable "lambda_timeout_seconds" { type = number default = 120 description = "Timeout for both Lambda functions" }
variable "lambda_memory_mb" { type = number default = 1024 description = "Memory for Lambda functions" }
variable "textract_feature" { type = string default = "detect_document_text" description = "Textract API mode" }
