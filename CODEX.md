# CLIPFORGE ENGINE
## Permanent Project Instructions, Engineering Standards & Completion Roadmap

**Project:** ClipForge Engine
**Repository:** https://github.com/Ayushjaiswal0001/clipping
**Target Instagram:** @clipnest7876
**Primary objective:** Build a fully automated, reliable, cloud-operable video clipping and campaign monetization platform.

---

# PART A — PROJECT VISION

ClipForge is an autonomous video clipping and monetization engine.

Its purpose is to discover legitimate monetization opportunities, identify suitable authorized source material, automatically produce professional short-form videos, publish them through officially supported integrations when authorized, submit eligible content to campaigns, and track performance and earnings.

The system should ultimately operate with minimal human intervention and minimal dependence on the owner's personal computer.

## Target operating outcome

The system should be capable of:

1. Discovering legitimate creator-reward campaigns.
2. Evaluating campaign profitability and eligibility.
3. Finding or receiving authorized source material.
4. Processing long-form videos.
5. Identifying interesting moments.
6. Generating high-quality short-form clips.
7. Adding accurate subtitles and professional editing.
8. Validating every rendered video.
9. Publishing to authorized Instagram accounts.
10. Submitting posts to eligible campaigns within their deadlines.
11. Tracking engagement, views, rewards, and payouts.
12. Producing operational and financial reports.
13. Recovering from failures automatically.
14. Operating through cloud infrastructure and scheduled workflows.

**Initial operating target: three Instagram Reels per day.**

This is a target, not a requirement to publish low-quality or unauthorized content.

---

# PART B — PERMANENT PROJECT RULES

These rules apply to every future Codex session.

## 1. Preserve existing work

- Inspect the repository before making changes.
- Use only the verified GitHub identity `Ayushjaiswal0001` and repository `Ayushjaiswal0001/clipping`; never push or publish project code from another account or to another remote.
- Before GitHub CLI or Git network operations, clear inherited `GITHUB_TOKEN` and `GH_TOKEN` overrides, explicitly select the stored `Ayushjaiswal0001` login, and verify `gh api user --jq .login` matches before accessing the repository.
- Preserve all working features.
- Never overwrite valid implementations without justification.
- Never discard uncommitted work.
- Never use destructive Git commands without explicit authorization.
- Maintain backward compatibility wherever practical.
- Use database migrations for schema changes.
- Do not duplicate functionality that already exists.

## 2. Autonomous engineering

Codex should independently:

- Inspect.
- Plan.
- Implement.
- Test.
- Debug.
- Refactor.
- Integrate.
- Document.
- Verify.

Do not repeatedly ask the owner for approval for ordinary engineering decisions.

Ask for intervention only when external credentials, legal authorization, financial commitments, account ownership verification, or explicit permission are required.

When blocked, continue implementing unrelated work safely.

## 3. No fake completion

A feature is not complete merely because:

- A file exists.
- A function has been written.
- A workflow YAML file exists.
- A mock test passes.
- A dashboard displays sample data.
- Documentation describes the feature.

A feature is complete only when its actual behavior has been tested at the appropriate level.

Clearly distinguish:

- Implemented.
- Unit-tested.
- Integration-tested.
- End-to-end tested.
- Deployed.
- Live integration verified.
- Production operational.

Never fabricate successful integrations, revenue, campaigns, or deployment results.

## 4. Zero-budget engineering

Initial budget: ₹0.

Prioritize:

- Open-source software.
- CPU-compatible AI models.
- Free-tier infrastructure.
- GitHub Actions within applicable limits.
- Turso/libSQL within applicable limits.
- Cloudflare R2 or another verified storage option.
- Open-source video-processing libraries.

No mandatory paid AI APIs.

No automatic subscriptions, paid upgrades, or unexpected billing.

Implement resource quotas and usage controls.

## 5. AI requirements

The core processing pipeline must operate without mandatory paid AI services.

Preferred technologies:

