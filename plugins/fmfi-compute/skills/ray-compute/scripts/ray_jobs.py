# /// script
# requires-python = "==3.11.*"
# dependencies = ["ray[default]==2.59.0"]
# ///
"""Prepare, submit, and inspect jobs on an FMFI personal Ray cluster."""

import argparse
import hashlib
import json
import logging
import math
import os
from pathlib import Path
import re
import shutil
import signal
import sys
import tempfile
from uuid import uuid4

from fmfi_credentials import CredentialsError, PERSONAL_ADDRESS, load_settings

JOB_ID = re.compile(r"[a-zA-Z0-9_-]+")
PACKAGE = re.compile(r"([a-zA-Z0-9][a-zA-Z0-9_.-]*)(?:==[a-zA-Z0-9_.+-]+)?")
PRIVATE_NAMES = {
    ".aws", ".azure", ".codex", ".claude", ".docker", ".git", ".gitignore",
    ".gnupg", ".kube", ".netrc", ".npmrc", ".pypirc", ".rayignore", ".ssh",
    ".venv", "__pycache__", "credentials", "credentials.env", "credentials.json", "secrets",
    "venv",
}
PRIVATE_SUFFIXES = {".crt", ".key", ".p12", ".pem", ".pfx", ".ppk"}


class InputError(Exception):
    """Report a safe error to the caller."""


class RequestDeadline(Exception):
    """Stop a stalled client operation."""


def connection_settings(*, require_token=True):
    address, token = load_settings("ray")
    if not PERSONAL_ADDRESS.fullmatch(address):
        raise InputError("Save the personal cluster address from Compute Hub with fmfi_credentials.py ray.")
    if require_token and (not token or any(char.isspace() for char in token)):
        raise InputError("Save a current Ray token from Compute Hub with fmfi_credentials.py ray.")
    return address.rstrip("/"), token


def upload_file(root, name):
    relative = Path(name)
    if relative.is_absolute() or not relative.parts or ".." in relative.parts:
        raise InputError("Use file paths relative to the project root.")
    path = root
    for part in relative.parts:
        lower = part.lower()
        if (
            lower in PRIVATE_NAMES
            or lower.startswith((".env", "id_rsa", "id_ed25519"))
            or Path(lower).suffix in PRIVATE_SUFFIXES
        ):
            raise InputError("The upload list includes an excluded path.")
        path /= part
        if path.is_symlink():
            raise InputError("The upload list includes a symbolic link.")
    if not path.is_file():
        raise InputError("Each upload path must name an existing regular file.")
    return path


