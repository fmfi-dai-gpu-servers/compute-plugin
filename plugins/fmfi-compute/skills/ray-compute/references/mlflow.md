# Track Ray results in MLflow

Use [FMFI MLflow](https://mlflow.c.dai.fmph.uniba.sk) to compare metrics and parameters across runs. Keep the Ray submission ID with the run. The local publisher adds it as the `ray.submission_id` tag.

## Get access

1. Open [MLflow](https://mlflow.c.dai.fmph.uniba.sk) and sign in through the platform SSO.
2. Open the experiment that will receive the run. Ask the platform admin for read and edit access if you cannot see or write to the experiment.
3. Open [MLflow permissions](https://mlflow.c.dai.fmph.uniba.sk/oidc/permissions).
4. Select **Generate Access Token**. Ask the platform admin about API access if this control is unavailable.
5. Keep the token in the private terminal that runs the publisher.

Set the username to your MLflow account name. Use the MLflow access token as the password. In Bash or Zsh, read the token without echoing it.

```sh
export MLFLOW_TRACKING_USERNAME='your-mlflow-username'
printf 'MLflow access token: '
read -rs MLFLOW_TRACKING_PASSWORD
printf '\n'
export MLFLOW_TRACKING_PASSWORD
```

Use a fresh terminal for the publisher if your shell already uses `MLFLOW_TRACKING_TOKEN` for another server. The helper connects to `https://mlflow.c.dai.fmph.uniba.sk`. The two authentication variables belong in the local process environment. Keep them out of the Ray working directory, job arguments, and runtime environment. Ray job metadata can expose runtime environment values to API readers.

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

Check that the job succeeded. In the terminal with the Compute Hub exports, save the runner's log response to a private temporary file.

```sh
uv run --no-project "$RUNNER" status "$JOB_ID"
LOG_JSON=$(mktemp)
uv run --no-project "$RUNNER" logs "$JOB_ID" > "$LOG_JSON"
```

Preview the data and target. This command uses local Python and makes zero requests.

```sh
python3.11 "$PUBLISHER" --logs "$LOG_JSON" --experiment "$EXPERIMENT" --preview
```

If the user asks the assistant to publish, show the experiment and the exact metrics and parameters first. Get approval for the MLflow write. Then use the terminal with the MLflow credentials.

```sh
uv run --no-project "$PUBLISHER" --logs "$LOG_JSON" --experiment "$EXPERIMENT"
```

Add `--run-name NAME` to both commands to set a custom run name. Add `--log-summary` to both commands to also store the reviewed data as `ray-summary.json`. The publisher gives the run ID and direct run URL. If artifact storage rejects the summary, use the same URL to find the metrics and parameters.

If the job log tail lacks the result line, find it in **Ray Compute → Jobs** and copy only the actual result into a private JSON file with `submission_id` and `logs` fields. If the workload produced no structured result, use verified values from its output or add the summary to a subsequent run. When MLflow cannot confirm a write, check the experiment for the Ray submission ID before retrying.
