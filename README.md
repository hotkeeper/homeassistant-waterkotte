# homeassistant-waterkotte

Home Assistant custom integration for WATERKOTTE heat pumps with a RESÜMAT controller running firmware **8126**. It uses the same TCP endpoint as the original Java maintenance application.

## Installation

### HACS

1. In Home Assistant, open **HACS → ⋮ → Custom repositories**.
2. Add `https://github.com/hotkeeper/homeassistant-waterkotte` as an **Integration**.
3. In HACS, open **WATERKOTTE RESÜMAT**, select **Download**, and restart Home Assistant.

### Manual

1. Copy `custom_components/waterkotte_resuemat` into the `custom_components` directory in your Home Assistant configuration folder.
2. Restart Home Assistant.

### Configure the connection

1. Open **Settings → Devices & services → Add integration** and search for **WATERKOTTE RESÜMAT**.
2. Enter the IP address and TCP port of the heat pump or its serial-to-TCP gateway. If you are migrating from the Java application, use the values from `ip.address` and `ip.port`.

Home Assistant reads the controller during setup to check the connection and firmware. To change the IP address or port later, choose **Reconfigure** on the integration entry.

## Entities

- Sensors report temperatures, pressures, and operating hours. Binary sensors report compressor, pump, and operating status, plus warnings and faults.
- Numbers adjust heating and cooling curves, temperature targets, and hysteresis. Switches enable heating, cooling, and hot water and control the 24-hour heating boost.
- Text entities set heating and hot-water schedules in `HH:MM` format. End times accept `24:00`.
- **Controller date** and **Controller time** read and set the heat pump's own clock. Use the controls on the RESÜMAT device page or call `date.set_value` and `time.set_value` from an automation. The time field uses the controller's local time, including seconds.

The integration polls every 30 seconds and reads back each setting after writing it. Controls cover everyday operation.

The hot-water target accepts 30–60 °C. The minimum comes from channel 4.04 in the manual, and the maximum comes from the Java application's register map. [WATERKOTTE RESÜMAT 8126 manual](https://danielschmitz.info/wp-content/uploads/2015/03/Ai1geteilt-Bedienungsanleitung-12-09-05-mit-CI-mit-8126.pdf)

## Development checks

Use Linux or WSL with Python 3.14 and pip 25.1 or newer, preferably in a virtual environment. Tests use a simulated controller and run without a heat pump.

```sh
python -m pip install --group dev
python -m ruff check .
python -m ruff format --check .
python -m mypy custom_components tests
python -m pytest
```

GitHub Actions runs these checks alongside repository metadata validation, Hassfest, and HACS validation. Release tags must match the version in the integration manifest, for example `0.2.0`.
