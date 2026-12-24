# Find results

A Ray submission ID identifies a job and its logs. It does not identify an S3 object or an MLflow run. Use the destination recorded by the workload or the ID printed in its logs.

## Files in S3

Open [Compute Hub → Files](https://hub.c.dai.fmph.uniba.sk/files). Find the object key in the user's `datasets-<username>` bucket and select **Download**. For future runs, configure the workload to write results to a known prefix, such as `results/<run-name>/`. Use the S3 examples and credential controls on that page.

A file that the job only writes to Ray's local disk does not appear in Files. Write it to S3 while the job runs if you need to keep it. Use the project's existing approved method to supply storage credentials to the remote worker.

## Experiments in MLflow

Open [MLflow](https://mlflow.c.dai.fmph.uniba.sk) and sign in. Open the experiment and select the run by ID or name. Metrics and parameters appear after the workload logs them. Check your experiment permission if a known run is unavailable.

If the workload needs new experiment tracking, configure its MLflow tracking URI and experiment. Log the run ID for later lookup. Follow the platform's [MLflow access guide](https://github.com/fmfi-dai-gpu-servers/compute-wiki/blob/main/user-guide.md#mlflow--experiment-tracking) for permissions and access tokens. Use S3 for result files when the workload cannot store MLflow artifacts. The Ray token does not supply S3 or MLflow credentials.
