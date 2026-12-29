# Changelog

This changelog follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and SemVer. The entries below describe merged repository milestones, not published version tags. No GitHub Release or SemVer tag is recorded here as published.

## [Unreleased]

No versioned release has been published. Phase 5 work on this branch is not listed as merged history; add it after it is merged.

## Merged delivery history (not versioned releases)

### MVP base

- Added the initial vertical application slice, secure ingestion, classification pipeline, audit/review flow, ZIP export, WhatsApp preparation, and batch lifecycle: [`2e9ce99`](https://github.com/MurilloAntonioBento/Organizador-Documentos-Cobranca/commit/2e9ce99), [`d7ff98f`](https://github.com/MurilloAntonioBento/Organizador-Documentos-Cobranca/commit/d7ff98f), [`908c00f`](https://github.com/MurilloAntonioBento/Organizador-Documentos-Cobranca/commit/908c00f), [`4ce51d8`](https://github.com/MurilloAntonioBento/Organizador-Documentos-Cobranca/commit/4ce51d8), [`458f57b`](https://github.com/MurilloAntonioBento/Organizador-Documentos-Cobranca/commit/458f57b), [`28fee4c`](https://github.com/MurilloAntonioBento/Organizador-Documentos-Cobranca/commit/28fee4c).

### Phase 1 — hygiene, review safety, and responsive UI

- Merged as [PR #1](https://github.com/MurilloAntonioBento/Organizador-Documentos-Cobranca/pull/1) (`fa6ddd2`) and [PR #2](https://github.com/MurilloAntonioBento/Organizador-Documentos-Cobranca/pull/2) (`a7e2d45): repository hygiene and README fixes, backend review guards, WhatsApp safeguards, responsive audit cards, and accessibility states.

### Phase 2 — Compose, persistence, demo, and CI

- Merged as [PR #3](https://github.com/MurilloAntonioBento/Organizador-Documentos-Cobranca/pull/3) (`ae7ce80): Docker Compose packaging, SQLite persistence and reconciled deletion, synthetic zero-API demo, rate limiting, CI, dependency automation, and OpenAPI contract checks.

### Phase 3 — evaluations, telemetry, and cache

- Merged as [PR #13](https://github.com/MurilloAntonioBento/Organizador-Documentos-Cobranca/pull/13) (`ca4a2fb): synthetic offline/live evaluation harness, PII-free structured logs, telemetry, and composite SHA-256 classification cache.

### Phase 4 — security and privacy

- Merged as [PR #14](https://github.com/MurilloAntonioBento/Organizador-Documentos-Cobranca/pull/14) (`e759556): prompt-injection safeguards, strict structured outputs, resource and filename limits, human review protections, and LGPD/Free Tier warnings.

## Release preparation (draft, `[HUMAN-ONLY]`)

The following commands are planning notes only. Create tags or publish GitHub Releases only after explicit human approval and review of the final release contents.

```bash
git tag -a v1.0.0 -m "DocFlow v1.0.0"
git push origin v1.0.0
gh release create v1.0.0 --title "DocFlow v1.0.0" --generate-notes

git tag -a v2.0.0 -m "DocFlow v2.0.0"
git push origin v2.0.0
gh release create v2.0.0 --title "DocFlow v2.0.0" --generate-notes
```

The tag names and commands are proposed release steps, not evidence that either version has been tagged or published.
