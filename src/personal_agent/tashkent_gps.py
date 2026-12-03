"""Read a provider-authorized, read-only GTFS Realtime vehicle positions feed."""
import csv
import io
import math
import os
import time
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
from urllib.parse import urlsplit
from zipfile import ZipFile

import httpx

MAX_FEED_BYTES = 8_000_000


@lru_cache(maxsize=2)
def schedule(path, modified_at):
    """Keep the route labels and trip destinations from the provider's matching GTFS ZIP."""
    with ZipFile(path) as archive:
        tables = {}
        for filename, key, columns in (
            ('routes.txt', 'route_id', ('route_short_name', 'route_long_name', 'route_type')),
            ('trips.txt', 'trip_id', ('route_id', 'trip_headsign')),
        ):
            member = archive.getinfo(filename)
            if member.file_size > 80_000_000:
                raise ValueError('GTFS jadvali juda katta.')
            with archive.open(member) as raw:
                rows = csv.DictReader(io.TextIOWrapper(raw, encoding='utf-8-sig'))
                tables[filename] = {
                    row[key]: tuple(row.get(column, '') or '' for column in columns) for row in rows
                }
    return tables['routes.txt'], tables['trips.txt']


def read_vehicles(raw, routes, trips, now):
    from google.transit.gtfs_realtime_pb2 import FeedMessage
    feed = FeedMessage.FromString(raw)
    if not feed.IsInitialized() or feed.header.incrementality:
        raise ValueError('To‘liq GTFS Realtime oqimi kerak.')
    rows = {}
    for entity in feed.entity:
        if entity.is_deleted or not entity.HasField('vehicle'):
            continue
        vehicle = entity.vehicle
        if not vehicle.HasField('position'):
            continue
        position = vehicle.position
        lat, lon = position.latitude, position.longitude
        stamp = vehicle.timestamp or feed.header.timestamp
        if not (40.8 <= lat <= 41.9 and 68.6 <= lon <= 70.1 and -30 <= now-stamp <= 180):
            continue
        identity = vehicle.vehicle.id or entity.id
        if not identity:
            continue
        trip_id = vehicle.trip.trip_id
        route_id, destination = trips.get(trip_id, (vehicle.trip.route_id, ''))
        short_name, long_name, route_type = routes.get(route_id, ('', '', ''))
        if route_type and route_type != '3' and not (len(route_type)==3 and route_type.startswith('7')):
            continue
        bearing = position.bearing if position.HasField('bearing') and math.isfinite(position.bearing) else None
        key = 'tashkent:' + identity
        if key in rows and rows[key]['timestamp'] >= stamp:
            continue
        rows[key] = dict(id=key, label=(vehicle.vehicle.label or identity)[:60],
                         route=(short_name or long_name or route_id)[:100],
                         ref=short_name[:100], destination=destination[:140],
                         trip=trip_id, lat=lat, lon=lon, bearing=bearing,
                         at=datetime.fromtimestamp(stamp,timezone.utc).isoformat(), timestamp=stamp)
    return list(rows.values())


def live_buses():
    url = os.environ.get('HPA_TASHKENT_VEHICLES_URL', '').strip()
    if not url:
        return {'state':'not_configured','items':[]}
    from google.protobuf.message import DecodeError
    try:
        parsed = urlsplit(url)
        if parsed.scheme != 'https' or not parsed.hostname or parsed.username or parsed.password:
            raise ValueError('HTTPS oqim kerak.')
        token = os.environ.get('HPA_TASHKENT_GPS_TOKEN', '').strip()
        headers = {'Accept':'application/x-protobuf, application/octet-stream'}
        if token:
            headers['Authorization'] = 'Bearer ' + token
        with httpx.stream('GET', url, headers=headers, timeout=8, follow_redirects=False) as response:
            response.raise_for_status()
            raw = bytearray()
            for block in response.iter_bytes():
                if len(raw) + len(block) > MAX_FEED_BYTES:
                    raise ValueError('Oqim hajmi katta.')
                raw.extend(block)
        path = os.environ.get('HPA_TASHKENT_GTFS_ZIP', '').strip()
        routes, trips = schedule(path, Path(path).stat().st_mtime_ns) if path else ({}, {})
        return {'state':'active','items':read_vehicles(bytes(raw), routes, trips, time.time())}
    except (httpx.HTTPError, OSError, ValueError, KeyError, DecodeError):
        # Provider endpoints may contain credentials. Keep diagnostic messages independent of the URL.
        return {'state':'error','items':[]}
