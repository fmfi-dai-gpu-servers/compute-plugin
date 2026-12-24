"""Store FMFI credentials for local tools without reading the workload's .env."""

import argparse
import fcntl
import getpass
import json
import os
from pathlib import Path
import re
import stat
import sys
import tempfile
import warnings

FIELDS = {
    "ray": ("RAY_ADDRESS", "RAY_AUTH_TOKEN"),
    "mlflow": ("MLFLOW_TRACKING_USERNAME", "MLFLOW_TRACKING_PASSWORD"),
    "s3": ("S3_BUCKET", "S3_REGION", "S3_ACCESS_KEY", "S3_SECRET_KEY"),
}
LABELS = {"ray": "Ray", "mlflow": "MLflow", "s3": "S3"}
PROMPTS = {
    "ray": ("Personal Ray cluster address", "Ray access token"),
    "mlflow": ("MLflow username", "MLflow access token"),
    "s3": ("S3 bucket", "S3 region", "S3 access key", "S3 secret key"),
}
PERSONAL_ADDRESS = re.compile(
    r"https://ray-[a-z0-9](?:[a-z0-9-]{0,38}[a-z0-9])?\.c\.dai\.fmph\.uniba\.sk/?"
)


class CredentialsError(Exception):
    """Report a credential setup problem without exposing a value."""


def credentials_path():
    root = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    if not root.is_absolute():
        root = Path.home() / ".config"
    return root / "fmfi-compute" / "credentials.env"


def read_credentials(path):
    if path.parent.is_symlink():
        raise CredentialsError("Use a regular directory for the FMFI Compute credential file.")
    try:
        descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except FileNotFoundError:
        return {}
    except OSError:
        raise CredentialsError("Cannot open the FMFI Compute credential file.") from None
    with os.fdopen(descriptor, encoding="utf-8") as file:
        metadata = os.fstat(file.fileno())
        if not stat.S_ISREG(metadata.st_mode) or metadata.st_uid != os.getuid():
            raise CredentialsError("Use a regular FMFI Compute credential file owned by you.")
        if metadata.st_mode & 0o077:
            raise CredentialsError("Set the FMFI Compute credential file permissions to 0600.")
        try:
            values = {}
            allowed = {key for fields in FIELDS.values() for key in fields}
            for line in file:
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                key, value = line.split("=", 1)
                if key not in allowed or key in values:
                    raise ValueError
                values[key] = json.loads(value) if value.startswith('"') else value
                if not isinstance(values[key], str):
                    raise ValueError
            return values
        except (OSError, ValueError):
            raise CredentialsError("Invalid FMFI Compute credential file. Check its KEY=value entries.") from None


def load_settings(service):
    keys = FIELDS[service]
    environment = tuple(os.environ.get(key, "") for key in keys)
    if all(environment):
        return environment
    saved = read_credentials(credentials_path())
    if all(saved.get(key) for key in keys):
        return tuple(saved[key] for key in keys)
    return environment


def save_settings(service, values, path):
    try:
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        metadata = path.parent.stat()
        if path.parent.is_symlink() or metadata.st_uid != os.getuid() or metadata.st_mode & 0o022:
            raise CredentialsError("Use an FMFI Compute config directory writable only by you.")
        lock = os.open(
            path.with_suffix(".lock"), os.O_CREAT | os.O_WRONLY | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600
        )
        with os.fdopen(lock, "w") as guard:
            fcntl.flock(guard, fcntl.LOCK_EX)
            saved = read_credentials(path)
            saved.update(zip(FIELDS[service], values, strict=True))
            with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as file:
                staged_path = Path(file.name)
                try:
                    file.write("# FMFI Compute local credentials. Edit with fmfi_credentials.py.\n")
                    for key, value in saved.items():
                        file.write(f"{key}={json.dumps(value)}\n")
                    file.close()
                    staged_path.replace(path)
                finally:
                    staged_path.unlink(missing_ok=True)
    except OSError:
        raise CredentialsError("Cannot save the FMFI Compute credential file.") from None


def setup(service, path):
    if not sys.stdin.isatty():
        raise CredentialsError("Run credential setup in your own interactive terminal.")
    existing = read_credentials(path)
    values = []
    with warnings.catch_warnings():
        warnings.simplefilter("error", getpass.GetPassWarning)
        for key, label in zip(FIELDS[service], PROMPTS[service]):
            hidden = key in {"RAY_AUTH_TOKEN", "MLFLOW_TRACKING_PASSWORD", "S3_ACCESS_KEY", "S3_SECRET_KEY"}
            previous = "" if key == FIELDS[service][-1] else existing.get(key, "")
            prompt = f"{label} (Enter to keep saved value): " if previous else f"{label}: "
            read = getpass.getpass if hidden else input
            value = read(prompt).strip() or previous
            if not value or any(char.isspace() for char in value):
                raise CredentialsError(f"Enter a valid {label.lower()} from the platform.")
            values.append(value)
    if service == "ray":
        if not PERSONAL_ADDRESS.fullmatch(values[0]):
            raise CredentialsError("Enter the personal Ray cluster address from Compute Hub.")
        values[0] = values[0].rstrip("/")
    save_settings(service, values, path)
    print(f"Saved {LABELS[service]} credentials to {path}.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=(*FIELDS, "status"))
    args = parser.parse_args()
    path = credentials_path()
    try:
        if args.action == "status":
            for service, label in LABELS.items():
                print(f"{label}: {'configured' if all(load_settings(service)) else 'setup required'}")
        else:
            setup(args.action, path)
    except CredentialsError as error:
        print(error, file=sys.stderr)
        return 1
    except (EOFError, KeyboardInterrupt, getpass.GetPassWarning):
        print("Credential setup canceled.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
