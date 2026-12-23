# 3D Printer Energy Manager

[Deutsch – vollständige Anleitung](README.de.md)

**Release candidate: 1.0.0-rc.2** — public pre-release for testing, not yet a stable release.
A local Home Assistant custom integration for monitoring the energy consumption
and electricity costs of one or more 3D printers. It reads existing Home
Assistant entities and never controls a printer or switches its power.

## Features

- Per-print energy, cost, duration and average power.
- Live power and estimated total cost while printing.
- Separate printing, standby, powered-off and unassigned energy and time.
- Daily, weekly, monthly, yearly and lifetime statistics.
- Dashboard card with charts, comparisons, print history and CSV export.
- Optional completion notifications and diagnostics.
- Seven translations: English, German, French, Spanish, Italian, Dutch and Polish.

## Requirements

- A printer status sensor already available in Home Assistant that identifies
  printing, idle, completion and failures.
- One cumulative energy sensor per printer (Wh, kWh or MWh with
  `state_class: total` or `total_increasing`). An instantaneous watt sensor
  alone is insufficient.
- Optional: power sensor, dedicated power switch, print name, remaining time,
  and a stable unique print job ID.
- Turn on the printer and its energy meter before configuring the integration.

## Installation

Add https://github.com/Mystshadow/3D-Printer-Energy-Manager as a custom integration repository in Home Assistant Marketplace or HACS. Enable pre-releases and select 1.0.0-rc.2. Finish all prints and make a backup before updating. Restart Home Assistant and reload the browser. Do not remove existing integration entries or delete their stored data.

For manual installation, copy the complete
`custom_components/printer_energy_manager` directory to the
`custom_components` folder in your Home Assistant configuration and restart.

## Configuration

1. Open Settings → Devices & services → Add integration.
2. Select **3D Printer Energy Manager**.
3. Enter a printer name, choose its status sensor and the Automatic profile.
   Optionally choose the printer's power switch.
4. Choose the cumulative energy sensor, tariff and optional power sensor.
5. Optionally add print metadata and a notification target.
6. Confirm. Repeat for each printer.

The integration automatically registers its dashboard resource if resources
are managed in the UI. Reload the browser, edit a dashboard and add the
**3D Printer Energy Manager** card. For YAML resources or manual setup see
the [German guide](README.de.md).

## Measurement notes

Measurements start at setup, not at the meter's existing lifetime reading.
Operating time is printing plus standby. Powered-off and unassigned time
are reported separately. Print averages and CSV export include completed,
fully measured successful jobs only. A cumulative energy counter cannot
allocate every small increment exactly at a status or calendar boundary.
Live cost forecasts can be substantially too high or low during heating and are updated during printing. RC2 reconciles timestamp IDs observed during preparation and the first running transition. Genuine late ID changes and unavailable inputs still invalidate an uncertain measurement.

## Testing and support

RC1 has been exercised on H2C and X1C. RC2 has passed local automated tests and initial X1C field testing; longer everyday tests and independent testing are ongoing. Other printer models have not been verified.
Download diagnostics from the integration entry menu if you encounter an
issue. Review the system metadata and filename before sharing.

See [CHANGELOG.md](CHANGELOG.md) for changes.
Automated local tests use mocks rather than a running Home Assistant:
`python -m unittest discover -s tests -v`,
`node tests/test_card.cjs` and
`node --check custom_components/printer_energy_manager/www/card.js`.

## License

[MIT](LICENSE). Report issues via the [issue tracker](https://github.com/Mystshadow/3D-Printer-Energy-Manager/issues).
