#!/usr/bin/env python
"""Populate OSRM passenger routes concurrently before running simulations."""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd

from models import Coordinate
from routing import RouteCache, fetch_route, route_key


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", default="fleet_simulation/input/requests.csv")
    parser.add_argument("--cache", default="fleet_simulation/cache/osrm_routes.csv")
    parser.add_argument("--osrm-url", default="http://localhost:5000")
    parser.add_argument("--workers", type=int, default=16)
    parser.add_argument("--batch-size", type=int, default=256)
    args = parser.parse_args()

    requests = pd.read_csv(args.input)
    unique = {}
    for row in requests.itertuples(index=False):
        origin = Coordinate(float(row.pickup_lat), float(row.pickup_lon))
        destination = Coordinate(float(row.dropoff_lat), float(row.dropoff_lon))
        unique[route_key(origin, destination)] = (origin, destination)

    cache = RouteCache(args.cache, args.osrm_url)
    missing = [
        value
        for key, value in unique.items()
        if key not in cache.routes or cache.routes[key].status != "ok"
    ]
    print(f"Requests: {len(requests):,}; unique passenger routes: {len(unique):,}")
    print(f"Cached: {len(unique) - len(missing):,}; to retrieve: {len(missing):,}")

    with ThreadPoolExecutor(max_workers=args.workers) as executor:
        for start in range(0, len(missing), args.batch_size):
            batch = missing[start : start + args.batch_size]
            results = list(
                executor.map(
                    lambda pair: fetch_route(args.osrm_url, pair[0], pair[1]), batch
                )
            )
            for (origin, destination), result in zip(batch, results, strict=True):
                cache.routes[route_key(origin, destination)] = result
            cache.save()
            failures = sum(result.status != "ok" for result in results)
            print(
                f"Retrieved {min(start + len(batch), len(missing)):,}/{len(missing):,}; "
                f"batch failures: {failures}",
                flush=True,
            )

    failures = sum(cache.routes[key].status != "ok" for key in unique)
    if failures:
        raise SystemExit(f"Passenger route preparation completed with {failures} failures.")
    print(f"All {len(unique):,} passenger routes are cached in {args.cache}")


if __name__ == "__main__":
    main()
