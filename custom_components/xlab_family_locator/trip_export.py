"""Authorized trip history export helpers."""

from __future__ import annotations

import csv
import io
from datetime import UTC, datetime
from xml.sax.saxutils import escape

from .models import MemberConfig
from .trips import TripRecord

MAX_EXPORT_TRIPS = 100


def export_csv(trips: list[TripRecord], members: list[MemberConfig]) -> str:
    names = {member.id: member.name for member in members}
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(
        [
            "member",
            "trip_id",
            "status",
            "started_at",
            "ended_at",
            "duration_minutes",
            "distance_miles",
            "recorded_distance_miles",
            "estimated_distance",
            "avg_speed_mph",
            "max_speed_mph",
            "movement_type",
            "movement_source",
            "recorded_points",
            "sample_coverage_percent",
            "route_confidence",
            "sparse_gps",
            "stop_minutes",
            "start_label",
            "end_label",
        ]
    )
    for trip in trips[:MAX_EXPORT_TRIPS]:
        writer.writerow(
            [
                names.get(trip.member_id, "Unknown member"),
                trip.id,
                trip.status,
                trip.started_at.isoformat(),
                trip.ended_at.isoformat() if trip.ended_at else "",
                round(trip.duration_minutes, 1),
                round(trip.distance_miles, 2) if trip.distance_available else "",
                round(trip.recorded_distance_miles, 2) if trip.distance_available else "",
                "yes" if trip.distance_estimated else "no",
                round(trip.avg_speed_mph, 1) if trip.avg_speed_mph is not None else "",
                round(trip.max_speed_mph, 1) if trip.max_speed_mph is not None else "",
                trip.movement_type,
                trip.movement_source,
                trip.recorded_points,
                round(trip.data_completeness_percent, 1),
                trip.route_confidence,
                "yes" if trip.sparse_gps else "no",
                round(trip.stop_minutes, 1),
                trip.start_label,
                trip.end_label,
            ]
        )
    return output.getvalue()


def export_gpx(trips: list[TripRecord], members: list[MemberConfig]) -> str:
    names = {member.id: member.name for member in members}
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<gpx version="1.1" creator="xLab Family Locator" xmlns="http://www.topografix.com/GPX/1/1">',
        f"  <metadata><time>{datetime.now(UTC).isoformat()}</time></metadata>",
    ]
    for trip in trips[:MAX_EXPORT_TRIPS]:
        name = escape(
            f"{names.get(trip.member_id, 'Unknown member')} · {trip.started_at.isoformat()}"
        )
        lines.append(f"  <trk><name>{name}</name><type>{escape(trip.movement_type)}</type>")
        segments = trip.segments or [
            type(
                "Segment",
                (),
                {"coordinates": trip.route_points},
            )()
        ]
        for segment in segments:
            coordinates = getattr(segment, "coordinates", [])
            if len(coordinates) < 2:
                continue
            lines.append("    <trkseg>")
            for coordinate in coordinates:
                if not isinstance(coordinate, (list, tuple)) or len(coordinate) < 2:
                    continue
                lng, lat = float(coordinate[0]), float(coordinate[1])
                lines.append(f'      <trkpt lat="{lat}" lon="{lng}"></trkpt>')
            lines.append("    </trkseg>")
        lines.append("  </trk>")
    lines.append("</gpx>")
    return "\n".join(lines)
