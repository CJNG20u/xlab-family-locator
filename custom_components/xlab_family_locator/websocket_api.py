"""Authenticated WebSocket API for xLab Family Locator."""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.components import websocket_api
from homeassistant.core import HomeAssistant, callback

from .auth import get_loaded_data, is_active_admin
from .const import (
    MAP_SOURCES,
    PLATFORMS,
    ROLES,
    TRIP_QUERY_DEFAULT_LIMIT,
    TRIP_QUERY_MAX_LIMIT,
    UNIT_SYSTEMS,
    WS_DISCOVER_ENTITIES,
    WS_GET_SNAPSHOT,
    WS_MAP_SOURCE_UPDATE,
    WS_MEMBER_ADD,
    WS_MEMBER_DIAGNOSTICS,
    WS_MEMBER_REMOVE,
    WS_MEMBER_REQUEST_LOCATION,
    WS_MEMBER_SET_SHARING,
    WS_MEMBER_UPDATE,
    WS_SETTINGS_UPDATE,
    WS_SUBSCRIBE,
    WS_TRIPS_PURGE,
    WS_TRIPS_QUERY,
    WS_USERS_LIST,
)
from .coordinator import (
    FamilyLocatorData,
    LocationRequestRateLimited,
    LocationRequestUnavailable,
)
from .discovery import discover_entities_payload
from .models import MemberValidationError


