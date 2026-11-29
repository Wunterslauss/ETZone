<p align="center"><img src="docs/images/icon.png" width="96" alt="ETZone icon"></p>

# ETZone

<!-- ha-marketplace:exclude-start -->
[Nederlandse README](README.nl.md)
<!-- ha-marketplace:exclude-end -->

A Home Assistant integration (Marketplace / HACS custom repository) that combines a **Remeha eTwist** thermostat with
**tado smart radiator valves** for zone control. Everything is set up through the Home Assistant interface.

> **Status: early.** Tested in a Home Assistant test harness and in a local Home Assistant instance with simulated
> climate entities (the screenshots below). It has **not** been tried against a real eTwist or real tado valves yet.
> Start with *Zone control active* on, the *heat demand bridge* off, and watch what happens.

## What it does
- For every tado radiator valve you pick: a **Zone** switch and a **Target** temperature.
  Zone on → the valve is set to *heat* at the target. Zone off → the valve is turned *off*.
- **Zones heat demand** (binary sensor): turns on when an enabled zone is more than the hysteresis below its target,
  stays on until the target is reached, with configurable on/off delays.
- **Heat demand bridge** (switch): while there is heat demand, ETZone raises the eTwist setpoint to
  *eTwist room temperature + boost* (capped at a maximum, never lower than the original setpoint) and restores the original
  setpoint afterwards. The original setpoint is stored, also across restarts. With the bridge off, ETZone never touches the eTwist.
- **Zone control active** (master switch, off by default): while off, nothing is written to tado or the eTwist.

The bridge is a workaround: it makes the eTwist believe the living room is cold. It does not replace a real heat
request from every room.

## Requirements
- An eTwist as the only controller on the boiler (no tado thermostat in the loop), exposed to Home Assistant through
  [remeha_home](https://github.com/msvisser/remeha_home) as a `climate` entity.
- The tado integration with your radiator valves as `climate` entities.
- Home Assistant 2024.12 or newer (the Marketplace needs 2026.11 or newer; older versions use HACS).

## Installation

### Home Assistant Marketplace (2026.11 or newer)
1. Open **Settings → Marketplace**, accept the risk notice, and select **Add from link** (upper-right corner).
2. Under **GitHub link** enter `Wunterslauss/ETZone` and select **Add**. Home Assistant asks you to connect to GitHub (device sign-in, public read access only).
3. Open the ETZone page and select **Install**. If Home Assistant says a restart is needed, use the repair under Settings → System → Repairs.
4. Settings → Devices & services → **Add integration** → **ETZone**.
5. Select the eTwist and the radiator valves. Afterwards open **Configure** to change hysteresis, boost, maximum setpoint, delays, the minimum time between eTwist changes and whether changes made in the tado app are adopted.

### Older Home Assistant with HACS
HACS → ⋮ → **Custom repositories** → add `https://github.com/Wunterslauss/ETZone`, category **Integration**, download **ETZone**, restart, then continue with step 4 above.

## Screenshots
Captured on a local Home Assistant instance with simulated climate entities named like a real setup.

| Setup | Selection |
|---|---|
| ![Setup dialog](docs/images/setup-empty.png) | ![Filled setup dialog](docs/images/setup-filled.png) |

| Options | Device page |
|---|---|
| ![Options dialog](docs/images/options.png) | ![Device page](docs/images/device.png) |

The device page shows the integration running: heat demand is *on*, and the bridge has raised the simulated eTwist from
20.0 °C to 21.5 °C (its room temperature of 20.5 °C plus the 1.0 °C boost).

## Testing it safely
1. Leave **Zone control active** off and check that **Zones heat demand** behaves as expected.
2. Switch **Zone control active** on with the bridge off: the tado valves should follow the targets.
3. In Developer tools → Actions, try `climate.set_temperature` on your eTwist and see whether it accepts it and how it
   interacts with its schedule. **This is unverified.**
4. Only then enable the bridge, and watch the boiler and heat pump for a day.

## Limitations
- Remeha Home and tado are cloud APIs. ETZone only writes on a real difference and waits a minimum time between eTwist changes.
- Sync is two-way: a change made in the tado app or on a climate card is adopted into the zone switch and target (option **Adopt changes made in the tado app or on a climate card**, on by default). Echoes of ETZone's own writes are ignored for 90 seconds. With the option off, such changes are reverted on the next sync (every 30 minutes, or when a zone or target changes).
- With a hybrid system, Remeha decides between heat pump and boiler. A higher eTwist setpoint can change gas usage.
- Removing a room in the options leaves its old entities behind; delete them by hand.

<!-- ha-marketplace:exclude-start -->
## Development
```powershell
pip install -r requirements_test.txt
pytest tests
```
On Windows `tests/conftest.py` disables the socket blocking of pytest-socket, because asyncio needs a local socket pair there.

The icon (`custom_components/etzone/brand/`) is a dial split into four zones with a flame. Newer Home Assistant
versions can show it for custom integrations; older ones ignore the folder.

<!-- ha-marketplace:exclude-end -->

## License

MIT, see [LICENSE](LICENSE).
