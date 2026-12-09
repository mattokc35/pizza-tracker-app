"""Pluggable object storage client (Phase 4 — Media).

Structured the same way Auth0/geocoding were stubbed: until a real S3
bucket + CloudFront distribution are provisioned (``settings.storage_provider
== "stub"``, the default), uploads are written to local disk and served via
a dev-only FastAPI route (see ``app/routers/photos.py``'s
``/dev/stub-storage/{key}`` route), so the full presigned-upload ->
Celery-processing -> CDN-URL pipeline is exercisable in local dev/CI
without real AWS credentials.

To go live with real S3 + CloudFront:
1. Create an S3 bucket and a CloudFront distribution in front of it.
2. Set STORAGE_PROVIDER=s3, AWS_S3_BUCKET, AWS_REGION,
   AWS_ACCESS_KEY_ID/AWS_SECRET_ACCESS_KEY, and CLOUDFRONT_DOMAIN in the
   environment.
3. Nothing else needs to change: ``get_storage_client()`` picks the real S3
   client automatically, and callers already work purely in terms of
   storage keys + presigned PUT URLs + public CDN URLs.
"""
from __future__ import annotations

import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from app.config import settings


@dataclass
class PresignedUpload:
    # Opaque key identifying the stored object (e.g. "photos/<uuid>.jpg").
    key: str
    # URL the client should PUT the raw file bytes to.
    upload_url: str
    # Headers the client must send with the PUT (e.g. Content-Type).
    required_headers: dict[str, str]


class StorageClient(Protocol):
    def create_presigned_upload(
        self, *, content_type: str, extension: str
    ) -> PresignedUpload:
        ...

    def read_bytes(self, key: str) -> bytes:
        """Read back the raw bytes previously uploaded to ``key``."""
        ...

    def write_bytes(self, key: str, data: bytes, *, content_type: str) -> None:
        """Store processed bytes at ``key`` (e.g. the EXIF-stripped photo)."""
        ...

    def public_url(self, key: str) -> str:
        """The public (CDN-fronted, in real S3 mode) URL for ``key``."""
        ...


def _new_key(extension: str) -> str:
    return f"photos/{uuid.uuid4()}{extension}"


class StubStorageClient:
    """Local-disk stand-in for S3: "uploads" are just files on disk, and
    "presigned URLs" point at a dev-only FastAPI route that accepts a PUT
    and writes straight to that same directory. Deterministic, dependency
    free, and good enough to exercise the full upload -> process -> serve
    pipeline in local dev/CI."""

    def __init__(self, root: str | None = None):
        self._root = Path(root or settings.stub_storage_dir)
        self._root.mkdir(parents=True, exist_ok=True)

    def _path_for(self, key: str) -> Path:
        path = self._root / key
        path.parent.mkdir(parents=True, exist_ok=True)
        return path

    def create_presigned_upload(
        self, *, content_type: str, extension: str
    ) -> PresignedUpload:
        key = _new_key(extension)
        # Relative dev-API path; the frontend already has the base API URL
        # configured, so it just PUTs here like it would to a real S3
        # presigned URL.
        upload_url = f"/dev/stub-storage/{key}"
        return PresignedUpload(
            key=key,
            upload_url=upload_url,
            required_headers={"Content-Type": content_type},
        )

    def read_bytes(self, key: str) -> bytes:
        return self._path_for(key).read_bytes()

    def write_bytes(self, key: str, data: bytes, *, content_type: str) -> None:
        self._path_for(key).write_bytes(data)

    def public_url(self, key: str) -> str:
        return f"/dev/stub-storage/{key}"


class S3StorageClient:
    """Real S3 storage client, fronted by CloudFront for public reads."""

    def __init__(
        self,
        *,
        bucket: str,
        region: str,
        access_key_id: str,
        secret_access_key: str,
        cloudfront_domain: str,
    ):
        import boto3  # local import: optional dependency until s3 is used

        self._bucket = bucket
        self._cloudfront_domain = cloudfront_domain
        self._client = boto3.client(
            "s3",
            region_name=region,
            aws_access_key_id=access_key_id or None,
            aws_secret_access_key=secret_access_key or None,
        )

    def create_presigned_upload(
        self, *, content_type: str, extension: str
    ) -> PresignedUpload:
        key = _new_key(extension)
        upload_url = self._client.generate_presigned_url(
            "put_object",
            Params={
                "Bucket": self._bucket,
                "Key": key,
                "ContentType": content_type,
            },
            ExpiresIn=900,
        )
        return PresignedUpload(
            key=key,
            upload_url=upload_url,
            required_headers={"Content-Type": content_type},
        )

    def read_bytes(self, key: str) -> bytes:
        obj = self._client.get_object(Bucket=self._bucket, Key=key)
        return obj["Body"].read()

    def write_bytes(self, key: str, data: bytes, *, content_type: str) -> None:
        self._client.put_object(
            Bucket=self._bucket, Key=key, Body=data, ContentType=content_type
        )

    def public_url(self, key: str) -> str:
        if self._cloudfront_domain:
            return f"https://{self._cloudfront_domain}/{key}"
        # Fallback: direct S3 URL (works if the bucket/object is public, not
        # recommended for production — set CLOUDFRONT_DOMAIN instead).
        return f"https://{self._bucket}.s3.{self._client.meta.region_name}.amazonaws.com/{key}"


def get_storage_client() -> StorageClient:
    """Factory: returns the configured storage client. Falls back to the
    stub whenever real S3 isn't fully configured, so photo uploads never
    hard-fail because a bucket hasn't been provisioned yet."""
    if (
        settings.storage_provider == "s3"
        and settings.aws_s3_bucket
        and settings.aws_s3_bucket != "CHANGE_ME"
    ):
        return S3StorageClient(
            bucket=settings.aws_s3_bucket,
            region=settings.aws_region,
            access_key_id=settings.aws_access_key_id,
            secret_access_key=settings.aws_secret_access_key,
            cloudfront_domain=settings.cloudfront_domain,
        )
    return StubStorageClient()
