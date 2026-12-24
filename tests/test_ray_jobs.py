import importlib.util
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from types import ModuleType
from unittest.mock import Mock, patch

SOURCE = (
    Path(__file__).resolve().parents[1]
    / "plugins/fmfi-compute/skills/ray-compute/scripts/ray_jobs.py"
)
sys.path.insert(0, str(SOURCE.parent))
import fmfi_credentials
spec = importlib.util.spec_from_file_location("ray_jobs", SOURCE)
runner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)

ADDRESS = "https://ray-test-user.c.dai.fmph.uniba.sk"
TOKEN = "test-token-sentinel"


class RayJobsTest(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(tempfile.TemporaryDirectory())
        previous = Path.cwd()
        self.addCleanup(os.chdir, previous)
        os.chdir(directory)
        self.enterContext(patch.dict(
            os.environ, {"RAY_ADDRESS": ADDRESS, "XDG_CONFIG_HOME": directory}, clear=True
        ))
        self.client_factory = self.enterContext(patch.object(runner, "new_client"))
        self.client = self.client_factory.return_value

    def call(self, *args):
        stdout, stderr = StringIO(), StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            code = runner.main(args)
        return code, json.loads(stdout.getvalue() or stderr.getvalue())

    def prepare(self, *args):
        code, result = self.call("prepare", "--entrypoint", "python train.py", *args)
        self.assertEqual(code, 0, result)
        self.client_factory.assert_not_called()
        Path("plan.json").write_text(json.dumps(result))
        return result

    def submit(self, prepared):
        return self.call("submit", "--plan", "plan.json", "--approval", prepared["approval"])

    def test_prepare_offline_and_submit_only_approved_files(self):
        Path("src").mkdir()
        Path("src/train.py").write_text("print('done')")
        Path(".env").write_text("do not upload")
        Path("other.py").touch()
        prepared = self.prepare("--file", "src/train.py", "--pip", "packaging==26.0")
        job_id = prepared["plan"]["submission_id"]
        os.environ["RAY_AUTH_TOKEN"] = TOKEN

        def submit_job(**kwargs):
            stage = Path(kwargs["runtime_env"]["working_dir"])
            self.assertEqual(
                [path.relative_to(stage).as_posix() for path in stage.rglob("*") if path.is_file()],
                ["src/train.py"],
            )
            self.assertEqual((stage / "src/train.py").read_text(), "print('done')")
            self.assertEqual(kwargs["runtime_env"]["pip"], ["packaging==26.0"])
            self.assertEqual(kwargs["entrypoint"], "python train.py")
            self.assertEqual(kwargs["submission_id"], job_id)
            return job_id

        self.client.submit_job.side_effect = submit_job
        self.assertEqual(self.submit(prepared), (0, {"submission_id": job_id, "address": ADDRESS}))
        self.client_factory.assert_called_once_with(ADDRESS, TOKEN)
        self.client.submit_job.assert_called_once()
        self.client.get_job_status.assert_not_called()
        self.client.get_job_logs.assert_not_called()

    def test_rejects_files_outside_upload_scope(self):
        Path("source.py").touch()
        Path("linked.py").symlink_to("source.py")
        for path in ("linked.py", "../other.py", "/tmp/file.py", ".env", "private.pem", ".git/config"):
            with self.subTest(path=path):
                code, _ = self.call("prepare", "--entrypoint", "true", "--file", path)
                self.assertEqual(code, 1)
        self.client_factory.assert_not_called()

    def test_rejects_invalid_addresses(self):
        for address in (
            "http://ray-test-user.c.dai.fmph.uniba.sk",
            "https://ray.c.dai.fmph.uniba.sk",
            ADDRESS + ".example.org",
            ADDRESS + "/jobs",
            ADDRESS + "@example.org",
        ):
            with self.subTest(address=address), patch.dict(os.environ, {"RAY_ADDRESS": address}):
                code, result = self.call("prepare", "--entrypoint", "true")
                self.assertEqual(code, 1)
                self.assertIn("personal cluster address", result["error"])
        self.client_factory.assert_not_called()

    def test_changed_files_target_or_plan_need_new_approval(self):
        Path("train.py").write_text("print(1)")
        prepared = self.prepare("--file", "train.py")
        os.environ["RAY_AUTH_TOKEN"] = TOKEN
        with patch.dict(os.environ, {"RAY_ADDRESS": ADDRESS.replace("test-user", "another-user")}):
            self.assertIn("cluster address changed", self.submit(prepared)[1]["error"])
        Path("train.py").write_text("print(2)")
        self.assertIn("approved file changed", self.submit(prepared)[1]["error"])
        envelope = json.loads(Path("plan.json").read_text())
        envelope["plan"]["entrypoint"] = "python something_else.py"
        Path("plan.json").write_text(json.dumps(envelope))
        self.assertIn("approve the new plan", self.submit(prepared)[1]["error"])
        self.client_factory.assert_not_called()

    def test_missing_and_expired_credentials(self):
        prepared = self.prepare()
        self.assertIn("Save a current Ray token", self.submit(prepared)[1]["error"])
        self.client_factory.assert_not_called()

        os.environ["RAY_AUTH_TOKEN"] = TOKEN
        self.client_factory.side_effect = RuntimeError(f"Request failed with status code 401: {TOKEN}")
        _, result = self.submit(prepared)
        self.assertIn("Renew your token", result["error"])
        self.assertNotIn(TOKEN, result["error"])

    def test_submit_with_saved_credentials_and_no_shell_exports(self):
        os.environ.pop("RAY_ADDRESS")
        fmfi_credentials.save_settings("ray", (ADDRESS, TOKEN), fmfi_credentials.credentials_path())
        prepared = self.prepare()
        job_id = prepared["plan"]["submission_id"]
        self.client.submit_job.return_value = job_id
        self.assertEqual(self.submit(prepared), (0, {"submission_id": job_id, "address": ADDRESS}))
        self.client_factory.assert_called_once_with(ADDRESS, TOKEN)

    def test_ambiguous_submission_keeps_id_and_does_not_retry(self):
        prepared = self.prepare()
        os.environ["RAY_AUTH_TOKEN"] = TOKEN
        self.client.submit_job.side_effect = runner.RequestDeadline()
        code, result = self.submit(prepared)
        self.assertEqual(code, 1)
        self.assertIn(prepared["plan"]["submission_id"], result["error"])
        self.assertIn("before submitting again", result["error"])
        self.client.submit_job.assert_called_once()
        self.client.get_job_status.assert_not_called()

    def test_status_and_logs_are_separate_and_scoped_by_id(self):
        os.environ["RAY_AUTH_TOKEN"] = TOKEN
        self.client.get_job_status.return_value = "SUCCEEDED"
        self.client.get_job_logs.return_value = "old\n" * 150 + f"last {TOKEN}"
        self.assertEqual(self.call("status", "fmfi-job")[1]["status"], "SUCCEEDED")
        self.client.get_job_logs.assert_not_called()
        logs = self.call("logs", "fmfi-job")[1]["logs"]
        self.assertEqual(len(logs.splitlines()), 100)
        self.assertTrue(logs.endswith("last [redacted]"))
        self.client.get_job_status.assert_called_once_with("fmfi-job")
        self.client.get_job_logs.assert_called_once_with("fmfi-job")
        self.client.submit_job.assert_not_called()

    def test_sdk_uses_bearer_header_and_ignores_address_override(self):
        sdk = ModuleType("ray.job_submission")
        sdk.JobSubmissionClient = Mock()
        with patch.dict("sys.modules", {"ray.job_submission": sdk}):
            os.environ["RAY_API_SERVER_ADDRESS"] = "https://ignored.example.org"
            sdk_runner = ORIGINAL_CLIENT(ADDRESS, TOKEN)
        self.assertNotIn("RAY_API_SERVER_ADDRESS", os.environ)
        sdk.JobSubmissionClient.assert_called_once_with(
            address=ADDRESS, headers={"Authorization": f"Bearer {TOKEN}"}, verify=True
        )
        self.assertIs(sdk_runner, sdk.JobSubmissionClient.return_value)


ORIGINAL_CLIENT = runner.new_client


if __name__ == "__main__":
    unittest.main()
