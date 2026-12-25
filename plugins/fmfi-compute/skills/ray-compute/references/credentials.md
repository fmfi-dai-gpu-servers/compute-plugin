# Save credentials once

The local tools share `~/.config/fmfi-compute/credentials.env` on Linux and macOS. If `XDG_CONFIG_HOME` names an absolute path, they use its `fmfi-compute` subdirectory. Setup creates the file with mode `0600`. It stores Ray, MLflow, and S3 settings as plain text in the local user configuration directory.

Resolve `fmfi_credentials.py` from the installed skill's `scripts/` directory. When helping a user, provide the full path in the command. The user runs setup in a private interactive terminal. The token prompt hides the value as they type or paste it. Avoid opening the credential file, asking for values in chat, or passing token values as command arguments.

Use the selected Python 3.11 or newer as `FMFI_PYTHON`, or substitute its executable directly in the commands below. The helper needs only the Python standard library.

## Ray

1. Open a Ready personal cluster in [Compute Hub → Ray Compute](https://hub.c.dai.fmph.uniba.sk/compute).
2. Use the **Access Token** and **Cluster address** fields in the token panel.
3. Run this command with the actual helper path.

```sh
"$FMFI_PYTHON" /path/to/skills/ray-compute/scripts/fmfi_credentials.py ray
```

Paste the cluster address at the first prompt and the access token at the hidden prompt. When the token expires, select **Renew now** in Compute Hub and run the same command. Press Enter to keep the saved address. The next Ray operation reads the new token directly.

## MLflow

Open [MLflow permissions](https://mlflow.c.dai.fmph.uniba.sk/oidc/permissions) and generate an access token. Use the username for your MLflow account. Run this command with the actual helper path.

```sh
"$FMFI_PYTHON" /path/to/skills/ray-compute/scripts/fmfi_credentials.py mlflow
```

Press Enter at the username prompt to keep the saved username when you renew the token. Use the [MLflow guide](mlflow.md) to choose an experiment and publish a reviewed result.

## S3

Open [Compute Hub → Files](https://hub.c.dai.fmph.uniba.sk/files). Read the bucket, region, access key, and secret key in **S3 Credentials**.

```sh
"$FMFI_PYTHON" /path/to/skills/ray-compute/scripts/fmfi_credentials.py s3
```

Paste the bucket and region at their prompts. Paste each key at its hidden prompt. See the [S3 storage guide](storage.md) for a local client example that uses these settings.

## Check setup

```sh
"$FMFI_PYTHON" /path/to/skills/ray-compute/scripts/fmfi_credentials.py status
```

Status reports whether each service has its required settings. Platform authorization is checked on the service request. Each tool reads its settings on each invocation, including within an existing assistant session. A complete set of shell variables for a service takes precedence over its saved settings. For the saved setup, use a session without those previous exports. Renewing one service preserves the other services' settings.
