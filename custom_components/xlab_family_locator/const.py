"""Constants for the xLab Family Locator integration."""

from __future__ import annotations

from typing import Final

DOMAIN: Final = "xlab_family_locator"
NAME: Final = "xLab Family Locator"
VERSION: Final = "0.6.2"

# Storage
STORAGE_VERSION: Final = 1
STORAGE_KEY: Final = f"{DOMAIN}.storage"

# Panel
PANEL_URL_PATH: Final = "xlab-family-locator"
PANEL_WEBCOMPONENT: Final = "xlab-family-locator-panel"
PANEL_MODULE_FILE: Final = "xlab-family-locator-panel.js"
PANEL_STATIC_URL: Final = f"/{DOMAIN}_static"
PANEL_ICON: Final = "mdi:map-marker-radius"

# Config entry options
CONF_STALE_AFTER_MINUTES: Final = "stale_after_minutes"
CONF_ALLOW_NON_ADMIN_VIEWERS: Final = "allow_non_admin_viewers"
CONF_MAP_SOURCE: Final = "map_source"
CONF_MAP_TILE_URL: Final = "map_tile_url"
CONF_MAP_ATTRIBUTION: Final = "map_attribution"
CONF_EXTERNAL_TILES_CONSENT: Final = "external_tiles_consent"
CONF_TRIP_MIN_DISTANCE_MILES: Final = "trip_min_distance_miles"
CONF_TRIP_MIN_MOVEMENT_MINUTES: Final = "trip_min_movement_minutes"
CONF_TRIP_STATIONARY_MINUTES: Final = "trip_stationary_minutes"
CONF_TRIP_MAX_ACCURACY_METERS: Final = "trip_max_accuracy_meters"
CONF_TRIP_MAX_GAP_MINUTES: Final = "trip_max_gap_minutes"
CONF_TRIP_RETENTION_DAYS: Final = "trip_history_retention_days"
CONF_TRIP_HISTORY_VISIBILITY: Final = "trip_history_visibility"
CONF_TRIP_AUTO_LOCATION_REFRESH: Final = "trip_auto_location_refresh"
CONF_ALERT_INCLUDE_PLACE_NAMES: Final = "alert_include_place_names"
CONF_ALERT_GEOFENCE_DWELL_MINUTES: Final = "alert_geofence_dwell_minutes"
CONF_ALERT_MAX_ACCURACY_METERS: Final = "alert_max_accuracy_meters"
CONF_ALERT_HISTORY_RETENTION_DAYS: Final = "alert_history_retention_days"
CONF_ROUTING_PROVIDER: Final = "routing_provider"
CONF_ROUTING_URL: Final = "routing_url"
CONF_ROUTING_CONSENT: Final = "routing_consent"
CONF_ROUTING_TIMEOUT: Final = "routing_timeout"

