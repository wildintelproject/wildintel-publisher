"""Uploading the public images of a Camtrap DP package to a S3-compatible bucket (AWS S3, MinIO or any other).

Not a metadata repository but a preprocessing step: it runs once on the product's own folder, before the user chooses
where to publish, and leaves media.csv pointing at the public URLs, so every repository later treats the images as already
hosted. Keys are made from the content of each file (see domain/objects.py), so equal files are stored once and uploading
again is harmless."""
from __future__ import annotations

import asyncio
import threading
import logging
import tempfile
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Any

from wildintel_publisher.modules.products.domain.ports import PackageMedia
from wildintel_publisher.modules.s3.domain.objects import (
    Connection, Remote, archive_key, content_key, media_manifest, object_url, public_url, resolve_credentials,
)
from wildintel_publisher.modules.s3.domain.ports import ObjectStore, Progress, S3Config, S3Service
from wildintel_publisher.shared.errors import AlreadyPublished, InvalidRequest, InvalidValue
from wildintel_publisher.shared import background

logger = logging.getLogger(__name__)


def _initial_status() -> dict[str, Any]:
    """The status of an upload that has just started.

    ``stage`` is ``downloading``, ``hashing``, ``uploading`` or ``rewriting`` while it runs, then ``done``.

    Returns:
        A new status.

    Examples:
        >>> _initial_status()["status"], _initial_status()["uploaded"]
        ('running', 0)
    """
    return {
        "status": "running", "stage": "", "error": None,
        "downloaded_images": 0, "uploaded": 0, "total": 0, "rewritten": None, "log": [], "dry_run": False,
    }


