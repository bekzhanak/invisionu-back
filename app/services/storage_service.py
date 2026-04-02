from __future__ import annotations

from datetime import datetime, timedelta
from functools import lru_cache
from pathlib import Path
import re
from uuid import uuid4

import boto3
from botocore.client import Config
from botocore.exceptions import BotoCoreError, ClientError

from app.core.config import settings
from app.core.security import utc_now
from app.models.applicant import ApplicationFileCategory


class StorageServiceError(Exception):
    def __init__(self, detail: str, status_code: int = 502):
        super().__init__(detail)
        self.detail = detail
        self.status_code = status_code


def build_application_object_key(
    *,
    application_id: int,
    category: ApplicationFileCategory,
    filename: str,
) -> str:
    suffix = Path(filename).suffix.lower()
    return f"applications/{application_id}/{category.value}/{uuid4().hex}{suffix}"


def build_application_audio_object_key(*, application_id: int) -> str:
    return f"applications/{application_id}/presentation_audio/{uuid4().hex}.wav"


def upload_object(*, object_key: str, file_obj, content_type: str) -> None:
    try:
        _private_s3_client().upload_fileobj(
            Fileobj=file_obj,
            Bucket=settings.s3_bucket_name,
            Key=object_key,
            ExtraArgs={"ContentType": content_type},
        )
    except (BotoCoreError, ClientError) as exc:
        raise StorageServiceError(f"Failed to upload file to object storage: {exc}") from exc


def download_object(*, object_key: str, destination_path: Path) -> None:
    try:
        _private_s3_client().download_file(
            Bucket=settings.s3_bucket_name,
            Key=object_key,
            Filename=str(destination_path),
        )
    except (BotoCoreError, ClientError) as exc:
        raise StorageServiceError(f"Failed to download file from object storage: {exc}") from exc


def delete_object(*, object_key: str) -> None:
    try:
        _private_s3_client().delete_object(Bucket=settings.s3_bucket_name, Key=object_key)
    except (BotoCoreError, ClientError) as exc:
        raise StorageServiceError(f"Failed to delete file from object storage: {exc}") from exc


def object_exists(*, object_key: str) -> bool:
    try:
        _private_s3_client().head_object(Bucket=settings.s3_bucket_name, Key=object_key)
        return True
    except ClientError as exc:
        error_code = exc.response.get("Error", {}).get("Code")
        if error_code in {"404", "NoSuchKey", "NotFound"}:
            return False
        raise StorageServiceError(f"Failed to verify file in object storage: {exc}") from exc
    except BotoCoreError as exc:
        raise StorageServiceError(f"Failed to verify file in object storage: {exc}") from exc


def generate_download_url(*, object_key: str, original_name: str, mime_type: str) -> tuple[str, datetime]:
    expires_at = utc_now() + timedelta(seconds=settings.s3_download_url_expire_seconds)
    safe_name = _sanitize_filename(original_name) or "download"

    try:
        url = _public_s3_client().generate_presigned_url(
            ClientMethod="get_object",
            Params={
                "Bucket": settings.s3_bucket_name,
                "Key": object_key,
                "ResponseContentDisposition": f'attachment; filename="{safe_name}"',
                "ResponseContentType": mime_type,
            },
            ExpiresIn=settings.s3_download_url_expire_seconds,
        )
    except (BotoCoreError, ClientError) as exc:
        raise StorageServiceError(f"Failed to create a download URL: {exc}") from exc

    return url, expires_at


@lru_cache(maxsize=1)
def _private_s3_client():
    return _build_client(settings.s3_endpoint_url)


@lru_cache(maxsize=1)
def _public_s3_client():
    return _build_client(settings.s3_public_endpoint_url or settings.s3_endpoint_url)


def _build_client(endpoint_url: str):
    return boto3.client(
        "s3",
        endpoint_url=endpoint_url,
        aws_access_key_id=settings.s3_access_key,
        aws_secret_access_key=settings.s3_secret_key,
        region_name=settings.s3_region,
        use_ssl=settings.s3_use_ssl,
        config=Config(signature_version="s3v4", s3={"addressing_style": "path"}),
    )


def _sanitize_filename(filename: str) -> str:
    name = Path(filename).name
    return re.sub(r"[^A-Za-z0-9._-]+", "_", name)
