import os
from pathlib import Path
import stat
import sys
import tempfile
import unittest
from unittest.mock import patch

SCRIPTS = (
    Path(__file__).resolve().parents[1]
    / "plugins/fmfi-compute/skills/ray-compute/scripts"
)
sys.path.insert(0, str(SCRIPTS))
import fmfi_credentials as credentials


class CredentialsTest(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.dict(os.environ, {"XDG_CONFIG_HOME": directory}, clear=True))
        self.path = credentials.credentials_path()

    def test_setup_creates_private_file_and_keeps_other_service_on_renewal(self):
        self.assertEqual(credentials.load_settings("ray"), ("", ""))
        address = "https://ray-test-user.c.dai.fmph.uniba.sk"
        credentials.save_settings("ray", (address, "synthetic-ray-token"), self.path)
        credentials.save_settings("mlflow", ("test-user", 'synthetic-mlflow-"value"'), self.path)
        s3 = ("datasets-test", "us-east-1", "mock-access", "mock-secret")
        credentials.save_settings("s3", s3, self.path)
        credentials.save_settings("ray", (address, "new-ray-token"), self.path)

        self.assertEqual(stat.S_IMODE(self.path.stat().st_mode), 0o600)
        self.assertEqual(stat.S_IMODE(self.path.parent.stat().st_mode), 0o700)
        self.assertEqual(credentials.load_settings("ray"), (address, "new-ray-token"))
        self.assertEqual(credentials.load_settings("mlflow"), ("test-user", 'synthetic-mlflow-"value"'))
        self.assertEqual(credentials.load_settings("s3"), s3)

    def test_explicit_environment_is_used_as_a_pair(self):
        credentials.save_settings("mlflow", ("saved-user", "saved-token"), self.path)
        with patch.dict(os.environ, {"MLFLOW_TRACKING_USERNAME": "shell-user"}):
            self.assertEqual(credentials.load_settings("mlflow"), ("saved-user", "saved-token"))
            os.environ["MLFLOW_TRACKING_PASSWORD"] = "shell-token"
            self.assertEqual(credentials.load_settings("mlflow"), ("shell-user", "shell-token"))

    def test_rejects_files_with_group_reads_and_symbolic_links(self):
        credentials.save_settings("mlflow", ("test-user", "synthetic-token"), self.path)
        self.path.chmod(0o640)
        with self.assertRaisesRegex(credentials.CredentialsError, "0600"):
            credentials.load_settings("mlflow")
        original = self.path.with_name("original.env")
        self.path.rename(original)
        self.path.symlink_to(original)
        with self.assertRaises(credentials.CredentialsError):
            credentials.load_settings("mlflow")

    def test_reports_malformed_file_without_exposing_its_contents(self):
        credentials.save_settings("mlflow", ("test-user", "synthetic-token"), self.path)
        self.path.write_text('MLFLOW_TRACKING_PASSWORD="malformed-secret')
        with self.assertRaises(credentials.CredentialsError) as error:
            credentials.load_settings("mlflow")
        self.assertNotIn("malformed-secret", str(error.exception))


if __name__ == "__main__":
    unittest.main()
