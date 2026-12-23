"""Exercise cache age through HTTP, the coordinator and published HA states."""

from collections import deque
from datetime import datetime, timedelta, timezone
import logging
from unittest.mock import AsyncMock, MagicMock, patch

from freezegun.api import FrozenDateTimeFactory
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from multidict import CIMultiDict, CIMultiDictProxy
import pytest
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
)

from custom_components.buienalarm.api import BuienalarmApiClient
from custom_components.buienalarm.const import API_ENDPOINT, DOMAIN


def _response(status: int, age: str | None) -> AsyncMock:
    """Return a distinct response with aiohttp-style case-insensitive headers."""
    response = AsyncMock()
    response.__aenter__.return_value = response
    response.status = status
    response.reason = "Service unavailable" if status == 503 else "OK"
    headers = CIMultiDict({"Content-Type": "application/json"})
    if age is not None:
        headers["aGe"] = age
    response.headers = CIMultiDictProxy(headers)
    response.json.return_value = {
        "data": [
            {
                "timestamp": int(datetime.now(timezone.utc).timestamp()),
                "precipitationrate": 2.4,
                "precipitationtype": "rain",
            }
        ]
    }
    return response


async def test_cache_age_across_refreshes(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """Keep one entry loaded; exercise valid, absent, malformed and failed updates."""
    freezer.move_to("2026-11-01T12:00:00Z")
    entries = [
        MockConfigEntry(
            domain=DOMAIN,
            version=2,
            title=f"Location {index}",
            unique_id=f"{latitude}_5.0",
            data={
                "latitude": latitude,
                "longitude": 5.0,
                "refresh_interval": 86400 if index else 300,
            },
        )
        for index, latitude in enumerate((52.0, 53.0))
    ]
    registry = er.async_get(hass)
    cache_entity_ids = []
    for index, entry in enumerate(entries):
        entry.add_to_hass(hass)
        # Enable only this diagnostic entity, as a user would in the registry.
        cache_entity_ids.append(
            registry.async_get_or_create(
                "sensor",
                DOMAIN,
                f"{entry.entry_id}_cache_age",
                config_entry=entry,
                suggested_object_id=f"cache_age_location_{index}",
            ).entity_id
        )

    sequence = [
        (200, "12", "12"),
        (200, "3", "3"),
        (200, "0", "0"),
        (200, None, STATE_UNAVAILABLE),
        (200, "41", "41"),
        (200, "invalid", STATE_UNAVAILABLE),
        (200, "7", "7"),
        (503, "42", STATE_UNAVAILABLE),
        (200, "8", "8"),
    ]
    responses = {
        API_ENDPOINT.format(52.0, 5.0): deque(
            [_response(200, "99")]
            + [_response(status, age) for status, age, _ in sequence]
        ),
        API_ENDPOINT.format(53.0, 5.0): deque(
            [_response(200, "99"), _response(200, "55"), _response(200, "56")]
        ),
    }

    def get(url: str, **_kwargs: object) -> AsyncMock:
        """Consume only mocked responses for the requested entry."""
        return responses[url].popleft()

    with patch("aiohttp.ClientSession.get", side_effect=get) as mock_get:
        assert await hass.config_entries.async_setup(entries[0].entry_id)
        await hass.async_block_till_done()
        assert all(entry.state is ConfigEntryState.LOADED for entry in entries)
        entry, other_entry = entries
        cache_id, other_cache_id = cache_entity_ids
        coordinator = entry.runtime_data
        other_coordinator = other_entry.runtime_data
        forecast_id = registry.async_get_entity_id(
            "sensor", DOMAIN, f"{entry.entry_id}_precipitationrate_now"
        )
        assert forecast_id is not None
        assert hass.states.get(other_cache_id).state == "55"
        for index, (status, _, expected) in enumerate(sequence):
            if index:
                # Fire the normal polling timer; keep the forecast clock fixed
                # so cache metadata is the only changing source measurement.
                async_fire_time_changed(
                    hass, datetime.now(timezone.utc) + timedelta(seconds=301)
                )
                await hass.async_block_till_done()
            assert entry.runtime_data is coordinator
            assert other_entry.runtime_data is other_coordinator
            assert coordinator.last_update_success is (status == 200)
            assert hass.states.get(cache_id).state == expected
            assert hass.states.get(forecast_id).state == (
                "2.4" if status == 200 else STATE_UNAVAILABLE
            )
            if status == 200:
                expected_age = None if expected == STATE_UNAVAILABLE else int(expected)
                assert coordinator.data["cache_age"] == expected_age
            assert hass.states.get(other_cache_id).state == "55"
            assert (
                registry.async_get(cache_id).unique_id == f"{entry.entry_id}_cache_age"
            )
            assert registry.async_get(cache_id).disabled_by is None

        await other_coordinator.async_refresh()
        await hass.async_block_till_done()
        assert hass.states.get(other_cache_id).state == "56"
        assert hass.states.get(cache_id).state == "8"
        assert mock_get.call_count == len(sequence) + 4
        assert all(not pending for pending in responses.values())

        for entry in entries:
            assert await hass.config_entries.async_unload(entry.entry_id)
        await hass.async_block_till_done()


async def test_cache_age_diagnostic_logs(
    hass: HomeAssistant, caplog: pytest.LogCaptureFixture
) -> None:
    """Log only classified Age and seconds, never raw headers or response data."""
    responses = [
        _response(200, "0"),
        _response(200, None),
        _response(200, "private-invalid-age"),
    ]
    for response in responses:
        headers = CIMultiDict(response.headers)
        headers["X-Private"] = "private-header-value"
        response.headers = CIMultiDictProxy(headers)
        response.json.return_value["private"] = "private-payload-value"
    session = MagicMock()
    session.get.side_effect = responses
    client = BuienalarmApiClient(52.0, 5.0, session, hass, entry_id="test-entry")

    with caplog.at_level(logging.DEBUG, logger="custom_components.buienalarm.api"):
        for _ in responses:
            await client.async_get_nowcast()

    assert "Cache Age: status=valid seconds=0" in caplog.text
    assert "Cache Age: status=missing seconds=None" in caplog.text
    assert "Cache Age: status=invalid seconds=None" in caplog.text
    assert "id=test-entry" in caplog.text
    assert "private-invalid-age" not in caplog.text
    assert "private-header-value" not in caplog.text
    assert "private-payload-value" not in caplog.text
