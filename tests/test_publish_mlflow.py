import importlib.util
import json
import os
from pathlib import Path
import sys
import tempfile
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import Mock, patch

SOURCE = (
    Path(__file__).resolve().parents[1]
    / "plugins/fmfi-compute/skills/ray-compute/scripts/publish_mlflow.py"
)
sys.path.insert(0, str(SOURCE.parent))
import fmfi_credentials
spec = importlib.util.spec_from_file_location("publish_mlflow", SOURCE)
publisher = importlib.util.module_from_spec(spec)
spec.loader.exec_module(publisher)


class PublishMlflowTest(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(tempfile.TemporaryDirectory())
        self.config = directory
        self.logs = Path(directory) / "logs.json"
        self.summary = {
            "submission_id": "fmfi-test",
            "metrics": {"score": 0.9},
            "params": {"epochs": 3},
        }

    def write_logs(self, logs):
        self.logs.write_text(json.dumps({"submission_id": "fmfi-test", "logs": logs}))

    def test_extract_result_from_ray_logs(self):
        self.write_logs('Progress\nFMFI_RESULT_JSON={"metrics":{"score":0.9},"params":{"epochs":3}}')
        self.assertEqual(publisher.parse_result(self.logs), self.summary)

    def test_reject_ambiguous_or_invalid_result(self):
        for logs in (
            "Progress only",
            "FMFI_RESULT_JSON={}\nFMFI_RESULT_JSON={}",
            'FMFI_RESULT_JSON={"metrics":{"score":NaN}}',
            'FMFI_RESULT_JSON={"metrics":{"score":true}}',
            'FMFI_RESULT_JSON={"metrics":{"score":0.9},"artifact_path":"/tmp/a"}',
        ):
            with self.subTest(logs=logs):
                self.write_logs(logs)
                with self.assertRaises(publisher.ResultError):
                    publisher.parse_result(self.logs)

    def test_local_client_uses_only_the_platform_tracking_endpoint(self):
        mlflow = ModuleType("mlflow")
        mlflow.MlflowClient = Mock()
        with patch.dict(sys.modules, {"mlflow": mlflow}), patch.dict(
            os.environ, {"XDG_CONFIG_HOME": self.config}, clear=True
        ):
            with self.assertRaisesRegex(publisher.ResultError, "access token"):
                publisher.mlflow_client()
            os.environ["MLFLOW_TRACKING_USERNAME"] = "mock-user"
            os.environ["MLFLOW_TRACKING_PASSWORD"] = "mock-password"
            os.environ["MLFLOW_TRACKING_URI"] = "https://ignored.invalid"
            publisher.mlflow_client()
        mlflow.MlflowClient.assert_called_once_with(tracking_uri=publisher.TRACKING_URI)

    def test_mlflow_client_uses_saved_credentials_without_shell_exports(self):
        mlflow = ModuleType("mlflow")
        mlflow.MlflowClient = Mock()
        with patch.dict(sys.modules, {"mlflow": mlflow}), patch.dict(
            os.environ, {"XDG_CONFIG_HOME": self.config}, clear=True
        ):
            fmfi_credentials.save_settings(
                "mlflow", ("saved-user", "saved-token"), fmfi_credentials.credentials_path()
            )
            publisher.mlflow_client()
            self.assertEqual(os.environ["MLFLOW_TRACKING_USERNAME"], "saved-user")
            self.assertEqual(os.environ["MLFLOW_TRACKING_PASSWORD"], "saved-token")
        mlflow.MlflowClient.assert_called_once_with(tracking_uri=publisher.TRACKING_URI)

    def test_publish_links_the_ray_job_even_when_the_optional_artifact_fails(self):
        client = Mock()
        client.get_experiment_by_name.return_value = SimpleNamespace(
            lifecycle_stage="active", experiment_id="42"
        )
        client.create_run.return_value = SimpleNamespace(info=SimpleNamespace(run_id="run42"))
        client.log_dict.side_effect = PermissionError("test secret in remote error")
        entities = ModuleType("mlflow.entities")
        entities.Metric = Mock(side_effect=lambda *args: args)
        entities.Param = Mock(side_effect=lambda *args: args)
        args = SimpleNamespace(experiment="Test experiment", run_name=None, log_summary=True)
        with patch.dict(sys.modules, {"mlflow.entities": entities}):
            with patch.object(publisher, "mlflow_client", return_value=client):
                result = publisher.publish(args, self.summary)
        client.create_run.assert_called_once_with(
            "42", run_name="fmfi-test", tags={"ray.submission_id": "fmfi-test"}
        )
        client.log_batch.assert_called_once()
        metrics = client.log_batch.call_args.kwargs["metrics"]
        self.assertEqual(metrics[0][:2], ("score", 0.9))
        self.assertEqual(client.log_batch.call_args.kwargs["params"], [("epochs", "3")])
        client.log_dict.assert_called_once_with("run42", self.summary, "ray-summary.json")
        client.set_terminated.assert_called_once_with("run42")
        self.assertEqual(result["run_url"], f"{publisher.TRACKING_URI}/#/experiments/42/runs/run42")
        self.assertIn("summary artifact", result["warning"])
        self.assertNotIn("test secret", str(result))


if __name__ == "__main__":
    unittest.main()