def _send_not_loaded(connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    connection.send_error(
        msg["id"],
        websocket_api.ERR_NOT_FOUND,
        "xLab Family Locator is not configured or is currently unloaded",
    )


def _send_unauthorized(connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    connection.send_error(
        msg["id"],
        websocket_api.ERR_UNAUTHORIZED,
        "You are not authorized to access family location data",
    )


def _get_data(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
    *,
    admin: bool = False,
) -> FamilyLocatorData | None:
    """Resolve data and enforce authorization before every command."""
    data = get_loaded_data(hass)
    if data is None:
        _send_not_loaded(connection, msg)
        return None
    if admin:
        if not is_active_admin(connection.user):
            _send_unauthorized(connection, msg)
            return None
    elif not data.can_view(connection.user):
        _send_unauthorized(connection, msg)
        return None
    return data


@callback
@websocket_api.websocket_command({vol.Required("type"): WS_GET_SNAPSHOT})
def websocket_get_snapshot(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Return the authorized initial family snapshot."""
    data = _get_data(hass, connection, msg)
    if data is None:
        return
    connection.send_result(msg["id"], data.snapshot_for_user(connection.user))


@callback
@websocket_api.websocket_command({vol.Required("type"): WS_SUBSCRIBE})
def websocket_subscribe(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Stream authorized snapshots over this specific connection."""
    data = _get_data(hass, connection, msg)
    if data is None:
        return

    @callback
    def remove_listener() -> None:
        """Remove the in-process listener.

        Home Assistant also iterates connection.subscriptions while closing a
        connection, so this callback must not mutate that dictionary.
        """
        remove()

    @callback
    def forward() -> None:
        current = get_loaded_data(hass)
        if current is None or not current.can_view(connection.user):
            remove_listener()
            connection.subscriptions.pop(msg["id"], None)
            connection.send_error(
                msg["id"],
                websocket_api.ERR_UNAUTHORIZED,
                "Your access to family locations has been revoked",
            )
            return
        connection.send_event(msg["id"], current.snapshot_for_user(connection.user))

    remove = data.async_add_listener(forward)
    connection.subscriptions[msg["id"]] = remove_listener
    connection.send_result(msg["id"])
    forward()


@callback
@websocket_api.require_admin
@websocket_api.websocket_command({vol.Required("type"): WS_DISCOVER_ENTITIES})
@websocket_api.async_response
async def websocket_discover_entities(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Return coordinate-free entities available for enrollment."""
    data = _get_data(hass, connection, msg, admin=True)
    if data is None:
        return
    connection.send_result(msg["id"], discover_entities_payload(hass, data.store.members))


MEMBER_ADD_SCHEMA = {
    vol.Required("type"): WS_MEMBER_ADD,
    vol.Required("name"): str,
    vol.Required("role"): vol.In(ROLES),
    vol.Required("platform"): vol.In(PLATFORMS),
    vol.Optional("device_model", default=""): str,
    vol.Optional("tracker_entity_id", default=""): str,
    vol.Optional("battery_entity_id"): vol.Any(None, str),
    vol.Optional("charging_entity_id"): vol.Any(None, str),
    vol.Optional("activity_entity_id"): vol.Any(None, str),
    vol.Optional("speed_entity_id"): vol.Any(None, str),
    vol.Optional("address_entity_id"): vol.Any(None, str),
    vol.Optional("device_id"): vol.Any(None, str),
    vol.Optional("accent_color"): str,
    vol.Optional("sharing_enabled", default=True): bool,
    vol.Optional("history_shared", default=True): bool,
    vol.Optional("history_user_id"): vol.Any(None, str),
    vol.Required("consent_given"): bool,
}


@websocket_api.require_admin
@websocket_api.websocket_command(MEMBER_ADD_SCHEMA)
@websocket_api.async_response
async def websocket_member_add(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Enroll a family member after explicit consent."""
    data = _get_data(hass, connection, msg, admin=True)
    if data is None:
        return
    payload = {key: value for key, value in msg.items() if key not in ("id", "type")}
    try:
        member = await data.async_add_member(payload)
    except MemberValidationError as err:
        connection.send_error(msg["id"], websocket_api.ERR_INVALID_FORMAT, str(err))
        return
    connection.send_result(msg["id"], {"memberId": member.id})


MEMBER_UPDATE_SCHEMA = {
    vol.Required("type"): WS_MEMBER_UPDATE,
    vol.Required("member_id"): str,
    vol.Optional("name"): str,
    vol.Optional("role"): vol.In(ROLES),
    vol.Optional("platform"): vol.In(PLATFORMS),
    vol.Optional("device_model"): str,
    vol.Optional("tracker_entity_id"): str,
    vol.Optional("battery_entity_id"): vol.Any(None, str),
    vol.Optional("charging_entity_id"): vol.Any(None, str),
    vol.Optional("activity_entity_id"): vol.Any(None, str),
    vol.Optional("speed_entity_id"): vol.Any(None, str),
    vol.Optional("address_entity_id"): vol.Any(None, str),
    vol.Optional("device_id"): vol.Any(None, str),
    vol.Optional("accent_color"): str,
    vol.Optional("sharing_enabled"): bool,
    vol.Optional("history_shared"): bool,
    vol.Optional("history_user_id"): vol.Any(None, str),
}


@websocket_api.require_admin
@websocket_api.websocket_command(MEMBER_UPDATE_SCHEMA)
@websocket_api.async_response
async def websocket_member_update(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Update an enrolled member's mapping or display preferences."""
    data = _get_data(hass, connection, msg, admin=True)
    if data is None:
        return
    member_id = msg["member_id"]
    payload = {key: value for key, value in msg.items() if key not in ("id", "type", "member_id")}
    try:
        await data.async_update_member(member_id, payload)
    except KeyError:
        connection.send_error(msg["id"], websocket_api.ERR_NOT_FOUND, "Member not found")
        return
    except MemberValidationError as err:
        connection.send_error(msg["id"], websocket_api.ERR_INVALID_FORMAT, str(err))
        return
    connection.send_result(msg["id"], {"memberId": member_id})


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): WS_MEMBER_REMOVE,
        vol.Required("member_id"): str,
    }
)
@websocket_api.async_response
async def websocket_member_remove(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Remove an enrolled member."""
    data = _get_data(hass, connection, msg, admin=True)
    if data is None:
        return
    removed = await data.async_remove_member(msg["member_id"])
    if not removed:
        connection.send_error(msg["id"], websocket_api.ERR_NOT_FOUND, "Member not found")
        return
    connection.send_result(msg["id"], {"removed": True})


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): WS_MEMBER_SET_SHARING,
        vol.Required("member_id"): str,
        vol.Required("sharing_enabled"): bool,
    }
)
@websocket_api.async_response
async def websocket_member_set_sharing(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Pause or resume integration-level location sharing."""
    data = _get_data(hass, connection, msg, admin=True)
    if data is None:
        return
    try:
        await data.async_set_sharing(msg["member_id"], msg["sharing_enabled"])
    except KeyError:
        connection.send_error(msg["id"], websocket_api.ERR_NOT_FOUND, "Member not found")
        return
    connection.send_result(
        msg["id"],
        {"memberId": msg["member_id"], "sharingEnabled": msg["sharing_enabled"]},
    )


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): WS_MAP_SOURCE_UPDATE,
        vol.Required("map_source"): vol.In(MAP_SOURCES),
        vol.Optional("map_tile_url", default=""): str,
        vol.Optional("map_attribution", default=""): str,
        vol.Required("external_tiles_consent"): bool,
    }
)
@websocket_api.async_response
async def websocket_map_set_source(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Change the map source with an explicit external-tile opt-in."""
    data = _get_data(hass, connection, msg, admin=True)
    if data is None:
        return
    try:
        await data.async_set_map_source(
            source=msg["map_source"],
            tile_url=msg["map_tile_url"],
            attribution=msg["map_attribution"],
            external_tiles_consent=msg["external_tiles_consent"],
        )
    except MemberValidationError as err:
        connection.send_error(msg["id"], websocket_api.ERR_INVALID_FORMAT, str(err))
        return
    connection.send_result(msg["id"], {"updated": True})


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): WS_MEMBER_REQUEST_LOCATION,
        vol.Required("member_id"): str,
    }
)
@websocket_api.async_response
async def websocket_member_request_location(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Request a rate-limited native Companion location update."""
    data = _get_data(hass, connection, msg, admin=True)
    if data is None:
        return
    try:
        result = await data.async_request_location_update(msg["member_id"])
    except KeyError:
        connection.send_error(msg["id"], websocket_api.ERR_NOT_FOUND, "Member not found")
        return
    except LocationRequestRateLimited as err:
        connection.send_error(msg["id"], "rate_limited", str(err))
        return
    except LocationRequestUnavailable as err:
        connection.send_error(msg["id"], websocket_api.ERR_NOT_SUPPORTED, str(err))
        return
    connection.send_result(msg["id"], result)


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): WS_SETTINGS_UPDATE,
        vol.Optional("unit_system"): vol.In(UNIT_SYSTEMS),
        vol.Optional("show_place_geofences"): bool,
        vol.Optional("show_accuracy"): bool,
    }
)
@websocket_api.async_response
async def websocket_settings_update(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Update display settings that do not require a reload."""
    data = _get_data(hass, connection, msg, admin=True)
    if data is None:
        return
    patch = {key: value for key, value in msg.items() if key not in ("id", "type")}
    try:
        await data.async_update_settings(patch)
    except MemberValidationError as err:
        connection.send_error(msg["id"], websocket_api.ERR_INVALID_FORMAT, str(err))
        return
    connection.send_result(msg["id"], {"updated": True})


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): WS_MEMBER_DIAGNOSTICS,
        vol.Required("member_id"): str,
    }
)
@websocket_api.async_response
async def websocket_member_diagnostics(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Return privacy-safe tracking diagnostics for one member."""
    data = _get_data(hass, connection, msg, admin=True)
    if data is None:
        return
    try:
        result = await data.async_member_diagnostics(connection.user, msg["member_id"])
    except KeyError:
        connection.send_error(msg["id"], websocket_api.ERR_NOT_FOUND, "Member not found")
        return
    except PermissionError:
        _send_unauthorized(connection, msg)
        return
    connection.send_result(msg["id"], result)


@callback
@websocket_api.websocket_command(
    {
        vol.Required("type"): WS_TRIPS_QUERY,
        vol.Optional("member_id"): vol.Any(None, str),
        vol.Required("start"): str,
        vol.Required("end"): str,
        vol.Optional("offset", default=0): vol.All(int, vol.Range(min=0)),
        vol.Optional("limit", default=TRIP_QUERY_DEFAULT_LIMIT): vol.All(
            int, vol.Range(min=1, max=TRIP_QUERY_MAX_LIMIT)
        ),
    }
)
@websocket_api.async_response
async def websocket_trips_query(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Return authorized, bounded trip history."""
    data = _get_data(hass, connection, msg)
    if data is None:
        return
    try:
        start = _parse_iso(msg["start"])
        end = _parse_iso(msg["end"])
    except ValueError:
        connection.send_error(
            msg["id"], websocket_api.ERR_INVALID_FORMAT, "Invalid history date range"
        )
        return
    try:
        result = await data.async_query_trips(
            connection.user,
            member_id=msg.get("member_id"),
            start=start,
            end=end,
            offset=msg["offset"],
            limit=msg["limit"],
        )
    except KeyError:
        connection.send_error(msg["id"], websocket_api.ERR_NOT_FOUND, "Member not found")
        return
    except PermissionError:
        _send_unauthorized(connection, msg)
        return
    connection.send_result(msg["id"], result)


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): WS_TRIPS_PURGE,
        vol.Required("member_id"): str,
    }
)
@websocket_api.async_response
async def websocket_trips_purge(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Delete integration-owned trip records for a member."""
    data = _get_data(hass, connection, msg, admin=True)
    if data is None:
        return
    removed = await data.async_purge_member_trips(msg["member_id"])
    connection.send_result(msg["id"], {"removed": removed})


@websocket_api.require_admin
@websocket_api.websocket_command({vol.Required("type"): WS_USERS_LIST})
@websocket_api.async_response
async def websocket_users_list(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """List Home Assistant users for participant self-history mapping."""
    data = _get_data(hass, connection, msg, admin=True)
    if data is None:
        return
    users = await hass.auth.async_get_users()
    connection.send_result(
        msg["id"],
        {
            "users": [
                {
                    "id": user.id,
                    "name": user.name,
                    "isAdmin": user.is_admin,
                    "isActive": user.is_active,
                }
                for user in users
            ]
        },
    )


COMMANDS = (
    websocket_get_snapshot,
    websocket_subscribe,
    websocket_discover_entities,
    websocket_member_add,
    websocket_member_update,
    websocket_member_remove,
    websocket_member_set_sharing,
    websocket_settings_update,
    websocket_map_set_source,
    websocket_member_request_location,
    websocket_member_diagnostics,
    websocket_trips_query,
    websocket_trips_purge,
    websocket_users_list,
)


@callback
def async_register_websocket_commands(hass: HomeAssistant) -> None:
    """Register all WebSocket commands once per Home Assistant process."""
    for command in COMMANDS:
        websocket_api.async_register_command(hass, command)


def _parse_iso(value: str):
    from datetime import UTC, datetime

    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=UTC)
    return parsed.astimezone(UTC)
