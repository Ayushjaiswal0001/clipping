"""ClipForge CLI for safe setup, campaigns, media processing and operations."""

from __future__ import annotations

import argparse
import json
import logging
import os
import shutil
import sys
import tempfile
import unicodedata
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path

from clipforge import __version__
from clipforge.campaigns.base import AdapterStatus
from clipforge.campaigns.discovery import _upsert_campaigns, discover_and_store
from clipforge.campaigns.evidence import store_campaign_details
from clipforge.campaigns.monitoring import monitor_campaign_expiry
from clipforge.campaigns.registry import default_registry
from clipforge.campaigns.scoring import rank_campaigns
from clipforge.config import ConfigurationError, Settings
from clipforge.db import Database, DatabaseError
from clipforge.editorial import record_candidate_review
from clipforge.intelligence import detect_scenes, generate_clip_candidates
from clipforge.ledger import revenue_report
from clipforge.logging import configure_logging
from clipforge.oauth import MetaOAuth, OAuthConfig, OAuthError, TokenVault
from clipforge.oauth_callback import LocalOAuthCallbackServer
from clipforge.operations import (
    PermanentJobError,
    analytics_summary,
    cleanup_partial_artifacts,
    enqueue_job,
    execute_next_job,
    operations_report,
    quota_usage_report,
    recover_stale_jobs,
)
from clipforge.rendering import render_candidate, validate_render
from clipforge.sources import get_source, ingest_local_video
from clipforge.storage import S3CompatibleStorage, StorageError, build_media_storage
from clipforge.submissions import prepare_campaign_submission
from clipforge.transcription import transcribe_source

logger = logging.getLogger(__name__)


