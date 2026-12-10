"""Pure trip detection and statistics for xLab Family Locator.

This module is deliberately independent of Home Assistant and Recorder so the
same engine can process live samples and bounded historical queries. It never
invents points: gaps split route segments and all estimates are labelled.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from typing import Any

from .const import (
    CONF_TRIP_HISTORY_VISIBILITY,
    CONF_TRIP_MAX_ACCURACY_METERS,
    CONF_TRIP_MAX_GAP_MINUTES,
    CONF_TRIP_MIN_DISTANCE_MILES,
    CONF_TRIP_MIN_MOVEMENT_MINUTES,
    CONF_TRIP_RETENTION_DAYS,
    CONF_TRIP_STATIONARY_MINUTES,
    DEFAULT_TRIP_HISTORY_VISIBILITY,
    DEFAULT_TRIP_MAX_ACCURACY_METERS,
    DEFAULT_TRIP_MAX_GAP_MINUTES,
    DEFAULT_TRIP_MIN_DISTANCE_MILES,
    DEFAULT_TRIP_MIN_MOVEMENT_MINUTES,
    DEFAULT_TRIP_RETENTION_DAYS,
    DEFAULT_TRIP_STATIONARY_MINUTES,
    TRIP_HISTORY_VISIBILITIES,
    TRIP_ROUTE_GAP_MINUTES,
)

MILES_PER_METER = 1 / 1609.344
MAX_REASONABLE_SPEED_MPH = 140.0
MIN_ESTIMATED_SPEED_INTERVAL_SECONDS = 10
MIN_ESTIMATED_SPEED_ACCURACY_METERS = 100


@dataclass(slots=True)
class TripSettings:
    """Configurable trip detection thresholds."""

    min_distance_miles: float = DEFAULT_TRIP_MIN_DISTANCE_MILES
    min_movement_minutes: float = DEFAULT_TRIP_MIN_MOVEMENT_MINUTES
    stationary_minutes: float = DEFAULT_TRIP_STATIONARY_MINUTES
    max_accuracy_meters: float = DEFAULT_TRIP_MAX_ACCURACY_METERS
    max_gap_minutes: float = DEFAULT_TRIP_MAX_GAP_MINUTES
    retention_days: int = DEFAULT_TRIP_RETENTION_DAYS
    visibility: str = DEFAULT_TRIP_HISTORY_VISIBILITY

    @classmethod
    def from_options(cls, options: dict[str, Any]) -> TripSettings:
        """Build settings from config entry options with safe bounds."""
        return cls(
            min_distance_miles=_bounded_float(
                options.get(CONF_TRIP_MIN_DISTANCE_MILES),
                DEFAULT_TRIP_MIN_DISTANCE_MILES,
                0.02,
                25.0,
            ),
            min_movement_minutes=_bounded_float(
                options.get(CONF_TRIP_MIN_MOVEMENT_MINUTES),
                DEFAULT_TRIP_MIN_MOVEMENT_MINUTES,
                0.5,
                120.0,
            ),
            stationary_minutes=_bounded_float(
                options.get(CONF_TRIP_STATIONARY_MINUTES),
                DEFAULT_TRIP_STATIONARY_MINUTES,
                1.0,
                240.0,
            ),
            max_accuracy_meters=_bounded_float(
                options.get(CONF_TRIP_MAX_ACCURACY_METERS),
                DEFAULT_TRIP_MAX_ACCURACY_METERS,
                10.0,
                1000.0,
            ),
            max_gap_minutes=_bounded_float(
                options.get(CONF_TRIP_MAX_GAP_MINUTES),
                DEFAULT_TRIP_MAX_GAP_MINUTES,
                2.0,
                240.0,
            ),
            retention_days=int(
                _bounded_float(
                    options.get(CONF_TRIP_RETENTION_DAYS),
                    DEFAULT_TRIP_RETENTION_DAYS,
                    1,
                    3650,
                )
            ),
            visibility=(
                str(options.get(CONF_TRIP_HISTORY_VISIBILITY, DEFAULT_TRIP_HISTORY_VISIBILITY))
                if options.get(CONF_TRIP_HISTORY_VISIBILITY) in TRIP_HISTORY_VISIBILITIES
                else DEFAULT_TRIP_HISTORY_VISIBILITY
            ),
        )


@dataclass(slots=True)
class TripSample:
    """One validated tracker observation."""

    timestamp: datetime
    lat: float
    lng: float
    accuracy_m: float | None = None
    speed_mph: float | None = None
    speed_source: str | None = None
    activity: str | None = None
    activity_confidence: float | None = None
    activity_age_seconds: float | None = None
    zone_id: str | None = None
    zone_name: str | None = None
    address_label: str | None = None
    address_street: str | None = None


@dataclass(slots=True)
class SampleValidation:
    """Validated samples plus rejection diagnostics (no coordinates logged)."""

    samples: list[TripSample] = field(default_factory=list)
    rejected: dict[str, int] = field(default_factory=dict)
    raw_count: int = 0

    @property
    def rejected_count(self) -> int:
        return sum(self.rejected.values())


@dataclass(slots=True)
class TripSegment:
    """A continuous sequence of recorded points. Gaps start a new segment."""

    id: str
    coordinates: list[list[float]]
    source: str = "recorded_gps"

    def to_payload(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "coordinates": self.coordinates,
            "source": self.source,
        }


@dataclass(slots=True)
class TripRecord:
    """Integration-owned trip summary and recorded route segments."""

    id: str
    member_id: str
    status: str
    started_at: datetime
    ended_at: datetime | None
    start_label: str
    end_label: str
    start_place_id: str | None
    end_place_id: str | None
    duration_minutes: float
    distance_miles: float
    avg_speed_mph: float | None
    max_speed_mph: float | None
    max_speed_source: str | None
    movement_type: str
    movement_source: str
    recorded_points: int
    data_completeness_percent: float
    start_address: str | None
    end_address: str | None
    segments: list[TripSegment] = field(default_factory=list)
    has_estimated_segments: bool = False
    recorded_distance_miles: float = 0.0
    distance_estimated: bool = False
    distance_available: bool = True
    route_points: list[list[float]] = field(default_factory=list)
    gap_connections: list[list[list[float]]] = field(default_factory=list)
    avg_speed_source: str | None = None
    average_sample_interval_seconds: float | None = None
    sampling_density_per_minute: float | None = None
    route_confidence: str = "unavailable"
    route_confidence_percent: int = 0
    sparse_gps: bool = False
    stop_minutes: float = 0.0
    interrupted: bool = False
    last_seen_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))

    @property
    def last_seen(self) -> datetime:
        return self.ended_at or self.last_seen_at

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "member_id": self.member_id,
            "status": self.status,
            "started_at": self.started_at.isoformat(),
            "ended_at": self.ended_at.isoformat() if self.ended_at else None,
            "start_label": self.start_label,
            "end_label": self.end_label,
            "start_place_id": self.start_place_id,
            "end_place_id": self.end_place_id,
            "duration_minutes": self.duration_minutes,
            "distance_miles": self.distance_miles,
            "avg_speed_mph": self.avg_speed_mph,
            "max_speed_mph": self.max_speed_mph,
            "max_speed_source": self.max_speed_source,
            "movement_type": self.movement_type,
            "movement_source": self.movement_source,
            "recorded_points": self.recorded_points,
            "data_completeness_percent": self.data_completeness_percent,
            "start_address": self.start_address,
            "end_address": self.end_address,
            "segments": [segment.to_payload() for segment in self.segments],
            "has_estimated_segments": self.has_estimated_segments,
            "recorded_distance_miles": self.recorded_distance_miles,
            "distance_estimated": self.distance_estimated,
            "distance_available": self.distance_available,
            "route_points": self.route_points,
            "gap_connections": self.gap_connections,
            "avg_speed_source": self.avg_speed_source,
            "average_sample_interval_seconds": self.average_sample_interval_seconds,
            "sampling_density_per_minute": self.sampling_density_per_minute,
            "route_confidence": self.route_confidence,
            "route_confidence_percent": self.route_confidence_percent,
            "sparse_gps": self.sparse_gps,
            "stop_minutes": self.stop_minutes,
            "interrupted": self.interrupted,
            "last_seen_at": self.last_seen.isoformat(),
            "created_at": self.created_at.isoformat(),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> TripRecord:
        segments = [
            TripSegment(
                id=str(segment.get("id") or f"segment_{index}"),
                coordinates=[
                    [float(point[0]), float(point[1])]
                    for point in segment.get("coordinates", [])
                    if isinstance(point, (list, tuple)) and len(point) >= 2
                ],
                source="recorded_gps",
            )
            for index, segment in enumerate(data.get("segments") or [])
            if isinstance(segment, dict)
        ]
        route_points = _clean_coordinates(data.get("route_points")) or [
            coordinate for segment in segments for coordinate in segment.coordinates
        ]
        distance = _safe_float(data.get("distance_miles")) or 0.0
        recorded_points = int(data.get("recorded_points") or 0)
        distance_available = data.get("distance_available")
        if distance_available is None:
            distance_available = len(route_points) >= 2 and (distance > 0 or recorded_points >= 2)
        recorded_distance = _safe_float(data.get("recorded_distance_miles"))
        if recorded_distance is None:
            recorded_distance = sum(_segment_distance(segment.coordinates) for segment in segments)
        avg_speed = _safe_float(data.get("avg_speed_mph"))
        route_confidence = str(data.get("route_confidence") or "")
        if route_confidence not in ("high", "medium", "low", "unavailable"):
            route_confidence = (
                "medium"
                if recorded_points >= 5 and len(route_points) >= 2
                else "low"
                if len(route_points) >= 2
                else "unavailable"
            )
        sparse_gps = data.get("sparse_gps")
        if sparse_gps is None:
            sparse_gps = route_confidence in ("low", "unavailable")
        confidence_percent = int(data.get("route_confidence_percent") or 0)
        if confidence_percent == 0:
            confidence_percent = {"high": 90, "medium": 65, "low": 35}.get(route_confidence, 0)
        return cls(
            id=str(data["id"]),
            member_id=str(data["member_id"]),
            status=str(data["status"]),
            started_at=_parse_datetime(data["started_at"]),
            ended_at=_parse_datetime(data["ended_at"]) if data.get("ended_at") else None,
            start_label=str(data.get("start_label") or "Recorded location"),
            end_label=str(data.get("end_label") or "Recorded location"),
            start_place_id=_optional_str(data.get("start_place_id")),
            end_place_id=_optional_str(data.get("end_place_id")),
            duration_minutes=_safe_float(data.get("duration_minutes")) or 0.0,
            distance_miles=distance,
            avg_speed_mph=avg_speed,
            max_speed_mph=_safe_float(data.get("max_speed_mph")),
            max_speed_source=_optional_str(data.get("max_speed_source")),
            movement_type=str(data.get("movement_type") or "unknown"),
            movement_source=str(data.get("movement_source") or "unknown"),
            recorded_points=recorded_points,
            data_completeness_percent=_safe_float(data.get("data_completeness_percent")) or 0.0,
            start_address=_optional_str(data.get("start_address")),
            end_address=_optional_str(data.get("end_address")),
            segments=segments,
            has_estimated_segments=len(segments) > 1,
            recorded_distance_miles=recorded_distance,
            distance_estimated=bool(
                data.get(
                    "distance_estimated",
                    distance > recorded_distance + 0.000001,
                )
            ),
            distance_available=bool(distance_available),
            route_points=route_points,
            gap_connections=_clean_connections(data.get("gap_connections")),
            avg_speed_source=(
                _optional_str(data.get("avg_speed_source"))
                or ("distance_duration" if avg_speed is not None else None)
            ),
            average_sample_interval_seconds=_safe_float(
                data.get("average_sample_interval_seconds")
            ),
            sampling_density_per_minute=_safe_float(data.get("sampling_density_per_minute")),
            route_confidence=route_confidence,
            route_confidence_percent=confidence_percent,
            sparse_gps=bool(sparse_gps),
            stop_minutes=_safe_float(data.get("stop_minutes")) or 0.0,
            interrupted=bool(data.get("interrupted", False)),
            last_seen_at=_parse_datetime(
                data.get("last_seen_at") or data.get("ended_at") or data.get("started_at")
            ),
            created_at=_parse_datetime(data.get("created_at"))
            if data.get("created_at")
            else datetime.now(UTC),
        )

    def to_payload(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "memberId": self.member_id,
            "status": self.status,
            "startedAtIso": self.started_at.isoformat(),
            "endedAtIso": self.ended_at.isoformat() if self.ended_at else None,
            "startLabel": self.start_label,
            "endLabel": self.end_label,
            "startPlaceId": self.start_place_id,
            "endPlaceId": self.end_place_id,
            "durationMinutes": round(self.duration_minutes, 1),
            "distanceMiles": (round(self.distance_miles, 2) if self.distance_available else None),
            "distanceAvailable": self.distance_available,
            "distanceEstimated": self.distance_estimated,
            "recordedDistanceMiles": (
                round(self.recorded_distance_miles, 2) if self.distance_available else None
            ),
            "avgSpeedMph": _round_or_none(self.avg_speed_mph, 1),
            "avgSpeedSource": self.avg_speed_source,
            "averageSampleIntervalSeconds": _round_or_none(self.average_sample_interval_seconds, 1),
            "samplingDensityPerMinute": _round_or_none(self.sampling_density_per_minute, 2),
            "routeConfidence": self.route_confidence,
            "routeConfidencePercent": self.route_confidence_percent,
            "sparseGps": self.sparse_gps,
            "stopMinutes": round(self.stop_minutes, 1),
            "interrupted": self.interrupted,
            "maxSpeedMph": _round_or_none(self.max_speed_mph, 1),
            "maxSpeedSource": self.max_speed_source,
            "movementType": self.movement_type,
            "movementSource": self.movement_source,
            "recordedPoints": self.recorded_points,
            "dataCompletenessPercent": round(self.data_completeness_percent, 1),
            "startAddress": self.start_address,
            "endAddress": self.end_address,
            "hasEstimatedSegments": len(self.segments) > 1,
            "hasGpsGaps": bool(self.gap_connections),
            "lastUpdatedIso": self.last_seen.isoformat(),
            "segments": [segment.to_payload() for segment in self.segments],
            "routePoints": self.route_points,
            "gapConnections": self.gap_connections,
        }


def detect_trips(
    member_id: str,
    samples: list[TripSample],
    settings: TripSettings,
    *,
    now: datetime | None = None,
) -> list[TripRecord]:
    """Detect trips from ordered or unordered samples using hysteresis."""
    now = _as_utc(now or datetime.now(UTC))
    valid = validate_samples(samples, settings).samples
    trips: list[TripRecord] = []
    candidate: list[TripSample] = []
    active: list[TripSample] = []
    last_moving: TripSample | None = None
    stationary_since: datetime | None = None

    def close_active(end_sample: TripSample | None, *, completed: bool) -> None:
        nonlocal active, last_moving, stationary_since
        if len(active) >= 2:
            trip = _build_trip(
                member_id,
                active,
                end_sample or active[-1],
                settings,
                status="completed" if completed else "active",
            )
            if trip is not None:
                trips.append(trip)
        active = []
        last_moving = None
        stationary_since = None

    for sample in valid:
        if not active:
            if not candidate:
                candidate = [sample]
                continue
            if (
                sample.timestamp - candidate[-1].timestamp
            ).total_seconds() / 60 > settings.max_gap_minutes:
                candidate = [sample]
                continue
            if _is_stationary(candidate[-1], sample, settings):
                candidate = [sample]
                continue
            candidate.append(sample)
            distance = _distance_for_samples(candidate)
            duration = (sample.timestamp - candidate[0].timestamp).total_seconds() / 60
            reported_motion = _has_reported_motion(candidate, settings)
            if distance >= settings.min_distance_miles or (
                duration >= settings.min_movement_minutes and reported_motion
            ):
                active = list(candidate)
                candidate = []
                last_moving = sample
                stationary_since = None
            continue

        gap_minutes = (sample.timestamp - active[-1].timestamp).total_seconds() / 60
        if gap_minutes > settings.max_gap_minutes:
            close_active(last_moving or active[-1], completed=True)
            candidate = [sample]
            continue

        if _is_stationary(active[-1], sample, settings):
            if stationary_since is None:
                stationary_since = sample.timestamp
        else:
            stationary_since = None
            last_moving = sample
        active.append(sample)

        if (
            stationary_since is not None
            and (sample.timestamp - stationary_since).total_seconds() / 60
            >= settings.stationary_minutes
        ):
            close_active(last_moving or active[-1], completed=True)
            candidate = [sample]

    if active:
        last_sample = active[-1]
        ongoing = (
            last_moving is not None
            and (now - last_sample.timestamp).total_seconds() / 60 <= settings.max_gap_minutes
        )
        close_active(
            last_moving or last_sample,
            completed=not ongoing,
        )

    return trips


def validate_samples(samples: list[TripSample], settings: TripSettings) -> SampleValidation:
    """Return valid samples and aggregate rejection reasons without coordinates."""
    report = SampleValidation(raw_count=len(samples))
    ordered = sorted(
        (sample for sample in samples if sample.timestamp is not None),
        key=lambda sample: _as_utc(sample.timestamp),
    )
    valid: list[TripSample] = []
    seen_timestamps: set[datetime] = set()

    def reject(reason: str) -> None:
        report.rejected[reason] = report.rejected.get(reason, 0) + 1

    for sample in ordered:
        timestamp = _as_utc(sample.timestamp)
        if timestamp in seen_timestamps:
            reject("duplicate_timestamp")
            continue
        if not _valid_coordinate(sample.lat, sample.lng):
            reject("invalid_coordinate")
            continue
        if sample.accuracy_m is not None and sample.accuracy_m > settings.max_accuracy_meters:
            reject("low_accuracy")
            continue
        if sample.speed_mph is not None and not (0 <= sample.speed_mph <= MAX_REASONABLE_SPEED_MPH):
            reject("invalid_speed")
            sample = replace(sample, speed_mph=None, speed_source=None)
        if valid:
            previous = valid[-1]
            seconds = (timestamp - previous.timestamp).total_seconds()
            if seconds <= 0:
                reject("non_increasing_timestamp")
                continue
            distance = _haversine_miles(previous.lat, previous.lng, sample.lat, sample.lng)
            speed = distance / (seconds / 3600)
            drift_threshold = max(
                0.03,
                ((sample.accuracy_m or 0) * 3) * MILES_PER_METER,
            )
            if speed > MAX_REASONABLE_SPEED_MPH and distance > drift_threshold:
                reject("impossible_speed")
                continue
        accepted = replace(sample, timestamp=timestamp)
        valid.append(accepted)
        seen_timestamps.add(timestamp)
    report.samples = valid
    return report


def _build_trip(
    member_id: str,
    samples: list[TripSample],
    end_sample: TripSample,
    settings: TripSettings,
    *,
    status: str,
) -> TripRecord | None:
    end_index = next(
        (index for index, sample in enumerate(samples) if sample is end_sample),
        len(samples) - 1,
    )
    used = samples[: end_index + 1]
    if len(used) < 2:
        return None
    start_sample = used[0]
    last_sample = used[-1]
    segments = _build_segments(used)
    route_points = _route_points(used)
    recorded_distance, gap_distance, gap_connections = _distance_breakdown(used)
    distance = recorded_distance + gap_distance
    distance_available = len(route_points) >= 2
    distance_estimated = gap_distance > 0.000001
    if not distance_available and not _has_reported_motion(used, settings):
        return None
    if distance < settings.min_distance_miles and not _has_reported_motion(used, settings):
        return None
    duration = max(0.0, (last_sample.timestamp - start_sample.timestamp).total_seconds() / 60)
    avg_speed = distance / (duration / 60) if distance_available and duration > 0 else None
    avg_speed_source = None
    if avg_speed is not None:
        avg_speed_source = "estimated_gap_distance" if distance_estimated else "recorded_distance"
    max_speed, max_source = _max_speed(used, settings)
    movement_type, movement_source = _movement_type(used, avg_speed if distance_available else None)
    completeness = _data_completeness(used, settings)
    stop_minutes = _stop_minutes(used, settings)
    quality = _route_quality(used, settings, completeness, gap_connections)
    start_label = _sample_label(start_sample)
    end_label = _sample_label(last_sample)
    return TripRecord(
        id=f"trip_{member_id}_{int(start_sample.timestamp.timestamp())}",
        member_id=member_id,
        status=status,
        started_at=start_sample.timestamp,
        ended_at=last_sample.timestamp if status == "completed" else None,
        start_label=start_label,
        end_label=end_label if status == "completed" else "In progress",
        start_place_id=start_sample.zone_id,
        end_place_id=last_sample.zone_id if status == "completed" else None,
        duration_minutes=duration,
        distance_miles=distance,
        avg_speed_mph=avg_speed,
        max_speed_mph=max_speed,
        max_speed_source=max_source,
        movement_type=movement_type,
        movement_source=movement_source,
        recorded_points=len(used),
        data_completeness_percent=completeness,
        start_address=start_sample.address_label or start_sample.address_street,
        end_address=(
            last_sample.address_label or last_sample.address_street
            if status == "completed"
            else None
        ),
        segments=segments,
        has_estimated_segments=bool(gap_connections),
        recorded_distance_miles=recorded_distance,
        distance_estimated=distance_estimated,
        distance_available=distance_available,
        route_points=route_points,
        gap_connections=gap_connections,
        avg_speed_source=avg_speed_source,
        average_sample_interval_seconds=quality["average_interval_seconds"],
        sampling_density_per_minute=quality["sampling_density_per_minute"],
        route_confidence=quality["route_confidence"],
        route_confidence_percent=quality["route_confidence_percent"],
        sparse_gps=quality["sparse_gps"],
        stop_minutes=stop_minutes,
        interrupted=bool(gap_connections) and completeness < 50,
        last_seen_at=last_sample.timestamp,
        created_at=datetime.now(UTC),
    )


def _build_segments(samples: list[TripSample]) -> list[TripSegment]:
    groups: list[list[TripSample]] = []
    current: list[TripSample] = []
    for sample in samples:
        if current:
            gap = (sample.timestamp - current[-1].timestamp).total_seconds() / 60
            if gap > TRIP_ROUTE_GAP_MINUTES:
                groups.append(current)
                current = []
        current.append(sample)
    if current:
        groups.append(current)
    return [
        TripSegment(
            id=f"segment_{index}",
            coordinates=[[sample.lng, sample.lat] for sample in group],
        )
        for index, group in enumerate(groups)
        if len(group) >= 2
    ]


def _route_points(samples: list[TripSample]) -> list[list[float]]:
    points: list[list[float]] = []
    for sample in samples:
        coordinate = [sample.lng, sample.lat]
        if not points or points[-1] != coordinate:
            points.append(coordinate)
    return points


def _distance_breakdown(
    samples: list[TripSample],
) -> tuple[float, float, list[list[list[float]]]]:
    """Split distance into continuous recorded distance and uncertain gaps."""
    recorded = 0.0
    gap_distance = 0.0
    connections: list[list[list[float]]] = []
    for index in range(1, len(samples)):
        previous = samples[index - 1]
        current = samples[index]
        distance = _haversine_miles(previous.lat, previous.lng, current.lat, current.lng)
        gap_minutes = (current.timestamp - previous.timestamp).total_seconds() / 60
        if gap_minutes <= TRIP_ROUTE_GAP_MINUTES:
            recorded += distance
        else:
            gap_distance += distance
            connections.append(
                [
                    [previous.lng, previous.lat],
                    [current.lng, current.lat],
                ]
            )
    return recorded, gap_distance, connections


def _clean_coordinates(value: Any) -> list[list[float]]:
    if not isinstance(value, (list, tuple)):
        return []
    cleaned: list[list[float]] = []
    for point in value:
        if not isinstance(point, (list, tuple)) or len(point) < 2:
            continue
        try:
            cleaned.append([float(point[0]), float(point[1])])
        except (TypeError, ValueError):
            continue
    return cleaned


def _clean_connections(value: Any) -> list[list[list[float]]]:
    if not isinstance(value, (list, tuple)):
        return []
    connections: list[list[list[float]]] = []
    for connection in value:
        coordinates = _clean_coordinates(connection)
        if len(coordinates) == 2:
            connections.append(coordinates)
    return connections


def _segment_distance(coordinates: list[list[float]]) -> float:
    return sum(
        _haversine_miles(
            coordinates[index - 1][1],
            coordinates[index - 1][0],
            coordinates[index][1],
            coordinates[index][0],
        )
        for index in range(1, len(coordinates))
    )


def _distance_for_samples(samples: list[TripSample]) -> float:
    return sum(
        _haversine_miles(
            samples[index - 1].lat,
            samples[index - 1].lng,
            samples[index].lat,
            samples[index].lng,
        )
        for index in range(1, len(samples))
    )


def _movement_type(samples: list[TripSample], avg_speed: float | None) -> tuple[str, str]:
    """Classify movement using activity first, then corroborated speed."""
    weighted: dict[str, float] = {}
    for sample in samples:
        movement = _activity_to_movement(sample.activity)
        if movement:
            weighted[movement] = weighted.get(movement, 0.0) + _activity_weight(sample)

    native_speeds = [
        sample.speed_mph
        for sample in samples
        if sample.speed_mph is not None and 1.5 <= sample.speed_mph <= MAX_REASONABLE_SPEED_MPH
    ]
    peak_native = max(native_speeds) if native_speeds else None
    strong_car_speed = bool(
        (len(native_speeds) >= 2 and peak_native is not None and peak_native >= 25)
        or (
            avg_speed is not None
            and avg_speed >= 5
            and peak_native is not None
            and peak_native >= 30
        )
    )

    activity_movement = (
        max(weighted, key=weighted.get) if weighted and max(weighted.values()) >= 1 else None
    )
    if activity_movement is not None:
        if activity_movement == "driving":
            return "driving", "activity_sensor"
        if strong_car_speed and activity_movement in ("cycling", "walking", "running"):
            # Slow traffic plus a high native speed is a car-like profile. Do
            # not label it cycling merely because one activity sample disagrees.
            return "driving", "speed_activity_conflict"
        if activity_movement == "stationary":
            if strong_car_speed:
                return "driving", "speed_activity_conflict"
            if avg_speed is not None and avg_speed >= 2:
                return "unknown", "conflicting_evidence"
            return "stationary", "activity_sensor"
        if peak_native is not None and peak_native >= 30:
            return "unknown", "conflicting_evidence"
        return activity_movement, "activity_sensor"

    if strong_car_speed:
        return "driving", "estimated_speed"
    if avg_speed is not None and len(samples) >= 3:
        if avg_speed >= 20:
            return "driving", "estimated_speed"
        if avg_speed >= 3:
            # Without activity or a high-speed sample, slow movement could be a
            # bicycle, a car in traffic or walking. Do not guess cycling.
            return "unknown", "estimated_speed"
        if avg_speed >= 1.2:
            return "walking", "estimated_speed"
    return "unknown", "unknown"


def _activity_weight(sample: TripSample) -> float:
    """Weight activity evidence by reported confidence and staleness."""
    confidence = sample.activity_confidence
    if confidence is None:
        confidence = 1.0
    confidence = min(1.0, max(0.1, confidence))
    age = sample.activity_age_seconds
    if age is None or age <= 120:
        recency = 1.0
    elif age <= 600:
        recency = 0.8
    elif age <= 1800:
        recency = 0.5
    else:
        recency = 0.25
    return confidence * recency


def _max_speed(
    samples: list[TripSample], settings: TripSettings
) -> tuple[float | None, str | None]:
    native = [
        sample.speed_mph
        for sample in samples
        if sample.speed_mph is not None
        and sample.speed_source
        and 0 <= sample.speed_mph <= MAX_REASONABLE_SPEED_MPH
    ]
    if native:
        return max(native), "native"
    estimated: list[float] = []
    for index in range(1, len(samples)):
        previous = samples[index - 1]
        current = samples[index]
        seconds = (current.timestamp - previous.timestamp).total_seconds()
        if seconds < MIN_ESTIMATED_SPEED_INTERVAL_SECONDS:
            continue
        if current.accuracy_m is None or current.accuracy_m > MIN_ESTIMATED_SPEED_ACCURACY_METERS:
            continue
        distance = _haversine_miles(previous.lat, previous.lng, current.lat, current.lng)
        estimated.append(distance / (seconds / 3600))
    if estimated:
        return max(estimated), "estimated_gps"
    return None, None


def _data_completeness(samples: list[TripSample], settings: TripSettings) -> float:
    """Percentage of trip duration covered by intervals within max sample gap.

    This measures temporal sampling coverage, not positional accuracy. A trip
    with sparse but accepted samples can be complete for its configured gap.
    """
    total = (samples[-1].timestamp - samples[0].timestamp).total_seconds()
    if total <= 0:
        return 100.0 if len(samples) >= 2 else 0.0
    covered = 0.0
    for index in range(1, len(samples)):
        seconds = (samples[index].timestamp - samples[index - 1].timestamp).total_seconds()
        if seconds <= settings.max_gap_minutes * 60:
            covered += seconds
    return min(100.0, max(0.0, covered / total * 100))


def _stop_minutes(samples: list[TripSample], settings: TripSettings) -> float:
    seconds = 0.0
    for index in range(1, len(samples)):
        if _is_stationary(samples[index - 1], samples[index], settings):
            seconds += max(
                0.0,
                (samples[index].timestamp - samples[index - 1].timestamp).total_seconds(),
            )
    return round(seconds / 60, 1)


def _route_quality(
    samples: list[TripSample],
    settings: TripSettings,
    completeness: float,
    gap_connections: list[list[list[float]]],
) -> dict[str, Any]:
    """Summarize temporal coverage, sample density and route confidence."""
    count = len(samples)
    duration_seconds = max(
        0.0,
        (samples[-1].timestamp - samples[0].timestamp).total_seconds(),
    )
    interval = duration_seconds / (count - 1) if count > 1 else None
    density = count / (duration_seconds / 60) if duration_seconds > 0 else None
    gaps = len(gap_connections)
    score = 0
    if completeness >= 90:
        score += 40
    elif completeness >= 60:
        score += 25
    elif completeness > 0:
        score += 10
    if interval is not None:
        if interval <= 120:
            score += 30
        elif interval <= 300:
            score += 20
        elif interval <= 600:
            score += 10
    if count >= 10:
        score += 20
    elif count >= 6:
        score += 12
    elif count >= 4:
        score += 5
    if gaps == 0:
        score += 10
    elif gaps <= 2:
        score += 5
    score = min(100, score)

    if count < 2:
        confidence = "unavailable"
        score = 0
    elif (
        count >= 8 and interval is not None and interval <= 180 and completeness >= 90 and gaps == 0
    ):
        confidence = "high"
    elif (
        count >= 5 and interval is not None and interval <= 300 and completeness >= 75 and gaps <= 2
    ):
        confidence = "medium"
    else:
        confidence = "low"

    sparse = confidence in ("low", "unavailable") or (
        interval is not None and interval > settings.max_gap_minutes * 60 / 2
    )
    return {
        "average_interval_seconds": interval,
        "sampling_density_per_minute": density,
        "route_confidence": confidence,
        "route_confidence_percent": score,
        "sparse_gps": sparse,
    }


def _sample_label(sample: TripSample) -> str:
    return sample.zone_name or sample.address_label or sample.address_street or "Recorded location"


def _is_stationary(previous: TripSample, current: TripSample, settings: TripSettings) -> bool:
    if current.speed_mph is not None and current.speed_mph >= 1.5:
        return False
    distance = _haversine_miles(previous.lat, previous.lng, current.lat, current.lng)
    threshold = max(0.006, ((current.accuracy_m or 0) * 2.5) * MILES_PER_METER)
    if distance > threshold:
        return False
    movement = _activity_to_movement(current.activity)
    return movement not in ("driving", "walking", "cycling", "running")


def _has_reported_motion(samples: list[TripSample], settings: TripSettings) -> bool:
    """Require corroborated motion; one speed sample alone is not enough."""
    del settings
    speed_samples = sum(
        1 for sample in samples if sample.speed_mph is not None and sample.speed_mph >= 1.5
    )
    activity_motion = any(
        _activity_to_movement(sample.activity) in ("driving", "walking", "cycling", "running")
        for sample in samples
    )
    return speed_samples >= 2 or activity_motion


def _activity_to_movement(activity: str | None) -> str | None:
    if not activity:
        return None
    normalized = activity.strip().lower()
    if normalized in ("automotive", "in_vehicle", "driving", "car"):
        return "driving"
    if normalized in ("walking", "on_foot"):
        return "walking"
    if normalized in ("running", "jogging"):
        return "running"
    if normalized in ("on_bicycle", "bicycle", "cycling", "bike"):
        return "cycling"
    if normalized in ("still", "stationary", "idle"):
        return "stationary"
    return None


def _valid_coordinate(lat: float, lng: float) -> bool:
    return -90 <= lat <= 90 and -180 <= lng <= 180


def _haversine_miles(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    radius_m = 6_371_000.0
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    delta_phi = math.radians(lat2 - lat1)
    delta_lambda = math.radians(lon2 - lon1)
    a = (
        math.sin(delta_phi / 2) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(delta_lambda / 2) ** 2
    )
    return radius_m * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a)) * MILES_PER_METER


def _parse_datetime(value: Any) -> datetime:
    if isinstance(value, datetime):
        return _as_utc(value)
    return _as_utc(datetime.fromisoformat(str(value)))


def _as_utc(value: datetime) -> datetime:
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


def _optional_str(value: Any) -> str | None:
    return str(value) if value not in (None, "") else None


def _safe_float(value: Any) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _bounded_float(value: Any, default: float, minimum: float, maximum: float) -> float:
    number = _safe_float(value)
    if number is None:
        return default
    return min(max(number, minimum), maximum)


def _round_or_none(value: float | None, digits: int) -> float | None:
    return None if value is None else round(value, digits)
