from functools import lru_cache
from typing import BinaryIO

import boto3
from botocore.client import Config
from botocore.exceptions import ClientError
from fastapi import UploadFile

from app.config import get_settings


class StorageService:
    def __init__(self) -> None:
        self.settings = get_settings()
        self.bucket = self.settings.minio_bucket
        self.client = boto3.client(
            "s3",
            endpoint_url=self.settings.minio_endpoint_url,
            aws_access_key_id=self.settings.minio_access_key,
            aws_secret_access_key=self.settings.minio_secret_key,
            config=Config(signature_version="s3v4"),
            region_name=self.settings.minio_region,
        )

    def ensure_bucket_exists(self) -> None:
        try:
            self.client.head_bucket(Bucket=self.bucket)
        except ClientError as exc:
            error_code = exc.response.get("Error", {}).get("Code")
            if error_code not in {"404", "NoSuchBucket", "NotFound"}:
                raise

            create_kwargs = {"Bucket": self.bucket}
            if self.settings.minio_region != "us-east-1":
                create_kwargs["CreateBucketConfiguration"] = {
                    "LocationConstraint": self.settings.minio_region,
                }
            self.client.create_bucket(**create_kwargs)

    def upload_file(
        self,
        file: UploadFile | BinaryIO,
        storage_key: str,
        content_type: str,
    ) -> None:
        file_obj = file.file if hasattr(file, "file") else file
        file_obj.seek(0)
        self.client.upload_fileobj(
            Fileobj=file_obj,
            Bucket=self.bucket,
            Key=storage_key,
            ExtraArgs={"ContentType": content_type},
        )

    def delete_file(self, storage_key: str) -> None:
        self.client.delete_object(Bucket=self.bucket, Key=storage_key)

    def get_file_object(self, storage_key: str, byte_range: str | None = None):
        kwargs = {
            "Bucket": self.bucket,
            "Key": storage_key,
        }
        if byte_range:
            kwargs["Range"] = byte_range

        return self.client.get_object(**kwargs)

    def generate_presigned_read_url(
        self,
        storage_key: str,
        expires_in: int | None = None,
    ) -> str:
        return self.client.generate_presigned_url(
            ClientMethod="get_object",
            Params={"Bucket": self.bucket, "Key": storage_key},
            ExpiresIn=expires_in or self.settings.minio_presigned_url_expires_seconds,
        )


@lru_cache
def get_storage_service() -> StorageService:
    return StorageService()


def ensure_bucket_exists() -> None:
    get_storage_service().ensure_bucket_exists()


def upload_file(
    file: UploadFile | BinaryIO,
    storage_key: str,
    content_type: str,
) -> None:
    get_storage_service().upload_file(file, storage_key, content_type)


def delete_file(storage_key: str) -> None:
    get_storage_service().delete_file(storage_key)


def get_file_object(storage_key: str, byte_range: str | None = None):
    return get_storage_service().get_file_object(storage_key, byte_range)


def generate_presigned_read_url(storage_key: str) -> str:
    return get_storage_service().generate_presigned_read_url(storage_key)
