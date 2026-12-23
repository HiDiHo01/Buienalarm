[![Dependabot Updates](https://github.com/HiDiHo01/Buienalarm/actions/workflows/dependabot/dependabot-updates/badge.svg?branch=main)](https://github.com/HiDiHo01/Buienalarm/actions/workflows/dependabot/dependabot-updates)
# Buienalarm Home Assistant Component

This is a custom component for Home Assistant that integrates with Buienalarm to provide accurate and up-to-date precipitation forecasts.

## Features

- Real-time precipitation forecasts for your location.
- Supports custom locations by latitude and longitude.
- Fully configurable through the Home Assistant UI.

## Installation

Buienalarm requires Home Assistant 2026.3.0 or later.

> [!IMPORTANT]
> On a clean Home Assistant installation, `v2026.5.5` can fail to load because
> it imports the undeclared `async_timeout` dependency. Use the Marketplace or
> HACS steps once a [published release](https://github.com/HiDiHo01/Buienalarm/releases)
> includes the [`asyncio.timeout` fix](https://github.com/HiDiHo01/Buienalarm/commit/57a549a107f47cfa0ff923ed611be52ea554c219).
> Until then, follow [Manual Installation](#manual-installation) using the tested
> source archive.

[![Open the Buienalarm repository in Home Assistant.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=HiDiHo01&repository=Buienalarm&category=integration)

### Marketplace (Home Assistant 2026.11 and later)

If you installed Buienalarm through HACS, Home Assistant carries over your
installation, custom repository, and update entity when you upgrade to 2026.11.
[Home Assistant release notes](https://www.home-assistant.io/blog/2026/11/04/release-202611/#thank-you-hacs)

1. Open **Settings > Marketplace** and select **Add from link**.
2. Connect GitHub if prompted. Enter `https://github.com/HiDiHo01/Buienalarm`
   and select **Add**. If the Marketplace asks for a type, choose **Integration**.
3. Open **Buienalarm**, select **Install**, and confirm the dialog shows a
   release containing the timeout fix before proceeding.
4. [Configure Buienalarm](#configuration-via-ui).

### HACS (Home Assistant versions before 2026.11)

1. Open HACS and select **Custom repositories** from the three-dot menu.
2. Enter `https://github.com/HiDiHo01/Buienalarm`, choose **Integration** as
   the category, and select **Add**.
3. Open **Buienalarm** in HACS and download a release containing the timeout fix.
4. Restart Home Assistant and [configure Buienalarm](#configuration-via-ui).

### Manual Installation

1. Download a [release](https://github.com/HiDiHo01/Buienalarm/releases) that
   contains the timeout fix. While that release is pending, use the
   [tested source archive](https://github.com/HiDiHo01/Buienalarm/archive/600538fcd0973bf14817dc38cb3a700bacd2dd2d.zip).
2. Extract the archive and copy its `custom_components/buienalarm` folder into
   your Home Assistant `custom_components` directory.
   ```
   <config>/custom_components/buienalarm/
   ```
3. Restart Home Assistant and [configure Buienalarm](#configuration-via-ui).

## Configuration

### Configuration via UI

1. Go to **Settings** > **Devices & Services**.
2. Click **Add Integration**.
3. Search for **Buienalarm** and follow the configuration prompts.

### Language

Buienalarm provides entity names and setup screens in English, Dutch, and German.
Home Assistant selects the language of those labels. Weather messages,
precipitation descriptions and types, and notifications follow Home Assistant's
configured language, with English as the fallback. To set a different language
for these texts at one location, open its integration options and choose
**Weather message language**.

The nowcast uses the selected language from the Buienalarm forecast when it is
available. If that text is missing, the integration summarizes the usable forecast
in the selected language. Entity IDs and raw forecast type codes are stable. If an
automation matches a Dutch text state, choose **Dutch** for that location or update
the comparison to match the selected language.

### Precipitation notifications

`notification_limit` sets the precipitation-intensity threshold in **mm/h**.
With `0`, any positive current or forecast precipitation produces a persistent
Home Assistant notification. With a value above `0`, the forecast intensity must
be **strictly greater** than that value; an equal value does not trigger it.

The notification shows the precipitation type (including snow or mixed
precipitation), intensity and forecast-bin start time in Home Assistant's local
time zone. Intensity is a rate, not accumulated rainfall in millimetres. The
earliest qualifying, unexpired five-minute bin is selected, including upcoming
precipitation. Notifications use the location's [weather message language](#language).
Locations that follow Home Assistant's configured language update their messages
and notifications without reloading the integration or refreshing the forecast.

There is one notification per location. Forecast changes update that notification
instead of adding more. An unchanged forecast does not recreate a dismissed
notification. The notification is removed when no qualifying forecast remains,
data becomes unavailable, or the integration is unloaded. Expired bins are
reevaluated even when the configured refresh interval is longer than five minutes.
Options override the initial configuration and take effect through the existing
reload flow.

### Sensor availability

Current precipitation rate, type and description require a valid reading
covering the current five-minute interval. A positive rate without a recognized
precipitation type leaves the description unavailable; the numeric rate and
the existing unknown-type fallback remain available. Future-only readings
do not establish the current rain or snow binary sensor state.

Forecast timing and period sensors require at least one unexpired, valid
five-minute interval. Empty, malformed and expired forecasts are unavailable,
while a valid zero rate is retained as a dry measurement. Comma-decimal API
rates remain supported.

### API cache age sensor

The **Cache age** sensor is disabled by default; enable it in Home Assistant's
entity settings if needed. It reports the HTTP `Age` response-header value in
seconds at the moment the forecast was fetched, not the elapsed time since
the last integration update. A missing, malformed or negative `Age` header
makes the sensor unavailable; a real `Age: 0` is valid. The sensor reads
response metadata independently of the forecast measurements.

When investigating an unavailable Cache age sensor, enable debug logging for
`custom_components.buienalarm.api` and `custom_components.buienalarm.coordinator`.
Compare `Cache Age: status=valid|missing|invalid` and `seconds` with the
coordinator's `cache_age` for the same entry over consecutive fetches.
An HTTP success with missing or invalid Age metadata does not make the rain
forecast unavailable. A failed coordinator update does make its entities
unavailable until a successful update. Share only the relevant sanitized
status and age lines, not full debug logs or location details.

### Example apexcharts-card

<img src="https://github.com/HiDiHo01/Buienalarm/blob/main/images/buienalarm%20card.png">

```
type: custom:apexcharts-card
graph_span: 2h
show:
  last_updated: true
span:
  start: minute
  offset: "-10m"
now:
  show: true
  label: Nu
  color: white
header:
  show: true
  title: Neerslag in mm/u (+2 uur)
series:
  - entity: sensor.buienalarm_neerslag_verwacht
    name: Neerslag
    unit: mm/u
    stroke_width: 8
    show:
      extremas: true
      header_color_threshold: true
    float_precision: 1
    type: line
    opacity: 1
    color: "#44739e"
    color_threshold:
      - value: 0
        color: "#89CFF0"
        opacity: 0.3
      - value: 0.1
        color: "#89CFF0"
        opacity: 0.4
      - value: 0.2
        color: "#87CEEB"
        opacity: 0.8
      - value: 0.4
        color: "#4473ff"
      - value: 0.6
        color: "#000080"
      - value: 0.8
        color: "#000080"
      - value: 1
        color: darkblue
      - value: 2
        color: "#000044"
    data_generator: |
      return entity.attributes.precipitation_data.map((record, index) => {
        return [record.time, record.precipitationrate, record.precipitationtype];
      });
experimental:
  color_threshold: true
apex_config:
  tooltip:
    x:
      format: HH:mm
  xaxis:
    type: datetime
    labels:
      useSeriesColors: true
      datetimeFormatter:
        hour: HH:mm
      format: HH:mm
  chart:
    height: 300px
    animations:
      enabled: true
      easing: easeinout
      speed: 2000
      animateGradually:
        enabled: true
        delay: 500
```

## Entities Provided

This integration creates the following sensor entities:

- `sensor.buienalarm_duur_neerslag`
- `sensor.buienalarm_melding`
- `sensor.buienalarm_mijn_melding`
- `sensor.buienalarm_neerslag`
- `sensor.buienalarm_neerslag_omschrijving`
- `sensor.buienalarm_neerslag_periodes`
- `sensor.buienalarm_neerslag_verwacht`
- `sensor.buienalarm_soort_neerslag`
- `sensor.buienalarm_volgende_neerslag`

## Customization

You can customize how the data is displayed in the Home Assistant UI by using Lovelace cards.

## Troubleshooting

If you encounter issues, check the Home Assistant logs for error messages related to the Buienalarm component. You can enable debug logging for detailed information:

```yaml
logger:
  default: warning
  logs:
    custom_components.buienalarm: debug
```

## Contributing

Contributions are welcome! If you find bugs or have feature requests, please open an issue or submit a pull request on [GitHub](https://github.com/HiDiHo01/Buienalarm).

## License

This project is licensed under the MIT License. See the [LICENSE](https://github.com/HiDiHo01/Buienalarm/blob/main/LICENSE) file for details.
