"""Private S3/R2 object-storage helpers for direct browser uploads.

The bucket must stay private. Browsers receive only a short-lived presigned
PUT URL for one server-chosen object key. Downloads continue to stream
through HireLens' authenticated endpoint; no public object URL is exposed.
"""
from django.conf import settings


class StorageError(RuntimeError):
    pass


def direct_upload_supported():
    return bool(getattr(settings, "USE_S3_STORAGE", False))


def _client():
    if not direct_upload_supported():
        raise StorageError("Private S3/R2 storage is not configured.")
    import boto3
    from botocore.config import Config

    return boto3.client(
        "s3",
        endpoint_url=settings.AWS_S3_ENDPOINT_URL,
        aws_access_key_id=settings.AWS_ACCESS_KEY_ID,
        aws_secret_access_key=settings.AWS_SECRET_ACCESS_KEY,
        region_name=settings.AWS_S3_REGION_NAME,
        config=Config(signature_version="s3v4"),
    )


def create_presigned_put(object_key, content_type, metadata=None, expires_in=180, content_length=None):
    """Return a short-lived presigned PUT URL for exactly one object key."""
    params = {
        "Bucket": settings.AWS_STORAGE_BUCKET_NAME,
        "Key": object_key,
        "ContentType": content_type,
    }
    if content_length is not None:
        params["ContentLength"] = int(content_length)
    if metadata:
        params["Metadata"] = {str(k): str(v) for k, v in metadata.items()}
    try:
        return _client().generate_presigned_url(
            "put_object", Params=params, ExpiresIn=int(expires_in)
        )
    except Exception as exc:
        raise StorageError(f"Could not create upload URL: {type(exc).__name__}: {exc}") from exc


def head_object(object_key):
    try:
        return _client().head_object(
            Bucket=settings.AWS_STORAGE_BUCKET_NAME, Key=object_key
        )
    except Exception as exc:
        raise StorageError(f"Uploaded object was not found: {type(exc).__name__}: {exc}") from exc


def get_object_bytes(object_key, max_bytes):
    """Download a bounded object for validation/parsing after direct upload."""
    try:
        response = _client().get_object(
            Bucket=settings.AWS_STORAGE_BUCKET_NAME, Key=object_key
        )
        body = response["Body"]
        data = body.read(max_bytes + 1)
        if len(data) > max_bytes:
            raise StorageError("Uploaded object exceeds the resume size limit.")
        return data
    except StorageError:
        raise
    except Exception as exc:
        raise StorageError(f"Could not read uploaded object: {type(exc).__name__}: {exc}") from exc


def delete_object(object_key):
    try:
        _client().delete_object(
            Bucket=settings.AWS_STORAGE_BUCKET_NAME, Key=object_key
        )
    except Exception:
        # Cleanup is best effort. The database record remains authoritative.
        pass


def copy_object(source_key, destination_key, content_type):
    try:
        _client().copy_object(
            Bucket=settings.AWS_STORAGE_BUCKET_NAME,
            CopySource={"Bucket": settings.AWS_STORAGE_BUCKET_NAME, "Key": source_key},
            Key=destination_key, ContentType=content_type, MetadataDirective="REPLACE",
        )
    except Exception as exc:
        raise StorageError(f"Could not finalize uploaded object: {type(exc).__name__}: {exc}") from exc