def _terminal_safe_text(value: str) -> str:
    """Make untrusted text inert in terminal output, including bidi controls."""
    safe: list[str] = []
    for character in value:
        category = unicodedata.category(character)
        if category in {"Cc", "Cf"}:
            codepoint = ord(character)
            escape = f"\\x{codepoint:02x}" if codepoint <= 0xFF else f"\\u{codepoint:04x}"
            safe.append(escape)
        else:
            safe.append(character)
    encoding = getattr(sys.stdout, "encoding", None) or "utf-8"
    return "".join(safe).encode(encoding, errors="backslashreplace").decode(encoding)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="clipforge", description="ClipForge Engine")
    parser.add_argument("--version", action="version", version=f"ClipForge {__version__}")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("setup", help="initialize the local or configured database")
    commands.add_parser("doctor", help="check runtime tools and database configuration")

    config = commands.add_parser("config", help="inspect runtime configuration")
    config_commands = config.add_subparsers(dest="config_command", required=True)
    config_commands.add_parser("check", help="validate environment configuration")
    commands.add_parser("health", help="check database health and migration state")

    database = commands.add_parser("db", help="database setup and health checks")
    database_commands = database.add_subparsers(dest="db_command", required=True)
    database_commands.add_parser("migrate", help="apply pending SQL migrations")
    database_commands.add_parser("status", help="show database mode and migrations")
    database_commands.add_parser("probe", help="write and read back a durable DB marker")

    storage = commands.add_parser("storage", help="verify configured remote object storage")
    storage_commands = storage.add_subparsers(dest="storage_command", required=True)
    storage_commands.add_parser(
        "probe", help="upload, verify, download and delete one temporary object"
    )

    discovery = commands.add_parser("discover", help="discover public campaign cards")
    discovery.add_argument("--platform", default="instagram", choices=("instagram",))
    discovery.add_argument("--adapter", default="content-rewards", choices=("content-rewards",))
    discovery.add_argument("--dry-run", action="store_true")

    campaigns = commands.add_parser("campaigns", help="inspect campaign evidence and status")
    campaign_commands = campaigns.add_subparsers(dest="campaign_command", required=True)
    campaign_discover = campaign_commands.add_parser(
        "discover", help="discover public campaign cards"
    )
    campaign_discover.add_argument("--dry-run", action="store_true")
    campaign_discover.add_argument("--platform", default="instagram", choices=("instagram",))
    campaign_commands.add_parser("rank", help="rank only campaigns with complete scores")
    refresh = campaign_commands.add_parser("refresh", help="fetch public details and terms")
    refresh.add_argument("--dry-run", action="store_true")
    inspect = campaign_commands.add_parser(
        "inspect", help="show stored evidence and missing fields"
    )
    inspect.add_argument("campaign_id")
    campaign_commands.add_parser("monitor", help="refresh expiry state from verified deadlines")

    sources = commands.add_parser("sources", help="ingest and inspect rights-aware media sources")
    source_commands = sources.add_subparsers(dest="source_command", required=True)
    source_add = source_commands.add_parser("add", help="copy a local video into ClipForge storage")
    source_add.add_argument("path", type=Path)
    source_add.add_argument("--rights-confirmed", action="store_true")
    source_add.add_argument("--evidence", default=None)
    source_add.add_argument(
        "--source-kind",
        choices=("USER_PROVIDED", "AUTHORIZED_URL"),
        default="USER_PROVIDED",
    )
    source_add.add_argument("--max-duration-seconds", type=float, default=3600)
    source_inspect = source_commands.add_parser("inspect", help="show rights and media metadata")
    source_inspect.add_argument("source_id")

    process = commands.add_parser("process", help="transcribe an ingested source on CPU")
    process.add_argument("source_id")
    process.add_argument("--model", default="small")
    process.add_argument("--cpu-threads", type=int, default=4)

    scenes = commands.add_parser("scenes", help="run FFmpeg scene detection")
    scene_commands = scenes.add_subparsers(dest="scene_command", required=True)
    scene_detect = scene_commands.add_parser("detect")
    scene_detect.add_argument("source_id")
    scene_detect.add_argument("--threshold", type=float, default=0.35)

    clips = commands.add_parser("clips", help="generate and inspect ranked clip candidates")
    clip_commands = clips.add_subparsers(dest="clip_command", required=True)
    clip_generate = clip_commands.add_parser("generate")
    clip_generate.add_argument("source_id")
    clip_generate.add_argument("--minimum-seconds", type=float, default=15)
    clip_generate.add_argument("--maximum-seconds", type=float, default=60)
    clip_list = clip_commands.add_parser("list")
    clip_list.add_argument("--source-id", default=None)
    clip_review = clip_commands.add_parser(
        "review", help="record an explicit editorial approval or rejection"
    )
    clip_review.add_argument("candidate_id")
    clip_review.add_argument("--decision", choices=("approve", "reject"), required=True)
    clip_review.add_argument("--actor", required=True)
    clip_review.add_argument("--evidence", required=True)

    render = commands.add_parser("render", help="render a reviewed clip candidate")
    render.add_argument("candidate_id")
    render.add_argument("--output-dir", type=Path, default=Path("media/renders"))

    validate = commands.add_parser("validate", help="validate rendered MP4 properties")
    validate.add_argument("path", type=Path)

    publish = commands.add_parser("publish", help="publish through the official Meta API")
    publish.add_argument("--dry-run", action="store_true", default=True)
    publish.add_argument("--execute", action="store_true", help="request a real API publish")
    publish.add_argument("--account-id", default="")
    publish.add_argument("--campaign-id", default="")
    publish.add_argument("--candidate-id", default="")
    publish.add_argument("--asset-id", default="")
    publish.add_argument("--credential-id", default="")
    publish.add_argument("--media-url", default="")
    publish.add_argument("--caption", default="")

    instagram = commands.add_parser("instagram", help="manage owner-authorized Instagram access")
    instagram_commands = instagram.add_subparsers(dest="instagram_command", required=True)
    authorize = instagram_commands.add_parser(
        "authorize",
        aliases=("auth",),
        help="complete official Instagram OAuth through a local callback",
    )
    authorize.add_argument("--timeout-seconds", type=int, default=300)

    submissions = commands.add_parser("submissions", help="prepare and monitor manual submissions")
    submission_commands = submissions.add_subparsers(dest="submission_command", required=True)
    submission_prepare = submission_commands.add_parser("prepare")
    submission_prepare.add_argument("--campaign-id", required=True)
    submission_prepare.add_argument("--post-id", required=True)
    submission_commands.add_parser("monitor")
    submission_commands.add_parser("inspect")

    commands.add_parser("analytics", help="show verified metric snapshots")
    commands.add_parser("revenue", help="show evidence-backed reward ledger totals")

    jobs = commands.add_parser("jobs", help="inspect or recover persistent jobs")
    job_commands = jobs.add_subparsers(dest="job_command", required=True)
    job_commands.add_parser("list")
    enqueue_transcription = job_commands.add_parser(
        "enqueue-transcription", help="queue one idempotent CPU transcription job"
    )
    enqueue_transcription.add_argument("source_id")
    job_commands.add_parser("work", help="execute one due allowlisted job")
    job_commands.add_parser("recover")

    commands.add_parser("usage", help="show quotas, measured usage and storage")
    cleanup = commands.add_parser("cleanup", help="remove aged partial files from media storage")
    cleanup.add_argument("--root", type=Path, default=None)
    cleanup.add_argument("--older-than-days", type=float, default=7)
    commands.add_parser("report", help="show a concise operational report")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        settings = Settings.from_env()
        configure_logging(settings.log_level)
        if args.command == "config" and args.config_command == "check":
            mode = "remote Turso" if settings.uses_remote_database else "local SQLite"
            print(
                f"Configuration valid; database mode: {mode}; "
                f"publishing={settings.publishing_enabled}; automation defaults are disabled"
            )
            return 0

        database = Database(settings)
        media_root = settings.database_path.parent / "media"
        media_storage = build_media_storage(settings, media_root)
        if args.command == "storage" and args.storage_command == "probe":
            return _storage_probe(media_storage)
        if args.command == "setup":
            applied = database.migrate()
            media_root.mkdir(parents=True, exist_ok=True)
            print(
                "Setup complete; migrations: "
                + (", ".join(applied) if applied else "already current")
            )
            print("Global publishing kill switch is active by default.")
            return 0

        if (
            args.command == "campaigns" and args.campaign_command == "discover"
        ) or args.command == "discover":
            if not args.dry_run:
                database.migrate()
            platform = getattr(args, "platform", "instagram")
            result, stored = discover_and_store(
                default_registry(),
                database,
                adapter_name=getattr(args, "adapter", "content-rewards"),
                publishing_platform=platform,
                dry_run=args.dry_run,
            )
            if result.status is not AdapterStatus.OK or result.value is None:
                logger.error("Campaign discovery %s: %s", result.status.value, result.message)
                return 1
            mode = "dry run; no database writes" if args.dry_run else f"stored {stored} records"
            print(f"{result.message} Platform filter: {platform}. Result: {mode}.")
            for campaign in result.value:
                rate = f"; listing rate={campaign.reward_rate:g}/1K" if campaign.reward_rate else ""
                print(
                    f"- {_terminal_safe_text(campaign.name)}{rate} "
                    "(eligibility UNKNOWN; score UNRANKED)"
                )
            return 0

        if args.command == "db" and args.db_command == "migrate":
            applied = database.migrate()
            print(
                "Applied migrations: " + ", ".join(applied)
                if applied
                else "Database schema is up to date"
            )
            return 0
        if args.command == "db" and args.db_command == "status":
            versions = database.applied_migrations()
            mode = "remote Turso" if settings.uses_remote_database else "local SQLite"
            print(
                f"Database mode: {mode}\nSchema: "
                + (", ".join(versions) if versions else "not initialized")
            )
            return 0
        if args.command == "db" and args.db_command == "probe":
            return _db_probe(database, settings)
        if args.command == "health":
            return _health(database)
        if args.command == "doctor":
            return _doctor(database, settings)

        database.migrate()
        if args.command == "campaigns":
            if args.campaign_command == "rank":
                return _campaign_rank(database)
            if args.campaign_command == "refresh":
                return _campaign_refresh(database, dry_run=args.dry_run)
            if args.campaign_command == "inspect":
                return _campaign_inspect(database, args.campaign_id)
            if args.campaign_command == "monitor":
                results = monitor_campaign_expiry(database)
                print(
                    json.dumps(
                        [
                            item.__dict__
                            if hasattr(item, "__dict__")
                            else {
                                "campaign_id": item.campaign_id,
                                "expiry_status": item.expiry_status,
                                "lifecycle_status": item.lifecycle_status,
                            }
                            for item in results
                        ],
                        indent=2,
                    )
                )
                return 0
        if args.command == "sources":
            if args.source_command == "add":
                return _source_add(database, settings, args, media_storage)
            source = get_source(
                database,
                args.source_id,
                storage=media_storage,
                storage_root=media_root,
            )
            print(
                json.dumps(
                    {
                        "source_id": source.source_id,
                        "sha256": source.sha256,
                        "original_name": source.original_name,
                        "storage_path": str(source.storage_path),
                        "duration_seconds": source.duration_seconds,
                        "resolution": f"{source.width}x{source.height}",
                        "has_audio": source.has_audio,
                        "authorization_status": source.authorization_status,
                        "authorization_evidence": source.authorization_evidence,
                        "publishing_ready": source.publishing_ready,
                    },
                    indent=2,
                )
            )
            return 0
        if args.command == "process":
            result = transcribe_source(
                database,
                args.source_id,
                model_name=args.model,
                cpu_threads=args.cpu_threads,
                model_cache=settings.database_path.parent / "models",
                storage=media_storage,
                storage_root=media_root,
            )
            print(
                f"Transcript {result.transcript_id}: {len(result.segments)} segment(s), "
                f"language={result.language or 'unknown'}, model={result.model_name}"
            )
            return 0
        if args.command == "scenes":
            intervals = detect_scenes(
                database,
                args.source_id,
                threshold=args.threshold,
                storage=media_storage,
                storage_root=media_root,
            )
            print(f"Detected {len(intervals)} scene interval(s).")
            for start, end in intervals:
                print(f"- {start:.3f}–{end:.3f}s")
            return 0
        if args.command == "clips":
            if args.clip_command == "generate":
                candidates = generate_clip_candidates(
                    database,
                    args.source_id,
                    minimum_duration=args.minimum_seconds,
                    maximum_duration=args.maximum_seconds,
                    storage=media_storage,
                    storage_root=media_root,
                )
                for candidate in candidates:
                    print(
                        f"{candidate.candidate_id}: {candidate.score} {candidate.quality_status}; "
                        f"{candidate.start_seconds:.2f}–{candidate.end_seconds:.2f}s"
                    )
                return 0
            if args.clip_command == "review":
                decision = "APPROVED" if args.decision == "approve" else "REJECTED"
                review_id = record_candidate_review(
                    database,
                    args.candidate_id,
                    decision=decision,
                    actor=args.actor,
                    evidence=args.evidence,
                )
                print(
                    f"Editorial review {review_id}: candidate={args.candidate_id}, "
                    f"decision={decision}"
                )
                return 0
            return _clip_list(database, args.source_id)
        if args.command == "render":
            output_root = args.output_dir
            if not output_root.is_absolute():
                output_root = settings.database_path.parent / output_root
            result = render_candidate(
                database,
                args.candidate_id,
                output_root=output_root,
                storage=media_storage,
                storage_root=media_root,
            )
            print(
                f"Rendered {result.output_path}; validated={result.validation.valid}; "
                f"publishing_ready={result.publishing_ready}"
            )
            return 0 if result.validation.valid else 1
        if args.command == "validate":
            validation = validate_render(args.path)
            print(
                json.dumps(
                    {
                        "valid": validation.valid,
                        "errors": validation.errors,
                        "duration_seconds": validation.duration_seconds,
                        "resolution": f"{validation.width}x{validation.height}",
                        "video_codec": validation.video_codec,
                        "audio_codec": validation.audio_codec,
                        "fps": validation.frame_rate,
                        "mean_volume_db": validation.mean_volume_db,
                        "black_frame_seconds": validation.black_frame_seconds,
                    },
                    indent=2,
                )
            )
            return 0 if validation.valid else 1
        if args.command == "publish":
            if args.execute:
                print(
                    "Real publishing remains disabled until the global kill switch, "
                    "Meta authorization, credentials and approvals are configured."
                )
                return 2
            print("Dry run only; no Instagram API request was sent. Publishing remains disabled.")
            return 0
        if args.command == "instagram" and args.instagram_command in {"authorize", "auth"}:
            return _instagram_authorize(database, settings, timeout_seconds=args.timeout_seconds)
        if args.command == "submissions":
            return _submission_command(database, args)
        if args.command == "analytics":
            print(json.dumps(analytics_summary(database), indent=2))
            return 0
        if args.command == "revenue":
            return _revenue(database)
        if args.command == "jobs":
            return _jobs(database, args, settings, media_storage)
        if args.command == "usage":
            report = operations_report(
                database, storage_root=settings.database_path.parent / "media"
            )
            payload = {
                "queued_jobs": report.queued_jobs,
                "running_jobs": report.running_jobs,
                "retry_jobs": report.retry_jobs,
                "dead_letter_jobs": report.dead_letter_jobs,
                "urgent_submissions": report.urgent_submissions,
                "unacknowledged_alerts": report.unacknowledged_alerts,
                "storage_bytes": report.storage_bytes,
                "quotas": quota_usage_report(database),
            }
            print(json.dumps(payload, indent=2))
            return 0
        if args.command == "cleanup":
            if args.older_than_days < 1 / 24 or args.older_than_days > 3650:
                raise ValueError("--older-than-days must be between 1 hour and 10 years")
            root = args.root or settings.database_path.parent / "media"
            result = cleanup_partial_artifacts(
                root, older_than=timedelta(days=args.older_than_days)
            )
            if media_storage.backend != "local":
                result["removed_remote_objects"] = media_storage.cleanup_partials(
                    older_than=timedelta(days=args.older_than_days)
                )
            print(json.dumps({"storage_root": str(root), **result}, indent=2))
            return 0
        if args.command == "report":
            return _report(database, settings)
    except (ConfigurationError, DatabaseError) as exc:
        logger.error("%s", exc)
        return 2
    except OAuthError as exc:
        logger.error("%s", exc)
        return 2
    except Exception as exc:
        logger.error("Command failed (%s): %s", type(exc).__name__, exc)
        return 1
    return 2


