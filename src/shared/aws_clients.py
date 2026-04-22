import os
import boto3
from botocore.config import Config

RETRY_CFG = Config(retries={'max_attempts': 5, 'mode': 'standard'})
AWS_REGION = os.getenv('AWS_REGION', os.getenv('AWS_DEFAULT_REGION', 'us-east-1'))

s3 = boto3.client('s3', region_name=AWS_REGION, config=RETRY_CFG)
sqs = boto3.client('sqs', region_name=AWS_REGION, config=RETRY_CFG)
textract = boto3.client('textract', region_name=AWS_REGION, config=RETRY_CFG)
secretsmanager = boto3.client('secretsmanager', region_name=AWS_REGION, config=RETRY_CFG)
