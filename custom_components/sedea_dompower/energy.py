"""Estimate cumulative outlet energy from consecutive power samples."""

from math import isfinite

MAX_GAP_SECONDS = 60
_OUTLETS = 6
_WATT_SECONDS_PER_KWH = 3_600_000


def _valid(value: object) -> bool:
    """Reject missing readings, booleans and non-finite or negative numbers."""
    if isinstance(value, bool) or not isinstance(value, (float, int)):
        return False
    try:
        return value >= 0 and isfinite(value)
    except OverflowError:
        return False


class EnergyAccumulator:
    """Integrate six synchronized power readings, retaining unrounded kWh."""

    def __init__(self) -> None:
        self._totals: tuple[float, ...] = (0.0,) * _OUTLETS
        self._restored: set[int] = set()
        self._previous: tuple[float, tuple[float, ...]] | None = None

    @property
    def totals(self) -> tuple[float, ...]:
        """Return the kWh estimates in outlet order, starting with outlet 1."""
        return self._totals

    def restore(self, index: int, kwh: float) -> None:
        """Add a saved total once per zero-based index, keeping new readings."""
        if (
            isinstance(index, bool)
            or not isinstance(index, int)
            or not 0 <= index < _OUTLETS
            or index in self._restored
            or not _valid(kwh)
        ):
            return
        restored = self._totals[index] + kwh
        if not isfinite(restored):
            return
        totals = list(self._totals)
        totals[index] = restored
        self._totals = tuple(totals)
        self._restored.add(index)

    def disconnect(self) -> None:
        """Break continuity without losing the accumulated energy."""
        self._previous = None

    def update(self, watts: tuple[float, ...], now: float) -> None:
        """Integrate a complete sample using monotonic seconds and trapezoids."""
        if (
            not _valid(now)
            or not isinstance(watts, tuple)
            or len(watts) != _OUTLETS
            or not all(_valid(value) for value in watts)
        ):
            self.disconnect()
            return

        previous = self._previous
        self._previous = (now, watts)
        if previous is None:
            return
        then, before = previous
        elapsed = now - then
        if elapsed < 0:
            self.disconnect()
            return
        if elapsed == 0 or elapsed > MAX_GAP_SECONDS:
            return

        # Scale the readings before summing to avoid overflowing the midpoint.
        scale = elapsed / (2 * _WATT_SECONDS_PER_KWH)
        totals = tuple(
            total + (start * scale + end * scale)
            for total, start, end in zip(self._totals, before, watts, strict=True)
        )
        if all(isfinite(total) for total in totals):
            self._totals = totals
        else:
            self.disconnect()