- faster-whisper.
- Whisper small or an appropriate configurable alternative.
- FFmpeg.
- PySceneDetect.
- OpenCV.
- Silero VAD.
- Optional llama.cpp and GGUF models.

All models must be selected based on actual resource requirements and verified performance.

GPU support may be optional. CPU operation must remain supported.

## 6. Content rights and platform safety

- Process only authorized source material.
- Track ownership and reuse permissions.
- Do not assume public accessibility grants reuse rights.
- Follow campaign terms.
- Follow Meta/Instagram official API requirements.
- Never extract session cookies.
- Never automate account access through unofficial browser bots.
- Never fabricate engagement or rewards.
- Never join campaigns without required authorization.

## 7. Publishing and financial safeguards

Publishing must remain disabled by default.

Campaign submissions must remain disabled or manual until their official authorization and requirements are verified.

Withdrawal must always require manual authorization.

Maintain a global emergency kill switch.

---

# PART C — TECHNICAL ARCHITECTURE

Maintain a modular architecture with clear separation between:

1. Configuration.
2. Database and migrations.
3. Campaign discovery.
4. Campaign intelligence.
5. Source ingestion.
6. Content rights management.
7. AI transcription.
8. Scene and speaker analysis.
9. Clip generation.
10. Clip ranking.
11. Video rendering.
12. Video validation.
13. Media storage.
14. Instagram integration.
15. Campaign submissions.
16. Analytics.
17. Revenue ledger.
18. Scheduling and job management.
19. Notifications.
20. CLI and operational reporting.

Use SQLite for development and Turso/libSQL for persistent cloud state.

Use cloud object storage for persistent media.

Keep secrets outside the repository.

---

# PART D — COMPLETE DEVELOPMENT ROADMAP

The following milestones define the complete project.

## M0 — Repository audit and architecture

- Inspect the existing repository.
- Establish architecture.
- Identify dependencies.
- Define security boundaries.
- Establish testing conventions.
- Record project decisions.

## M1 — Foundation

- Typed configuration.
- Environment validation.
- Database abstraction.
- Initial schema and migrations.
- CLI foundation.
- Logging and credential redaction.
- Disabled-by-default automation.
- CI and security baseline.

## M2 — Campaign discovery and intelligence

- Campaign provider architecture.
- Read-only campaign discovery.
- Campaign detail retrieval.
- Campaign normalization.
- Campaign deduplication.
- Eligibility evaluation.
- Campaign evidence storage.
- Reward and payout validation.
- Expiry and deadline tracking.
- Campaign ranking.
- Provider failure handling.
- Persistent discovery scheduling.

Unknown eligibility or payout information must remain unknown.

## M3 — Source ingestion

- Local video ingestion.
- Authorized cloud-source ingestion.
- Metadata extraction.
- Video hashing.
- Duplicate detection.
- Rights and permission tracking.
- File validation.
- Storage registration.
- Job creation.
- Resource quota checks.

## M4 — AI clipping engine

- Audio extraction.
- Transcription.
- Word-level or timestamped segments.
- Scene detection.
- Silence detection.
- Speaker segmentation where practical.
- Topic segmentation.
- Candidate clip generation.
- Clip boundary optimization.
- Context validation.
- Hook detection.
- Clip ranking.
- Duplicate clip detection.

Initial clip scoring:

- Hook strength: 25%.
- Content interest: 25%.
- Context completeness: 20%.
- Emotional or curiosity value: 15%.
- Ending quality: 10%.
- Technical quality: 5%.

Scoring must be explainable.

## M5 — Video rendering engine

- Vertical 9:16 conversion.
- Smart cropping.
- Face-aware cropping where practical.
- Speaker positioning.
- Accurate subtitle generation.
- Subtitle styling.
- Safe-area validation.
- Audio normalization.
- Optional licensed background music.
- Thumbnail generation.
- MP4 rendering.
- Output metadata.
- Render recovery.
- Video quality validation.

Default target:

- 1080 × 1920.
- H.264.
- AAC.
- 30 FPS.
- yuv420p.
- MP4.
- Normally 15–60 seconds, subject to campaign and platform requirements.

