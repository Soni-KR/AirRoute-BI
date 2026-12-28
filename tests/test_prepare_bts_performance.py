import csv
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

script_path = Path(__file__).resolve().parents[1] / "analysis" / "prepare_bts_performance.py"
spec = importlib.util.spec_from_file_location("prepare_bts_performance", script_path)
prepare_module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(prepare_module)
prepare = prepare_module.prepare


class PrepareBtsPerformanceTests(unittest.TestCase):
    def test_aggregates_by_date_carrier_and_matched_airport_pair(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            airports = root / "airports.jsonl"
            airports.write_text(
                '\n'.join(
                    [
                        json.dumps({"_id": 1, "iata": "AAA"}),
                        json.dumps({"_id": 2, "iata": "BBB"}),
                    ]
                ),
                encoding="utf-8",
            )
            source = root / "bts.csv"
            columns = [
                "FlightDate",
                "Reporting_Airline",
                "DOT_ID_Reporting_Airline",
                "Origin",
                "Dest",
                "DepDelay",
                "ArrDelay",
                "Cancelled",
                "Diverted",
            ]
            rows = [
                ["2014-06-01", "XX", "123.0", "AAA", "BBB", "20", "18", "0", "0"],
                ["2014-06-01", "XX", "123", "AAA", "BBB", "0", "5", "0", "0"],
                ["2014-06-01", "XX", "123", "AAA", "BBB", "", "", "1", "0"],
                ["2014-07-01", "XX", "123", "AAA", "BBB", "30", "30", "0", "0"],
                ["2014-06-01", "YY", "456", "MISS", "BBB", "10", "10", "0", "0"],
                ["2014-06-01", "XX", "123", "AAA", "BBB", "10", "10", "2", "0"],
            ]
            with source.open("w", newline="", encoding="utf-8") as file:
                writer = csv.writer(file)
                writer.writerow(columns)
                writer.writerows(rows)

            jsonl = root / "out.jsonl"
            csv_output = root / "out.csv"
            stats = prepare(source, airports, jsonl, csv_output)
            result = json.loads(jsonl.read_text(encoding="utf-8").strip())

            self.assertEqual(stats["input_records"], 6)
            self.assertEqual(stats["out_of_period_records"], 1)
            self.assertEqual(stats["matched_bts_records"], 3)
            self.assertEqual(stats["unmatched_airport_records"], 1)
            self.assertEqual(stats["invalid_identity_records"], 1)
            self.assertEqual(stats["aggregated_groups"], 1)
            self.assertEqual(result["flight_records"], 3)
            self.assertEqual(result["cancelled_flights"], 1)
            self.assertEqual(result["operated_flights"], 2)
            self.assertEqual(result["average_arrival_delay_min"], 11.5)
            self.assertEqual(result["arrival_delayed_15"], 1)
            self.assertEqual(result["arrival_delay_rate"], 0.5)
            self.assertTrue(csv_output.is_file())

    def test_ambiguous_airport_codes_are_not_joined(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            airports = root / "airports.jsonl"
            airports.write_text(
                "\n".join(
                    [
                        json.dumps({"_id": 1, "iata": "AAA"}),
                        json.dumps({"_id": 2, "iata": "AAA"}),
                        json.dumps({"_id": 3, "iata": "BBB"}),
                    ]
                ),
                encoding="utf-8",
            )
            source = root / "bts.csv"
            source.write_text(
                "FlightDate,Reporting_Airline,DOT_ID_Reporting_Airline,Origin,Dest,DepDelay,ArrDelay,Cancelled,Diverted\n"
                "2014-06-01,XX,123,AAA,BBB,0,0,0,0\n",
                encoding="utf-8",
            )

            stats = prepare(source, airports, root / "out.jsonl", root / "out.csv")

            self.assertEqual(stats["ambiguous_airport_records"], 1)
            self.assertEqual(stats["aggregated_groups"], 0)

    def test_dot_airline_id_is_part_of_the_group_identity(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            airports = root / "airports.jsonl"
            airports.write_text(
                '{"_id": 1, "iata": "AAA"}\n{"_id": 2, "iata": "BBB"}\n',
                encoding="utf-8",
            )
            source = root / "bts.csv"
            source.write_text(
                "FlightDate,Reporting_Airline,DOT_ID_Reporting_Airline,Origin,Dest,DepDelay,ArrDelay,Cancelled,Diverted\n"
                "2014-06-01,XX,123,AAA,BBB,0,0,0,0\n"
                "2014-06-01,XX,456,AAA,BBB,0,0,0,0\n",
                encoding="utf-8",
            )

            prepare(source, airports, root / "out.jsonl", root / "out.csv")
            records = [
                json.loads(line)
                for line in (root / "out.jsonl").read_text(encoding="utf-8").splitlines()
            ]

            self.assertEqual(len(records), 2)
            self.assertEqual({record["dot_airline_id"] for record in records}, {123, 456})
            self.assertEqual(len({record["_id"] for record in records}), 2)

    def test_accepts_bts_export_column_names_and_timestamp_dates(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            airports = root / "airports.jsonl"
            airports.write_text(
                '{"_id": 1, "iata": "AAA"}\n{"_id": 2, "iata": "BBB"}\n',
                encoding="utf-8",
            )
            source = root / "bts.csv"
            source.write_text(
                "FL_DATE,OP_UNIQUE_CARRIER,OP_CARRIER_AIRLINE_ID,ORIGIN,DEST,DEP_DELAY,ARR_DELAY,CANCELLED,DIVERTED\n"
                "6/1/2014 12:00:00 AM,AA,19805,AAA,BBB,-11,4,0,0\n",
                encoding="utf-8",
            )

            stats = prepare(source, airports, root / "out.jsonl", root / "out.csv")
            record = json.loads((root / "out.jsonl").read_text(encoding="utf-8").strip())

            self.assertEqual(stats["matched_bts_records"], 1)
            self.assertEqual(record["flight_date"], "2014-06-01")
            self.assertEqual(record["carrier_code"], "AA")
            self.assertEqual(record["dot_airline_id"], 19805)
            self.assertEqual(record["average_arrival_delay_min"], 4)

    def test_missing_required_columns_raise_a_clear_error(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            airports = root / "airports.jsonl"
            airports.write_text('{"_id": 1, "iata": "AAA"}\n', encoding="utf-8")
            source = root / "bts.csv"
            source.write_text("FlightDate,Origin,Dest\n", encoding="utf-8")

            with self.assertRaisesRegex(ValueError, "missing required columns"):
                prepare(source, airports, root / "out.jsonl", root / "out.csv")


if __name__ == "__main__":
    unittest.main()
