import io
import tempfile
import unittest
from contextlib import redirect_stdout
from datetime import UTC, datetime, timedelta
from pathlib import Path

from clipforge.cli import _storage_probe
from clipforge.config import ConfigurationError, Settings
from clipforge.storage import (
    LocalFilesystemStorage,
    S3CompatibleStorage,
    StorageError,
    build_media_storage,
    validate_object_key,
)


class _MissingObject(Exception):
    def __init__(self):
        self.response = {
            "ResponseMetadata": {"HTTPStatusCode": 404},
            "Error": {"Code": "NoSuchKey"},
        }


class _AccessDenied(Exception):
    response = {
        "ResponseMetadata": {"HTTPStatusCode": 403},
        "Error": {"Code": "AccessDenied"},
    }


class FakeS3Client:
    def __init__(self):
        self.objects = {}
        self.upload_args = []

    def upload_file(self, filename, bucket, key, *, ExtraArgs):
        self.upload_args.append(dict(ExtraArgs))
        self.objects[key] = {
            "body": Path(filename).read_bytes(),
            "Metadata": dict(ExtraArgs.get("Metadata", {})),
            "ContentType": ExtraArgs.get("ContentType"),
            "LastModified": datetime.now(UTC),
        }

    def head_object(self, *, Bucket, Key):
        item = self.objects.get(Key)
        if item is None:
            raise _MissingObject()
        return {
            "ContentLength": len(item["body"]),
            "Metadata": dict(item["Metadata"]),
            "ContentType": item["ContentType"],
            "LastModified": item["LastModified"],
        }

    def download_file(self, bucket, key, filename):
        item = self.objects.get(key)
        if item is None:
            raise _MissingObject()
        Path(filename).write_bytes(item["body"])

    def delete_object(self, *, Bucket, Key):
        self.objects.pop(Key, None)

    def list_objects_v2(self, *, Bucket, Prefix, ContinuationToken=None):
        contents = [
            {"Key": key, "LastModified": item["LastModified"]}
            for key, item in self.objects.items()
            if key.startswith(Prefix)
        ]
        return {"Contents": contents, "IsTruncated": False}


def _r2(client):
    return S3CompatibleStorage(
        endpoint_url="https://account.r2.cloudflarestorage.com",
        bucket="clipforge-media",
        access_key_id="test-access-key",
        secret_access_key="test-secret-key",
        client=client,
    )


