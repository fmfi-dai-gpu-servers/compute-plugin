# Store and retrieve files

Use [Compute Hub → Files](https://hub.c.dai.fmph.uniba.sk/files) to open the user's `datasets-<username>` bucket. A file written to Ray's local disk only lasts as long as that storage is available. To keep it, use the workload's existing S3 integration to write the object before the job ends.

## Use the file browser

1. Sign in to Compute Hub and select **Files**.
2. Select **Upload** to place a local input or result in the bucket.
3. Find the object by its key and select **Download** to retrieve it.
4. Save the exact bucket and key with the Ray submission ID when the workload reports a result.

For future runs, choose a prefix such as `results/<run-name>/`. Pass the input or output key to the workload in its ordinary non-secret configuration.

## Use an S3 client from your machine

The platform's S3 endpoint is `https://storage.c.dai.fmph.uniba.sk`. Read the bucket, region, access key, and secret key in **Files → S3 Credentials**. Use the region displayed there. The credentials are separate from the Ray and MLflow tokens.

For an existing AWS CLI profile configured with those credentials, use:

```sh
aws --profile fmfi-compute --endpoint-url https://storage.c.dai.fmph.uniba.sk \
  s3 cp ./summary.json "s3://$BUCKET/results/$RUN_NAME/summary.json"

aws --profile fmfi-compute --endpoint-url https://storage.c.dai.fmph.uniba.sk \
  s3 cp "s3://$BUCKET/results/$RUN_NAME/summary.json" ./downloaded-summary.json
```

Set `BUCKET` and `RUN_NAME` before using these commands. Enter the keys in a private terminal when configuring the profile. Keep the profile and keys out of project files and Ray uploads.

If a workload needs S3 credentials on a worker, use its existing platform-approved credential setup. The plugin's submit command takes source files and runtime settings. Use the file browser or a local client for uploads and downloads that do not need to run in Ray.
