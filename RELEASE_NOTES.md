## Release Candidate 4

- Fix a false rejection of newly reported minute-rounded print starts after a recent idle state.
- Recheck the cached job identity every 30 seconds during printing and compare bound IDs at completion.
- Require a matching ID at completion after a restored job or a bridged status interruption.
- Keep the 120-second limit for short status outages. A missing start or a real meter gap still prevents a complete measurement.
- No new required sensors, dashboard changes or retroactive history changes.

### Local validation
118 Python tests, JavaScript checks and a simulated replay of recorded events passed. The overnight print completed in the replay with nine short outages bridged. Live testing is pending.

### Update
Finish active prints, back up Home Assistant, update the integration, restart Home Assistant and reload the dashboard. Keep the existing configuration.
