"""Prepare BTS June 2014 on-time records for AirRoute BI."""

from __future__ import annotations

import argparse
import csv
import json
import math
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any

REQUIRED_COLUMNS = {
    "FlightDate",
    "Reporting_Airline",
    "DOT_ID_Reporting_Airline",
    "Origin",
    "Dest",
    "DepDelay",
    "ArrDelay",
    "Cancelled",
    "Diverted",
}
FIELD_ALIASES = {
    "FlightDate": ("FlightDate", "FL_DATE"),
    "Reporting_Airline": ("Reporting_Airline", "OP_UNIQUE_CARRIER"),
    "DOT_ID_Reporting_Airline": (
        "DOT_ID_Reporting_Airline",
        "OP_CARRIER_AIRLINE_ID",
    ),
    "Origin": ("Origin", "ORIGIN"),
    "Dest": ("Dest", "DEST"),
    "DepDelay": ("DepDelay", "DEP_DELAY"),
    "ArrDelay": ("ArrDelay", "ARR_DELAY"),
    "Cancelled": ("Cancelled", "CANCELLED"),
    "Diverted": ("Diverted", "DIVERTED"),
}
INVALID_CODES = {"", "-", "N/A", "NULL"}
OUTPUT_FIELDS = [
    "_id",
    "flight_date",
    "carrier_code",
    "dot_airline_id",
    "source_id",
    "destination_id",
    "origin_iata",
    "destination_iata",
    "flight_records",
    "operated_flights",
    "cancelled_flights",
    "diverted_flights",
    "cancellation_rate",
    "departure_delay_observations",
    "departure_delayed_15",
    "average_departure_delay_min",
    "arrival_delay_observations",
    "arrival_delayed_15",
    "average_arrival_delay_min",
    "arrival_delay_rate",
]


def _clean_code(value: str | None) -> str | None:
    code = (value or "").strip().upper()
    return None if code in INVALID_CODES else code


def _number(value: str | None) -> float | None:
    if value is None or not value.strip():
        return None
    try:
        result = float(value)
    except ValueError:
        return None
    return result if math.isfinite(result) else None


def _date(value: str) -> str:
    value = value.strip()
    for fmt in ("%Y-%m-%d", "%Y%m%d", "%m/%d/%Y %I:%M:%S %p"):
        try:
            parsed = datetime.strptime(value, fmt).date()
            return parsed.isoformat()
        except ValueError:
            pass
    raise ValueError(f"Invalid BTS FlightDate value: {value!r}")


def _airport_code_map(path: Path) -> tuple[dict[str, int], set[str]]:
    code_ids: dict[str, set[int]] = defaultdict(set)
    with path.open(encoding="utf-8") as source:
        for line_number, line in enumerate(source, 1):
            if not line.strip():
                continue
            try:
                airport = json.loads(line)
                airport_id = int(airport["_id"])
            except (json.JSONDecodeError, KeyError, TypeError, ValueError) as error:
                raise ValueError(f"{path}:{line_number}: invalid airport JSON record") from error
            code = _clean_code(airport.get("iata"))
            if code:
                code_ids[code].add(airport_id)

    ambiguous = {code for code, ids in code_ids.items() if len(ids) != 1}
    unique = {code: next(iter(ids)) for code, ids in code_ids.items() if len(ids) == 1}
    return unique, ambiguous


