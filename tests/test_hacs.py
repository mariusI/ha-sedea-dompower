"""Check the downloadable integration and dashboard without importing HA."""

import json
import re
import struct
import unittest
from importlib.util import module_from_spec, spec_from_file_location
from itertools import combinations
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
COMPONENT = ROOT / "custom_components" / "sedea_dompower"
spec = spec_from_file_location("dompower_const", COMPONENT / "const.py")
assert spec is not None and spec.loader is not None
const = module_from_spec(spec)
spec.loader.exec_module(const)
PORTS = tuple(range(1, 7))
CONNECTED = "binary_sensor.sedea_dompower_connected"
REFRESH = "button.sedea_dompower_refresh"


def read_json(path):
    """Reject duplicate keys in manifests and translations."""

    def unique(pairs):
        fields = dict(pairs)
        if len(fields) != len(pairs):
            raise ValueError(f"Duplicate key in {path.name}")
        return fields

    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique)


def flatten(messages, prefix=""):
    for key, value in messages.items():
        path = f"{prefix}{key}"
        if isinstance(value, dict):
            yield from flatten(value, f"{path}.")
        else:
            yield path, value


def walk(node):
    yield node
    if isinstance(node, dict):
        for value in node.values():
            yield from walk(value)
    if isinstance(node, list):
        for value in node:
            yield from walk(value)


class DistributionTests(unittest.TestCase):
    def test_hacs_and_component_manifests(self):
        metadata = read_json(ROOT / "hacs.json")
        manifest = read_json(COMPONENT / "manifest.json")
        self.assertEqual(COMPONENT.name, const.DOMAIN)
        self.assertEqual(manifest["domain"], const.DOMAIN)
        self.assertEqual(manifest["name"], const.NAME)
        self.assertEqual(metadata["name"], const.NAME)
        self.assertRegex(metadata["homeassistant"], r"^20\d\d\.\d+\.\d+$")
        self.assertRegex(manifest["version"], r"^\d+\.\d+\.\d+(?:[-+].+)?$")
        self.assertIs(manifest["config_flow"], True)
        self.assertEqual(manifest["iot_class"], "local_polling")
        self.assertEqual(manifest["integration_type"], "device")
        self.assertTrue(manifest["codeowners"])
        for owner in manifest["codeowners"]:
            self.assertRegex(owner, r"^@[\w/-]+$")
        for field in ("documentation", "issue_tracker"):
            self.assertTrue(manifest[field].startswith("https://"))
        modules = ("__init__", "config_flow", "binary_sensor", "button", "sensor", "switch")
        for name in modules:
            self.assertTrue((COMPONENT / f"{name}.py").is_file(), name)

    def test_brand_icon_is_square_png(self):
        data = (COMPONENT / "brand" / "icon.png").read_bytes()
        self.assertTrue(data.startswith(b"\x89PNG\r\n\x1a\n\0\0\0\rIHDR"))
        width, height = struct.unpack_from(">II", data, 16)
        self.assertEqual(width, height)
        self.assertGreater(width, 0)
        self.assertIn(b"IDAT", data)
        self.assertEqual(data[-8:], b"IEND\xae\x42\x60\x82")

    def test_translations_cover_every_form_and_error(self):
        translations = {}
        for language in ("en", "ro", "fr"):
            doc = read_json(COMPONENT / "translations" / f"{language}.json")
            translations[language] = dict(flatten(doc))
        english = translations["en"]
        required = {
            "config.step.user.data.host",
            "config.step.reconfigure.data.host",
            "config.error.invalid_host",
            "config.error.cannot_connect",
            "config.error.invalid_response",
            "config.abort.already_configured",
            "config.abort.reconfigure_successful",
            f"options.step.init.data.{const.CONF_WRITABLE}",
            "options.error.invalid_selection",
            "entity.binary_sensor.connected.name",
            "entity.binary_sensor.relay.name",
            "entity.button.refresh.name",
            "entity.sensor.power.name",
            "entity.sensor.current.name",
            "entity.sensor.energy.name",
            "entity.sensor.total_power.name",
            "entity.switch.outlet.name",
        }
        self.assertFalse(required - english.keys(), required - english.keys())
        port_key = r"entity\.\w+\.(relay|outlet|power|current|energy)\.name"
        for language, messages in translations.items():
            with self.subTest(language=language):
                self.assertEqual(messages.keys(), english.keys())
                for key, message in messages.items():
                    self.assertIsInstance(message, str, key)
                    self.assertTrue(message.strip(), key)
                    if re.fullmatch(port_key, key):
                        self.assertIn("{port}", message, key)
                    self.assertCountEqual(
                        re.findall(r"{\w+}", message),
                        re.findall(r"{\w+}", english[key]),
                        key,
                    )


