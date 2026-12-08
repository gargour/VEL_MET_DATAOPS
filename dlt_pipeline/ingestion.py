"""Initial ingestion entrypoint; expanded implementation follows the audit."""
import dlt
import requests


@dlt.resource(name="stations_gbfs", write_disposition="append")
def get_gbfs_stations():
    response = requests.get(
        "https://gbfs.capitalbikeshare.com/gbfs/en/station_status.json", timeout=(5, 30)
    )
    response.raise_for_status()
    payload = response.json()
    if not isinstance(payload, dict):
        raise ValueError("GBFS response must be a JSON object")
    yield from payload.get("data", {}).get("stations", [])


@dlt.resource(name="meteo_open_meteo", write_disposition="append")
def get_open_meteo():
    response = requests.get(
        "https://api.open-meteo.com/v1/forecast?latitude=38.8951&longitude=-77.0364&current=temperature_2m,precipitation,weather_code",
        timeout=(5, 30),
    )
    response.raise_for_status()
    payload = response.json()
    current = payload.get("current") if isinstance(payload, dict) else None
    if not isinstance(current, dict):
        raise ValueError("Open-Meteo response is missing current observations")
    yield current


@dlt.source
def velos_meteo_source():
    return [get_gbfs_stations(), get_open_meteo()]


if __name__ == "__main__":
    import os

    db_path = os.getenv("DUCKDB_PATH", "velos_meteo_pipeline.duckdb")
    pipeline = dlt.pipeline(
        pipeline_name="velos_meteo_pipeline", destination="duckdb",
        dataset_name="raw_data", credentials=db_path,
    )
    print(pipeline.run(velos_meteo_source()))