def prepare(
    input_path: Path,
    airports_path: Path,
    jsonl_path: Path,
    csv_path: Path,
) -> dict[str, Any]:
    airport_ids, ambiguous_codes = _airport_code_map(airports_path)
    grouped: dict[tuple[str, str, int, int, int], dict[str, Any]] = {}
    ambiguous_codes_seen: set[str] = set()
    unmatched_codes_seen: set[str] = set()
    stats = {
        "input_records": 0,
        "june_2014_records": 0,
        "out_of_period_records": 0,
        "matched_bts_records": 0,
        "unmatched_airport_records": 0,
        "ambiguous_airport_records": 0,
        "invalid_identity_records": 0,
        "aggregated_groups": 0,
    }

    with input_path.open(encoding="utf-8-sig", newline="") as source:
        reader = csv.DictReader(source)
        if reader.fieldnames is None:
            raise ValueError(f"{input_path}: CSV header is missing")
        reader.fieldnames = [field.strip() for field in reader.fieldnames]
        source_columns: dict[str, str] = {}
        for canonical, aliases in FIELD_ALIASES.items():
            source_column = next((alias for alias in aliases if alias in reader.fieldnames), None)
            if source_column:
                source_columns[canonical] = source_column
        missing = sorted(REQUIRED_COLUMNS.difference(source_columns))
        if missing:
            raise ValueError(f"{input_path}: missing required columns: {', '.join(missing)}")

        for line_number, row in enumerate(reader, 2):
            stats["input_records"] += 1
            try:
                flight_date = _date(row[source_columns["FlightDate"]])
            except ValueError as error:
                raise ValueError(f"{input_path}:{line_number}: {error}") from error
            if not flight_date.startswith("2014-06-"):
                stats["out_of_period_records"] += 1
                continue
            stats["june_2014_records"] += 1

            origin_code = _clean_code(row[source_columns["Origin"]])
            destination_code = _clean_code(row[source_columns["Dest"]])
            carrier_code = _clean_code(row[source_columns["Reporting_Airline"]])
            if not origin_code or not destination_code or not carrier_code:
                stats["invalid_identity_records"] += 1
                continue
            if origin_code in ambiguous_codes or destination_code in ambiguous_codes:
                stats["ambiguous_airport_records"] += 1
                if origin_code in ambiguous_codes:
                    ambiguous_codes_seen.add(origin_code)
                if destination_code in ambiguous_codes:
                    ambiguous_codes_seen.add(destination_code)
                continue
            source_id = airport_ids.get(origin_code)
            destination_id = airport_ids.get(destination_code)
            if source_id is None or destination_id is None:
                stats["unmatched_airport_records"] += 1
                if source_id is None and origin_code not in ambiguous_codes:
                    unmatched_codes_seen.add(origin_code)
                if destination_id is None and destination_code not in ambiguous_codes:
                    unmatched_codes_seen.add(destination_code)
                continue
            if source_id == destination_id:
                stats["invalid_identity_records"] += 1
                continue

            dot_id_number = _number(row[source_columns["DOT_ID_Reporting_Airline"]])
            if dot_id_number is None or not dot_id_number.is_integer():
                stats["invalid_identity_records"] += 1
                continue
            dot_airline_id = int(dot_id_number)

            cancelled_value = _number(row[source_columns["Cancelled"]])
            diverted_value = _number(row[source_columns["Diverted"]])
            if cancelled_value not in (0, 1) or diverted_value not in (0, 1):
                stats["invalid_identity_records"] += 1
                continue

            key = (flight_date, carrier_code, dot_airline_id, source_id, destination_id)
            group = grouped.setdefault(
                key,
                {
                    "_id": f"{flight_date}:{carrier_code}:{dot_airline_id}:{source_id}:{destination_id}",
                    "flight_date": flight_date,
                    "carrier_code": carrier_code,
                    "dot_airline_id": dot_airline_id,
                    "source_id": source_id,
                    "destination_id": destination_id,
                    "origin_iata": origin_code,
                    "destination_iata": destination_code,
                    "flight_records": 0,
                    "cancelled_flights": 0,
                    "diverted_flights": 0,
                    "departure_delay_observations": 0,
                    "departure_delayed_15": 0,
                    "departure_delay_sum": 0.0,
                    "arrival_delay_observations": 0,
                    "arrival_delayed_15": 0,
                    "arrival_delay_sum": 0.0,
                },
            )
            stats["matched_bts_records"] += 1
            group["flight_records"] += 1
            cancelled = cancelled_value == 1
            diverted = diverted_value == 1
            group["cancelled_flights"] += int(cancelled)
            group["diverted_flights"] += int(diverted)

            departure_delay = _number(row[source_columns["DepDelay"]])
            arrival_delay = _number(row[source_columns["ArrDelay"]])
            if not cancelled and departure_delay is not None:
                group["departure_delay_observations"] += 1
                group["departure_delay_sum"] += departure_delay
                group["departure_delayed_15"] += int(departure_delay >= 15)
            if not cancelled and arrival_delay is not None:
                group["arrival_delay_observations"] += 1
                group["arrival_delay_sum"] += arrival_delay
                group["arrival_delayed_15"] += int(arrival_delay >= 15)

    jsonl_path.parent.mkdir(parents=True, exist_ok=True)
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    with jsonl_path.open("w", encoding="utf-8", newline="\n") as jsonl, csv_path.open(
        "w", encoding="utf-8", newline=""
    ) as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=OUTPUT_FIELDS)
        writer.writeheader()
        for group in grouped.values():
            records = dict(group)
            records["operated_flights"] = records["flight_records"] - records["cancelled_flights"]
            records["cancellation_rate"] = (
                records["cancelled_flights"] / records["flight_records"]
                if records["flight_records"]
                else 0.0
            )
            records["average_departure_delay_min"] = (
                records["departure_delay_sum"] / records["departure_delay_observations"]
                if records["departure_delay_observations"]
                else None
            )
            records["average_arrival_delay_min"] = (
                records["arrival_delay_sum"] / records["arrival_delay_observations"]
                if records["arrival_delay_observations"]
                else None
            )
            records["arrival_delay_rate"] = (
                records["arrival_delayed_15"] / records["arrival_delay_observations"]
                if records["arrival_delay_observations"]
                else None
            )
            records.pop("departure_delay_sum")
            records.pop("arrival_delay_sum")
            row = {field: records.get(field) for field in OUTPUT_FIELDS}
            jsonl.write(json.dumps(row, ensure_ascii=False, allow_nan=False) + "\n")
            writer.writerow(row)

    stats["aggregated_groups"] = len(grouped)
    stats["ambiguous_bts_iata_codes"] = sorted(ambiguous_codes_seen)
    stats["unmatched_bts_iata_codes"] = sorted(unmatched_codes_seen)
    return stats


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--input",
        type=Path,
        default=Path("data/raw/bts_on_time_2014_06.csv"),
        help="BTS June 2014 CSV downloaded from TranStats",
    )
    parser.add_argument("--airports", type=Path, default=Path("data/clean/airports.jsonl"))
    parser.add_argument(
        "--jsonl", type=Path, default=Path("data/clean/bts_flight_performance.jsonl")
    )
    parser.add_argument("--csv", type=Path, default=Path("data/clean/bts_flight_performance.csv"))
    args = parser.parse_args()
    for path in (args.input, args.airports):
        if not path.is_file():
            parser.error(f"required file not found: {path}")
    try:
        stats = prepare(args.input, args.airports, args.jsonl, args.csv)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    print(json.dumps(stats, indent=2))


if __name__ == "__main__":
    main()
