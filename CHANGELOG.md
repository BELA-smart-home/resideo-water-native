# Changelog

## v0.2.0-beta.1 — unreleased

- Experimental native HA valve control, disabled by default; opening requires a separate option.
- Fresh selected-device checks, dry-state guard for opening, serialized commands and limited read-back.
- No application-level write retries or changes to leak-protection settings.
- 24 offline protocol tests pass; close and open commands successfully validated on one physical Resideo L5. Broader compatibility remains unverified.

## v0.1.0 — 2026-12-24

- Initial experimental read-only L5 release.
- Normal Resideo account authentication and device selection by location.
- Eight entities: valve, leak, connectivity, and five diagnostic readings.
- Polls the selected L5 every 120 seconds; preserves uncertainty when offline.
- Basic English and Lithuanian setup translations.
- Successful installation and initial live readings verified on one L5.
- No valve control, device settings writes, or support for separate L1 leak detectors.
