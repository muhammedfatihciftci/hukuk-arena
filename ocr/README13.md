# Hukuk Arena PDF Engine 13.0

Run from a private working directory containing the registered editions and Engine 12 output. Keep PDFs, images, decisions, OCR caches and exports outside version control. The existing local12.py panel now serves the Engine 13 results. The original BelgeX code is unchanged.

    python -m unittest discover -s ocr -p test_engine13.py
    python ocr/engine13.py anayasa is ticaret milletlerarasi

Use --archive only with the matching private check835.json and diff13.json exports. Default mode rebuilds field evidence from cached page readings. Both modes reuse retries12 and existing result13 field evidence. The optional --scan path needs an approved offline runtime, installed Turkish model and source PNGs. It only reads disputed regions. No OCR service credentials are needed.

Use --visual visual13.json --reviews reviews13.json --laws laws13.json to process trusted local evidence. The panel reads these files from its private working directory if present. The review queue includes per-field warnings, proposals and hashes. The outputs under result13 are private. The CLI does not import, publish, modify maintenance settings or connect to the database.

## Evidence

Key each visual or legal entry by book-page-number. Visual entries map stem, A through E or exam to before, after and image (SHA-256 of the cached full page). Exam corrections also require the same year. Only supply manually inspected page evidence. No guessed words. Numeric, polarity and option conflicts remain held.

Legal entries bind hash (legal_hash of the exact row), date (ISO), answer (zero-based), unique, original, at_exam (year), reason and articles. Each article has law, article and digest of normalized official evidence text. Law snapshots use law:article keys with date, official URL and text including article identifier. These files are trusted reviewer inputs and must never come from an untrusted upload. Retrieval suggestions are not decisions. Changes require renewed review. The 90-day limit does not detect newly enacted changes by itself. Refresh source evidence before release.

Each output is a separate batch. Do not replace an existing verified bank with the batch. Missing legal evidence leaves a row in review. Candidates remain inactive. Incomplete source blocks are preserved separately. Always check the private database for open reports, duplicate items and fresh review fingerprints before any separate release.
