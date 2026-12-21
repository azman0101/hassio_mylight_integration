"""Counter-derived power calculations adapted from acesyde/hassio_mylight_integration."""

from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import patch

from custom_components.mylight_systems.coordinator import (
    MyLightSystemsDataUpdateCoordinator,
    _average_power,
    _powers_from_rates,
)


def test_power_signs_and_missing_values():
    """Positive power enters the house, missing inputs stay unknown."""
    assert _average_power(12.1, 12, 300) == 0
    assert _average_power(0, 100, 0) is None
    assert _powers_from_rates({}, False) == {}
    rates = {"produced": 500, "green": 300, "grid": 100, "returned": 200}
    assert _powers_from_rates(rates, False) == {
        "solar_power": 500,
        "consumption_power": 400,
        "grid_net_power": -100,
        "grid_returned_power": 200,
    }
    battery = _powers_from_rates({"billed": 10, "charge": 100, "discharge": 30, "returned": 0}, True)
    assert battery["msb_net_power"] == -70
    assert battery["grid_net_power"] == 10
    assert "grid_returned_power" not in battery


def test_sampling_window_and_local_day():
    """Short refreshes leave the reference intact and midnight resets it."""
    state = SimpleNamespace(_previous_counters=None, _last_powers={}, has_virtual_battery=False)
    start = datetime(2026, 1, 1, 22, 54, tzinfo=UTC)
    data = SimpleNamespace(
        grid_energy=None,
        grid_energy_without_battery=None,
        msb_charge=None,
        msb_discharge=None,
        green_energy=None,
    )

    def sample(minutes, value, day):
        data.produced_energy = SimpleNamespace(value=value)
        with patch("custom_components.mylight_systems.coordinator.dt_util.utcnow", return_value=start + timedelta(minutes=minutes)):
            return MyLightSystemsDataUpdateCoordinator._compute_powers(state, day, data)

    today = start.date()
    tomorrow = today + timedelta(days=1)
    assert sample(0, 0, today) == {}
    assert sample(1, 6000, today) == {}
    assert sample(5, 30000, today) == {"solar_power": 100}
    assert sample(6, 0, tomorrow) == {}
    assert sample(11, 15000, tomorrow) == {"solar_power": 50}
