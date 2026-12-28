"""Stable identifiers shared by configuration and entity platforms."""

DOMAIN = "sedea_dompower"
NAME = "SEDEA DOMPOWER"
MODEL = "531006"
PORTS = tuple(range(1, 7))
CONF_WRITABLE = "writable"


def allowed_ports(value: object) -> frozenset[int]:
    """Accept only the string values produced by the multi-select form."""
    if not isinstance(value, (list, tuple)) or not all(
        isinstance(item, str) and item in ("1", "2", "3", "4", "5", "6")
        for item in value
    ):
        return frozenset()
    return frozenset(int(item) for item in value)
