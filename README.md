# SEDEA DOMPOWER 531006 for Home Assistant

[Română](README.ro.md) · **v0.1.0** · Home Assistant Core **2026.3.0+** · [MIT](LICENSE)

Monitor all six outlets of a SEDEA DOMPOWER 531006 over your local network. See which relays are on, measure power and current, and track estimated energy per outlet. **The integration starts in read-only mode.** Enable switching only for outlets you choose.

[**Add the repository to HACS**](https://my.home-assistant.io/redirect/hacs_repository/?owner=mariusI&repository=ha-sedea-dompower&category=integration) · [**Set up the installed integration**](https://my.home-assistant.io/redirect/config_flow_start/?domain=sedea_dompower)

This independent community integration is available as a **custom repository**. It has no default catalog listing. The setup interface supports English, Romanian and French.

## Install

Already using the YAML package? [Stop the old polling first](#moving-from-yaml). Otherwise, choose one installation method.

Repository URL for either method

```text
https://github.com/mariusI/ha-sedea-dompower
```

- **[Home Assistant Marketplace](https://www.home-assistant.io/integrations/marketplace/) · Core 2026.11 and later.** Open **Settings → Marketplace → Add from link**. Connect GitHub if prompted. Paste the URL, choose **Integration** if asked and select **Add**. Open the repository and select **Install**. Continue if setup opens, or restart Home Assistant Core if requested.
- **[HACS](https://www.hacs.xyz/docs/faq/custom_repositories/) · earlier supported versions.** Use the HACS link above or open **HACS → ⋮ → Custom repositories**. Paste the URL, choose **Integration** and select **Add**. Find SEDEA DOMPOWER, download it and restart Home Assistant Core.

## Connect a strip

1. Connect the strip to your LAN and reserve its private IPv4 address in your router using DHCP. Home Assistant must be able to reach it over plain HTTP. Restrict access to trusted devices and never expose the strip to the internet.
2. If setup has not opened, [start configuration](https://my.home-assistant.io/redirect/config_flow_start/?domain=sedea_dompower) or use **Settings → Devices & services → Add integration → SEDEA DOMPOWER**.
3. Enter only the private IPv4 address, with the last octet between 1 and 254. Each strip needs its own entry. Setup is manual, with no automatic discovery or Wi-Fi pairing.
4. Check connectivity and readings before enabling any controls. If the IP changes, use **⋮ → Reconfigure** on the entry. Changing the address clears the list of controllable outlets.

### Choose which outlets can switch

Open **Configure** on the integration entry. Unselected switches appear as unavailable. Their relay sensors continue to report the actual state. Leave the selection empty for monitoring only. To test switching, physically verify that an outlet is empty and select only that outlet. **A reading of 0 W does not prove that a socket is empty.** Keep the Home Assistant host, network equipment and critical loads out of the selection.

The integration checks the relay state after each command. If confirmation fails, verify the physical state before retrying.

## What appears in Home Assistant

| Scope | Entities |
| --- | --- |
| Each of six outlets | Relay state (binary sensor), power (W), current (A), cumulative energy estimate (kWh) |
| Whole strip | Total power (W), connectivity and manual refresh |
| Optional controls | Six switches, each available only when selected in **Configure** |

The strip is polled every 20 seconds. After three minutes of repeated failures, retries slow to once every five minutes. If connectivity drops, check the DHCP reservation and guest network isolation, then request a refresh.

Energy uses the trapezoidal rule between consecutive power samples up to 60 seconds apart. Downtime and longer gaps are excluded, so totals can understate actual use. In the [Energy dashboard](https://www.home-assistant.io/docs/energy/individual-devices/), count each load only once.

**Optional dashboard for the first strip.** Create an [empty dashboard](https://www.home-assistant.io/dashboards/dashboards/), open **Edit dashboard → ⋮ → Raw configuration editor**, paste [dashboard-hacs.yaml](dashboard-hacs.yaml) and save. Check the entity IDs if you renamed devices, migrated from YAML or added more strips.

## Moving from YAML

1. Back up your configuration and note any entity IDs used by automations, dashboards and energy tracking.
2. Remove the package include or move `dompower.yaml` out of the automatically included directory. Check the configuration and restart Core. Confirm that YAML polling has stopped **before adding the same strip** to the integration.
3. Set up the integration in read-only mode. Update references and replace the old Energy sources. Entity IDs and history are not automatically migrated or merged.

To keep the standalone YAML setup, use the [English guide](docs/YAML.md), [Romanian guide](docs/YAML.ro.md) and [legacy dashboard](dashboard.yaml). Run only one implementation per strip.

## Verification and feedback

The original YAML prototype read all six channels on a physical 531006 with Home Assistant Core 2026.12.3. An off/on test was confirmed on empty outlet 6 only. [Automated checks](https://github.com/mariusI/ha-sedea-dompower/actions/workflows/validate.yml) load the Python integration in Home Assistant Core 2026.3.0 and 2026.12.3 with a simulated strip. They exercise configuration, outlet permissions, readback and reconfiguration. **A physical test of the Python integration is still pending.**

Run the suite in a Python virtual environment from the repository root.

```sh
python -m pip install -r requirements-dev.txt
python -m unittest discover -s tests -v
```

For bug reports, include the model, firmware if known, Core and integration versions, installation method, expected behavior and actual result. Remove credentials, IP and MAC addresses, network names, serial numbers and setup URLs before sharing excerpts.
