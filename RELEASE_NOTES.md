## Release Candidate 3

### Bug fixes
- Corrected minute-rounded Bambu start timestamps during the first preparation-to-printing transition.
- Added conservative recovery from brief status interruptions (up to 120 seconds) when the same stable job ID, a continuously on configured power switch and a valid monotonic cumulative meter support continuity.
- Improved diagnostic reasons for job ID changes and rejected status recoveries.

### New feature
- Optional current-print cover preview per printer, with tap-to-enlarge popup.
- Only current, available images during active prints; no image history or notification attachments.
- Updated all seven supported languages.

### Compatibility
- Existing configuration, energy statistics and print history are preserved by design.
- No mandatory reconfiguration. Select an optional image entity in the integration options.
- Previous incomplete measurements are not changed retroactively.
- Finish all prints, back up Home Assistant, update, restart and reload the dashboard.

### Validation
- Local Python and JavaScript regression tests and syntax checks passed.
- A private replay of the reported independent installation's sensor events now produces one complete print with 0.91 kWh and no duplicate history entry.
- Live Home Assistant testing and GitHub checks for this release are required before publication and stable release.

**Pre-release: extended field testing required.**
