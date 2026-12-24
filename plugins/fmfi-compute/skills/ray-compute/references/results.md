# Find and publish results

Use the Ray submission ID for status and logs. A workload can also report the exact S3 object key or MLflow run ID. Use the identifier for each destination.

| What the user needs | Where to go |
|---|---|
| Job outcome, stdout, stderr | [Compute Hub → Ray Compute](https://hub.c.dai.fmph.uniba.sk/compute) or the bundled [Ray runner](jobs.md) |
| Files that the workload saved | [Compute Hub → Files](https://hub.c.dai.fmph.uniba.sk/files). See [S3 storage](storage.md) for access and commands. |
| An experiment that the workload already tracked | [MLflow](https://mlflow.c.dai.fmph.uniba.sk). Select its experiment and run. |
| Publish new MLflow metrics from a Ray job | See the bundled [MLflow workflow](mlflow.md) for access, a Ray result example, and the local publisher. |

Use the actual submission ID, object key, or run ID when available. Ask for the missing identifier or the intended destination if the output is ambiguous. For a job that already publishes to MLflow through an approved workload setup, reuse its reported run instead of creating a second one.
