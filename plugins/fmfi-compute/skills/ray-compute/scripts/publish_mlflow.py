"""Publish a reviewed Ray result from a local machine to FMFI MLflow."""

import argparse
import json
import os
from pathlib import Path
import re
import sys
import time

from fmfi_credentials import CredentialsError, FIELDS, load_settings

TRACKING_URI = "https://mlflow.c.dai.fmph.uniba.sk"
MARKER = "FMFI_RESULT_JSON="


class ResultError(Exception):
    """Report a safe error to the caller."""


def parse_result(path):
    try:
        job = json.loads(path.read_text())
        submission_id = job["submission_id"]
        logs = job["logs"]
        if not isinstance(submission_id, str) or not re.fullmatch(r"[a-zA-Z0-9_-]+", submission_id):
            raise ValueError
        matches = [line.removeprefix(MARKER) for line in logs.splitlines() if line.startswith(MARKER)]
        if len(matches) != 1:
            raise ResultError("Expected one FMFI_RESULT_JSON line in the Ray logs.")
        result = json.loads(matches[0])
    except (OSError, KeyError, TypeError, ValueError, AttributeError):
        raise ResultError("Read a JSON response from the Ray runner's logs command.") from None

    if not isinstance(result, dict) or result.keys() - {"metrics", "params"}:
        raise ResultError("Report only metrics and params in FMFI_RESULT_JSON.")
    metrics = result.get("metrics", {})
    params = result.get("params", {})
    if not isinstance(metrics, dict) or not isinstance(params, dict) or not (metrics or params):
        raise ResultError("Report at least one metric or parameter.")
    if any(
        type(value) not in (int, float) or not -sys.float_info.max <= value <= sys.float_info.max
        for value in metrics.values()
    ):
        raise ResultError("Report only finite numeric values as metrics.")
    if any(type(value) not in (str, int, float, bool) for value in params.values()):
        raise ResultError("Report only strings, numbers, or booleans as parameters.")
    if any(
        isinstance(value, float) and not -sys.float_info.max <= value <= sys.float_info.max
        for value in params.values()
    ):
        raise ResultError("Report only finite numbers as parameters.")
    return {"submission_id": submission_id, "metrics": metrics, "params": params}


def mlflow_client():
    credentials = load_settings("mlflow")
    if not all(credentials):
        raise ResultError("Save the MLflow username and access token with fmfi_credentials.py mlflow.")
    os.environ.pop("MLFLOW_TRACKING_TOKEN", None)
    os.environ.update(zip(FIELDS["mlflow"], credentials))
    os.environ["MLFLOW_SUPPRESS_PRINTING_URL_TO_STDOUT"] = "true"
    try:
        from mlflow import MlflowClient
    except ImportError:
        raise ResultError(f"Cannot load the MLflow SDK. Check mlflow-skinny==3.17.1 in {sys.executable}.") from None

    return MlflowClient(tracking_uri=TRACKING_URI)


def publish(args, summary):
    client = mlflow_client()
    result = {"experiment": args.experiment, "submission_id": summary["submission_id"]}
    try:
        experiment = client.get_experiment_by_name(args.experiment)
        if experiment is None or experiment.lifecycle_stage != "active":
            raise ResultError("Choose an existing active experiment you can edit in MLflow.")
        run = client.create_run(
            experiment.experiment_id,
            run_name=args.run_name or summary["submission_id"],
            tags={"ray.submission_id": summary["submission_id"]},
        )
    except ResultError:
        raise
    except Exception:
        raise ResultError(
            "MLflow did not confirm run creation. Check your token and experiment permissions. "
            "Check the experiment for the Ray submission ID before retrying."
        ) from None

    run_id = run.info.run_id
    result.update({
        "run_id": run_id,
        "run_url": f"{TRACKING_URI}/#/experiments/{experiment.experiment_id}/runs/{run_id}",
    })
    try:
        from mlflow.entities import Metric, Param
        timestamp = int(time.time() * 1000)
        client.log_batch(
            run_id,
            metrics=[Metric(key, value, timestamp, 0) for key, value in summary["metrics"].items()],
            params=[Param(key, str(value)) for key, value in summary["params"].items()],
            synchronous=True,
        )
    except Exception:
        result["error"] = "MLflow did not confirm the metrics and parameters. Check this run before retrying."
        try:
            client.set_terminated(run_id, "FAILED")
        except Exception:
            pass
        return result

    if args.log_summary:
        try:
            client.log_dict(run_id, summary, "ray-summary.json")
            result["artifact"] = "ray-summary.json"
        except Exception:
            result["warning"] = "The metrics and parameters were logged. MLflow did not confirm the summary artifact."
    try:
        client.set_terminated(run_id)
    except Exception:
        result["error"] = "The metrics and parameters were logged. MLflow did not confirm the final run status."
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--logs", type=Path, required=True, help="JSON response from ray_jobs.py logs")
    parser.add_argument("--experiment", required=True, help="Name of an existing MLflow experiment")
    parser.add_argument("--run-name")
    parser.add_argument("--log-summary", action="store_true", help="Also log ray-summary.json as an artifact")
    parser.add_argument("--preview", action="store_true", help="Show the data without contacting MLflow")
    args = parser.parse_args()
    try:
        summary = parse_result(args.logs)
        if args.preview:
            result = {
                "tracking_uri": TRACKING_URI,
                "experiment": args.experiment,
                "run_name": args.run_name or summary["submission_id"],
                "log_summary": args.log_summary,
                **summary,
            }
        else:
            result = publish(args, summary)
    except (ResultError, CredentialsError) as error:
        print(json.dumps({"error": str(error)}), file=sys.stderr)
        return 1
    print(json.dumps(result, allow_nan=False))
    return int("error" in result)


if __name__ == "__main__":
    sys.exit(main())
