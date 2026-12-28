"""Boot a fresh Home Assistant Core instance and exercise the real integration.

Run this file with Python inside the HA image. The project can be read-only.
Only the two device transport methods are replaced. No strip is contacted.
"""

import asyncio
from dataclasses import replace
from importlib import import_module
from pathlib import Path
from shutil import copytree
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from homeassistant import bootstrap, loader
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError

DOMAIN = "sedea_dompower"
SOURCE = Path(__file__).resolve().parents[1] / "custom_components" / DOMAIN
HOST = "10.24.37.42"
CHECK = TestCase()


async def exercise(hass, device):
    """Run config, options, platform services, reconfiguration and unload."""
    snapshot = device.Snapshot(
        relays=(True, False, False, True, False, True),
        watts=(1.25, 0.0, 0.0, 2.75, 0.0, 4.0),
        amps=(0.1, 0.0, 0.0, 0.2, 0.0, 0.3),
    )
    writes = []
    offline = False

    async def read(_client):
        if offline:
            raise device.DompowerConnectionError("Simulated outage")
        return snapshot

    async def write(_client, port, enabled):
        nonlocal snapshot
        writes.append((port, enabled))
        relays = list(snapshot.relays)
        relays[port - 1] = enabled
        snapshot = replace(snapshot, relays=tuple(relays))
        return snapshot

    def state(entity_id):
        entity = hass.states.get(entity_id)
        if entity is None:
            CHECK.fail(f"Missing {entity_id}: {hass.states.async_entity_ids()}")
        return entity.state

    entries = hass.config_entries
    with (
        patch.object(device.DompowerClient, "async_read", read),
        patch.object(device.DompowerClient, "async_set", write),
    ):
        flow = await entries.flow.async_init(DOMAIN, context={"source": "user"})
        CHECK.assertEqual(flow["type"], "form")
        result = await entries.flow.async_configure(flow["flow_id"], {"host": HOST})
        CHECK.assertEqual(result["type"], "create_entry")
        entry = result["result"]
        await hass.async_block_till_done()
        CHECK.assertEqual(entry.state, ConfigEntryState.LOADED)
        CHECK.assertEqual(state("binary_sensor.sedea_dompower_connected"), "on")
        CHECK.assertEqual(float(state("sensor.sedea_dompower_total_power")), 8.0)
        state("button.sedea_dompower_refresh")
        for i in range(6):
            port = i + 1
            CHECK.assertEqual(state(f"switch.sedea_dompower_outlet_{port}"), "unavailable")
            CHECK.assertEqual(
                state(f"binary_sensor.sedea_dompower_relay_{port}"),
                "on" if snapshot.relays[i] else "off",
            )
            CHECK.assertEqual(
                float(state(f"sensor.sedea_dompower_power_{port}")), snapshot.watts[i]
            )
            CHECK.assertEqual(
                float(state(f"sensor.sedea_dompower_current_{port}")), snapshot.amps[i]
            )
            CHECK.assertGreaterEqual(
                float(state(f"sensor.sedea_dompower_energy_{port}")), 0.0
            )
        with CHECK.assertRaises(HomeAssistantError):
            await entry.runtime_data.async_set_outlet(6, False)
        CHECK.assertEqual(writes, [])

        duplicate = await entries.flow.async_init(
            DOMAIN, context={"source": "user"}, data={"host": HOST}
        )
        CHECK.assertEqual(duplicate["reason"], "already_configured")

        options = await entries.options.async_init(entry.entry_id)
        result = await entries.options.async_configure(
            options["flow_id"], {"writable": ["6"]}
        )
        CHECK.assertEqual(result["type"], "create_entry")
        await hass.async_block_till_done()
        CHECK.assertEqual(entry.state, ConfigEntryState.LOADED)
        CHECK.assertEqual(entry.runtime_data.writable, {6})
        with CHECK.assertRaises(HomeAssistantError):
            await entry.runtime_data.async_set_outlet(1, False)
        outlet = "switch.sedea_dompower_outlet_6"
        CHECK.assertEqual(state(outlet), "on")
        for target in ("off", "on"):
            await hass.services.async_call(
                "switch", f"turn_{target}", {"entity_id": outlet}, blocking=True
            )
            await hass.async_block_till_done()
            CHECK.assertEqual(state(outlet), target)
            CHECK.assertEqual(state("binary_sensor.sedea_dompower_relay_6"), target)
        CHECK.assertEqual(writes, [(6, False), (6, True)])

        # Losing contact must remove stale switch states and block writes.
        offline = True
        await entry.runtime_data.async_refresh()
        CHECK.assertEqual(state("binary_sensor.sedea_dompower_connected"), "off")
        CHECK.assertEqual(state(outlet), "unavailable")
        CHECK.assertEqual(state("sensor.sedea_dompower_power_1"), "unavailable")
        with CHECK.assertRaises(HomeAssistantError):
            await entry.runtime_data.async_set_outlet(6, False)
        offline = False
        await hass.services.async_call(
            "button", "press", {"entity_id": "button.sedea_dompower_refresh"},
            blocking=True,
        )
        await hass.async_block_till_done()
        CHECK.assertEqual(state("binary_sensor.sedea_dompower_connected"), "on")
        CHECK.assertEqual(state(outlet), "on")

        flow = await entries.flow.async_init(
            DOMAIN, context={"source": "reconfigure", "entry_id": entry.entry_id}
        )
        result = await entries.flow.async_configure(
            flow["flow_id"], {"host": "10.24.37.43"}
        )
        CHECK.assertEqual(result["reason"], "reconfigure_successful")
        await hass.async_block_till_done()
        CHECK.assertEqual(entry.state, ConfigEntryState.LOADED)
        CHECK.assertEqual(entry.runtime_data.client.host, "10.24.37.43")
        CHECK.assertFalse(entry.runtime_data.writable)
        CHECK.assertEqual(state(outlet), "unavailable")
        with CHECK.assertRaises(HomeAssistantError):
            await entry.runtime_data.async_set_outlet(6, False)
        CHECK.assertEqual(writes, [(6, False), (6, True)])
        CHECK.assertTrue(await entries.async_unload(entry.entry_id))
        CHECK.assertEqual(entry.state, ConfigEntryState.NOT_LOADED)


async def run(config_dir):
    hass = HomeAssistant(config_dir)
    hass.config.skip_pip = True
    loader.async_setup(hass)
    try:
        config = {"homeassistant": {"time_zone": "UTC", "unit_system": "metric"}}
        CHECK.assertIs(await bootstrap.async_from_config_dict(config, hass), hass)
        await hass.async_start()
        CHECK.assertIn(DOMAIN, await loader.async_get_custom_components(hass))
        device = await hass.async_add_executor_job(
            import_module, f"custom_components.{DOMAIN}.client"
        )
        await exercise(hass, device)
    finally:
        await hass.async_stop(force=True)


if __name__ == "__main__":
    with TemporaryDirectory(prefix="dompower-smoke-") as directory:
        components = Path(directory) / "custom_components"
        copytree(SOURCE, components / DOMAIN)
        (components / "__init__.py").touch()
        asyncio.run(run(directory))
    print("HA runtime smoke test passed")