def _instagram_authorize(
    database: Database,
    settings: Settings,
    *,
    timeout_seconds: int,
) -> int:
    if not 1 <= timeout_seconds <= 600:
        raise ValueError("--timeout-seconds must be between 1 and 600")
    if os.environ.get("GITHUB_ACTIONS", "").lower() == "true":
        raise OAuthError("Interactive Instagram authorization is disabled in GitHub Actions")
    client_id = os.environ.get("CLIPFORGE_META_APP_ID", "")
    client_secret = os.environ.get("CLIPFORGE_META_APP_SECRET", "")
    redirect_uri = os.environ.get(
        "CLIPFORGE_META_REDIRECT_URI",
        "http://127.0.0.1:8765/instagram/callback",
    )
    if not client_id or not client_secret:
        raise OAuthError("CLIPFORGE_META_APP_ID and CLIPFORGE_META_APP_SECRET are required")
    oauth = MetaOAuth(
        database,
        OAuthConfig(
            client_id=client_id,
            client_secret=client_secret,
            redirect_uri=redirect_uri,
            target_username=settings.instagram_target_username,
        ),
    )
    vault = TokenVault.from_env()
    callback = LocalOAuthCallbackServer(
        oauth,
        vault,
        redirect_uri,
        timeout_seconds=timeout_seconds,
    )
    authorization_url, _ = oauth.build_authorization_url()
    print("Open this official Instagram authorization URL manually in your browser:")
    print(authorization_url)
    print("Waiting on 127.0.0.1; no publishing or campaign submission will occur.")
    completion = callback.serve()
    print(
        f"Instagram account @{completion.username} verified; encrypted credential "
        "stored locally. Publishing remains disabled."
    )
    return 0


