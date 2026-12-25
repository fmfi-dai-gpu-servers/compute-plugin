"""Check local Python and SDK requirements without importing SDKs."""

import argparse
from importlib.metadata import PackageNotFoundError, version
import sys


REQUIREMENTS = {
    "ray": ("ray", "ray[default]==2.59.0", "2.59.0"),
    "mlflow": ("mlflow-skinny", "mlflow-skinny==3.17.1", "3.17.1"),
    "s3": ("boto3", "boto3", None),
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("service", nargs="?", choices=REQUIREMENTS)
    args = parser.parse_args()
    if sys.version_info < (3, 11):
        print(f"Python 3.11 or newer is required. Selected interpreter: {sys.executable}.", file=sys.stderr)
        return 1
    if args.service:
        package, requirement, expected = REQUIREMENTS[args.service]
        try:
            installed = version(package)
        except PackageNotFoundError:
            installed = None
        if installed is None or (expected is not None and installed != expected):
            found = f"Found {package} {installed}." if installed else f"{package} is missing."
            print(f"Requires {requirement} in {sys.executable}. {found}", file=sys.stderr)
            return 1
    print(sys.executable)
    return 0


if __name__ == "__main__":
    sys.exit(main())