Provide presets for podcasts, educational content, entertainment, gaming, and general content.

## M6 — Official Instagram integration

- Official Meta documentation verification.
- Business/Creator account eligibility.
- OAuth.
- Token storage.
- Token expiry.
- Permission verification.
- Media container creation.
- Publishing.
- Publishing status polling.
- Permalink retrieval.
- Error handling.
- Rate limits.
- Duplicate prevention.
- Publishing audit logs.
- Dry-run mode.
- Emergency kill switch.

Real publishing must remain disabled until the owner authorizes the integration.

## M7 — Campaign submissions and revenue

- Campaign-to-post matching.
- Eligibility checks.
- Submission preparation.
- Submission deadline monitoring.
- Official submission adapters where permitted.
- Submission verification.
- Retry and recovery.
- Duplicate submission prevention.
- Submission status tracking.
- Reward verification.
- Revenue ledger.
- Payout tracking.

Revenue states:

- ESTIMATED.
- APPROVED.
- PAYABLE.
- PAID.
- DISPUTED.
- REJECTED.

Estimated earnings must never be presented as confirmed or withdrawable earnings.

## M8 — Analytics and operations

- Views and engagement.
- Post analytics.
- Campaign performance.
- Reward tracking.
- Revenue reporting.
- Profitability analysis.
- Resource usage.
- Storage monitoring.
- Job monitoring.
- Failure monitoring.
- Automatic recovery.
- Operational reports.
- Alerts.
- Global kill switch.

## M9 — Cloud deployment and autonomous operation

- Persistent database deployment.
- Cloud media storage.
- GitHub Actions configuration.
- Scheduled campaign discovery.
- Processing queue.
- Rendering jobs.
- Publishing workflow.
- Submission deadline workflow.
- Analytics workflow.
- Recovery workflow.
- Cleanup workflow.
- Secret configuration.
- Cloud health monitoring.
- Usage and quota enforcement.

No cloud workflow should depend on the owner's computer remaining switched on.

## M10 — End-to-end verification and production readiness

- Real authorized source-video testing.
- Full processing verification.
- Three representative clip outputs where source material permits.
- Rendering quality audit.
- Persistent storage verification.
- Database recovery testing.
- Workflow execution verification.
- Campaign integration audit.
- Instagram integration audit.
- Security review.
- Performance testing.
- Resource-limit testing.
- Failure-recovery testing.
- Clean-machine setup verification.
- Final operational documentation.

---

# PART E — CORE WORKFLOW

The intended complete operational pipeline is:

Campaign discovery
→ Campaign verification
→ Campaign ranking
→ Authorized source selection
→ Ingestion
→ Rights verification
→ Transcription
→ Scene analysis
→ Candidate generation
→ Clip ranking
→ Rendering
→ Quality validation
→ Persistent storage
→ Publishing authorization check
→ Official Instagram publishing
→ Permalink retrieval
→ Campaign matching
→ Authorized campaign submission
→ Submission verification
→ Analytics
→ Reward tracking
→ Revenue reporting.

Every stage must have:

- A defined input.
- A defined output.
- A database record where appropriate.
- Error handling.
- Retry policy.
- Idempotency.
- Logging.
- Tests.

---

# PART F — DATA AND RELIABILITY REQUIREMENTS

Use migrations and preserve database integrity.

Support:

- Campaigns.
- Campaign rules.
- Campaign evidence.
- Source assets.
- Source rights.
- Transcripts.
- Scenes.
- Clip candidates.
- Clips.
- Render jobs.
- Rendered assets.
- Instagram accounts.
- OAuth credentials.
- Posts.
- Submissions.
- Metrics.
- Reward ledger.
- Payout transactions.
- Jobs.
- Approvals.
- Audit logs.
- Storage assets.
- Model registry.
- System settings.
- Usage quotas.
- Notifications.

Implement:

