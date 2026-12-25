# Store and retrieve files

Use [Compute Hub → Files](https://hub.c.dai.fmph.uniba.sk/files) to open the user's `datasets-<username>` bucket. A file written to Ray's local disk only lasts as long as that storage is available. To keep it, use the workload's existing S3 integration to write the object before the job ends.

## Use the file browser

1. Sign in to Compute Hub and select **Files**.
2. Select **Upload** to place a local input or result in the bucket.
3. Find the object by its key and select **Download** to retrieve it.
4. Save the exact bucket and key with the Ray submission ID when the workload reports a result.

For future runs, choose a prefix such as `results/<run-name>/`. Pass the input or output key to the workload in its ordinary non-secret configuration.

## Use an S3 client from your machine

The platform's S3 endpoint is `https://storage.c.dai.fmph.uniba.sk`. Save the bucket, region, access key, and secret key with [S3 credential setup](credentials.md#s3). Use the region displayed in Compute Hub.

Set `FMFI_SCRIPTS` to the absolute path of the installed skill's `scripts/` directory, where `fmfi_credentials.py` lives. This local example uses the saved settings to list up to ten objects.

The example requires `boto3` in the selected Python environment. Run `"$FMFI_PYTHON" "$FMFI_SCRIPTS/check_requirements.py" s3` before running it.

```sh
"$FMFI_PYTHON" - "$FMFI_SCRIPTS" <<'PY'
import sys
import boto3

sys.path.insert(0, sys.argv[1])
from fmfi_credentials import load_settings

bucket, region, access_key, secret_key = load_settings("s3")
if not all((bucket, region, access_key, secret_key)):
    raise SystemExit("Run fmfi_credentials.py s3 in your private terminal.")
s3 = boto3.client(
    "s3",
    endpoint_url="https://storage.c.dai.fmph.uniba.sk",
    region_name=region,
    aws_access_key_id=access_key,
    aws_secret_access_key=secret_key,
)
for obj in s3.list_objects_v2(Bucket=bucket, MaxKeys=10).get("Contents", []):
    print(obj["Key"])
PY
```

Use `s3.download_file(bucket, object_key, local_path)` to download a known object, or `s3.upload_file(local_path, bucket, object_key)` to upload a local file. Confirm the paths and key before a transfer.

If a workload needs S3 credentials on a worker, use its existing platform-approved credential setup. The plugin's submit command takes source files and runtime settings. Use the file browser or a local client for uploads and downloads that do not need to run in Ray.