def _db_probe(database: Database, settings: Settings) -> int:
    database.migrate()
    key = "clipforge_database_probe"
    marker = {"run_id": str(uuid.uuid4()), "at": datetime.now(UTC).isoformat(timespec="seconds")}
    connection = database.connect()
    try:
        connection.execute(
            "INSERT INTO system_settings (key, value_json) VALUES (?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value_json = excluded.value_json, "
            "updated_at = CURRENT_TIMESTAMP",
            (key, json.dumps(marker)),
        )
        connection.commit()
    finally:
        connection.close()
    verify = database.connect()
    try:
        row = verify.execute(
            "SELECT value_json FROM system_settings WHERE key = ?", (key,)
        ).fetchone()
    finally:
        verify.close()
    if row is None or json.loads(row[0]) != marker:
        print("Database read-after-write probe failed")
        return 1
    mode = "remote Turso" if settings.uses_remote_database else "local SQLite"
    print(f"Database durable marker read back across connections: PASS ({mode})")
    return 0


def _storage_probe(media_storage) -> int:
    if not isinstance(media_storage, S3CompatibleStorage):
        print("Live object storage probe requires the configured S3-compatible backend")
        return 1

    probe_id = uuid.uuid4().hex
    key = f"probes/{probe_id}.bin"
    marker_name = "clipforge-probe-id"
    payload = b"ClipForge private object storage probe v1\n" + probe_id.encode("ascii")
    stage = "upload and metadata verification"
    with tempfile.TemporaryDirectory(prefix="clipforge-storage-probe-") as directory:
        root = Path(directory)
        source = root / "probe.bin"
        destination = root / "downloaded.bin"
        source.write_bytes(payload)
        try:
            stored = media_storage.put_file(
                source,
                key,
                content_type="application/octet-stream",
                metadata={marker_name: probe_id},
            )
            if stored.size_bytes != len(payload) or stored.metadata.get(marker_name) != probe_id:
                raise StorageError("Uploaded object metadata did not match the probe")
            stage = "download and integrity verification"
            downloaded = media_storage.download_file(
                key,
                destination,
                expected_sha256=stored.sha256,
                expected_size=len(payload),
            )
            if downloaded.sha256 != stored.sha256 or destination.read_bytes() != payload:
                raise StorageError("Downloaded probe did not match the uploaded bytes")
            stage = "delete and absence verification"
            media_storage.delete(key)
            if media_storage.head(key) is not None:
                raise StorageError("Deleted probe object remained visible")
        except Exception as exc:
            try:
                existing = media_storage.head(key)
                if existing is not None and existing.metadata.get(marker_name) == probe_id:
                    media_storage.delete(key)
            except Exception:
                pass
            detail = str(exc) if isinstance(exc, StorageError) else type(exc).__name__
            response = getattr(getattr(exc, "__cause__", None), "response", None)
            if isinstance(response, dict):
                status = response.get("ResponseMetadata", {}).get("HTTPStatusCode")
                provider_code = response.get("Error", {}).get("Code")
                if isinstance(status, int):
                    detail += f"; provider_status={status}"
                if isinstance(provider_code, str) and len(provider_code) <= 64:
                    detail += f"; provider_code={provider_code}"
            print(f"Live object storage probe failed during {stage}: {detail}")
            return 1

    print(
        "S3-compatible object probe passed: upload, integrity, download, delete, and absence check"
    )
    return 0


