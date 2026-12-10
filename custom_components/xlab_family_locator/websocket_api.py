"""Authenticated WebSocket API for xLab Family Locator."""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.components import websocket_api
from homeassistant.core import HomeAssistant, callback

from .alerts import AlertValidationError
from .auth import get_loaded_data, is_active_admin
from .const import (
    MAP_SOURCES,
    PLATFORMS,
    ROLES,
    SAFETY_EVENT_TYPES,
    TRIP_QUERY_DEFAULT_LIMIT,
    TRIP_QUERY_MAX_LIMIT,
    UNIT_SYSTEMS,
    WS_ALERTS_ADD,
    WS_ALERTS_HISTORY,
    WS_ALERTS_HISTORY_CLEAR,
    WS_ALERTS_REMOVE,
    WS_ALERTS_SET_PAUSED,
    WS_ALERTS_TEST,
    WS_ALERTS_UPDATE,
    WS_DIAGNOSTICS_EXPORT,
    WS_DISCOVER_ENTITIES,
    WS_GET_SNAPSHOT,
    WS_MAP_SOURCE_UPDATE,
    WS_MEMBER_ADD,
    WS_MEMBER_DIAGNOSTICS,
    WS_MEMBER_REMOVE,
    WS_MEMBER_REQUEST_LOCATION,
    WS_MEMBER_SET_SHARING,
    WS_MEMBER_UPDATE,
    WS_NOTIFICATION_TARGETS,
    WS_PLACES_ADD,
    WS_PLACES_REMOVE,
    WS_PLACES_UPDATE,
    WS_ROUTING_ROUTE,
    WS_SAFETY_ACK,
    WS_SAFETY_CANCEL,
    WS_SAFETY_HISTORY,
    WS_SAFETY_RESOLVE,
    WS_SAFETY_SETTINGS_UPDATE,
    WS_SAFETY_STATUS,
    WS_SAFETY_TEST,
    WS_SAFETY_TRIGGER,
    WS_SETTINGS_UPDATE,
    WS_SUBSCRIBE,
    WS_TRIPS_EXPORT,
    WS_TRIPS_PURGE,
    WS_TRIPS_QUERY,
    WS_TRIPS_REMOVE,
    WS_USERS_LIST,
)
from .coordinator import (
    FamilyLocatorData,
    LocationRequestRateLimited,
    LocationRequestUnavailable,
)
from .discovery import discover_entities_payload
from .models import MemberValidationError
from .routing import RoutingUnavailable
from .safety import SafetyValidationError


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
    data.async_notify()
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
    data.async_notify()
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
        vol.Required("type"): WS_TRIPS_REMOVE,
        vol.Required("trip_ids"): [str],
    }
)
@websocket_api.async_response
async def websocket_trips_remove(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Delete selected integration-owned trip records."""
    data = _get_data(hass, connection, msg, admin=True)
    if data is None:
        return
    removed = await data.async_remove_trips(msg["trip_ids"])
    connection.send_result(msg["id"], {"removed": removed})


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): WS_TRIPS_EXPORT,
        vol.Optional("member_id"): vol.Any(None, str),
        vol.Required("start"): str,
        vol.Required("end"): str,
        vol.Required("format"): vol.In(("csv", "gpx")),
    }
)
@websocket_api.async_response
async def websocket_trips_export(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Export authorized trip history locally without uploading it."""
    data = _get_data(hass, connection, msg, admin=True)
    if data is None:
        return
    try:
        start = _parse_iso(msg["start"])
        end = _parse_iso(msg["end"])
    except ValueError:
        connection.send_error(
            msg["id"], websocket_api.ERR_INVALID_FORMAT, "Invalid export date range"
        )
        return
    try:
        result = await data.async_export_trips(
            connection.user,
            member_id=msg.get("member_id"),
            start=start,
            end=end,
            fmt=msg["format"],
        )
    except PermissionError:
        _send_unauthorized(connection, msg)
        return
    connection.send_result(msg["id"], result)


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
    data.async_notify()
    connection.send_result(msg["id"], result)


PLACE_ADD_SCHEMA = {
    vol.Required("type"): WS_PLACES_ADD,
    vol.Required("name"): str,
    vol.Required("lat"): vol.Coerce(float),
    vol.Required("lng"): vol.Coerce(float),
    vol.Required("radius_meters"): vol.Coerce(float),
    vol.Optional("icon", default="mdi:map-marker"): str,
    vol.Optional("description", default=""): str,
}

PLACE_UPDATE_SCHEMA = {
    vol.Required("type"): WS_PLACES_UPDATE,
    vol.Required("place_id"): str,
    vol.Optional("name"): str,
    vol.Optional("lat"): vol.Coerce(float),
    vol.Optional("lng"): vol.Coerce(float),
    vol.Optional("radius_meters"): vol.Coerce(float),
    vol.Optional("icon"): str,
    vol.Optional("description"): str,
}

ALERT_COMMON_FIELDS = {
    vol.Optional("place_id"): vol.Any(None, str),
    vol.Optional("scheduled_time"): vol.Any(None, str),
    vol.Optional("battery_threshold"): vol.Any(None, int),
    vol.Optional("unavailable_minutes"): vol.Any(None, int),
    vol.Optional("days"): [str],
    vol.Optional("active_start"): vol.Any(None, str),
    vol.Optional("active_end"): vol.Any(None, str),
    vol.Optional("grace_minutes"): int,
    vol.Optional("cooldown_minutes"): int,
    vol.Optional("exception_dates"): [str],
    vol.Optional("paused"): bool,
}

ALERT_FIELDS = {
    vol.Optional("name"): str,
    vol.Optional("member_id"): str,
    vol.Optional("alert_type"): str,
    vol.Optional("recipient_member_ids"): [str],
    **ALERT_COMMON_FIELDS,
}


@websocket_api.require_admin
@websocket_api.websocket_command(PLACE_ADD_SCHEMA)
@websocket_api.async_response
async def websocket_place_add(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Create an integration-owned custom place."""
    data = _get_data(hass, connection, msg, admin=True)
    if data is None:
        return
    try:
        place = await data.alert_manager.async_add_place(
            {key: value for key, value in msg.items() if key not in ("id", "type")}
        )
    except AlertValidationError as err:
        connection.send_error(msg["id"], websocket_api.ERR_INVALID_FORMAT, str(err))
        return
    data.async_notify()
    connection.send_result(msg["id"], {"place": place.to_payload()})


@websocket_api.require_admin
@websocket_api.websocket_command(PLACE_UPDATE_SCHEMA)
@websocket_api.async_response
async def websocket_place_update(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Update an integration-owned custom place."""
    data = _get_data(hass, connection, msg, admin=True)
    if data is None:
        return
    try:
        place = await data.alert_manager.async_update_place(
            msg["place_id"],
            {key: value for key, value in msg.items() if key not in ("id", "type", "place_id")},
        )
    except KeyError:
        connection.send_error(msg["id"], websocket_api.ERR_NOT_FOUND, "Place not found")
        return
    except AlertValidationError as err:
        connection.send_error(msg["id"], websocket_api.ERR_INVALID_FORMAT, str(err))
        return
    data.async_notify()
    connection.send_result(msg["id"], {"place": place.to_payload()})


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): WS_PLACES_REMOVE,
        vol.Required("place_id"): str,
    }
)
@websocket_api.async_response
async def websocket_place_remove(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Delete a custom place and any rules that reference it."""
    data = _get_data(hass, connection, msg, admin=True)
    if data is None:
        return
    removed = await data.alert_manager.async_remove_place(msg["place_id"])
    if not removed:
        connection.send_error(msg["id"], websocket_api.ERR_NOT_FOUND, "Place not found")
        return
    data.async_notify()
    connection.send_result(msg["id"], {"removed": True})


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): WS_ALERTS_ADD,
        vol.Required("name"): str,
        vol.Required("member_id"): str,
        vol.Required("alert_type"): str,
        vol.Required("recipient_member_ids"): [str],
        **ALERT_COMMON_FIELDS,
    }
)
@websocket_api.async_response
async def websocket_alert_add(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Create an alert rule."""
    data = _get_data(hass, connection, msg, admin=True)
    if data is None:
        return
    try:
        rule = await data.alert_manager.async_add_alert(
            {key: value for key, value in msg.items() if key not in ("id", "type")},
            data.store.members,
        )
    except AlertValidationError as err:
        connection.send_error(msg["id"], websocket_api.ERR_INVALID_FORMAT, str(err))
        return
    data.async_notify()
    connection.send_result(msg["id"], {"alert": rule.to_payload()})


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): WS_ALERTS_UPDATE,
        vol.Required("alert_id"): str,
        **ALERT_FIELDS,
    }
)
@websocket_api.async_response
async def websocket_alert_update(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Update an alert rule."""
    data = _get_data(hass, connection, msg, admin=True)
    if data is None:
        return
    try:
        rule = await data.alert_manager.async_update_alert(
            msg["alert_id"],
            {key: value for key, value in msg.items() if key not in ("id", "type", "alert_id")},
            data.store.members,
        )
    except KeyError:
        connection.send_error(msg["id"], websocket_api.ERR_NOT_FOUND, "Alert not found")
        return
    except AlertValidationError as err:
        connection.send_error(msg["id"], websocket_api.ERR_INVALID_FORMAT, str(err))
        return
    data.async_notify()
    connection.send_result(msg["id"], {"alert": rule.to_payload()})


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): WS_ALERTS_REMOVE,
        vol.Required("alert_id"): str,
    }
)
@websocket_api.async_response
async def websocket_alert_remove(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Delete an alert rule."""
    data = _get_data(hass, connection, msg, admin=True)
    if data is None:
        return
    removed = await data.alert_manager.async_remove_alert(msg["alert_id"])
    if not removed:
        connection.send_error(msg["id"], websocket_api.ERR_NOT_FOUND, "Alert not found")
        return
    data.async_notify()
    connection.send_result(msg["id"], {"removed": True})


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): WS_ALERTS_SET_PAUSED,
        vol.Required("alert_id"): str,
        vol.Required("paused"): bool,
    }
)
@websocket_api.async_response
async def websocket_alert_set_paused(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Pause or resume an alert rule."""
    data = _get_data(hass, connection, msg, admin=True)
    if data is None:
        return
    try:
        rule = await data.alert_manager.async_set_alert_paused(msg["alert_id"], msg["paused"])
    except KeyError:
        connection.send_error(msg["id"], websocket_api.ERR_NOT_FOUND, "Alert not found")
        return
    except AlertValidationError as err:
        connection.send_error(msg["id"], websocket_api.ERR_INVALID_FORMAT, str(err))
        return
    data.async_notify()
    connection.send_result(msg["id"], {"alert": rule.to_payload()})


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): WS_ALERTS_HISTORY,
        vol.Optional("offset", default=0): vol.All(int, vol.Range(min=0)),
        vol.Optional("limit", default=50): vol.All(int, vol.Range(min=1, max=100)),
    }
)
@websocket_api.async_response
async def websocket_alert_history(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Return bounded, admin-only alert event history."""
    data = _get_data(hass, connection, msg, admin=True)
    if data is None:
        return
    connection.send_result(
        msg["id"],
        data.alert_manager.history_payload(msg["offset"], msg["limit"]),
    )


@websocket_api.require_admin
@websocket_api.websocket_command({vol.Required("type"): WS_ALERTS_HISTORY_CLEAR})
@websocket_api.async_response
async def websocket_alert_history_clear(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Clear integration-owned alert history."""
    data = _get_data(hass, connection, msg, admin=True)
    if data is None:
        return
    removed = await data.alert_manager.async_clear_history()
    data.async_notify()
    connection.send_result(msg["id"], {"removed": removed})


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): WS_ALERTS_TEST,
        vol.Required("alert_id"): str,
    }
)
@websocket_api.async_response
async def websocket_alert_test(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Send a best-effort test notification to an alert's recipients."""
    data = _get_data(hass, connection, msg, admin=True)
    if data is None:
        return
    try:
        result = await data.alert_manager.async_test_notification(
            msg["alert_id"], data.store.members, data.options
        )
    except KeyError as err:
        connection.send_error(
            msg["id"],
            websocket_api.ERR_NOT_FOUND,
            "Alert or member not found" if "alert" in str(err) else "Member not found",
        )
        return
    data.async_notify()
    connection.send_result(msg["id"], result)


@websocket_api.require_admin
@websocket_api.websocket_command({vol.Required("type"): WS_NOTIFICATION_TARGETS})
@websocket_api.async_response
async def websocket_notification_targets(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """List enrolled Companion notification recipients without service names."""
    data = _get_data(hass, connection, msg, admin=True)
    if data is None:
        return
    connection.send_result(
        msg["id"],
        {"targets": data.alert_manager.notification_targets(data.store.members)},
    )


@websocket_api.require_admin
@websocket_api.websocket_command({vol.Required("type"): WS_DIAGNOSTICS_EXPORT})
@websocket_api.async_response
async def websocket_diagnostics_export(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Return a privacy-safe diagnostic document."""
    data = _get_data(hass, connection, msg, admin=True)
    if data is None:
        return
    try:
        result = await data.async_export_diagnostics(connection.user)
    except PermissionError:
        _send_unauthorized(connection, msg)
        return
    connection.send_result(msg["id"], result)


@callback
@websocket_api.websocket_command(
    {
        vol.Required("type"): WS_ROUTING_ROUTE,
        vol.Required("member_id"): str,
        vol.Required("place_id"): str,
    }
)
@websocket_api.async_response
async def websocket_routing_route(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Return an explicitly enabled estimated road route."""
    data = _get_data(hass, connection, msg)
    if data is None:
        return
    try:
        result = await data.async_route_to_place(connection.user, msg["member_id"], msg["place_id"])
    except PermissionError:
        _send_unauthorized(connection, msg)
        return
    except KeyError:
        connection.send_error(msg["id"], websocket_api.ERR_NOT_FOUND, "Member or place not found")
        return
    except RoutingUnavailable as err:
        connection.send_error(msg["id"], websocket_api.ERR_NOT_SUPPORTED, str(err))
        return
    connection.send_result(msg["id"], result)


@websocket_api.require_admin
@websocket_api.websocket_command({vol.Required("type"): WS_SAFETY_STATUS})
@websocket_api.async_response
async def websocket_safety_status(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Return Safety Center settings and active events."""
    data = _get_data(hass, connection, msg, admin=True)
    if data is None:
        return
    connection.send_result(msg["id"], data.safety_manager.status_payload())


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): WS_SAFETY_TRIGGER,
        vol.Required("event_type"): vol.In(SAFETY_EVENT_TYPES),
        vol.Required("member_id"): str,
        vol.Optional("message", default=""): str,
    }
)
@websocket_api.async_response
async def websocket_safety_trigger(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Trigger a manual SOS or voluntary check-in."""
    data = _get_data(hass, connection, msg, admin=True)
    if data is None:
        return
    try:
        result = await data.safety_manager.async_trigger(
            msg["event_type"],
            msg["member_id"],
            msg["message"],
            data.store.members,
            data.options,
        )
    except SafetyValidationError as err:
        connection.send_error(msg["id"], websocket_api.ERR_INVALID_FORMAT, str(err))
        return
    data.async_notify()
    connection.send_result(msg["id"], {"event": result})


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): WS_SAFETY_ACK,
        vol.Required("event_id"): str,
    }
)
@websocket_api.async_response
async def websocket_safety_ack(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Acknowledge a safety event from the authenticated administrator."""
    data = _get_data(hass, connection, msg, admin=True)
    if data is None:
        return
    try:
        event = await data.safety_manager.async_acknowledge(msg["event_id"], connection.user.id)
    except KeyError:
        connection.send_error(msg["id"], websocket_api.ERR_NOT_FOUND, "Safety event not found")
        return
    except SafetyValidationError as err:
        connection.send_error(msg["id"], websocket_api.ERR_INVALID_FORMAT, str(err))
        return
    data.async_notify()
    connection.send_result(msg["id"], {"event": event.to_payload()})


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): WS_SAFETY_CANCEL,
        vol.Required("event_id"): str,
    }
)
@websocket_api.async_response
async def websocket_safety_cancel(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Cancel an active safety event."""
    data = _get_data(hass, connection, msg, admin=True)
    if data is None:
        return
    try:
        event = await data.safety_manager.async_cancel(msg["event_id"], connection.user.id)
    except KeyError:
        connection.send_error(msg["id"], websocket_api.ERR_NOT_FOUND, "Safety event not found")
        return
    except SafetyValidationError as err:
        connection.send_error(msg["id"], websocket_api.ERR_INVALID_FORMAT, str(err))
        return
    data.async_notify()
    connection.send_result(msg["id"], {"event": event.to_payload()})


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): WS_SAFETY_RESOLVE,
        vol.Required("event_id"): str,
        vol.Optional("note", default=""): str,
    }
)
@websocket_api.async_response
async def websocket_safety_resolve(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Resolve an active safety event."""
    data = _get_data(hass, connection, msg, admin=True)
    if data is None:
        return
    try:
        event = await data.safety_manager.async_resolve(
            msg["event_id"], connection.user.id, msg["note"]
        )
    except KeyError:
        connection.send_error(msg["id"], websocket_api.ERR_NOT_FOUND, "Safety event not found")
        return
    except SafetyValidationError as err:
        connection.send_error(msg["id"], websocket_api.ERR_INVALID_FORMAT, str(err))
        return
    data.async_notify()
    connection.send_result(msg["id"], {"event": event.to_payload()})


@websocket_api.require_admin
@websocket_api.websocket_command({vol.Required("type"): WS_SAFETY_TEST})
@websocket_api.async_response
async def websocket_safety_test(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Send a best-effort test notification to safety contacts."""
    data = _get_data(hass, connection, msg, admin=True)
    if data is None:
        return
    result = await data.safety_manager.async_test_notification(data.store.members)
    connection.send_result(msg["id"], result)


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): WS_SAFETY_HISTORY,
        vol.Optional("offset", default=0): vol.All(int, vol.Range(min=0)),
        vol.Optional("limit", default=50): vol.All(int, vol.Range(min=1, max=100)),
    }
)
@websocket_api.async_response
async def websocket_safety_history(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Return bounded safety history."""
    data = _get_data(hass, connection, msg, admin=True)
    if data is None:
        return
    connection.send_result(
        msg["id"],
        data.safety_manager.history_payload(msg["offset"], msg["limit"]),
    )


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): WS_SAFETY_SETTINGS_UPDATE,
        vol.Optional("enabled"): bool,
        vol.Optional("contact_member_ids"): [str],
        vol.Optional("include_location"): bool,
        vol.Optional("cancellation_seconds"): int,
    }
)
@websocket_api.async_response
async def websocket_safety_settings_update(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Update Safety Center settings."""
    data = _get_data(hass, connection, msg, admin=True)
    if data is None:
        return
    try:
        result = await data.safety_manager.async_update_settings(
            {key: value for key, value in msg.items() if key not in ("id", "type")},
            data.store.members,
        )
    except SafetyValidationError as err:
        connection.send_error(msg["id"], websocket_api.ERR_INVALID_FORMAT, str(err))
        return
    data.async_notify()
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
    data.async_notify()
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
    data.async_notify()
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
    websocket_place_add,
    websocket_place_update,
    websocket_place_remove,
    websocket_alert_add,
    websocket_alert_update,
    websocket_alert_remove,
    websocket_alert_set_paused,
    websocket_alert_history,
    websocket_alert_history_clear,
    websocket_alert_test,
    websocket_notification_targets,
    websocket_diagnostics_export,
    websocket_routing_route,
    websocket_safety_status,
    websocket_safety_trigger,
    websocket_safety_ack,
    websocket_safety_cancel,
    websocket_safety_resolve,
    websocket_safety_history,
    websocket_safety_settings_update,
    websocket_safety_test,
    websocket_trips_query,
    websocket_trips_purge,
    websocket_trips_remove,
    websocket_trips_export,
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
