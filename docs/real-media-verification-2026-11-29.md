# Real-media verification — 29 November 2026

## Rights and source selection

The earlier NASA results and rights record are preserved in [the 28 November report](real-media-verification-2026-11-28.md); its source remains PENDING for promotional/campaign use.

Two Pexels interview/podcast videos were checked and found to contain no audio stream, so they were excluded from speech transcription. The [USGS “Working with the USGS MD-DE-DC Water Science Center” item](https://www.usgs.gov/media/videos/working-usgs-md-de-dc-water-science-center) is 3:49 and is marked Public Domain on its item page. The page credits Natalie Bates (contractor for USGS) and Lonnie Lanham (USGS).

A 20.05-second excerpt was made locally from that video for private pipeline QA. The source excerpt is 1920×1080 H.264 with audio; SHA-256 is 710870ff8eaa329b509d0e2d3970f33071b161196cf039dbb03aeed9ca8fd947. ClipForge ingested it with rights PENDING and publishing_ready=false. The USGS copyright label does not by itself establish publicity/model releases, endorsement rights, or campaign-specific clearance. No output was posted or submitted.

## M3–M4 measurements

- Ingested duration: 20.05 seconds; video 1920×1080, H.264; audio present.
- faster-whisper small, CPU INT8, four threads: English, 9 segments and 42 word timings. No reference transcript was available for WER measurement.
- FFmpeg scene detection: 4 intervals — 0.000–4.972, 4.972–9.276, 9.276–13.046, and 13.046–20.053 seconds.
- The clip generator produced these candidates; READY is a heuristic score only:

| Candidate | Source interval | Duration | Score | Visual review |
|---|---:|---:|---:|---|
| 9b00b402-1d53-4e5f-8536-4f18396366b5 | 4.69–8.97 s | 4.28 s | 70.5 | Rendered; visible speaker handoff; rejected as a representative edit |
| fb6b126f-cde3-414c-9798-b772268672c9 | 13.09–19.99 s | 6.90 s | 69.75 | Rendered; source changes to an end card; rejected as a representative edit |
| 57e0ec91-1d2c-4c60-b704-5d8e909dabde | 13.09–17.41 s | 4.33 s | 70.5 | Selected for crop and subtitle QA |

## M5 render checks

The selected output is in ignored local data at .data/pexels_qa/media/renders/57e0ec91-1d2c-4c60-b704-5d8e909dabde.mp4.

- FFmpeg/ffprobe validation: valid; 1080×1920; 30 FPS; H.264 video and AAC audio; 4.333 seconds; 2,966,507 bytes.
- Video starts at 0.000 s for 4.333 s; audio starts at 0.000 s for 4.320 s (0.013-second duration difference).
- Mean volume: -19.1 dBFS; detected black-frame duration: 0.
- Frames at 1.0 and 3.5 seconds were visually reviewed. The subject remained in frame, captions stayed in the lower safe area, and text matched the source transcript at those checks. The clip crop is centered but retains visible USGS branding from the source.
- ClipForge reported validated=true and publishing_ready=false because the source rights record remains PENDING.

The 4.28-second exploratory render had 0.267 seconds of detected black frames. The 6.90-second exploratory render had no detected black frames but included the source end card. All three were pipeline outputs; only the 4.33-second one was selected for this visual QA. These samples are short and not cleared for campaign use. No independent human transcription or editorial review was performed.

No NASA records or earlier measurements were changed.
