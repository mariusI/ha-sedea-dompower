"""Offline checks for the shipped YAML. No device, secrets or network required."""

import ast
import json
import math
import re
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import parse_qs, urlsplit

import yaml
from jinja2 import Environment, StrictUndefined


ROOT = Path(__file__).resolve().parents[1]
STATUS = "sensor.dompower_531006"
HOST = "10.24.37.42"  # Fictional private address for rendering only.
NOW = datetime(2026, 1, 1, 12, 4, tzinfo=timezone.utc)
PORTS = range(1, 7)


class StrictLoader(yaml.SafeLoader):
    def construct_mapping(self, node, deep=False):
        mapping = super().construct_mapping(node, deep=deep)
        if len(node.value) != len(mapping):
            raise ValueError(f"Duplicate YAML key at {node.start_mark}")
        return mapping


def load(name):
    return yaml.load((ROOT / name).read_text(encoding="utf-8"), Loader=StrictLoader)


CFG = load("dompower.yaml")
DASH = load("dashboard.yaml")
POLL, ENTITIES = CFG["template"]
STEPS = POLL["actions"]
STATUS_ENTITY = POLL["sensor"][0]
READ = CFG["rest_command"]["dompower_read"]["url"]
SET = CFG["rest_command"]["dompower_set"]["url"]


def fixture():
    return {
        "response": 511,
        "code": 200,
        "data": {
            "watt": ["1.25", "0.00", "2.75", "0.00", "4.00", "3.50"],
            "amp": ["0.1", "0", "0.2", "0", "0.3", "0.4"],
            "switch": [1, 0, 1, 0, 1, 1],
            "unused": "ignored",
        },
    }


def is_number(value):
    try:
        return math.isfinite(float(value))
    except (TypeError, ValueError, OverflowError):
        return False


def from_json(value, default):
    try:
        return json.loads(value)
    except (TypeError, ValueError):
        return default


ENV = Environment(undefined=StrictUndefined)
ENV.filters.update(regex_match=lambda v, pattern: bool(re.match(pattern, v)), from_json=from_json)
ENV.globals.update(is_number=is_number, as_timestamp=lambda dt: dt.timestamp(), now=lambda: NOW)


def render(source, **variables):
    # Approximate HA's template result parsing, retaining URLs and state strings.
    text = ENV.from_string(source).render(**variables).strip()
    try:
        return ast.literal_eval(text)
    except (SyntaxError, ValueError):
        return text


def poll(body, host=HOST, writable=None, status=200):
    ctx = dict(STEPS[0]["variables"], host=host)
    if writable is not None:
        ctx["writable"] = writable
    for step in STEPS[1:]:
        if "if" in step:
            if render(step["if"][0]["value_template"], **ctx):
                ctx["result"] = {"status": status, "content": body}
            continue
        for key, expression in step["variables"].items():
            ctx[key] = render(expression, **ctx)
    state = render(STATUS_ENTITY["state"], **ctx)
    attrs = {k: render(expr, **ctx) for k, expr in STATUS_ENTITY["attributes"].items()}
    return state, attrs


def context(state, attrs):
    def attr(entity, key):
        assert entity == STATUS
        return attrs.get(key)

    def is_state(entity, value):
        if entity == STATUS:
            return state == value
        assert entity.startswith("binary_sensor.dompower_relay_")
        number = int(entity.rsplit("_", 1)[-1])
        return ("on" if attrs["data"]["switch"][number - 1] else "off") == value

    return dict(state_attr=attr, is_state=is_state, has_value=lambda _: state == "ok")


def walk(value):
    if isinstance(value, dict):
        for v in value.values():
            yield from walk(v)
    elif isinstance(value, list):
        for v in value:
            yield from walk(v)
    else:
        yield value