DEFAULT_STALE_AFTER_MINUTES: Final = 15
MIN_STALE_AFTER_MINUTES: Final = 1
MAX_STALE_AFTER_MINUTES: Final = 1440
DEFAULT_ALLOW_NON_ADMIN_VIEWERS: Final = False
DEFAULT_MAP_SOURCE: Final = "amoled"
MAP_SOURCE_AMOLED: Final = "amoled"
MAP_SOURCE_OPENFREEMAP_DARK: Final = "openfreemap_dark"
MAP_SOURCE_OPENFREEMAP_LIGHT: Final = "openfreemap_light"
MAP_SOURCE_LOCAL_TILES: Final = "local_tiles"
LEGACY_MAP_SOURCE_CARTO: Final = "carto_dark"
MAP_SOURCES: Final = (
    MAP_SOURCE_AMOLED,
    MAP_SOURCE_OPENFREEMAP_DARK,
    MAP_SOURCE_OPENFREEMAP_LIGHT,
    MAP_SOURCE_LOCAL_TILES,
)
OPENFREEMAP_STYLE_URLS: Final = {
    MAP_SOURCE_OPENFREEMAP_DARK: "https://tiles.openfreemap.org/styles/dark",
    MAP_SOURCE_OPENFREEMAP_LIGHT: "https://tiles.openfreemap.org/styles/liberty",
}
OPENFREEMAP_ATTRIBUTION: Final = (
    '© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> '
    'contributors · <a href="https://www.openmaptiles.org/">OpenMapTiles</a> · '
    '<a href="https://openfreemap.org/">OpenFreeMap</a>'
)
DEFAULT_MAP_TILE_URL: Final = ""
DEFAULT_MAP_ATTRIBUTION: Final = ""
DEFAULT_EXTERNAL_TILES_CONSENT: Final = False
DEFAULT_TRIP_MIN_DISTANCE_MILES: Final = 0.2
DEFAULT_TRIP_MIN_MOVEMENT_MINUTES: Final = 2
DEFAULT_TRIP_STATIONARY_MINUTES: Final = 8
DEFAULT_TRIP_MAX_ACCURACY_METERS: Final = 100
DEFAULT_TRIP_MAX_GAP_MINUTES: Final = 30
DEFAULT_TRIP_RETENTION_DAYS: Final = 90
DEFAULT_TRIP_HISTORY_VISIBILITY: Final = "admins"
DEFAULT_TRIP_AUTO_LOCATION_REFRESH: Final = False
DEFAULT_ALERT_INCLUDE_PLACE_NAMES: Final = True
DEFAULT_ALERT_GEOFENCE_DWELL_MINUTES: Final = 2
DEFAULT_ALERT_MAX_ACCURACY_METERS: Final = 100
DEFAULT_ALERT_HISTORY_RETENTION_DAYS: Final = 90
ROUTING_PROVIDERS: Final = ("disabled", "osrm", "valhalla")
DEFAULT_ROUTING_PROVIDER: Final = "disabled"
DEFAULT_ROUTING_URL: Final = ""
DEFAULT_ROUTING_CONSENT: Final = False
DEFAULT_ROUTING_TIMEOUT: Final = 10
ROUTING_MIN_INTERVAL_SECONDS: Final = 5
ROUTING_CACHE_SECONDS: Final = 120
ALERT_GEOFENCE_DWELL_MINUTES_MIN: Final = 0
ALERT_GEOFENCE_DWELL_MINUTES_MAX: Final = 30
ALERT_ACCURACY_MIN_METERS: Final = 10
ALERT_ACCURACY_MAX_METERS: Final = 1000
ALERT_HISTORY_RETENTION_OPTIONS: Final = (30, 90, 180, 365)
ALERT_HISTORY_MAX_ENTRIES: Final = 1000
SAFETY_HISTORY_MAX_ENTRIES: Final = 500
SAFETY_EVENT_TYPES: Final = (
    "sos",
    "checkin_ok",
    "checkin_arrived",
    "checkin_help",
    "checkin_contact",
)
SAFETY_ACTION_PREFIX: Final = "XLAB_SAFETY_ACK_"
DEFAULT_SAFETY_ENABLED: Final = False
DEFAULT_SAFETY_INCLUDE_LOCATION: Final = True
DEFAULT_SAFETY_CANCELLATION_SECONDS: Final = 10
ALERT_TYPES: Final = (
    "arrival",
    "departure",
    "scheduled_arrival",
    "scheduled_departure",
    "low_battery",
    "location_unavailable",
    "location_restored",
    "battery_recovered",
    "charging_started",
    "charging_stopped",
    "speed_threshold",
    "extended_stay",
    "trip_started",
    "trip_completed",
)
PLACE_ALERT_TYPES: Final = (
    "arrival",
    "departure",
    "scheduled_arrival",
    "scheduled_departure",
    "extended_stay",
    "trip_started",
    "trip_completed",
)
SCHEDULED_ALERT_TYPES: Final = ("scheduled_arrival", "scheduled_departure")
WEEKDAYS: Final = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
LOCATION_ALERT_TYPES: Final = ("location_unavailable", "location_restored")
BATTERY_THRESHOLD_PRESETS: Final = (5, 10, 15, 20)
PLACE_RADIUS_PRESETS: Final = (50, 100, 200, 500)
PLACE_RADIUS_MIN: Final = 20
PLACE_RADIUS_MAX: Final = 10000
ALERT_TITLE: Final = "xLab Family Locator"
ALERT_HISTORY_RESULT_VALUES: Final = (
    "requested",
    "sent",
    "partial",
    "failed",
    "skipped",
)
TRIP_HISTORY_VISIBILITIES: Final = ("admins", "viewers")
TRIP_RETENTION_DAYS_OPTIONS: Final = (30, 90, 180, 365)
TRIP_QUERY_MAX_DAYS: Final = 365
TRIP_HISTORY_CHUNK_DAYS: Final = 7
TRIP_QUERY_MAX_SAMPLES: Final = 20000
TRIP_QUERY_DEFAULT_LIMIT: Final = 50
TRIP_QUERY_MAX_LIMIT: Final = 100
TRIP_ROUTE_GAP_MINUTES: Final = 5
TRIP_AUTO_LOCATION_REFRESH_INTERVAL_SECONDS: Final = 900

