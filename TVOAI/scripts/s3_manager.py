import os
import time
import logging
import mimetypes
import boto3
from botocore.exceptions import BotoCoreError, ClientError

class S3Manager:
    def __init__(self, logger=None):
        self.__logger = logger or logging.getLogger(self.__class__.__name__)
        self.__logger.info("Initializing AWS S3 client...")
        
        self.access_key_id = os.getenv("AWS_ACCESS_KEY_ID")
        self.secret_access_key = os.getenv("AWS_SECRET_ACCESS_KEY")
        self.region = os.getenv("AWS_DEFAULT_REGION", "us-east-1")
        self.bucket_name = os.getenv("AWS_S3_BUCKET_NAME")
        
        if not all([self.access_key_id, self.secret_access_key, self.bucket_name]):
            self.__logger.error("AWS S3 environment variables (AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY, AWS_S3_BUCKET_NAME) are not fully configured.")
            
        self.s3_client = boto3.client(
            "s3",
            aws_access_key_id=self.access_key_id,
            aws_secret_access_key=self.secret_access_key,
            region_name=self.region
        )
        self.__logger.info("AWS S3 client initialized successfully.")

    def upload_file(self, file_path: str, s3_key: str = None, max_retries: int = 3) -> str | None:
        """
        Uploads a local file to S3. Auto-detects content-type and implements retries.
        Returns the public URL of the uploaded S3 object on success, or None on failure.
        """
        if not os.path.exists(file_path):
            self.__logger.error("Local file does not exist: %s", file_path)
            return None

        if not s3_key:
            s3_key = os.path.basename(file_path)

        # Guess MIME type (e.g. video/mp4, image/png)
        content_type, _ = mimetypes.guess_type(file_path)
        if not content_type:
            content_type = "application/octet-stream"

        self.__logger.info("Starting upload of %s to S3 bucket %s with key %s (MIME: %s)...", file_path, self.bucket_name, s3_key, content_type)

        attempt = 0
        while attempt < max_retries:
            attempt += 1
            try:
                # Perform the file upload
                self.s3_client.upload_file(
                    Filename=file_path,
                    Bucket=self.bucket_name,
                    Key=s3_key,
                    ExtraArgs={
                        "ContentType": content_type
                    }
                )
                
                # Construct the S3 URL
                s3_url = f"https://{self.bucket_name}.s3.{self.region}.amazonaws.com/{s3_key}"
                self.__logger.info("S3 upload successful on attempt %d: %s", attempt, s3_url)
                return s3_url
                
            except (BotoCoreError, ClientError) as error:
                self.__logger.error("S3 upload attempt %d failed: %s", attempt, error)
                if attempt < max_retries:
                    sleep_time = 2 ** attempt # Exponential backoff
                    self.__logger.info("Retrying in %d seconds...", sleep_time)
                    time.sleep(sleep_time)
                else:
                    self.__logger.error("Max retries reached. S3 upload failed.")
            except Exception as e:
                self.__logger.error("Unexpected error during S3 upload: %s", e)
                break

        return None