class PackageTests(unittest.TestCase):
    def test_syntax_and_documented_examples(self):
        for doc in (CFG, DASH):
            for value in walk(doc):
                if isinstance(value, str) and ("{{" in value or "{%" in value):
                    ENV.from_string(value)
        for name in ("docs/YAML.md", "docs/YAML.ro.md"):
            doc = (ROOT / name).read_text(encoding="utf-8")
            sample = re.search(r"```json\n(.*?)\n```", doc, re.S).group(1)
            self.assertEqual(poll(sample)[0], "ok")
            for link in re.findall(r"\]\(([^)#]+)\)", doc):
                if "://" not in link:
                    self.assertTrue(((ROOT / name).parent / link).exists(), link)

    def test_unconfigured_and_read_only_defaults(self):
        defaults = STEPS[0]["variables"]
        self.assertEqual(defaults["host"], "SET_ME")
        self.assertEqual(defaults["writable"], [])
        self.assertEqual(poll(fixture(), defaults["host"])[0], "unconfigured")
        state, attrs = poll(fixture())
        self.assertEqual(attrs["writable"], [])
        for i in PORTS:
            self.assertEqual(render(SET, **context(state, attrs), port=i, level=0),
                             f"http://{HOST}/?cmd=511")

    def test_only_simple_private_ipv4_hosts(self):
        for host in (HOST, "172.16.0.4", "172.31.254.254", "192.168.53.11"):
            self.assertEqual(render(READ, host=host), f"http://{host}/?cmd=511")
        for host in ("", "SET_ME", "127.0.0.1", "172.32.0.4", "172.15.0.4",
                     "10.5.0.255", "10.05.0.5", "10.300.0.4", "192.0.2.3",
                     HOST + ":80", HOST + "/path", HOST + "\n", None, 10):
            self.assertEqual(render(READ, host=host), "")
            self.assertEqual(poll(fixture(), host)[0], "unconfigured")

    def test_normalization_and_metrics(self):
        for body in (fixture(), json.dumps(fixture())):
            state, attrs = poll(body)
            self.assertEqual(state, "ok")
            self.assertEqual(set(attrs["data"]), {"watt", "amp", "switch"})
            ctx = context(state, attrs)
            for i, binary in enumerate(ENTITIES["binary_sensor"]):
                self.assertEqual(render(binary["state"], **ctx), bool(fixture()["data"]["switch"][i]))
            readings = {s["default_entity_id"]: render(s["state"], **ctx)
                        for s in ENTITIES["sensor"]}
            self.assertEqual(readings["sensor.dompower_total_power"], 11.5)
            for i in PORTS:
                for key, kind in (("watt", "power"), ("amp", "current")):
                    self.assertEqual(readings[f"sensor.dompower_{kind}_{i}"],
                                     float(fixture()["data"][key][i - 1]))

    def test_malformed_read_never_enables_control(self):
        bad = [None, "", "not JSON", [], {}, {"code": 200}, dict(fixture(), code=500),
               dict(fixture(), response=200), dict(fixture(), data=None)]
        for field in ("watt", "amp", "switch"):
            for value in (None, {}, "000000", [0] * 5, [0] * 7,
                          [0] * 5 + ["NaN"], [None] * 6, [True] * 6, [-1] * 6):
                packet = fixture()
                packet["data"][field] = value
                bad.append(packet)
        for value in (2, 0.1, "1.0"):
            packet = fixture()
            packet["data"]["switch"][0] = value
            bad.append(packet)
        for body in bad:
            state, attrs = poll(body, writable=[1])
            self.assertEqual(state, "offline")
            self.assertEqual(attrs["data"], {})
            self.assertEqual(attrs["writable"], [])
            self.assertNotIn("cmd=200", render(SET, **context(state, attrs), port=1, level=1))
        self.assertEqual(poll(fixture(), status=503)[0], "offline")
        for group in ENTITIES.values():
            for item in group:
                self.assertFalse(render(item["availability"], **context(*poll(None))))

    def test_six_independent_switches_and_readback(self):
        for i in PORTS:
            ctx = context(*poll(fixture(), writable=[i]))
            for j, switch in enumerate(ENTITIES["switch"], 1):
                self.assertEqual(render(switch["availability"], **ctx), i == j)
                self.assertEqual(render(switch["state"], **ctx), bool(fixture()["data"]["switch"][j-1]))
                for action, level in (("turn_on", 1), ("turn_off", 0)):
                    request, delay, refresh = switch[action]
                    self.assertEqual(request["action"], "rest_command.dompower_set")
                    self.assertEqual(delay["delay"], "00:00:01")
                    self.assertEqual(refresh["target"]["entity_id"], "input_button.dompower_refresh")
                    target = urlsplit(render(SET, **ctx, **request["data"]))
                    self.assertEqual(target.netloc, HOST)
                    query = parse_qs(target.query)
                    if i == j:
                        self.assertEqual(query["cmd"], ["200"])
                        self.assertEqual(json.loads(query["json"][0]), {"port": i, "state": level})
                    else:
                        self.assertEqual(query, {"cmd": ["511"]})

    def test_refuse_invalid_or_stale_writes(self):
        for setting in (True, "1,2", [1, False], [1, 7], [0], [1.0], {"port": 1}):
            self.assertEqual(poll(fixture(), writable=setting)[1]["writable"], [])
        state, attrs = poll(fixture(), writable=[1, 6])
        ctx = context(state, attrs)
        for bad in (0, 7, "1", True, 1.0, None):
            self.assertNotIn("cmd=200", render(SET, **ctx, port=bad, level=0))
        for bad in (-1, 2, "1", True, None):
            self.assertNotIn("cmd=200", render(SET, **ctx, port=6, level=bad))
        self.assertNotIn("cmd=200", render(SET, **ctx))
        attrs["sampled_at"] -= 61
        self.assertNotIn("cmd=200", render(SET, **ctx, port=1, level=1))

    def test_retry_while_offline(self):
        expression = POLL["conditions"][0]["value_template"]
        for age, minute, platform, expected in ((20, 4, "time_pattern", True),
                (300, 4, "time_pattern", False), (300, 5, "time_pattern", True),
                (300, 4, "state", True), (300, 4, "homeassistant", True)):
            current = NOW.replace(minute=minute)
            sensor = SimpleNamespace(last_changed=current - timedelta(seconds=age))
            self.assertEqual(render(expression, now=lambda: current,
                is_state=lambda e, s: e == STATUS and s == "offline",
                states=SimpleNamespace(sensor=SimpleNamespace(dompower_531006=sensor)),
                trigger=SimpleNamespace(platform=platform)), expected)

    def test_dashboard_and_entity_ids(self):
        entities = [STATUS_ENTITY] + sum(ENTITIES.values(), [])
        ids = {e["default_entity_id"] for e in entities}
        self.assertEqual(len(ids), len(entities))
        all_ids = [s["unique_id"] for s in entities + CFG["sensor"]]
        self.assertEqual(len(set(all_ids)), len(all_ids))
        for i, integral in enumerate(CFG["sensor"], 1):
            self.assertEqual(integral["source"], f"sensor.dompower_power_{i}")
            self.assertEqual((integral["unit_prefix"], integral["unit_time"]), ("k", "h"))
            ids.add("sensor." + integral["name"].lower().replace(" ", "_"))
        ids.add("input_button.dompower_refresh")
        refs = {s for s in walk(DASH) if isinstance(s, str)
                and re.fullmatch(r"(?:binary_sensor|sensor|switch|input_button)\.dompower_\w+", s)}
        self.assertEqual(len(refs), 33)
        self.assertEqual(ids, refs)
        for i, section in enumerate(DASH["views"][0]["sections"], 1):
            card = section["cards"][0]
            self.assertFalse(card["show_header_toggle"])
            actions = [item for item in card["entities"] if item.get("type") == "conditional"]
            self.assertEqual(len(actions), 2)
            for row in actions:
                button = row["row"]["tap_action"]
                self.assertIn("confirmation", button)
                self.assertEqual(button["target"]["entity_id"], f"switch.dompower_outlet_{i}")


if __name__ == "__main__":
    unittest.main()