class StorageTests(unittest.TestCase):
    def test_s3_storage_probe_uploads_verifies_downloads_and_deletes(self):
        client = FakeS3Client()
        storage = _r2(client)
        output = io.StringIO()

        with redirect_stdout(output):
            result = _storage_probe(storage)

        self.assertEqual(result, 0)
        self.assertIn("upload, integrity, download, delete", output.getvalue())
        self.assertEqual(client.objects, {})
        self.assertEqual(len(client.upload_args), 1)

    def test_s3_storage_probe_reports_safe_provider_diagnostics(self):
        class DeniedClient(FakeS3Client):
            def head_object(self, *, Bucket, Key):
                raise _AccessDenied("secret-value-must-not-be-logged")

        output = io.StringIO()
        with redirect_stdout(output):
            result = _storage_probe(_r2(DeniedClient()))

        self.assertEqual(result, 1)
        self.assertIn("upload and metadata verification", output.getvalue())
        self.assertIn("HeadObject", output.getvalue())
        self.assertIn("provider_status=403", output.getvalue())
        self.assertIn("provider_code=AccessDenied", output.getvalue())
        self.assertNotIn("secret-value-must-not-be-logged", output.getvalue())

    def test_local_storage_upload_metadata_and_recovery(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            source = root / "input.bin"
            source.write_bytes(b"media bytes\x00\x01")
            storage = LocalFilesystemStorage(root / "objects")
            uploaded = storage.put_file(
                source,
                "sources/example.mp4",
                content_type="video/mp4",
                metadata={"source-id": "source-1"},
            )
            self.assertEqual(uploaded.size_bytes, len(source.read_bytes()))
            headed = storage.head("sources/example.mp4")
            self.assertIsNotNone(headed)
            self.assertEqual(headed.sha256, uploaded.sha256)
            self.assertEqual(headed.size_bytes, uploaded.size_bytes)
            self.assertEqual(headed.content_type, "video/mp4")
            self.assertEqual(headed.metadata, {"source-id": "source-1"})

            recovered_path = root / "recovered" / "example.mp4"
            recovered = storage.download_file(
                "sources/example.mp4",
                recovered_path,
                expected_sha256=uploaded.sha256,
                expected_size=uploaded.size_bytes,
            )
            self.assertEqual(recovered.sha256, uploaded.sha256)
            self.assertEqual(recovered_path.read_bytes(), source.read_bytes())

    def test_local_storage_rejects_corruption_and_path_traversal(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            source = root / "input.bin"
            source.write_bytes(b"original")
            storage = LocalFilesystemStorage(root / "objects")
            info = storage.put_file(source, "sources/video.mp4")
            storage.path_for_key(info.key).write_bytes(b"changed")
            with self.assertRaises(StorageError):
                storage.download_file(
                    info.key,
                    root / "recovered.mp4",
                    expected_sha256=info.sha256,
                )
            with self.assertRaises(StorageError):
                validate_object_key("../outside.mp4")
            with self.assertRaises(StorageError):
                storage.path_for_key("sources/../../outside.mp4")

    def test_s3_storage_verifies_upload_download_and_private_defaults(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            source = root / "input.mp4"
            source.write_bytes(b"licensed media test bytes")
            client = FakeS3Client()
            storage = _r2(client)
            uploaded = storage.put_file(
                source,
                "sources/asset-1.mp4",
                content_type="video/mp4",
                metadata={"source-id": "asset-1"},
            )
            self.assertEqual(storage.head(uploaded.key), uploaded)
            self.assertNotIn("ACL", client.upload_args[0])
            self.assertEqual(client.upload_args[0]["Metadata"]["sha256"], uploaded.sha256)

            destination = root / "recovered.mp4"
            downloaded = storage.download_file(
                uploaded.key,
                destination,
                expected_sha256=uploaded.sha256,
                expected_size=uploaded.size_bytes,
            )
            self.assertEqual(downloaded.sha256, uploaded.sha256)
            self.assertEqual(destination.read_bytes(), source.read_bytes())

    def test_s3_storage_rejects_changed_payload_and_cleans_partial_download(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            source = root / "input.mp4"
            source.write_bytes(b"original payload")
            client = FakeS3Client()
            storage = _r2(client)
            info = storage.put_file(source, "renders/candidate.mp4", content_type="video/mp4")

            source.write_bytes(b"different payload")
            with self.assertRaises(StorageError):
                storage.put_file(source, "renders/candidate.mp4", content_type="video/mp4")

            client.objects[f"clipforge/{info.key}"]["body"] = b"tampered payload"
            destination = root / "recovered.mp4"
            with self.assertRaises(StorageError):
                storage.download_file(info.key, destination)
            self.assertFalse(destination.exists())
            self.assertFalse(list(root.glob("*.partial")))

    def test_s3_partial_cleanup_only_deletes_stale_partial_objects(self):
        client = FakeS3Client()
        storage = _r2(client)
        now = datetime.now(UTC)
        client.objects["clipforge/tmp/old.partial"] = {
            "body": b"partial",
            "Metadata": {"sha256": "0" * 64},
            "ContentType": "application/octet-stream",
            "LastModified": now - timedelta(days=2),
        }
        client.objects["clipforge/sources/complete.mp4"] = {
            "body": b"complete",
            "Metadata": {"sha256": "1" * 64},
            "ContentType": "video/mp4",
            "LastModified": now - timedelta(days=10),
        }
        self.assertEqual(storage.cleanup_partials(older_than=timedelta(days=1), now=now), 1)
        self.assertNotIn("clipforge/tmp/old.partial", client.objects)
        self.assertIn("clipforge/sources/complete.mp4", client.objects)

    def test_backend_factory_uses_local_by_default_and_r2_only_when_configured(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            default = Settings.from_env({})
            self.assertIsInstance(
                build_media_storage(default, Path(temporary_directory) / "media"),
                LocalFilesystemStorage,
            )
            with self.assertRaises(ConfigurationError):
                Settings.from_env({"CLIPFORGE_MEDIA_STORAGE_BACKEND": "r2"})


if __name__ == "__main__":
    unittest.main()
