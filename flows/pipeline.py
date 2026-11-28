"""End-to-end pipeline: extract -> load -> dbt build (transform + 100 tests) -> insights.

If any dbt test fails the flow fails, so bad data never reaches the dashboard.

Run once:           python flows/pipeline.py
Skip the download:  python flows/pipeline.py --no-extract
Weekly schedule:    python flows/pipeline.py --serve      (Mondays 03:00, Prefect's scheduler)
"""
import argparse
import subprocess
import sys
from pathlib import Path

from prefect import flow, get_run_logger, task

ROOT = Path(__file__).resolve().parents[1]
PY = sys.executable
DBT = [PY, "-m", "dbt.cli.main"]
DBT_ARGS = ["--project-dir", "dbt_cricket", "--profiles-dir", "dbt_cricket"]
INSIGHTS = sorted((ROOT / "analysis").glob("insight_*.py"))


def run(cmd: list[str]) -> None:
    log = get_run_logger()
    log.info("$ %s", " ".join(str(c) for c in cmd))
    result = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace")
    tail = "\n".join((result.stdout + result.stderr).strip().splitlines()[-15:])
    if result.returncode != 0:
        log.error(tail)
        raise RuntimeError(f"{cmd[1] if len(cmd) > 1 else cmd[0]} failed with exit code {result.returncode}")
    log.info(tail)


@task(retries=2, retry_delay_seconds=60)
def extract() -> None:
    """Download new or revised Cricsheet files (network: retried)."""
    run([PY, "extract/download.py"])


@task
def load() -> None:
    """Parse every match file into raw.* tables in DuckDB."""
    run([PY, "load/load_duckdb.py"])


@task
def transform_and_test() -> None:
    """dbt deps + build: staging, intermediate and marts, with every test."""
    run(DBT + ["deps"] + DBT_ARGS)
    run(DBT + ["build"] + DBT_ARGS)


@task
def insights() -> None:
    """Regenerate every insight write-up and chart in docs/insights/."""
    for script in INSIGHTS:
        run([PY, str(script.relative_to(ROOT))])


@flow(name="psl-vs-t20i", log_prints=True)
def pipeline(do_extract: bool = True, do_insights: bool = True) -> None:
    if do_extract:
        extract()
    load()
    transform_and_test()          # tests fail -> flow fails -> dashboard keeps the last good data
    if do_insights:
        insights()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-extract", action="store_true", help="use the files already in data/raw")
    ap.add_argument("--no-insights", action="store_true")
    ap.add_argument("--serve", action="store_true", help="run weekly on a schedule (Mondays 03:00)")
    a = ap.parse_args()
    if a.serve:
        pipeline.serve(name="weekly", cron="0 3 * * 1",
                       parameters={"do_extract": True, "do_insights": not a.no_insights})
    else:
        pipeline(do_extract=not a.no_extract, do_insights=not a.no_insights)
