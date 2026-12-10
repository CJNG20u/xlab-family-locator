"""Synthetic trip detection and statistics tests."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from custom_components.xlab_family_locator.trips import (
    TripSample,
    TripSettings,
    detect_trips,
    validate_samples,
)

START = datetime(2026, 11, 1, 8, 0, tzinfo=UTC)


def settings(**overrides: float) -> TripSettings:
    data = {
        "min_distance_miles": 0.2,
        "min_movement_minutes": 2,
        "stationary_minutes": 8,
        "max_accuracy_meters": 100,
        "max_gap_minutes": 30,
    }
    data.update(overrides)
    return TripSettings(**data)  # type: ignore[arg-type]


def moving_samples(
    *,
    count: int = 10,
    minutes: int = 2,
    activity: str = "in_vehicle",
    speed: float | None = 30.0,
    accuracy: float = 10.0,
    lat: float = 45.5,
    lng: float = -122.6,
    lng_step: float = 0.003,
    start: datetime = START,
) -> list[TripSample]:
    return [
        TripSample(
            timestamp=start + timedelta(minutes=minutes * index),
            lat=lat,
            lng=lng + lng_step * index,
            accuracy_m=accuracy,
            speed_mph=speed,
            speed_source="device_tracker" if speed is not None else None,
            activity=activity,
        )
        for index in range(count)
    ]


def test_driving_trip_start_end_stats_and_route() -> None:
    samples = moving_samples()
    # Add a stationary tail to close the trip.
    last = samples[-1]
    for index in range(1, 6):
        samples.append(
            TripSample(
                timestamp=last.timestamp + timedelta(minutes=2 * index),
                lat=last.lat,
                lng=last.lng,
                accuracy_m=8,
                speed_mph=0,
                speed_source="device_tracker",
                activity="still",
            )
        )
    trips = detect_trips(
        "member_1",
        samples,
        settings(),
        now=last.timestamp + timedelta(minutes=20),
    )

    assert len(trips) == 1
    trip = trips[0]
    assert trip.status == "completed"
    assert trip.movement_type == "driving"
    assert trip.movement_source == "activity_sensor"
    assert trip.distance_miles > 0.2
    assert trip.duration_minutes >= 18
    assert trip.avg_speed_mph is not None
    assert trip.max_speed_mph == 30.0
    assert trip.max_speed_source == "native"
    assert trip.recorded_points >= 10
    assert len(trip.segments) == 1
    assert len(trip.segments[0].coordinates) >= 10
    assert trip.start_label == "Recorded location"
    assert trip.end_label == "Recorded location"


def test_ongoing_trip_is_active() -> None:
    samples = moving_samples(count=8)
    trips = detect_trips(
        "member_1",
        samples,
        settings(),
        now=samples[-1].timestamp + timedelta(minutes=2),
    )
    assert len(trips) == 1
    assert trips[0].status == "active"
    assert trips[0].ended_at is None


def test_walking_trip_classified_from_activity() -> None:
    samples = moving_samples(count=12, minutes=3, activity="walking", speed=3.2, lng_step=0.0008)
    trips = detect_trips("member_1", samples, settings(), now=samples[-1].timestamp)
    assert trips
    assert trips[0].movement_type == "walking"
    assert trips[0].movement_source == "activity_sensor"


def test_running_and_cycling_are_preserved() -> None:
    for activity, expected in (
        ("running", "running"),
        ("on_bicycle", "cycling"),
    ):
        samples = moving_samples(
            count=12,
            minutes=2,
            activity=activity,
            speed=12,
            lng_step=0.0015,
        )
        trips = detect_trips("member_1", samples, settings(), now=samples[-1].timestamp)
        assert trips
        assert trips[0].movement_type == expected


def test_missing_speed_uses_labelled_gps_estimate() -> None:
    samples = moving_samples(count=12, speed=None, activity="in_vehicle")
    trips = detect_trips("member_1", samples, settings(), now=samples[-1].timestamp)
    assert trips
    assert trips[0].max_speed_source == "estimated_gps"
    assert trips[0].max_speed_mph is not None


def test_stationary_gps_drift_does_not_create_trip() -> None:
    samples = [
        TripSample(
            timestamp=START + timedelta(minutes=index * 2),
            lat=45.5 + (0.00001 if index % 2 else -0.00001),
            lng=-122.6 + (0.00001 if index % 3 else -0.00001),
            accuracy_m=30,
            speed_mph=0,
            speed_source="device_tracker",
            activity="still",
        )
        for index in range(20)
    ]
    assert detect_trips("member_1", samples, settings(), now=samples[-1].timestamp) == []


def test_invalid_and_impossible_gps_samples_are_rejected() -> None:
    samples = moving_samples(count=4)
    invalid = TripSample(
        timestamp=samples[2].timestamp + timedelta(seconds=10),
        lat=200,
        lng=999,
        accuracy_m=5,
        speed_mph=10,
        speed_source="device_tracker",
        activity="in_vehicle",
    )
    spike = TripSample(
        timestamp=samples[2].timestamp + timedelta(minutes=1),
        lat=45.5,
        lng=-100.0,
        accuracy_m=5,
        speed_mph=100,
        speed_source="device_tracker",
        activity="in_vehicle",
    )
    trips = detect_trips(
        "member_1",
        [samples[0], samples[1], invalid, spike, samples[2], samples[3]],
        settings(),
        now=samples[-1].timestamp,
    )
    assert trips
    assert all(
        point[0] > -130 and point[0] < -120
        for trip in trips
        for segment in trip.segments
        for point in segment.coordinates
    )


def test_route_gap_is_disconnected_and_reduces_completeness() -> None:
    first = moving_samples(count=6, lng_step=0.003)
    last = first[-1]
    second = [
        TripSample(
            timestamp=last.timestamp + timedelta(minutes=12 + index * 2),
            lat=last.lat,
            lng=last.lng + 0.003 * (index + 1),
            accuracy_m=10,
            speed_mph=30,
            speed_source="device_tracker",
            activity="in_vehicle",
        )
        for index in range(6)
    ]
    samples = first + second
    trips = detect_trips(
        "member_1", samples, settings(max_gap_minutes=30), now=samples[-1].timestamp
    )
    assert trips
    trip = trips[0]
    assert len(trip.segments) == 2
    assert trip.has_estimated_segments is True
    assert trip.to_payload()["hasEstimatedSegments"] is True
    assert trip.distance_estimated is True
    assert trip.recorded_distance_miles > 0
    assert len(trip.gap_connections) == 1
    # Completeness is temporal sample coverage against max_gap, not the
    # narrower visual route-gap threshold.
    assert trip.data_completeness_percent == 100
    assert len(trip.route_points) == len(samples)


def test_long_gap_ends_trip() -> None:
    first = moving_samples(count=6)
    last = first[-1]
    later = [
        TripSample(
            timestamp=last.timestamp + timedelta(minutes=60 + index * 2),
            lat=last.lat,
            lng=last.lng + 0.003 * (index + 1),
            accuracy_m=10,
            speed_mph=30,
            speed_source="device_tracker",
            activity="in_vehicle",
        )
        for index in range(4)
    ]
    samples = first + later
    trips = detect_trips(
        "member_1", samples, settings(max_gap_minutes=30), now=samples[-1].timestamp
    )
    assert len(trips) == 2
    assert trips[0].status == "completed"
    assert trips[0].ended_at is not None
    assert trips[1].status == "active"


def test_no_movement_activity_unknown_does_not_claim_driving() -> None:
    samples = moving_samples(count=10, activity="unknown", speed=None)
    trips = detect_trips("member_1", samples, settings(), now=samples[-1].timestamp)
    assert trips
    assert trips[0].movement_source == "estimated_speed"
    assert trips[0].movement_type in ("driving", "walking", "cycling", "unknown")


def test_sparse_four_point_trip_keeps_distance_and_points() -> None:
    """Regression for a 15-minute trip with four irregular GPS fixes."""
    start = START
    timestamps = [0, 4, 9, 15]
    lngs = [0.0, 0.002, 0.006, 0.01]
    samples = [
        TripSample(
            timestamp=start + timedelta(minutes=minutes),
            lat=45.5,
            lng=-122.6 + lng,
            accuracy_m=25,
            speed_mph=38 if index == 3 else None,
            speed_source="device_tracker" if index == 3 else None,
            activity="unknown",
        )
        for index, (minutes, lng) in enumerate(zip(timestamps, lngs, strict=True))
    ]
    trips = detect_trips("member_1", samples, settings(), now=start + timedelta(minutes=15))
    assert len(trips) == 1
    trip = trips[0]
    assert trip.distance_available is True
    assert trip.distance_miles > 0
    assert trip.avg_speed_mph is not None
    assert trip.recorded_points == 4
    assert len(trip.route_points) == 4
    assert trip.data_completeness_percent == 100
    assert trip.movement_type != "driving"
    assert trip.movement_source != "speed_sensor"
    assert trip.distance_estimated is True
    assert len(trip.gap_connections) >= 1


def test_single_speed_sample_does_not_create_zero_distance_trip() -> None:
    samples = [
        TripSample(
            timestamp=START + timedelta(minutes=index * 5),
            lat=45.5,
            lng=-122.6,
            accuracy_m=10,
            speed_mph=38 if index == 3 else None,
            speed_source="device_tracker" if index == 3 else None,
            activity="unknown",
        )
        for index in range(4)
    ]
    assert detect_trips("member_1", samples, settings(), now=samples[-1].timestamp) == []


def test_distance_unavailable_when_points_do_not_displace() -> None:
    samples = [
        TripSample(
            timestamp=START + timedelta(minutes=index * 2),
            lat=45.5,
            lng=-122.6,
            accuracy_m=10,
            speed_mph=5,
            speed_source="device_tracker",
            activity="in_vehicle",
        )
        for index in range(4)
    ]
    trips = detect_trips("member_1", samples, settings(), now=samples[-1].timestamp)
    assert len(trips) == 1
    trip = trips[0]
    assert trip.distance_available is False
    assert trip.distance_miles == 0
    assert trip.avg_speed_mph is None
    assert trip.to_payload()["distanceMiles"] is None


def test_repeated_coordinates_are_deduplicated_for_route_points() -> None:
    samples = [
        TripSample(
            timestamp=START + timedelta(minutes=index),
            lat=45.5 if index < 2 else 45.5001,
            lng=-122.6 if index < 2 else -122.5999,
            accuracy_m=10,
            speed_mph=3,
            speed_source="device_tracker",
            activity="walking",
        )
        for index in range(4)
    ]
    trips = detect_trips("member_1", samples, settings(), now=samples[-1].timestamp)
    assert trips
    assert len(trips[0].route_points) == 2


def test_low_accuracy_sample_is_rejected_and_reported() -> None:
    samples = moving_samples(count=8)
    samples[3].accuracy_m = 500
    report = validate_samples(samples, settings())
    assert report.rejected.get("low_accuracy") == 1
    assert len(report.samples) == 7
    trips = detect_trips("member_1", samples, settings(), now=samples[-1].timestamp)
    assert trips
    assert trips[0].recorded_points == 7


def sparse_trip_samples(
    *,
    activity: str | None,
    speed_at_last: float | None = 38,
    activity_confidence: float | None = None,
) -> list[TripSample]:
    return [
        TripSample(
            timestamp=START + timedelta(minutes=minutes),
            lat=45.5,
            lng=-122.6 + lng,
            accuracy_m=20,
            speed_mph=speed_at_last if index == 3 else None,
            speed_source="device_tracker" if index == 3 and speed_at_last else None,
            activity=activity,
            activity_confidence=activity_confidence,
        )
        for index, (minutes, lng) in enumerate(
            zip([0, 4, 9, 15], [0.0, 0.01, 0.02, 0.03], strict=True)
        )
    ]


def test_slow_traffic_car_uses_automotive_activity() -> None:
    samples = [
        TripSample(
            timestamp=START + timedelta(minutes=index),
            lat=45.5,
            lng=-122.6 + 0.001 * index,
            accuracy_m=15,
            speed_mph=7,
            speed_source="device_tracker",
            activity="automotive",
        )
        for index in range(8)
    ]
    trips = detect_trips("member_1", samples, settings(), now=samples[-1].timestamp)
    assert trips
    assert trips[0].movement_type == "driving"
    assert trips[0].movement_source == "activity_sensor"


def test_sparse_car_without_activity_is_estimated_driving_not_cycling() -> None:
    samples = sparse_trip_samples(activity=None, speed_at_last=38)
    trips = detect_trips("member_1", samples, settings(), now=samples[-1].timestamp)
    assert trips
    assert trips[0].movement_type == "driving"
    assert trips[0].movement_source == "estimated_speed"
    assert trips[0].route_confidence == "low"
    assert trips[0].sparse_gps is True


def test_conflicting_cycling_activity_and_high_speed_prefers_car_profile() -> None:
    samples = sparse_trip_samples(activity="on_bicycle", speed_at_last=38)
    trips = detect_trips("member_1", samples, settings(), now=samples[-1].timestamp)
    assert trips
    assert trips[0].movement_type == "driving"
    assert trips[0].movement_source == "speed_activity_conflict"


def test_cycling_activity_without_car_speed_remains_cycling() -> None:
    samples = sparse_trip_samples(activity="on_bicycle", speed_at_last=15)
    trips = detect_trips("member_1", samples, settings(), now=samples[-1].timestamp)
    assert trips
    assert trips[0].movement_type == "cycling"
    assert trips[0].movement_source == "activity_sensor"


def test_missing_activity_and_moderate_speed_is_unknown_not_cycling() -> None:
    samples = sparse_trip_samples(activity=None, speed_at_last=15)
    trips = detect_trips("member_1", samples, settings(), now=samples[-1].timestamp)
    assert trips
    assert trips[0].movement_type == "unknown"
    assert trips[0].movement_source == "estimated_speed"


def test_low_confidence_walking_activity_yields_to_car_speed_profile() -> None:
    samples = sparse_trip_samples(activity="walking", speed_at_last=38, activity_confidence=0.2)
    trips = detect_trips("member_1", samples, settings(), now=samples[-1].timestamp)
    assert trips
    assert trips[0].movement_type == "driving"
    # Low-confidence activity is ignored in favour of the corroborated speed profile.
    assert trips[0].movement_source == "estimated_speed"


def test_route_confidence_high_needs_dense_samples() -> None:
    dense = moving_samples(count=12, minutes=1, speed=25)
    trips = detect_trips("member_1", dense, settings(), now=dense[-1].timestamp)
    assert trips
    assert trips[0].route_confidence == "high"
    assert trips[0].sparse_gps is False


def test_very_slow_conflicting_trip_is_unknown_not_cycling() -> None:
    samples = [
        TripSample(
            timestamp=START + timedelta(minutes=index * 4),
            lat=45.5,
            lng=-122.6 + 0.0015 * index,
            accuracy_m=20,
            speed_mph=38 if index == 3 else None,
            speed_source="device_tracker" if index == 3 else None,
            activity="on_bicycle",
        )
        for index in range(4)
    ]
    trips = detect_trips("member_1", samples, settings(), now=samples[-1].timestamp)
    assert trips
    assert trips[0].movement_type == "unknown"
    assert trips[0].movement_source == "conflicting_evidence"


def test_impossible_speed_values_are_sanitized() -> None:
    samples = moving_samples(count=6)
    samples[2].speed_mph = 500
    samples[2].speed_source = "speed_sensor"
    samples[3].speed_mph = -5
    samples[3].speed_source = "speed_sensor"
    report = validate_samples(samples, settings())
    assert report.rejected.get("invalid_speed") == 2
    assert report.samples[2].speed_mph is None
    assert report.samples[3].speed_mph is None
    trips = detect_trips("member_1", samples, settings(), now=samples[-1].timestamp)
    assert trips
    assert trips[0].max_speed_mph is None or trips[0].max_speed_mph <= 140
