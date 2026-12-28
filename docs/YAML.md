# SEDEA DOMPOWER 531006 for Home Assistant

[Română](YAML.ro.md) · [Package](../dompower.yaml) · [Dashboard](../dashboard.yaml) · [MIT license](../LICENSE)

Monitor **six outlets on one SEDEA DOMPOWER 531006** over the local network. Read relay states, watts and amps, estimate energy per outlet in kWh and see total power. The package uses built-in Home Assistant integrations. No HACS, custom Python component or cloud account is required.

**Monitoring is the default.** Choose exactly which outlets Home Assistant may switch. Leave the host running Home Assistant, network equipment and any critical loads out of that list.

## Check compatibility first

The strip must already be on your LAN. Wi-Fi setup is outside the scope of this package. Reserve its private IPv4 address in your router (last octet 1–254) and confirm Home Assistant can reach it over HTTP. The prototype used plain HTTP without credentials. Keep access restricted to trusted clients and never forward the strip's port to the internet.

From the Home Assistant network, open `http://<STRIP_IP>/?cmd=511` after replacing the placeholder. This reads status. Expect `response` 511, `code` 200 and three arrays with six entries each in `data`. Here is a **synthetic** example.

```json
{
  "response": 511,
  "code": 200,
  "data": {
    "switch": [1, 0, 0, 0, 0, 1],
    "watt": ["8.50", "0.00", "0.00", "0.00", "0.00", "0.00"],
    "amp": ["0.1", "0.0", "0.0", "0.0", "0.0", "0.0"]
  }
}
```

**What was tested**

The original prototype ran against one physical 531006 with Home Assistant Core 2026.12.3. It read all six channels and confirmed that empty outlet 6 switched off and back on. The public package has separate offline tests. The public version still needs field reports across firmware versions and outlets.

## Install

1. Back up your Home Assistant configuration. Copy [dompower.yaml](../dompower.yaml) next to `configuration.yaml`.
2. In your local copy, replace `SET_ME` in `host: "SET_ME"` with the strip's private IPv4 address only. Keep the quotes and leave `writable: []` unchanged.
3. Merge this [package entry](https://www.home-assistant.io/docs/configuration/packages/) into `configuration.yaml`. Keep just one `homeassistant` section and one `packages` key.

   ```yaml
   homeassistant:
     packages:
       sedea_dompower: !include dompower.yaml
   ```

   If you already use `packages: !include_dir_named packages`, put only `dompower.yaml` in that directory instead and skip the entry above.
4. In [Settings → Tools → YAML](https://www.home-assistant.io/docs/tools/dev-tools/), check the configuration. Resolve errors before restarting Home Assistant Core. In **Tools → States**, look for `sensor.dompower_531006` with state `ok`.
5. Optional [dashboard](https://www.home-assistant.io/dashboards/dashboards/) — go to **Settings → Dashboards → Add dashboard → New dashboard from scratch**. Open the empty dashboard, choose **Edit dashboard → ⋮ → Raw configuration editor**, paste all of [dashboard.yaml](../dashboard.yaml) and save. This replaces the contents of the dashboard you are editing.

## Enable control selectively

After the first successful read, physically verify that a test outlet is empty. A reading of 0 W alone does not establish this. If outlet 6 is empty, change `writable: []` to `writable: [6]`, check the configuration and restart Core. Switch that outlet off and on, then verify its relay state. Use integers 1 through 6 only. Restore `writable: []` and repeat the check and restart to disable control through this package.

The dashboard asks for confirmation before each change. The package checks the outlet list again and only builds a switching request for readings less than 60 seconds old. These controls apply inside this package. The strip itself may still accept commands from other LAN clients.

## Entities and troubleshooting

Replace `N` with the outlet number from 1 to 6.

| Entity | Purpose |
| --- | --- |
| `sensor.dompower_531006` | Connection status |
| `input_button.dompower_refresh` | Request a fresh reading |
| `binary_sensor.dompower_relay_N` | Read relay state even when switching is disabled |
| `switch.dompower_outlet_N` | Control an explicitly enabled outlet |
| `sensor.dompower_power_N`, `sensor.dompower_current_N` | Instantaneous power (W) and current (A) |
| `sensor.dompower_energy_N` | Estimated cumulative energy (kWh) |
| `sensor.dompower_total_power` | Sum of all six power readings (W) |

- **`unconfigured`** — check the host value and package include.
- **`offline`** — check the DHCP reservation, LAN access from Home Assistant and the response format. Guest isolation can block traffic even when the router lists the strip. Normal polling is every 20 seconds. Longer outages reduce retries to about once every five minutes. Use the refresh button after fixing connectivity.
- **Missing dashboard entity** — check for ID conflicts with existing entities. The package targets one strip and uses fixed identifiers.
- **Energy** — Home Assistant [integrates power over time](https://www.home-assistant.io/integrations/integration/) using the trapezoidal method. Gaps and rapid load changes affect the estimate. Collection starts at installation.

## Remove

Remove the optional dashboard and package entry, then move the package file outside any automatically included directory. Check the configuration and restart Core. Removing this package does not disconnect the strip from Wi-Fi.

## Related work

[MaxSmart for Home Assistant](https://github.com/Superkikim/mh-maxsmart-hass) supports related Revogi-based products. An [openHAB protocol example](https://community.openhab.org/t/http-get-request-with-json-result/41566) documents similar local HTTP commands. Compatibility with other devices is unverified.

## Tests and feedback

In a Python virtual environment, run these offline checks from the repository root.

```sh
python -m pip install -r requirements-dev.txt
python -m unittest discover -s tests -v
```

When opening an issue, include the model, firmware if known, Home Assistant Core version, connection status, expected result and observed result. Mention which empty outlet you tested, if any. Share only redacted examples. Omit credentials, network names and addresses, serial numbers, setup URLs, full logs and screenshots of your home.

[MIT](../LICENSE) · Independent community project.