def _health(database: Database) -> int:
    if not database.check_connection():
        print("Database health check failed")
        return 1
    versions = database.applied_migrations()
    if not versions:
        print("Database reachable; schema not initialized. Run `clipforge setup`.")
        return 1
    print(f"Database healthy; {len(versions)} migration(s) applied")
    return 0


def _doctor(database: Database, settings: Settings) -> int:
    tools = {name: shutil.which(name) is not None for name in ("ffmpeg", "ffprobe")}
    report = {
        "python": sys.version.split()[0],
        "database_mode": "remote Turso" if settings.uses_remote_database else "local SQLite",
        "database_reachable": database.check_connection(),
        "publishing_enabled": settings.publishing_enabled,
        "target_instagram": "@" + settings.instagram_target_username,
        "global_kill_switch": "active unless explicitly disabled in the database",
        "tools": tools,
    }
    print(json.dumps(report, indent=2))
    return 0 if report["database_reachable"] and all(tools.values()) else 1


def _campaign_rank(database: Database) -> int:
    connection = database.connect()
    try:
        rows = connection.execute(
            "SELECT id, external_campaign_id, name, profitability_score, eligibility_status "
            "FROM campaigns"
        ).fetchall()
    finally:
        connection.close()
    ranked = rank_campaigns((row[0], row[3]) for row in rows)
    by_id = {row[0]: row for row in rows}
    if not ranked:
        print("No campaigns are stored yet. Run `clipforge discover` first.")
        return 0
    for item in ranked:
        row = by_id[item.campaign_id]
        score_text = f"rank #{item.rank}; score={item.score:g}" if item.rank else "UNRANKED"
        print(f"{score_text}; eligibility={row[4]}; {_terminal_safe_text(row[2])} [{row[1]}]")
    return 0


