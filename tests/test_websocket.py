"""WebSocket authorization, subscription and command tests."""

from __future__ import annotations

from custom_components.xlab_family_locator.const import (
    CONF_ALLOW_NON_ADMIN_VIEWERS,
    DOMAIN,
    WS_GET_SNAPSHOT,
    WS_MEMBER_ADD,
    WS_MEMBER_REMOVE,
    WS_MEMBER_SET_SHARING,
    WS_SUBSCRIBE,
)
from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry


def add_phone_states(hass: HomeAssistant) -> None:
    hass.states.async_set(
        "device_tracker.phone",
        "not_home",
        {
            "friendly_name": "Phone",
            "latitude": 45.5,
            "longitude": -122.6,
            "gps_accuracy": 15,
        },
    )
    hass.states.async_set(
        "sensor.phone_battery_level",
        "55",
        {"friendly_name": "Phone Battery", "unit_of_measurement": "%"},
    )


MEMBER_ADD = {
    "type": WS_MEMBER_ADD,
    "name": "Test Person",
    "role": "member",
    "platform": "android",
    "device_model": "Test Phone",
    "tracker_entity_id": "device_tracker.phone",
    "battery_entity_id": "sensor.phone_battery_level",
    "consent_given": True,
}


async def test_admin_snapshot_and_member_commands(
    hass: HomeAssistant, config_entry: MockConfigEntry, hass_ws_client
) -> None:
    add_phone_states(hass)
    client = await hass_ws_client(hass)

    await client.send_json({"id": 1, "type": WS_GET_SNAPSHOT})
    result = await client.receive_json()
    assert result["success"] is True
    assert result["result"]["origin"] == "home_assistant"

    await client.send_json({"id": 2, **MEMBER_ADD})
    result = await client.receive_json()
    assert result["success"] is True
    member_id = result["result"]["memberId"]

    await client.send_json({"id": 3, "type": WS_GET_SNAPSHOT})
    result = await client.receive_json()
    assert result["result"]["members"][0]["id"] == member_id

    await client.send_json(
        {
            "id": 4,
            "type": WS_MEMBER_SET_SHARING,
            "member_id": member_id,
            "sharing_enabled": False,
        }
    )
    result = await client.receive_json()
    assert result["success"] is True

    await client.send_json({"id": 5, "type": WS_GET_SNAPSHOT})
    result = await client.receive_json()
    assert result["result"]["members"][0]["location"] is None
    assert result["result"]["members"][0]["signalQuality"] == "paused"

    await client.send_json({"id": 6, "type": WS_MEMBER_REMOVE, "member_id": member_id})
    result = await client.receive_json()
    assert result["success"] is True


async def test_non_admin_is_denied_by_default(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    hass_ws_client,
    hass_read_only_access_token: str,
) -> None:
    client = await hass_ws_client(hass, access_token=hass_read_only_access_token)

    await client.send_json({"id": 1, "type": WS_GET_SNAPSHOT})
    result = await client.receive_json()
    assert result["success"] is False
    assert result["error"]["code"] == "unauthorized"

    await client.send_json({"id": 2, "type": WS_SUBSCRIBE})
    result = await client.receive_json()
    assert result["success"] is False
    assert result["error"]["code"] == "unauthorized"


async def test_non_admin_viewer_option_allows_snapshot(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    hass_ws_client,
    hass_read_only_access_token: str,
) -> None:
    hass.config_entries.async_update_entry(
        config_entry,
        options={**config_entry.options, CONF_ALLOW_NON_ADMIN_VIEWERS: True},
    )
    await hass.async_block_till_done()

    client = await hass_ws_client(hass, access_token=hass_read_only_access_token)
    await client.send_json({"id": 1, "type": WS_GET_SNAPSHOT})
    result = await client.receive_json()
    assert result["success"] is True
    assert result["result"]["viewer"]["isAdmin"] is False
    assert result["result"]["viewer"]["canView"] is True


async def test_non_admin_cannot_change_configuration(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    hass_ws_client,
    hass_read_only_access_token: str,
) -> None:
    client = await hass_ws_client(hass, access_token=hass_read_only_access_token)
    await client.send_json({"id": 1, **MEMBER_ADD})
    result = await client.receive_json()
    assert result["success"] is False
    assert result["error"]["code"] == "unauthorized"