def file_digest(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def approval_id(plan):
    data = json.dumps(plan, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(data.encode()).hexdigest()


def prepare(args):
    address, _ = connection_settings(require_token=False)
    if not args.entrypoint.strip():
        raise InputError("Supply the command to run on Ray.")
    for package in args.pip:
        match = PACKAGE.fullmatch(package)
        if not match:
            raise InputError("Use a package name or a package name with an exact version.")
        name = re.sub(r"[-_.]+", "-", match[1]).lower()
        if name.startswith(("torch", "cuda", "cupy", "nvidia-", "triton")):
            raise InputError("Select a Compute Hub worker image for the GPU stack.")
    for value in (args.cpus, args.gpus):
        if value is not None and (not math.isfinite(value) or value < 0):
            raise InputError("Ray entrypoint resources must be finite and nonnegative.")

    root = Path.cwd()
    files = {}
    for name in args.file:
        path = upload_file(root, name)
        files[path.relative_to(root).as_posix()] = file_digest(path)
    plan = {
        "address": address,
        "submission_id": f"fmfi-{uuid4().hex}",
        "entrypoint": args.entrypoint,
        "files": files,
        "pip": args.pip,
        "cpus": args.cpus,
        "gpus": args.gpus,
    }
    return {"approval": approval_id(plan), "plan": plan}


def read_plan(path, approval):
    try:
        envelope = json.loads(path.read_text())
        plan = envelope["plan"]
        if envelope["approval"] == approval == approval_id(plan):
            return plan
    except (OSError, KeyError, TypeError, ValueError):
        pass
    raise InputError("Prepare the job again and approve the new plan.")


def new_client(address, token):
    # The SDK reads its environment before it uses the explicit address.
    os.environ["RAY_ADDRESS"] = address
    os.environ.pop("RAY_API_SERVER_ADDRESS", None)
    os.environ.pop("RAY_OVERRIDE_RUNTIME_ENV_DEFAULT_EXCLUDES", None)
    os.environ["RAY_RUNTIME_ENV_IGNORE_GITIGNORE"] = "1"
    try:
        from ray.job_submission import JobSubmissionClient
    except ImportError:
        raise InputError("Use uv run with the runner's pinned Ray SDK dependency.") from None

    logging.getLogger("ray.dashboard.modules.dashboard_sdk").setLevel(logging.CRITICAL)
    return JobSubmissionClient(
        address=address, headers={"Authorization": f"Bearer {token}"}, verify=True
    )


def submit(args):
    plan = read_plan(args.plan, args.approval)
    address, token = connection_settings()
    if plan["address"] != address:
        raise InputError("The cluster address changed. Prepare the job again.")
    with tempfile.TemporaryDirectory(prefix="fmfi-ray-") as directory:
        stage = Path(directory)
        for name, digest in plan["files"].items():
            source = upload_file(Path.cwd(), name)
            destination = stage / name
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, destination)
            if file_digest(destination) != digest:
                raise InputError("An approved file changed. Prepare the job again.")

        runtime_env = {}
        if plan["files"]:
            runtime_env["working_dir"] = directory
        if plan["pip"]:
            runtime_env["pip"] = plan["pip"]

        client = new_client(plan["address"], token)
        try:
            job_id = client.submit_job(
                entrypoint=plan["entrypoint"],
                submission_id=plan["submission_id"],
                runtime_env=runtime_env,
                entrypoint_num_cpus=plan["cpus"],
                entrypoint_num_gpus=plan["gpus"],
            )
        except Exception as error:
            if response_status(error) in {401, 403} or type(error).__name__ == "AuthenticationError":
                raise request_error(error) from None
            raise InputError(
                f"Ray did not confirm submission {plan['submission_id']}. "
                "Check its status before submitting again."
            ) from None
    return {"submission_id": job_id, "address": plan["address"]}


def inspect_job(args):
    if not JOB_ID.fullmatch(args.job_id):
        raise InputError("Supply a valid Ray submission ID.")
    address, token = connection_settings()
    client = new_client(address, token)
    result = {"submission_id": args.job_id, "address": address}
    if args.action == "status":
        result["status"] = client.get_job_status(args.job_id)
    else:
        logs = client.get_job_logs(args.job_id).replace(token, "[redacted]")
        result["logs"] = "\n".join(logs.splitlines()[-100:])[-16000:]
    return result


def response_status(error):
    response = getattr(error, "response", None)
    if response is not None:
        return response.status_code
    # The SDK uses RuntimeError for some non-success responses.
    match = re.match(r"Request failed with status code (\d{3}):", str(error))
    if match:
        return int(match[1])


def request_error(error):
    status = response_status(error)
    if status == 403:
        return InputError("Ray denied access. Check your account and personal cluster in Compute Hub.")
    if status == 401 or type(error).__name__ == "AuthenticationError":
        return InputError("Ray rejected the credentials. Renew your token in Compute Hub and run fmfi_credentials.py ray.")
    if status == 404:
        return InputError("Ray could not find the cluster or job. Check the cluster and submission ID.")
    if isinstance(error, RequestDeadline):
        return InputError("Ray did not respond in time. Check cluster readiness in Compute Hub.")
    return InputError("Ray is unavailable. Check cluster readiness and access in Compute Hub.")


def deadline(_signum, _frame):
    raise RequestDeadline()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    command = commands.add_parser("prepare")
    command.add_argument("--entrypoint", required=True)
    command.add_argument("--file", action="append", default=[])
    command.add_argument("--pip", action="append", default=[])
    command.add_argument("--cpus", type=float)
    command.add_argument("--gpus", type=float)
    command = commands.add_parser("submit")
    command.add_argument("--plan", type=Path, required=True)
    command.add_argument("--approval", required=True)
    for action in ("status", "logs"):
        commands.add_parser(action).add_argument("job_id")

    args = parser.parse_args(argv)
    use_alarm = args.action != "prepare" and hasattr(signal, "SIGALRM")
    if use_alarm:
        signal.signal(signal.SIGALRM, deadline)
        signal.alarm(120 if args.action == "submit" else 20)
    try:
        if args.action == "prepare":
            result = prepare(args)
        elif args.action == "submit":
            result = submit(args)
        else:
            result = inspect_job(args)
    except (InputError, CredentialsError) as error:
        print(json.dumps({"error": str(error)}), file=sys.stderr)
        return 1
    except OSError as error:
        message = (
            "Cannot read the project files. Check the upload list."
            if args.action == "prepare"
            else str(request_error(error))
        )
        print(json.dumps({"error": message}), file=sys.stderr)
        return 1
    except Exception as error:
        print(json.dumps({"error": str(request_error(error))}), file=sys.stderr)
        return 1
    finally:
        if use_alarm:
            signal.alarm(0)

    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
