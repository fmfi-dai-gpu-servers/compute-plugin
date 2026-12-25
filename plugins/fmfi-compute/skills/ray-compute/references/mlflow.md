# Track Ray results in MLflow

Use [FMFI MLflow](https://mlflow.c.dai.fmph.uniba.sk) to compare metrics and parameters across runs. Keep the Ray submission ID with the run. The local publisher adds it as the `ray.submission_id` tag.

## Get access

1. Open [MLflow](https://mlflow.c.dai.fmph.uniba.sk) and sign in through the platform SSO.
2. Open the experiment that will receive the run. Ask the platform admin for read and edit access if you cannot see or write to the experiment.
3. Open [MLflow permissions](https://mlflow.c.dai.fmph.uniba.sk/oidc/permissions).
4. Select **Generate Access Token**. Ask the platform admin about API access if this control is unavailable.
5. Save the username and access token with the [local credential helper](credentials.md).

The publisher reads the saved credentials when it connects to FMFI MLflow. The token stays in the local publisher process during use. Keep it out of the Ray working directory, job arguments, and runtime environment. Ray job metadata can expose runtime environment values to API readers.

## Emit a small result from Ray

At the end of the driver, print one compact line with the final metrics and parameters. Replace the sample values with real outputs from the workload. Include fields that are suitable for both Ray logs and the target experiment.

```python
import json

summary = {
    "metrics": {"validation_accuracy": 0.91},
    "params": {"model": "baseline", "epochs": 3},
}
print("FMFI_RESULT_JSON=" + json.dumps(summary, allow_nan=False), flush=True)
```

Use finite numeric metrics and scalar parameters. Keep the line short so it fits in the runner's log tail. Store large files such as checkpoints in S3 through the workload's existing storage setup. See [S3 storage](storage.md).

## Preview and publish locally

Resolve `ray_jobs.py` and `publish_mlflow.py` under the installed skill's `scripts/` directory. Set `RUNNER` and `PUBLISHER` to their absolute paths. Set `JOB_ID` to the Ray submission ID and `EXPERIMENT` to the exact name of an existing writable experiment.

Check that the job succeeded. With [Ray setup and its SDK check](jobs.md) complete, save the runner's log response to a private temporary file.

```sh
"$FMFI_PYTHON" "$RUNNER" status "$JOB_ID"
LOG_JSON=$(mktemp)
"$FMFI_PYTHON" "$RUNNER" logs "$JOB_ID" > "$LOG_JSON"
```

Preview the data and target. This command uses local Python and makes zero requests.

```sh
"$FMFI_PYTHON" "$PUBLISHER" --logs "$LOG_JSON" --experiment "$EXPERIMENT" --preview
```

Publishing requires `mlflow-skinny==3.17.1` in the selected Python environment. Run `"$FMFI_PYTHON" "$CHECK" mlflow`, where `CHECK` is the absolute path to the skill's `scripts/check_requirements.py`. If the user asks the assistant to publish, show the experiment and the exact metrics and parameters first. Get approval for the MLflow write. Then run the publisher with the saved credentials.

```sh
"$FMFI_PYTHON" "$PUBLISHER" --logs "$LOG_JSON" --experiment "$EXPERIMENT"
```

Add `--run-name NAME` to both commands to set a custom run name. Add `--log-summary` to both commands to also store the reviewed data as `ray-summary.json`. The publisher gives the run ID and direct run URL. If artifact storage rejects the summary, use the same URL to find the metrics and parameters.

If the job log tail lacks the result line, find it in **Ray Compute → Jobs** and copy only the actual result into a private JSON file with `submission_id` and `logs` fields. If the workload produced no structured result, use verified values from its output or add the summary to a subsequent run. When MLflow cannot confirm a write, check the experiment for the Ray submission ID before retrying.
