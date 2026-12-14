from unittest.mock import Mock

import pytest

import entry.deploy.module.api.deploy_api_application as deploy_module
from core.common.bootstrap import run_bootstrap
from entry.deploy.module.api.deploy_api_application import DeployApiApplication
from util.runtime_environment_util import resolve_value_from_environment_variables


def test_init_builds_bootstrap_config_from_environment(monkeypatch):
    # Arrange
    TEST_S3_BUCKET_NAME = "test_s3_bucket_name"
    TEST_S3_ROOT_PATH = "test_s3_root_path"
    TEST_S3_SENTIMENT_MODEL_URI = "s3://test-s3-bucket-name/test-s3-root-path/sentiment-model/"

    environment_values = {
        "S3_BUCKET_NAME": TEST_S3_BUCKET_NAME,
        "S3_ROOT_PATH": TEST_S3_ROOT_PATH,
        "S3_SENTIMENT_MODEL_URI": TEST_S3_SENTIMENT_MODEL_URI,
    }

    monkeypatch.setattr(
        deploy_module,
        resolve_value_from_environment_variables.__name__,
        lambda key: environment_values[key],
    )

    # Act
    application = DeployApiApplication()

    # Assert
    assert application.s3_sentiment_model_uri == TEST_S3_SENTIMENT_MODEL_URI
    assert application.bootstrap_config is deploy_module.LOCAL_BOOTSTRAP_CONFIG


def test_validate_environment_succeeds_when_src_directory_exists(
        monkeypatch,
        tmp_path,
):
    # Arrange
    (tmp_path / deploy_module.SRC_DIRECTORY_NAME).mkdir()

    monkeypatch.setattr(
        deploy_module,
        "BASE_DIRECTORY_PATH",
        tmp_path,
    )

    # Act / Assert
    DeployApiApplication._validate_environment()


def test_validate_environment_raises_when_src_directory_is_missing(
        monkeypatch,
        tmp_path,
):
    # Arrange
    monkeypatch.setattr(
        deploy_module,
        "BASE_DIRECTORY_PATH",
        tmp_path,
    )

    # Act / Assert
    with pytest.raises(RuntimeError, match="src"):
        DeployApiApplication._validate_environment()


def test_run_executes_validate_bootstrap_and_uvicorn_in_order(monkeypatch):
    # Arrange
    application = DeployApiApplication.__new__(DeployApiApplication)
    application.bootstrap_config = Mock()
    application.s3_sentiment_model_uri = "s3://test-s3-bucket-name/test-s3-root-path/sentiment-model/"

    execution_order = []

    def validate():
        execution_order.append("validate")

    def download(s3_uri, target_directory_path):
        execution_order.append("download")
        assert s3_uri == application.s3_sentiment_model_uri

    def bootstrap(config):
        execution_order.append("bootstrap")
        assert config is application.bootstrap_config

    def run_uvicorn(**kwargs):
        execution_order.append("uvicorn")
        assert kwargs["app"] is deploy_module.application
        assert kwargs["host"] == "0.0.0.0"
        assert kwargs["port"] == 8000

    monkeypatch.setattr(application, DeployApiApplication._validate_environment.__name__, validate)
    monkeypatch.setattr(deploy_module, run_bootstrap.__name__, bootstrap)
    monkeypatch.setattr(deploy_module, "download_from_s3_to_directory", download)
    monkeypatch.setattr(deploy_module.uvicorn, "run", run_uvicorn)

    # Act
    application.run()

    # Assert
    assert execution_order == ["validate", "download", "bootstrap", "uvicorn"]


def test_run_stops_when_environment_validation_fails(monkeypatch):
    # Arrange
    application = DeployApiApplication.__new__(DeployApiApplication)
    application.bootstrap_config = Mock()

    download_mock = Mock()
    bootstrap_mock = Mock()
    uvicorn_mock = Mock()

    def fail_validation():
        raise RuntimeError("Missing required directory")

    monkeypatch.setattr(application, DeployApiApplication._validate_environment.__name__, fail_validation)
    monkeypatch.setattr(deploy_module, "download_from_s3_to_directory", download_mock)
    monkeypatch.setattr(deploy_module, run_bootstrap.__name__, bootstrap_mock)
    monkeypatch.setattr(deploy_module.uvicorn, "run", uvicorn_mock)

    # Act / Assert
    with pytest.raises(RuntimeError, match="Missing required directory"):
        application.run()

    download_mock.assert_not_called()
    bootstrap_mock.assert_not_called()
    uvicorn_mock.assert_not_called()
