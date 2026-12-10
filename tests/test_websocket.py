"""WebSocket authorization, subscription and command tests."""

from __future__ import annotations

from custom_components.xlab_family_locator.const import (
    CONF_ALLOW_NON_ADMIN_VIEWERS,
    CONF_TRIP_HISTORY_VISIBILITY,
    DOMAIN,
    WS_GET_SNAPSHOT,
    WS_MEMBER_ADD,
    WS_MEMBER_REMOVE,
    WS_MEMBER_SET_SHARING,
    WS_SUBSCRIBE,
    WS_TRIPS_PURGE,
    WS_TRIPS_QUERY,
    WS_USERS_LIST,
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


async def test_trip_history_is_admin_only_until_explicitly_shared(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    hass_ws_client,
    hass_read_only_access_token: str,
) -> None:
    add_phone_states(hass)
    admin = await hass_ws_client(hass)
    await admin.send_json({"id": 70, **MEMBER_ADD})
    member_id = (await admin.receive_json())["result"]["memberId"]

    query = {
        "type": WS_TRIPS_QUERY,
        "member_id": member_id,
        "start": "2026-01-01T00:00:00+00:00",
        "end": "2026-12-31T00:00:00+00:00",
    }

    # Default visibility is administrators only, even with viewers allowed.
    hass.config_entries.async_update_entry(
        config_entry,
        options={**config_entry.options, CONF_ALLOW_NON_ADMIN_VIEWERS: True},
    )
    await hass.async_block_till_done()
    viewer = await hass_ws_client(hass, access_token=hass_read_only_access_token)
    await viewer.send_json({"id": 71, **query})
    result = await viewer.receive_json()
    assert result["success"] is False
    assert result["error"]["code"] == "unauthorized"

    # Admin can query and receives an honest Recorder availability report.
    await admin.send_json({"id": 72, **query})
    result = await admin.receive_json()
    assert result["success"] is True
    assert result["result"]["trips"] == []
    assert result["result"]["recorderAvailable"] is False
    assert "Recorder" in (result["result"]["message"] or "")

    # Explicit viewer visibility plus member history sharing grants access.
    hass.config_entries.async_update_entry(
        config_entry,
        options={
            **config_entry.options,
            CONF_ALLOW_NON_ADMIN_VIEWERS: True,
            CONF_TRIP_HISTORY_VISIBILITY: "viewers",
        },
    )
    await hass.async_block_till_done()
    await viewer.send_json({"id": 73, **query})
    result = await viewer.receive_json()
    assert result["success"] is True

    # Pausing member history sharing revokes viewer history immediately.
    await admin.send_json(
        {
            "id": 74,
            "type": "xlab_family_locator/members/update",
            "member_id": member_id,
            "history_shared": False,
        }
    )
    result = await admin.receive_json()
    assert result["success"] is True

    await viewer.send_json({"id": 75, **query})
    result = await viewer.receive_json()
    assert result["success"] is False
    assert result["error"]["code"] == "unauthorized"

    # Viewers can never purge integration-owned trip records.
    await viewer.send_json({"id": 76, "type": WS_TRIPS_PURGE, "member_id": member_id})
    result = await viewer.receive_json()
    assert result["success"] is False
    assert result["error"]["code"] == "unauthorized"

    # User listing for participant self-history mapping is admin-only.
    await admin.send_json({"id": 77, "type": WS_USERS_LIST})
    result = await admin.receive_json()
    assert result["success"] is True
    assert result["result"]["users"]


async def test_member_history_can_be_restricted_to_one_viewer(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    hass_ws_client,
    hass_read_only_access_token: str,
    hass_read_only_user,
) -> None:
    add_phone_states(hass)
    admin = await hass_ws_client(hass)
    await admin.send_json({"id": 80, **MEMBER_ADD})
    member_id = (await admin.receive_json())["result"]["memberId"]

    viewer_user = hass_read_only_user
    hass.config_entries.async_update_entry(
        config_entry,
        options={**config_entry.options, CONF_ALLOW_NON_ADMIN_VIEWERS: True},
    )
    await hass.async_block_till_done()
    await admin.send_json(
        {
            "id": 81,
            "type": "xlab_family_locator/members/update",
            "member_id": member_id,
            "history_user_id": viewer_user.id,
        }
    )
    assert (await admin.receive_json())["success"] is True

    query = {
        "type": WS_TRIPS_QUERY,
        "member_id": member_id,
        "start": "2026-01-01T00:00:00+00:00",
        "end": "2026-12-31T00:00:00+00:00",
    }
    viewer = await hass_ws_client(hass, access_token=hass_read_only_access_token)
    await viewer.send_json({"id": 82, **query})
    assert (await viewer.receive_json())["success"] is True

    # General viewer visibility must not bypass an explicit restriction.
    hass.config_entries.async_update_entry(
        config_entry,
        options={
            **config_entry.options,
            CONF_TRIP_HISTORY_VISIBILITY: "viewers",
        },
    )
    await hass.async_block_till_done()
    await admin.send_json(
        {
            "id": 83,
            "type": "xlab_family_locator/members/update",
            "member_id": member_id,
            "history_user_id": "someone_else",
        }
    )
    assert (await admin.receive_json())["success"] is True
    await viewer.send_json({"id": 84, **query})
    result = await viewer.receive_json()
    assert result["success"] is False
    assert result["error"]["code"] == "unauthorized"


async def test_member_diagnostics_are_admin_only_and_privacy_safe(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    hass_ws_client,
    hass_read_only_access_token: str,
) -> None:
    add_phone_states(hass)
    admin = await hass_ws_client(hass)
    await admin.send_json({"id": 90, **MEMBER_ADD})
    member_id = (await admin.receive_json())["result"]["memberId"]

    await admin.send_json(
        {
            "id": 91,
            "type": "xlab_family_locator/members/diagnostics",
            "member_id": member_id,
        }
    )
    result = await admin.receive_json()
    assert result["success"] is True
    diagnostics = result["result"]
    assert diagnostics["memberId"] == member_id
    assert diagnostics["recorderAvailable"] is False
    assert "latitude" not in str(diagnostics).lower()
    assert "longitude" not in str(diagnostics).lower()
    assert "address" not in str(diagnostics).lower() or "geocodedLocationAvailable" in diagnostics

    viewer = await hass_ws_client(hass, access_token=hass_read_only_access_token)
    await viewer.send_json(
        {
            "id": 92,
            "type": "xlab_family_locator/members/diagnostics",
            "member_id": member_id,
        }
    )
    result = await viewer.receive_json()
    assert result["success"] is False
    assert result["error"]["code"] == "unauthorized"


async def test_custom_places_alerts_and_history_over_websocket(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    hass_ws_client,
    hass_read_only_access_token: str,
) -> None:
    add_phone_states(hass)
    client = await hass_ws_client(hass)
    await client.send_json({"id": 100, **MEMBER_ADD})
    member_id = (await client.receive_json())["result"]["memberId"]

    await client.send_json(
        {
            "id": 101,
            "type": "xlab_family_locator/places/add",
            "name": "Synthetic School",
            "lat": 45.51,
            "lng": -122.59,
            "radius_meters": 150,
            "icon": "mdi:school",
            "description": "Synthetic",
        }
    )
    place = (await client.receive_json())["result"]["place"]
    assert place["source"] == "custom"

    await client.send_json(
        {
            "id": 102,
            "type": "xlab_family_locator/alerts/add",
            "name": "Arrival test",
            "member_id": member_id,
            "alert_type": "arrival",
            "place_id": place["id"],
            "recipient_member_ids": [member_id],
            "days": ["mon", "tue", "wed", "thu", "fri", "sat", "sun"],
        }
    )
    alert = (await client.receive_json())["result"]["alert"]
    assert alert["placeId"] == place["id"]

    await client.send_json({"id": 103, "type": WS_GET_SNAPSHOT})
    snapshot = (await client.receive_json())["result"]
    assert any(item["id"] == place["id"] for item in snapshot["places"])
    assert any(item["id"] == alert["id"] for item in snapshot["alerts"])

    await client.send_json(
        {
            "id": 104,
            "type": "xlab_family_locator/alerts/test",
            "alert_id": alert["id"],
        }
    )
    result = await client.receive_json()
    assert result["success"] is True
    assert result["result"]["result"] == "failed"

    await client.send_json({"id": 105, "type": "xlab_family_locator/alerts/history"})
    history = (await client.receive_json())["result"]
    assert history["total"] == 1
    assert history["events"][0]["result"] == "failed"

    # Removing the place removes dependent rules.
    await client.send_json(
        {
            "id": 106,
            "type": "xlab_family_locator/places/remove",
            "place_id": place["id"],
        }
    )
    assert (await client.receive_json())["success"] is True
    await client.send_json({"id": 107, "type": WS_GET_SNAPSHOT})
    snapshot = (await client.receive_json())["result"]
    assert not any(item["id"] == alert["id"] for item in snapshot["alerts"])

    viewer = await hass_ws_client(hass, access_token=hass_read_only_access_token)
    await viewer.send_json(
        {
            "id": 108,
            "type": "xlab_family_locator/places/add",
            "name": "Unauthorized",
            "lat": 0,
            "lng": 0,
            "radius_meters": 100,
        }
    )
    denied = await viewer.receive_json()
    assert denied["success"] is False
    assert denied["error"]["code"] == "unauthorized"

    await viewer.send_json({"id": 109, "type": "xlab_family_locator/alerts/history"})
    denied = await viewer.receive_json()
    assert denied["success"] is False
    assert denied["error"]["code"] == "unauthorized"


async def test_safety_center_websocket_flow_and_permissions(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    hass_ws_client,
    hass_read_only_access_token: str,
) -> None:
    add_phone_states(hass)
    client = await hass_ws_client(hass)
    await client.send_json({"id": 120, **MEMBER_ADD})
    member_id = (await client.receive_json())["result"]["memberId"]

    await client.send_json(
        {
            "id": 121,
            "type": "xlab_family_locator/safety/settings/update",
            "enabled": True,
            "contact_member_ids": [member_id],
            "include_location": True,
            "cancellation_seconds": 10,
        }
    )
    result = await client.receive_json()
    assert result["success"] is True
    assert result["result"]["enabled"] is True

    await client.send_json(
        {
            "id": 122,
            "type": "xlab_family_locator/safety/trigger",
            "event_type": "sos",
            "member_id": member_id,
            "message": "Synthetic test",
        }
    )
    result = await client.receive_json()
    assert result["success"] is True
    event_id = result["result"]["event"]["id"]
    assert result["result"]["event"]["notificationResult"] == "failed"

    await client.send_json(
        {"id": 123, "type": "xlab_family_locator/safety/ack", "event_id": event_id}
    )
    result = await client.receive_json()
    assert result["result"]["event"]["status"] == "acknowledged"

    await client.send_json(
        {
            "id": 124,
            "type": "xlab_family_locator/safety/resolve",
            "event_id": event_id,
            "note": "Resolved",
        }
    )
    result = await client.receive_json()
    assert result["result"]["event"]["status"] == "resolved"

    await client.send_json({"id": 125, "type": "xlab_family_locator/safety/history"})
    history = (await client.receive_json())["result"]
    assert history["total"] == 1

    viewer = await hass_ws_client(hass, access_token=hass_read_only_access_token)
    await viewer.send_json({"id": 126, "type": "xlab_family_locator/safety/status"})
    denied = await viewer.receive_json()
    assert denied["success"] is False
    assert denied["error"]["code"] == "unauthorized"