def _campaign_refresh(database: Database, *, dry_run: bool) -> int:
    adapter = default_registry().get("content-rewards")
    connection = database.connect()
    try:
        campaigns = connection.execute(
            "SELECT id, external_campaign_id, campaign_url FROM campaigns "
            "WHERE platform = 'content-rewards'"
        ).fetchall()
    finally:
        connection.close()
    if not campaigns:
        result = adapter.discover_campaigns(platform="instagram")
        if result.status is not AdapterStatus.OK or result.value is None:
            print(f"Discovery failed: {result.status.value}: {result.message}")
            return 1
        if not dry_run:
            _upsert_campaigns(database, result.value, adapter_name="content-rewards")
            connection = database.connect()
            try:
                campaigns = connection.execute(
                    "SELECT id, external_campaign_id, campaign_url FROM campaigns "
                    "WHERE platform = 'content-rewards'"
                ).fetchall()
            finally:
                connection.close()
        else:
            campaigns = [(None, item.external_campaign_id, item.url) for item in result.value]
    failures = 0
    for campaign_id, external_id, url in campaigns:
        detail = adapter.get_campaign_details(external_id)
        if detail.status is not AdapterStatus.OK or detail.value is None:
            failures += 1
            print(f"{external_id}: {detail.status.value}; {detail.message}")
            continue
        details = detail.value
        if not dry_run and campaign_id:
            store_campaign_details(database, campaign_id, details, evidence_url=url or details.url)
        eligibility = "UNKNOWN" if dry_run else _read_eligibility(database, campaign_id)
        missing = ", ".join(details.missing_fields) or "none"
        print(f"{details.name}: {eligibility}; missing={missing}")
    print("Public campaign detail reads finished; no campaign was joined or submitted.")
    return 1 if failures else 0


