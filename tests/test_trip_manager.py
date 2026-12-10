"""Trip store and manager tests without a live Recorder."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from custom_components.xlab_family_locator.models import MemberConfig
from custom_components.xlab_family_locator.trip_manager import HistoryQuery, TripManager
from custom_components.xlab_family_locator.trip_store import TripStore
from custom_components.xlab_family_locator.trips import (
    TripRecord,
    TripSample,
    TripSegment,
    TripSettings,
)
from homeassistant.core import HomeAssistant

START = datetime.now(UTC).replace(microsecond=0) - timedelta(hours=2)


def settings() -> TripSettings:
    return TripSettings(
        min_distance_miles=0.05,
        min_movement_minutes=0.5,
        stationary_minutes=2,
        max_accuracy_meters=100,
        max_gap_minutes=30,
        retention_days=30,
    )


def make_trip(
    member_id: str = "member_1",
    *,
    status: str = "completed",
    started: datetime = START,
    last_seen: datetime | None = None,
    distance: float = 1.2,
) -> TripRecord:
    ended = last_seen or started + timedelta(minutes=20)
    return TripRecord(
        id=f"trip_{member_id}_{int(started.timestamp())}",
        member_id=member_id,
        status=status,
        started_at=started,
        ended_at=ended if status == "completed" else None,
        start_label="Recorded location",
        end_label="Recorded location",
        start_place_id=None,
        end_place_id=None,
        duration_minutes=20,
        distance_miles=distance,
        avg_speed_mph=4,
        max_speed_mph=8,
        max_speed_source="native",
        movement_type="driving",
        movement_source="activity_sensor",
        recorded_points=2,
        data_completeness_percent=100,
        start_address=None,
        end_address=None,
        segments=[
            TripSegment(
                id="segment_0",
                coordinates=[[-122.6, 45.5], [-122.59, 45.51]],
            )
        ],
        last_seen_at=ended,
    )


def moving_samples(count: int = 12) -> list[TripSample]:
    return [
        TripSample(
            timestamp=START + timedelta(minutes=index),
            lat=45.5,
            lng=-122.6 + index * 0.004,
            accuracy_m=8,
            speed_mph=25,
            speed_source="device_tracker",
            activity="in_vehicle",
        )
        for index in range(count)
    ]


async def test_store_merges_prefers_completed_and_purges_old(hass: HomeAssistant) -> None:
    store = TripStore(hass, "test_entry")
    active = make_trip(status="active")
    completed = make_trip(status="completed")
    assert store.add_or_replace(active)
    assert store.add_or_replace(completed)
    assert len(store.trips) == 1
    assert store.trips[0].status == "completed"

    stale = make_trip(started=datetime.now(UTC) - timedelta(days=40))
    store.trips.append(stale)
    store.purge_older_than(30)
    assert stale not in store.trips


async def test_store_save_load_round_trip(hass: HomeAssistant) -> None:
    store = TripStore(hass, "round_trip")
    store.trips.append(make_trip())
    await store.async_save()

    loaded = TripStore(hass, "round_trip")
    await loaded.async_load(30)
    assert len(loaded.trips) == 1
    assert loaded.trips[0].to_payload()["segments"][0]["coordinates"] == [
        [-122.6, 45.5],
        [-122.59, 45.51],
    ]


async def test_live_sampling_detects_and_persists_trip(hass: HomeAssistant) -> None:
    manager = TripManager(hass, TripStore(hass, "live"))
    changed = False
    for sample in moving_samples():
        changed = manager.record_live_sample("member_1", sample, settings()) or changed
    assert changed
    assert manager.active_trip("member_1") is not None
    assert manager.snapshot_payload()[0]["status"] == "active"

    # A later long gap closes the active trip; one lone sample is not a new trip.
    last = moving_samples()[-1]
    manager.record_live_sample(
        "member_1",
        TripSample(
            timestamp=last.timestamp + timedelta(hours=3),
            lat=45.6,
            lng=-122.4,
            accuracy_m=10,
            speed_mph=20,
            speed_source="device_tracker",
            activity="in_vehicle",
        ),
        settings(),
    )
    assert manager.snapshot_payload() == []
    assert manager.store.trips[-1].status == "completed"


async def test_query_without_recorder_uses_integration_store(hass: HomeAssistant) -> None:
    manager = TripManager(hass, TripStore(hass, "query"))
    manager.store.trips.append(make_trip())
    member = MemberConfig(
        id="member_1",
        name="Test Person",
        role="member",
        platform="android",
        device_model="Test Phone",
        tracker_entity_id="device_tracker.phone",
        created_at=(START - timedelta(days=1)).isoformat(),
    )
    now = datetime.now(UTC)
    result = await manager.async_query_member(member, now - timedelta(hours=6), now, settings())
    assert result.recorder_available is False
    assert len(result.trips) == 1
    payload = result.payload(0, 1)
    assert payload["source"] == "integration_store"
    assert "Recorder is not available" in (payload["message"] or "")


async def test_query_rejects_ranges_before_enrollment(hass: HomeAssistant) -> None:
    manager = TripManager(hass, TripStore(hass, "enrollment"))
    member = MemberConfig(
        id="member_1",
        name="Test Person",
        role="member",
        platform="android",
        device_model="Test Phone",
        tracker_entity_id="device_tracker.phone",
        created_at=datetime.now(UTC).isoformat(),
    )
    result = await manager.async_query_member(
        member,
        datetime.now(UTC) - timedelta(days=2),
        datetime.now(UTC) - timedelta(days=1),
        settings(),
    )
    assert result.trips == []
    assert "enrollment" in (result.message or "")


async def test_purge_member_removes_only_that_member(hass: HomeAssistant) -> None:
    manager = TripManager(hass, TripStore(hass, "purge"))
    manager.store.trips.extend([make_trip("member_1"), make_trip("member_2")])
    assert manager.purge_member("member_1") == 1
    assert [trip.member_id for trip in manager.store.trips] == ["member_2"]


async def test_history_cache_is_isolated_by_authorization_scope(
    hass: HomeAssistant,
) -> None:
    manager = TripManager(hass, TripStore(hass, "auth_cache"))
    member = MemberConfig(
        id="member_1",
        name="Test Person",
        role="member",
        platform="android",
        device_model="Test Phone",
        tracker_entity_id="device_tracker.phone",
        created_at=(START - timedelta(days=1)).isoformat(),
    )
    now = datetime.now(UTC)
    await manager.async_query_member(
        member,
        now - timedelta(hours=6),
        now,
        settings(),
        auth_scope="user_a|viewer",
    )
    await manager.async_query_member(
        member,
        now - timedelta(hours=6),
        now,
        settings(),
        auth_scope="user_b|viewer",
    )
    assert len(manager._cache) == 2
    await manager.async_query_member(
        member,
        now - timedelta(hours=6),
        now,
        settings(),
        auth_scope="user_a|viewer",
    )
    assert len(manager._cache) == 2


def test_history_payload_aggregates_available_and_partial_distances() -> None:
    available = make_trip("member_1", distance=2.4)
    available.recorded_distance_miles = 0.8
    available.distance_estimated = True
    unavailable = make_trip("member_2", started=START + timedelta(hours=1))
    unavailable.distance_available = False
    unavailable.distance_miles = 0.0
    unavailable.recorded_distance_miles = 0.0
    unavailable.route_points = []
    payload = HistoryQuery(
        [available, unavailable],
        recorder_available=True,
    ).payload(0, 10)
    assert payload["totalDistanceMiles"] == 2.4
    assert payload["totalRecordedDistanceMiles"] == 0.8
    assert payload["totalEstimatedDistanceMiles"] == 1.6
    assert payload["totalDistanceAvailable"] is True
    assert payload["totalDistancePartial"] is True


def test_trip_export_csv_and_gpx_are_local_and_auditable() -> None:
    from custom_components.xlab_family_locator.models import MemberConfig
    from custom_components.xlab_family_locator.trip_export import export_csv, export_gpx

    member = MemberConfig(
        id="member_1",
        name="Test Person",
        role="member",
        platform="android",
        device_model="Test Phone",
        tracker_entity_id="device_tracker.phone",
    )
    trip = make_trip()
    csv_text = export_csv([trip], [member])
    assert "recorded_distance_miles" in csv_text
    assert "Test Person" in csv_text
    assert "-122.6" not in csv_text
    gpx_text = export_gpx([trip], [member])
    assert "<gpx" in gpx_text
    assert 'lat="45.5"' in gpx_text
    assert 'lon="-122.6"' in gpx_text


async def test_remove_trips_deletes_only_selected_records(hass: HomeAssistant) -> None:
    manager = TripManager(hass, TripStore(hass, "remove_trips"))
    first = make_trip("member_1")
    second = make_trip("member_2")
    manager.store.trips.extend([first, second])
    assert manager.remove_trips({first.id}) == 1
    assert [trip.id for trip in manager.store.trips] == [second.id]