DEFAULT_OPTIONS: Final[dict[str, object]] = {
    CONF_STALE_AFTER_MINUTES: DEFAULT_STALE_AFTER_MINUTES,
    CONF_ALLOW_NON_ADMIN_VIEWERS: DEFAULT_ALLOW_NON_ADMIN_VIEWERS,
    CONF_MAP_SOURCE: DEFAULT_MAP_SOURCE,
    CONF_MAP_TILE_URL: DEFAULT_MAP_TILE_URL,
    CONF_MAP_ATTRIBUTION: DEFAULT_MAP_ATTRIBUTION,
    CONF_EXTERNAL_TILES_CONSENT: DEFAULT_EXTERNAL_TILES_CONSENT,
    CONF_TRIP_MIN_DISTANCE_MILES: DEFAULT_TRIP_MIN_DISTANCE_MILES,
    CONF_TRIP_MIN_MOVEMENT_MINUTES: DEFAULT_TRIP_MIN_MOVEMENT_MINUTES,
    CONF_TRIP_STATIONARY_MINUTES: DEFAULT_TRIP_STATIONARY_MINUTES,
    CONF_TRIP_MAX_ACCURACY_METERS: DEFAULT_TRIP_MAX_ACCURACY_METERS,
    CONF_TRIP_MAX_GAP_MINUTES: DEFAULT_TRIP_MAX_GAP_MINUTES,
    CONF_TRIP_RETENTION_DAYS: DEFAULT_TRIP_RETENTION_DAYS,
    CONF_TRIP_HISTORY_VISIBILITY: DEFAULT_TRIP_HISTORY_VISIBILITY,
    CONF_TRIP_AUTO_LOCATION_REFRESH: DEFAULT_TRIP_AUTO_LOCATION_REFRESH,
    CONF_ALERT_INCLUDE_PLACE_NAMES: DEFAULT_ALERT_INCLUDE_PLACE_NAMES,
    CONF_ALERT_GEOFENCE_DWELL_MINUTES: DEFAULT_ALERT_GEOFENCE_DWELL_MINUTES,
    CONF_ALERT_MAX_ACCURACY_METERS: DEFAULT_ALERT_MAX_ACCURACY_METERS,
    CONF_ALERT_HISTORY_RETENTION_DAYS: DEFAULT_ALERT_HISTORY_RETENTION_DAYS,
    CONF_ROUTING_PROVIDER: DEFAULT_ROUTING_PROVIDER,
    CONF_ROUTING_URL: DEFAULT_ROUTING_URL,
    CONF_ROUTING_CONSENT: DEFAULT_ROUTING_CONSENT,
    CONF_ROUTING_TIMEOUT: DEFAULT_ROUTING_TIMEOUT,
}

# Stored settings
CONF_UNIT_SYSTEM: Final = "unit_system"
CONF_SHOW_PLACE_GEOFENCES: Final = "show_place_geofences"
CONF_SHOW_ACCURACY: Final = "show_accuracy"
DEFAULT_UNIT_SYSTEM: Final = "home_assistant"
DEFAULT_SHOW_PLACE_GEOFENCES: Final = True
DEFAULT_SHOW_ACCURACY: Final = True
UNIT_SYSTEMS: Final = ("home_assistant", "metric", "imperial")

# Member roles / platforms
ROLES: Final = ("admin", "member", "dependent")
PLATFORMS: Final = ("android", "ios", "other")
ACCENT_COLORS: Final = (
    "#06B6D4",
    "#10B981",
    "#F59E0B",
    "#8B5CF6",
    "#EC4899",
    "#3B82F6",
)

# Entity domains accepted for each mapping
TRACKER_DOMAINS: Final = ("person", "device_tracker")
BATTERY_DOMAINS: Final = ("sensor",)
CHARGING_DOMAINS: Final = ("binary_sensor", "sensor")
ACTIVITY_DOMAINS: Final = ("sensor",)
SPEED_DOMAINS: Final = ("sensor",)
ADDRESS_DOMAINS: Final = ("sensor",)