async def test_subscription_updates_and_revocation(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    hass_ws_client,
    hass_read_only_access_token: str,
) -> None:
    hass.config_entries.async_update_entry(
        config_entry,
        options={**config_entry.options, CONF_ALLOW_NON_ADMIN_VIEWERS: True},
    )
    await hass.async_block_till_done()
    client = await hass_ws_client(hass, access_token=hass_read_only_access_token)

    await client.send_json({"id": 10, "type": WS_SUBSCRIBE})
    result = await client.receive_json()
    assert result["success"] is True
    event = await client.receive_json()
    assert event["type"] == "event"
    assert event["event"]["origin"] == "home_assistant"

    # Revoke viewer access while the subscription is live.
    hass.config_entries.async_update_entry(
        config_entry,
        options={**config_entry.options, CONF_ALLOW_NON_ADMIN_VIEWERS: False},
    )
    await hass.async_block_till_done()

    revoked = await client.receive_json()
    assert revoked["success"] is False
    assert revoked["error"]["code"] == "unauthorized"


async def test_commands_fail_closed_after_unload(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    hass_ws_client,
) -> None:
    await hass.config_entries.async_unload(config_entry.entry_id)
    await hass.async_block_till_done()

    client = await hass_ws_client(hass)
    await client.send_json({"id": 1, "type": WS_GET_SNAPSHOT})
    result = await client.receive_json()
    assert result["success"] is False
    assert result["error"]["code"] == "not_found"
    assert DOMAIN in hass.data


async def test_disconnect_cleans_up_subscription(
    hass: HomeAssistant, config_entry: MockConfigEntry, hass_ws_client
) -> None:
    data = hass.data[DOMAIN][config_entry.entry_id]
    client = await hass_ws_client(hass)
    await client.send_json({"id": 30, "type": WS_SUBSCRIBE})
    assert (await client.receive_json())["success"] is True
    assert (await client.receive_json())["type"] == "event"
    assert data._listeners

    await client.close()
    await hass.async_block_till_done()
    assert not data._listeners


async def test_map_source_requires_consent_over_websocket(
    hass: HomeAssistant, config_entry: MockConfigEntry, hass_ws_client
) -> None:
    client = await hass_ws_client(hass)
    await client.send_json(
        {
            "id": 40,
            "type": "xlab_family_locator/map/set_source",
            "map_source": "openfreemap_dark",
            "map_tile_url": "",
            "map_attribution": "© OpenStreetMap contributors · OpenMapTiles · OpenFreeMap",
            "external_tiles_consent": False,
        }
    )
    result = await client.receive_json()
    assert result["success"] is False
    assert result["error"]["code"] == "invalid_format"

    await client.send_json(
        {
            "id": 41,
            "type": "xlab_family_locator/map/set_source",
            "map_source": "openfreemap_dark",
            "map_tile_url": "",
            "map_attribution": "© OpenStreetMap contributors · OpenMapTiles · OpenFreeMap",
            "external_tiles_consent": True,
        }
    )
    result = await client.receive_json()
    assert result["success"] is True

    await client.send_json({"id": 42, "type": WS_GET_SNAPSHOT})
    result = await client.receive_json()
    assert result["result"]["settings"]["mapSource"] == "openfreemap_dark"
    assert (
        result["result"]["settings"]["mapStyleUrl"] == "https://tiles.openfreemap.org/styles/dark"
    )
    assert result["result"]["settings"]["externalTilesConsent"] is True


async def test_request_location_fails_without_native_target(
    hass: HomeAssistant, config_entry: MockConfigEntry, hass_ws_client
) -> None:
    add_phone_states(hass)
    client = await hass_ws_client(hass)
    await client.send_json({"id": 50, **MEMBER_ADD})
    result = await client.receive_json()
    member_id = result["result"]["memberId"]

    await client.send_json(
        {
            "id": 51,
            "type": "xlab_family_locator/members/request_location",
            "member_id": member_id,
        }
    )
    result = await client.receive_json()
    assert result["success"] is False
    assert result["error"]["code"] == "not_supported"


async def test_non_admin_cannot_request_location(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    hass_ws_client,
    hass_read_only_access_token: str,
) -> None:
    client = await hass_ws_client(hass, access_token=hass_read_only_access_token)
    await client.send_json(
        {
            "id": 60,
            "type": "xlab_family_locator/members/request_location",
            "member_id": "member_any",
        }
    )
    result = await client.receive_json()
    assert result["success"] is False
    assert result["error"]["code"] == "unauthorized"