- Transactions.
- Foreign keys.
- Unique constraints.
- Appropriate indexes.
- UTC timestamps.
- Idempotency keys.
- Job locking.
- Exponential backoff.
- Stale-job recovery.
- Dead-letter handling.
- Concurrency limits.
- Usage quotas.
- Safe cleanup.

Workers must execute only explicitly registered job types. Queue claims must run
the handler and persist success or a bounded retry/dead-letter result; operator
commands must not leave claimed work running without an executor. Stale recovery
must respect an unexpired execution lock.

An interrupted job must resume without creating duplicate clips, posts, submissions, or payments.

---

# PART G — QUALITY STANDARDS

Every milestone must have tests.

Required testing levels:

1. Unit tests.
2. Integration tests.
3. Regression tests.
4. End-to-end tests.
5. Failure-recovery tests.
6. Security checks.
7. Deployment verification.

Run the relevant repository checks, including:

- Dependency lock validation.
- Dependency synchronization.
- Ruff linting.
- Formatting checks.
- Type checking where configured.
- Full test suite.
- Migration checks.
- CLI smoke tests.
- Workflow validation.
- Real media processing.
- Database connectivity.

Do not weaken tests to make them pass.

Document every known limitation.

---

# PART H — CLOUD AND AUTOMATION RULES

Use scheduled cloud execution.

The system must be able to operate independently of the owner's laptop.

Required automated tasks:

- Campaign discovery.
- Campaign ranking.
- Source processing.
- Clip generation.
- Rendering.
- Safe publishing checks.
- Deadline monitoring.
- Analytics.
- Revenue reporting.
- Cleanup.
- Failure recovery.

The target is three high-quality Reels daily, provided there is suitable authorized content and campaign availability.

Do not publish duplicates or force the quota.

Do not assume GitHub cron can guarantee a 30-minute campaign submission deadline. Build an appropriate event-driven or sufficiently frequent mechanism where the platform and infrastructure permit it. Otherwise retain an urgent manual fallback.

---

# PART I — REQUIRED DOCUMENTATION

Maintain these documents:

- README.md
- CODEX.md
- ARCHITECTURE.md
- SECURITY.md
- DEPLOYMENT.md
- OPERATIONS.md
- TROUBLESHOOTING.md
- BLOCKERS.md
- CHANGELOG.md
- AUTONOMOUS_EXECUTION_LOG.md

Documentation must describe actual implementation, not intended functionality.

---

# PART J — PERMANENT SESSION BEHAVIOR

At the start of every new Codex session:

1. Read CODEX.md.
2. Read the current execution log.
3. Inspect Git status.
4. Review the latest commit.
5. Review outstanding tasks.
6. Identify the highest-priority unfinished task.
7. Continue from the actual repository state.

At the end of every session:

1. Record completed tasks.
2. Record changed files.
3. Record tests and results.
4. Record discovered defects.
5. Record unresolved blockers.
6. Update the project checklist.
7. Identify the next actionable task.

Do not restart completed milestones.

Do not ask the owner to repeat information already recorded.

Do not stop after generating a plan.

---

# PART K — FINAL DEFINITION OF DONE

ClipForge can be considered production-ready only when:

- Campaign discovery works through permitted access methods.
- Campaign eligibility is evidence-based.
- Authorized source ingestion works.
- Rights are tracked.
- CPU transcription works.
- Scene detection works.
- Clip generation works.
- Ranking is explainable.
- Professional video rendering works.
- Subtitles are validated.
- Real media passes quality checks.
- Persistent database connectivity is verified.
- Persistent media storage is verified.
- Official Meta integration is implemented.
- Instagram authorization is verified before publishing.
- Campaign submission works where officially permitted.
- Submission deadlines are handled.
- Revenue tracking is accurate.
- Cloud workflows are deployed and verified.
- Jobs recover safely.
- Security checks pass.
- Operational documentation is complete.
- A complete end-to-end test succeeds.

Never describe the project as production-ready while essential requirements remain unverified.

**The objective is one integrated, reliable, maintainable, autonomous platform—not a collection of disconnected modules.**
