# Prepare and run a job

Resolve the absolute path to `scripts/ray_jobs.py` from the installed skill location. In these examples, `$RUNNER` is that path. Run from the user's workload project root. Use a private temporary file, outside the project, for `$PLAN`.

Preparation needs local Python 3.11 and the personal cluster address. Use the [local credential helper](credentials.md) to save the address and token. Preparation makes zero Ray requests and only uses the address.

```sh
python3.11 "$RUNNER" prepare --entrypoint 'python train.py' \
  --file train.py --file config/train.json > "$PLAN"
```

Include one `--file` per necessary source or configuration file. Preserve relative paths. For a command that needs no project files, omit `--file`. Review the JSON plan with the user, including the target, command, files, dependencies, resources, and ID. Show each file name. File hashes bind the approval to the reviewed contents.

For MLflow metrics, follow the [MLflow guide](mlflow.md) to add a short result line to the driver before the upload review. Use the local publisher after the job succeeds. For durable files, see [S3 storage](storage.md).

Use `--pip PACKAGE` or `--pip PACKAGE==VERSION` once per compatible extra dependency. Use `--cpus` or `--gpus` for driver reservations. Keep GPU packages in the worker image. Keep tool credentials out of the entrypoint and the upload list.

After explicit approval, pass the recorded `approval` value as `$APPROVAL`. Use the pinned Ray SDK through the runner's inline `uv` metadata.

```sh
uv run --no-project "$RUNNER" submit --plan "$PLAN" --approval "$APPROVAL"
```

The runner stages only the reviewed files and validates their contents again. A successful response gives the submission ID and cluster URL. It does not wait for the job.

On request, use the original cluster address and query the submission ID.

```sh
uv run --no-project "$RUNNER" status "$JOB_ID"
uv run --no-project "$RUNNER" logs "$JOB_ID"
```

The runner returns a bounded tail of the job logs. Use the Jobs section in [Compute Hub](https://hub.c.dai.fmph.uniba.sk/compute) for a longer view. For an unavailable cluster, check readiness or whether the cluster expired. For a pending job, check quota and resource requests. For a failed job, inspect its logs before suggesting a change.