class S3UseCases(S3Service):
    """The use cases of the S3 image hosting, over its ports: ``S3Service``."""
    def __init__(self, config: S3Config, store: ObjectStore, media: PackageMedia, tasks: dict[str, dict[str, Any]]) -> None:
        """Builds the use cases.

        Args:
            config: The settings and the environment.
            store: The storage.
            media: The images and the media.csv of a package.
            tasks: Where the status of the uploads is kept. It is kept by whoever builds this, so that every instance sees the same
                ones; in memory, so gone on restart.
        """
        self._config, self._store, self._media = config, store, media
        # In memory: one process, gone on restart. Kept by whoever builds this, so that every instance sees the same ones.
        self._tasks = tasks
        self._running: set[threading.Thread] = set()

    def list_remotes(self) -> list[dict]:
        """See ``S3Service.list_remotes``."""
        access, secret = self._config.environment_credentials()
        return [
            {
                "id": r.id, "name": r.name, "kind": r.kind, "endpoint_url": r.endpoint_url, "region": r.region, "bucket": r.bucket,
                "prefix": r.prefix, "public_base_url": r.public_base_url, "verify_ssl": r.verify_ssl,
                "has_access_key": bool(r.access_key or access), "has_secret_key": bool(r.secret_key or secret),
            }
            for r in self._config.remotes()
        ]

    def get_remote(self, remote_id: str) -> Remote:
        """See ``S3Service.get_remote``."""
        for remote in self._config.remotes():
            if remote.id == remote_id:
                return remote
        raise InvalidValue(f"There is no S3 remote {remote_id!r} — add it on the settings page first.")

    def test_connection(
        self, *, remote_id: str | None = None, access_key: str | None = None, secret_key: str | None = None,
        bucket: str | None = None, endpoint_url: str | None = None, region: str | None = None,
        verify_ssl: bool | None = None,
    ) -> dict:
        """See ``S3Service.test_connection``."""
        try:
            remote = self.get_remote(remote_id) if remote_id else None
        except ValueError:
            remote = None  # a remote still being created on the settings page
        access, secret = resolve_credentials(access_key, secret_key, remote, self._config.environment_credentials())
        bucket = bucket or (remote.bucket if remote else None)
        if not bucket:
            raise InvalidValue("Missing S3 bucket name.")
        self._store.check_bucket(Connection(
            bucket=bucket, access_key=access, secret_key=secret,
            endpoint_url=endpoint_url if endpoint_url is not None else (remote.endpoint_url if remote else None),
            region=region if region is not None else (remote.region if remote else None),
            verify_ssl=verify_ssl if verify_ssl is not None else (remote.verify_ssl if remote else True),
        ))
        return {"ok": True}

    def remote_upload_config(self, remote_id: str, kind: str | None = None) -> dict[str, Any]:
        """See ``S3Service.remote_upload_config``."""
        remote = self.get_remote(remote_id)
        if kind is not None and remote.kind != kind:
            raise InvalidValue(
                f"The S3 remote {remote.name!r} holds {remote.kind}, not {kind}: use another, or change its kind on the settings page."
            )
        access, secret = resolve_credentials(None, None, remote, self._config.environment_credentials())
        return {
            "endpoint_url": remote.endpoint_url, "region": remote.region, "bucket": remote.bucket,
            "prefix": remote.prefix, "public_base_url": remote.public_base_url,
            "access_key": access, "secret_key": secret, "verify_ssl": remote.verify_ssl,
        }

    def run_upload(
        self, *, input_dir: Path, dry_run: bool = False, media_dir: Path | None = None,
        endpoint_url: str | None = None, region: str | None = None, bucket: str | None = None,
        prefix: str | None = None, public_base_url: str | None = None,
        access_key: str | None = None, secret_key: str | None = None, verify_ssl: bool | None = None,
        progress: Progress | None = None,
    ) -> dict[str, Any]:
        """See ``S3Service.run_upload``. Equal files are uploaded once; the others are logged as ``duplicate``."""
        def _report(**kwargs: Any) -> None:
            """Tells the caller how the upload goes, if it asked.

            Args:
                **kwargs: What changed in the status.
            """
            if progress is not None:
                progress(kwargs)

        if not bucket:
            raise InvalidValue("Missing S3 bucket name.")
        access, secret = resolve_credentials(access_key, secret_key, None, self._config.environment_credentials())
        prefix = prefix or ""
        retries = self._config.retries()

        # Images are kept and addressed by name, and cameras repeat names. A dry run or a failure leaves the table as it found it.
        table = self._media.distinct_file_names(input_dir)
        done = False
        try:
            result = self._upload(
                input_dir=input_dir, dry_run=dry_run, media_dir=media_dir, endpoint_url=endpoint_url, region=region, bucket=bucket,
                prefix=prefix, public_base_url=public_base_url, access=access, secret=secret, verify_ssl=verify_ssl, retries=retries,
                report=_report,
            )
            done = True
            return result
        finally:
            # A dry run, or an upload that did not end, leaves the table as it found it.
            if (dry_run or not done) and table is not None:
                self._media.restore_table(input_dir, table)

    def _upload(
        self, *, input_dir: Path, dry_run: bool, media_dir: Path | None, endpoint_url: str | None, region: str | None, bucket: str,
        prefix: str, public_base_url: str | None, access: str, secret: str, verify_ssl: bool | None, retries: Any,
        report: Callable[..., None],
    ) -> dict[str, Any]:
        """The upload of ``run_upload``, once the names of the package are distinct."""
        _report = report
        # Before the download: once the addresses are changed, where each image came from is not in media.csv any more.
        rows = self._media.public_rows(input_dir)

        _report(stage="downloading")
        failures = [
            {"file": name, "key": reason, "action": "failed"}
            for name, reason in self._media.download_public(
                input_dir, source_dir=media_dir or input_dir, retry_attempts=retries.attempts,
                retry_wait_seconds=retries.wait_seconds, workers=retries.download_workers,
            )
        ]
        _report(log=list(failures))

        files = self._media.downloaded(input_dir)
        if not files:
            detail = f" First failure: {failures[0]['file']} — {failures[0]['key']}" if failures else " (no public row in media.csv)"
            raise InvalidValue(f"No public image could be fetched, so there's nothing to upload.{detail}")
        _report(stage="hashing", total=len(files))
        content_hashes = {path.name: self._media.content_hash(path) for path in files}

        uploaded = 0
        # One entry per file ("uploaded", "would-upload" or "duplicate"), reported whole each time, so that the status
        # polled always carries the full list.
        log: list[dict[str, str]] = list(failures)
        _report(stage="uploading", uploaded=0, total=len(set(content_hashes.values())), log=list(log))
        upload = None if dry_run else self._store.uploader(
            Connection(
                bucket=bucket, access_key=access, secret_key=secret, endpoint_url=endpoint_url, region=region,
                verify_ssl=True if verify_ssl is None else verify_ssl,
            ),
            retries,
        )
        done: set[str] = set()
        for path in files:
            content_hash = content_hashes[path.name]
            key = content_key(content_hash, prefix)
            if content_hash in done:
                log.append({"file": path.name, "key": key, "action": "duplicate"})
                _report(log=list(log))
                continue
            if upload is not None:
                upload(path, key)
                uploaded += 1
            done.add(content_hash)
            log.append({"file": path.name, "key": key, "action": "would-upload" if dry_run else "uploaded"})
            _report(uploaded=uploaded, log=list(log))

        def address_of(content_hash: str) -> str:
            """Where an image with this content is read from.

            Args:
                content_hash: Its SHA-1.

            Returns:
                Its public address.
            """
            return public_url(
                content_hash, bucket=bucket, prefix=prefix, endpoint_url=endpoint_url, region=region, public_base_url=public_base_url,
            )

        rewritten = 0
        # A dry run uploads nothing, so the package is not pointed at addresses where there is nothing, and no record is kept.
        if not dry_run:
            _report(stage="rewriting")
            rewritten = self._media.point_to(input_dir, content_hashes, address_of)
            self._media.write_manifest(input_dir, media_manifest(
                rows, sha1=content_hashes, sha256={path.name: self._media.sha256(path) for path in files},
                urls={name: address_of(content_hash) for name, content_hash in content_hashes.items()},
                actions={e["file"]: e["action"] for e in log if e["action"] != "failed"},
                failures={e["file"]: e["key"] for e in failures}, created=datetime.now(timezone.utc).isoformat(timespec="seconds"),
            ))
        return {"downloaded_images": len(files), "uploaded": uploaded, "rewritten": rewritten}

    def publish_archive(
        self, *, input_dir: Path, dry_run: bool = False,
        endpoint_url: str | None = None, region: str | None = None, bucket: str | None = None,
        prefix: str | None = None, public_base_url: str | None = None,
        access_key: str | None = None, secret_key: str | None = None, verify_ssl: bool | None = None,
    ) -> dict[str, Any]:
        """See ``S3Service.publish_archive``. The zip is built apart, so the package is left as it is."""
        if not bucket:
            raise InvalidValue("Missing S3 bucket name.")
        access, secret = resolve_credentials(access_key, secret_key, None, self._config.environment_credentials())
        with tempfile.TemporaryDirectory(prefix="camtrapdp-archive-") as work:
            built = self._media.build_remote_zip(input_dir, Path(work))
            if built["errors"]:
                shown = "\n".join(f"- {message}" for message in built["errors"][:5])
                raise InvalidValue(f"The archive would be refused or emptied by GBIF, so it is not hosted:\n{shown}")
            name, version = built["name"], built["version"]
            if not name or not version:
                raise InvalidValue("datapackage.json needs a name and a version: they are the folder of the archive in the bucket.")
            zip_path = Path(built["zip"])
            key = archive_key(prefix or "", str(name), str(version), zip_path.name)
            url = object_url(key, bucket=bucket, endpoint_url=endpoint_url, region=region, public_base_url=public_base_url)
            connection = Connection(
                bucket=bucket, access_key=access, secret_key=secret, endpoint_url=endpoint_url, region=region,
                verify_ssl=True if verify_ssl is None else verify_ssl,
            )
            already_there = self._store.exists(connection, key)
            if already_there and not dry_run:
                raise AlreadyPublished(
                    f"{url} is already there. A version is never overwritten, as GBIF has it registered: bump the version "
                    "of datapackage.json to publish another."
                )
            if not dry_run:
                self._store.uploader(connection, self._config.retries())(zip_path, key)
        return {
            "url": url, "bucket": bucket, "key": key, "name": str(name), "version": str(version),
            "uploaded": not dry_run, "already_there": already_there, "warnings": built["warnings"],
        }

    async def _run(self, task_id: str, *, input_dir: Path, media_dir: Path | None, config: dict[str, Any]) -> None:
        """Runs an upload in a thread and leaves how it ends in its status; it raises nothing.

        Args:
            task_id: The task.
            input_dir: As in ``run_upload``.
            media_dir: As in ``run_upload``.
            config: The other arguments of ``run_upload``.
        """
        status = self._tasks[task_id]
        status["dry_run"] = bool(config.get("dry_run"))
        try:
            result = await asyncio.to_thread(
                self.run_upload, input_dir=input_dir, media_dir=media_dir, progress=status.update, **config,
            )
        except Exception as exc:
            logger.warning("S3 image upload failed: %s", exc, exc_info=logging.getLogger().isEnabledFor(logging.DEBUG))
            status["status"] = "error"
            status["error"] = str(exc)
            return
        status.update(result)
        status["status"] = "done"
        status["stage"] = "done"

    def start_upload(self, *, input_dir: Path, media_dir: Path | None = None, config: dict[str, Any]) -> str:
        """See ``S3Service.start_upload``."""
        if not self._media.has_media_table(input_dir):
            raise InvalidRequest(f"{input_dir} has no media.csv — nothing to upload.")
        task_id = uuid.uuid4().hex
        self._tasks[task_id] = _initial_status()
        coroutine = self._run(task_id, input_dir=input_dir, media_dir=media_dir, config=config)
        try:
            background.start(coroutine, self._running)
        except BaseException:
            # Not started: not left as a task that runs for ever.
            coroutine.close()
            del self._tasks[task_id]
            raise
        return task_id

    def upload_status(self, task_id: str) -> dict[str, Any] | None:
        """See ``S3Service.upload_status``."""
        return self._tasks.get(task_id)