# WebSocket commands
WS_PREFIX: Final = DOMAIN
WS_GET_SNAPSHOT: Final = f"{DOMAIN}/get_snapshot"
WS_SUBSCRIBE: Final = f"{DOMAIN}/subscribe"
WS_DISCOVER_ENTITIES: Final = f"{DOMAIN}/discover_entities"
WS_MEMBER_ADD: Final = f"{DOMAIN}/members/add"
WS_MEMBER_UPDATE: Final = f"{DOMAIN}/members/update"
WS_MEMBER_REMOVE: Final = f"{DOMAIN}/members/remove"
WS_MEMBER_SET_SHARING: Final = f"{DOMAIN}/members/set_sharing"
WS_SETTINGS_UPDATE: Final = f"{DOMAIN}/settings/update"
WS_MAP_SOURCE_UPDATE: Final = f"{DOMAIN}/map/set_source"
WS_MEMBER_REQUEST_LOCATION: Final = f"{DOMAIN}/members/request_location"
WS_MEMBER_DIAGNOSTICS: Final = f"{DOMAIN}/members/diagnostics"
WS_TRIPS_QUERY: Final = f"{DOMAIN}/trips/query"
WS_TRIPS_PURGE: Final = f"{DOMAIN}/trips/purge"
WS_TRIPS_REMOVE: Final = f"{DOMAIN}/trips/remove"
WS_TRIPS_EXPORT: Final = f"{DOMAIN}/trips/export"
WS_USERS_LIST: Final = f"{DOMAIN}/users/list"
WS_PLACES_ADD: Final = f"{DOMAIN}/places/add"
WS_PLACES_UPDATE: Final = f"{DOMAIN}/places/update"
WS_PLACES_REMOVE: Final = f"{DOMAIN}/places/remove"
WS_ALERTS_ADD: Final = f"{DOMAIN}/alerts/add"
WS_ALERTS_UPDATE: Final = f"{DOMAIN}/alerts/update"
WS_ALERTS_REMOVE: Final = f"{DOMAIN}/alerts/remove"
WS_ALERTS_SET_PAUSED: Final = f"{DOMAIN}/alerts/set_paused"
WS_ALERTS_HISTORY: Final = f"{DOMAIN}/alerts/history"
WS_ALERTS_HISTORY_CLEAR: Final = f"{DOMAIN}/alerts/history/clear"
WS_ALERTS_TEST: Final = f"{DOMAIN}/alerts/test"
WS_NOTIFICATION_TARGETS: Final = f"{DOMAIN}/notifications/targets"
WS_SAFETY_STATUS: Final = f"{DOMAIN}/safety/status"
WS_SAFETY_TRIGGER: Final = f"{DOMAIN}/safety/trigger"
WS_SAFETY_ACK: Final = f"{DOMAIN}/safety/ack"
WS_SAFETY_CANCEL: Final = f"{DOMAIN}/safety/cancel"
WS_SAFETY_RESOLVE: Final = f"{DOMAIN}/safety/resolve"
WS_SAFETY_HISTORY: Final = f"{DOMAIN}/safety/history"
WS_SAFETY_SETTINGS_UPDATE: Final = f"{DOMAIN}/safety/settings/update"
WS_SAFETY_TEST: Final = f"{DOMAIN}/safety/test"
WS_ROUTING_ROUTE: Final = f"{DOMAIN}/routing/route"
WS_DIAGNOSTICS_EXPORT: Final = f"{DOMAIN}/diagnostics/export"

# Snapshot capability flags. Features that are not implemented in 0.6.2
# must remain false so the frontend can disable them explicitly.
CAPABILITIES: Final[dict[str, bool]] = {
    "liveLocations": True,
    "battery": True,
    "activity": True,
    "speed": True,
    "zonesReadOnly": True,
    "memberManagement": True,
    "sharingControls": True,
    "tripHistory": True,
    "savedPlaces": True,
    "alerts": True,
    "safety": True,
    "crashDetection": False,
    "routing": True,
    "geocoding": False,
    "notifications": True,
    "history": True,
    "nativeDeviceDiscovery": True,
    "darkStreetMap": True,
    "locationUpdateRequest": True,
}

# Companion location request rate limiting
LOCATION_REQUEST_MIN_INTERVAL_SECONDS: Final = 60
LOCATION_REQUEST_MAX_PER_HOUR: Final = 5
LOCATION_REQUEST_WINDOW_SECONDS: Final = 3600

MAP_ATTRIBUTION_URL: Final = "https://www.openstreetmap.org/copyright"