def _campaign_inspect(database: Database, campaign_id: str) -> int:
    connection = database.connect()
    try:
        campaign = connection.execute(
            "SELECT id, external_campaign_id, name, eligibility_status, profitability_score, "
            "expiry_status, lifecycle_status, campaign_url FROM campaigns WHERE id = ? "
            "OR external_campaign_id = ?",
            (campaign_id, campaign_id),
        ).fetchone()
        if campaign is None:
            print("Campaign was not found")
            return 1
        evidence = connection.execute(
            "SELECT fact_key, status, value_json, evidence_url, observed_at, notes "
            "FROM campaign_evidence WHERE campaign_id = ? ORDER BY fact_key",
            (campaign[0],),
        ).fetchall()
    finally:
        connection.close()
    print(
        json.dumps(
            {
                "campaign_id": campaign[0],
                "external_campaign_id": campaign[1],
                "name": campaign[2],
                "eligibility": campaign[3],
                "profitability_score": campaign[4],
                "expiry": campaign[5],
                "lifecycle": campaign[6],
                "url": campaign[7],
                "evidence": [
                    {
                        "key": row[0],
                        "status": row[1],
                        "value": json.loads(row[2]) if row[2] else None,
                        "url": row[3],
                        "observed_at": row[4],
                        "notes": row[5],
                    }
                    for row in evidence
                ],
            },
            indent=2,
        )
    )
    return 0


def _read_eligibility(database: Database, campaign_id: str) -> str:
    connection = database.connect()
    try:
        return connection.execute(
            "SELECT eligibility_status FROM campaigns WHERE id = ?", (campaign_id,)
        ).fetchone()[0]
    finally:
        connection.close()


def _source_add(database: Database, settings: Settings, args: argparse.Namespace, storage) -> int:
    authorized = bool(args.rights_confirmed and args.evidence)
    asset = ingest_local_video(
        database,
        args.path,
        storage_root=settings.database_path.parent / "media",
        max_duration_seconds=args.max_duration_seconds,
        authorization_status="AUTHORIZED" if authorized else "PENDING",
        authorization_evidence=args.evidence,
        rights_confirmed=authorized,
        source_kind=args.source_kind,
        storage=storage,
    )
    print(
        f"Source {asset.source_id} ingested; rights={asset.authorization_status}; "
        f"publishing_ready={asset.publishing_ready}; source_kind={asset.source_kind}; "
        f"sha256={asset.sha256}"
    )
    return 0


def _clip_list(database: Database, source_id: str | None) -> int:
    connection = database.connect()
    try:
        if source_id:
            rows = connection.execute(
                "SELECT id, start_seconds, end_seconds, score, quality_status, "
                "transcript_text FROM clip_candidates WHERE source_id = ? ORDER BY score DESC",
                (source_id,),
            ).fetchall()
        else:
            rows = connection.execute(
                "SELECT id, start_seconds, end_seconds, score, quality_status, "
                "transcript_text FROM clip_candidates ORDER BY score DESC"
            ).fetchall()
    finally:
        connection.close()
    for row in rows:
        print(
            f"{row[0]}: score={row[3] if row[3] is not None else 'UNKNOWN'} "
            f"{row[4]}; {row[1]:.2f}–{row[2]:.2f}s; {row[5][:100]}"
        )
    return 0


def _submission_command(database: Database, args: argparse.Namespace) -> int:
    if args.submission_command == "prepare":
        result = prepare_campaign_submission(
            database, campaign_id=args.campaign_id, post_id=args.post_id
        )
        print(
            f"Prepared manual Content Rewards reminder {result.submission_id}; "
            f"status={result.status}; deadline={result.task.deadline_at.isoformat()}"
        )
        print("No external submission was sent; submit the post manually in Content Rewards.")
        return 0
    if args.submission_command == "monitor":
        from clipforge.operations import monitor_submissions_and_notify

        count = monitor_submissions_and_notify(database)
        print(f"Submission deadlines checked; {count} urgent reminder(s) emitted locally.")
        return 0
    connection = database.connect()
    try:
        rows = connection.execute(
            "SELECT id, campaign_id, post_permalink, published_at, deadline_at, status "
            "FROM submission_tasks ORDER BY deadline_at"
        ).fetchall()
    finally:
        connection.close()
    for row in rows:
        print(f"{row[0]}: {row[5]} deadline={row[4]} post={row[2]}")
    return 0


