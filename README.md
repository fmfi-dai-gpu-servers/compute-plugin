# FMFI Compute plugin

Set up a personal Ray cluster in Compute Hub, submit a local workload with your approval, and check its job status or logs. The plugin also helps you find the files and experiments your workload saves.

The assistant can link to the relevant Compute Hub walkthrough or example as you work. Sign in to browse the [Compute Hub guides](https://hub.c.dai.fmph.uniba.sk/guides) and [examples](https://hub.c.dai.fmph.uniba.sk/examples).

## Install

Use a current Codex CLI or Claude Code client. The local tools run on Python 3.11 or newer on Linux and macOS. Set `FMFI_PYTHON` to the Python executable you want to use, including one in a virtual environment or managed by uv. The examples below use `FMFI_PYTHON=python3`.

| Operation | Additional local requirement |
| --- | --- |
| Credential setup and status, Ray job preparation, MLflow preview | Python standard library only |
| Ray submit, status, and logs | `ray[default]==2.59.0` |
| MLflow publishing | `mlflow-skinny==3.17.1` |
| Local S3 example | `boto3` |

Install any required SDK yourself in the selected Python environment using a package source you trust. The plugin checks installed packages locally and does not download Python or SDKs. SDK availability depends on the selected Python version and platform.

Set the marketplace source to the public GitHub repository. To test a local checkout, set it to the absolute path of the repository instead.

**Codex CLI**

```sh
codex plugin marketplace add "https://github.com/fmfi-dai-gpu-servers/compute-plugin.git"
codex plugin add fmfi-compute@fmfi-dai-compute
```

Start a new Codex session and ask it to use the FMFI Ray Compute skill.

**Claude Code**

```sh
claude plugin marketplace add "https://github.com/fmfi-dai-gpu-servers/compute-plugin.git"
claude plugin install fmfi-compute@fmfi-dai-compute
```

Start a new Claude Code session and use `/fmfi-compute:ray-compute`.

## Start a job

1. Ask the assistant to help you get a personal Ray cluster.
2. Sign in at [Compute Hub → Ray Compute](https://hub.c.dai.fmph.uniba.sk/compute) and provision the cluster.
3. Save the Compute Hub cluster address and access token using [credential setup](plugins/fmfi-compute/skills/ray-compute/references/credentials.md).
4. Open the assistant in your workload folder.
5. Ask the assistant to prepare your workload and review the command, settings, and upload list.
6. Approve the submission when the plan matches your intended run.
7. Save the submission ID. Ask the assistant for status or logs when needed.

The skill includes an [S3 guide](plugins/fmfi-compute/skills/ray-compute/references/storage.md) and an [MLflow guide](plugins/fmfi-compute/skills/ray-compute/references/mlflow.md). Ask it to help you publish a small Ray result to MLflow. The publisher sends the reviewed metrics from your local machine and keeps the MLflow token there.

In a checkout of this repository, run the setup commands you need in your own terminal. For an installed plugin, ask the assistant for the exact command using the installed path.

```sh
FMFI_PYTHON=python3
"$FMFI_PYTHON" plugins/fmfi-compute/skills/ray-compute/scripts/fmfi_credentials.py ray
"$FMFI_PYTHON" plugins/fmfi-compute/skills/ray-compute/scripts/fmfi_credentials.py mlflow
"$FMFI_PYTHON" plugins/fmfi-compute/skills/ray-compute/scripts/fmfi_credentials.py s3
```

Each setup command creates or updates the private local `credentials.env`. Run the same command when you need to replace a token.

## Update an installed copy

For Codex, refresh the marketplace and install the new version.

```sh
codex plugin marketplace upgrade fmfi-dai-compute
codex plugin add fmfi-compute@fmfi-dai-compute
```

For Claude Code, update from the checkout where you installed the plugin. Use `--scope local` if you installed it only for that checkout.

```sh
claude plugin marketplace update fmfi-dai-compute
claude plugin update fmfi-compute@fmfi-dai-compute
```

Start a new session to load the updated skill.

## Pin a release

Set `MARKETPLACE_SOURCE` to the public GitHub clone URL and `RELEASE_TAG` to a published tag. If the marketplace is already present, uninstall the plugin and remove the marketplace before adding the pinned source again.

```sh
codex plugin remove fmfi-compute@fmfi-dai-compute
codex plugin marketplace remove fmfi-dai-compute
codex plugin marketplace add "$MARKETPLACE_SOURCE" --ref "$RELEASE_TAG"
codex plugin add fmfi-compute@fmfi-dai-compute
```

```sh
claude plugin uninstall fmfi-compute@fmfi-dai-compute
claude plugin marketplace remove fmfi-dai-compute
claude plugin marketplace add "$MARKETPLACE_SOURCE#$RELEASE_TAG"
claude plugin install fmfi-compute@fmfi-dai-compute
```

## Verify a release

Run `python3 -m unittest discover -s tests` and `claude plugin validate .` from the repository root. Install from this Git repository in both clients.

Use a standard platform account and a personal cluster for the live check. Submit a small job in each client. Confirm that the first response gives the ID and that status and logs appear on request. Use the bundled MLflow workflow to publish a test metric to an existing writable experiment. Confirm that the returned run links to the metric and Ray submission ID. Verify result file retrieval in Compute Hub Files. Publish the release tag after these checks pass.
