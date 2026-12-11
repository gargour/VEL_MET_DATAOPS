import duckdb

from scripts.backfill import trip_volume_report


def test_trip_volume_report_counts_distinct_ids_per_layer(tmp_path):
    db_path = tmp_path / "volume.duckdb"
    escaped_path = str(db_path).replace("'", "''")
    with duckdb.connect(":memory:") as con:
        con.execute(f"attach '{escaped_path}' as vel_met")
        con.execute("create schema vel_met.raw_data")
        con.execute("create table vel_met.raw_data.capital_bikeshare_trips (ride_id varchar)")
        con.execute("insert into vel_met.raw_data.capital_bikeshare_trips values ('r1'), ('r1'), ('r2')")
        con.execute("create schema vel_met.main_staging")
        con.execute(
            "create view vel_met.main_staging.stg_trips "
            "as select ride_id from vel_met.raw_data.capital_bikeshare_trips"
        )
        con.execute("create schema vel_met.main_intermediate")
        con.execute(
            "create view vel_met.main_intermediate.int_trip_enriched "
            "as select ride_id from vel_met.main_staging.stg_trips"
        )

    result = trip_volume_report(str(db_path))

    assert result["raw"] == {"rows": 3, "distinct_ride_ids": 2, "duplicate_ride_ids": 1}
    assert result["staging"] == {"rows": 3, "distinct_ride_ids": 2, "duplicate_ride_ids": 1}
    assert result["intermediate"] == {"rows": 3, "distinct_ride_ids": 2, "duplicate_ride_ids": 1}
    assert result["mart"] == {"rows": 0, "distinct_ride_ids": 0, "duplicate_ride_ids": 0}