class WritableOutletTests(unittest.TestCase):
    def test_all_64_selections_and_duplicate_values(self):
        self.assertEqual(const.PORTS, PORTS)
        for count in range(len(PORTS) + 1):
            for selection in combinations(PORTS, count):
                values = [str(n) for n in selection]
                result = const.allowed_ports(values)
                self.assertIsInstance(result, frozenset)
                self.assertEqual(result, frozenset(selection))
                self.assertEqual(const.allowed_ports(tuple(values + values)), result)

    def test_invalid_selection_disables_every_write(self):
        for bad in (None, False, 1, 1.0, "0", "7", "-1", "", "01", " 6", "1,2", {}, []):
            with self.subTest(value=bad):
                self.assertEqual(const.allowed_ports(["1", bad]), frozenset())
        for bad in (None, "1", True, 6, {"1"}, {"6": True}):
            self.assertEqual(const.allowed_ports(bad), frozenset())


class DashboardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = ROOT / "dashboard-hacs.yaml"
        dashboard = yaml.safe_load(path.read_text(encoding="utf-8"))
        cls.nodes = list(walk(dashboard))
        cls.sections = dashboard["views"][0]["sections"]

    def test_all_33_ids_belong_to_the_integration(self):
        expected = {CONNECTED, REFRESH, "sensor.sedea_dompower_total_power"}
        for port in PORTS:
            expected.add(f"binary_sensor.sedea_dompower_relay_{port}")
            expected.add(f"switch.sedea_dompower_outlet_{port}")
            for measurement in ("power", "current", "energy"):
                expected.add(f"sensor.sedea_dompower_{measurement}_{port}")
        pattern = r"\b(?:binary_sensor|sensor|switch|button|input_button)\.\w+"
        actual = {
            match
            for node in self.nodes
            if isinstance(node, str)
            for match in re.findall(pattern, node)
            if not match.startswith("switch.turn_") and match != "button.press"
        }
        self.assertEqual(actual, expected)

    def test_outlet_cards_cannot_switch_a_different_outlet(self):
        self.assertEqual(len(self.sections), 6)
        current = {"switch.turn_on": "off", "switch.turn_off": "on"}
        for port, section in enumerate(self.sections, 1):
            card = section["cards"][0]
            self.assertFalse(card["show_header_toggle"])
            rows = card["entities"]
            self.assertEqual(
                {row["entity"] for row in rows if "entity" in row},
                {
                    f"binary_sensor.sedea_dompower_relay_{port}",
                    f"sensor.sedea_dompower_power_{port}",
                    f"sensor.sedea_dompower_current_{port}",
                    f"sensor.sedea_dompower_energy_{port}",
                },
            )
            switch = f"switch.sedea_dompower_outlet_{port}"
            controls = [row for row in rows if row.get("type") == "conditional"]
            self.assertEqual(len(controls), 2)
            for control in controls:
                action = control["row"]["tap_action"]
                self.assertEqual(action["target"], {"entity_id": switch})
                conditions = {c["entity"]: c["state"] for c in control["conditions"]}
                self.assertEqual(
                    conditions, {CONNECTED: "on", switch: current[action["perform_action"]]}
                )

    def test_switch_and_refresh_targets(self):
        actions = [
            node
            for node in self.nodes
            if isinstance(node, dict) and node.get("action") == "perform-action"
        ]
        expected = [("button.press", REFRESH)]
        for port in PORTS:
            entity = f"switch.sedea_dompower_outlet_{port}"
            expected.extend([("switch.turn_on", entity), ("switch.turn_off", entity)])
        actual = []
        for action in actions:
            service = action["perform_action"]
            actual.append((service, action["target"]["entity_id"]))
            if service.startswith("switch."):
                self.assertTrue(action.get("confirmation"))
        self.assertCountEqual(actual, expected)


if __name__ == "__main__":
    unittest.main()
