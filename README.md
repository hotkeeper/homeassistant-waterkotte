# homeassistant-waterkotte

Home Assistant custom integration for WATERKOTTE heat pumps with a RESÜMAT controller running firmware **8126**. It uses the same TCP endpoint as the original Java maintenance application.

## Installation

1. Copy `custom_components/waterkotte_resuemat` into the `custom_components` directory in your Home Assistant configuration folder.
2. Restart Home Assistant.
3. Open **Settings → Devices & services → Add integration** and search for **WATERKOTTE RESÜMAT**.
4. Enter the IP address and TCP port of the heat pump or its serial-to-TCP gateway. Use the values from `ip.address` and `ip.port` in the Java application's configuration.

Home Assistant reads the controller during setup to check the connection and firmware. To change the IP address or port later, choose **Reconfigure** on the integration entry.

## Entities

- Sensors report temperatures, pressures, and operating hours. Binary sensors report compressor, pump, and operating status, plus warnings and faults.
- Numbers adjust heating and cooling curves, temperature targets, and hysteresis. Switches enable heating, cooling, and hot water and control the 24-hour heating boost.
- Text entities set heating and hot-water schedules in `HH:MM` format. End times accept `24:00`.

The integration polls every 30 seconds and reads back each setting after writing it. Controls cover everyday operation.

The hot-water target accepts 30–60 °C. The minimum comes from channel 4.04 in the manual, and the maximum comes from the Java application's register map. [WATERKOTTE RESÜMAT 8126 manual](https://danielschmitz.info/wp-content/uploads/2015/03/Ai1geteilt-Bedienungsanleitung-12-09-05-mit-CI-mit-8126.pdf)