def _revenue(database: Database) -> int:
    report = revenue_report(database)
    print(
        json.dumps(
            {
                "estimated_only_not_withdrawable": report.estimated,
                "approved": report.approved,
                "payable": report.payable,
                "paid": report.paid,
                "disputed": report.disputed,
                "rejected": report.rejected,
            },
            indent=2,
        )
    )
    return 0


def _jobs(
    database: Database,
    args: argparse.Namespace,
    settings: Settings,
    media_storage,
) -> int:
    if args.job_command == "recover":
        print(json.dumps(recover_stale_jobs(database), indent=2))
        return 0
    if args.job_command == "enqueue-transcription":
        connection = database.connect()
        try:
            source = connection.execute(
                "SELECT authorization_status FROM ingested_sources WHERE id = ?",
                (args.source_id,),
            ).fetchone()
        finally:
            connection.close()
        if source is None:
            raise ValueError("Source was not found")
        if source[0] == "BLOCKED":
            raise ValueError("Blocked-rights sources cannot be queued for transcription")
        job = enqueue_job(
            database,
            job_type="transcribe",
            entity_id=args.source_id,
            idempotency_key=f"transcribe:{args.source_id}:small:cpu-int8",
        )
        print(f"Transcription job {job.job_id}: {job.status} ({job.attempts}/{job.max_attempts})")
        return 0
    if args.job_command == "work":

        def transcribe(job) -> None:
            if not job.entity_id:
                raise PermanentJobError("SOURCE_ID_REQUIRED")
            connection = database.connect()
            try:
                source = connection.execute(
                    "SELECT authorization_status FROM ingested_sources WHERE id = ?",
                    (job.entity_id,),
                ).fetchone()
            finally:
                connection.close()
            if source is None:
                raise PermanentJobError("SOURCE_NOT_FOUND")
            if source[0] == "BLOCKED":
                raise PermanentJobError("SOURCE_RIGHTS_BLOCKED")
            media_root = settings.database_path.parent / "media"
            transcribe_source(
                database,
                job.entity_id,
                model_name="small",
                cpu_threads=4,
                model_cache=settings.database_path.parent / "models",
                storage=media_storage,
                storage_root=media_root,
                lock_owner_id=job.job_id,
                # The hosted job is capped at 360 minutes; keep a two-hour recovery margin.
                lock_lease=timedelta(hours=8),
            )

        execution = execute_next_job(database, {"transcribe": transcribe})
        if execution is None:
            print("No due job is available within the configured concurrency limit.")
            return 0
        if execution.error_code:
            print(f"Job {execution.job_id}: {execution.status} (error={execution.error_code})")
            return 1
        print(f"Job {execution.job_id}: {execution.status}")
        return 0
    connection = database.connect()
    try:
        rows = connection.execute(
            "SELECT id, job_type, entity_id, status, attempts, max_attempts, last_error "
            "FROM jobs ORDER BY created_at DESC LIMIT 100"
        ).fetchall()
    finally:
        connection.close()
    for row in rows:
        print(f"{row[0]}: {row[1]} {row[3]} attempt={row[4]}/{row[5]} error={row[6] or '-'}")
    return 0


def _report(database: Database, settings: Settings) -> int:
    operations = operations_report(database, storage_root=settings.database_path.parent / "media")
    payload = {
        "analytics": analytics_summary(database),
        "revenue": {
            "estimated_not_withdrawable": revenue_report(database).estimated,
            "payable": revenue_report(database).payable,
            "paid": revenue_report(database).paid,
        },
        "operations": {
            "queued_jobs": operations.queued_jobs,
            "running_jobs": operations.running_jobs,
            "retry_jobs": operations.retry_jobs,
            "dead_letter_jobs": operations.dead_letter_jobs,
            "urgent_submissions": operations.urgent_submissions,
            "unacknowledged_alerts": operations.unacknowledged_alerts,
            "storage_bytes": operations.storage_bytes,
        },
        "publishing_enabled": settings.publishing_enabled,
        "target_instagram": "@" + settings.instagram_target_username,
    }
    print(json.dumps(payload, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
