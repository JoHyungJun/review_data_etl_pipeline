from unittest.mock import Mock

import entry.deploy.module.kafka.deploy_kafka_application as deploy_module
from core.common.bootstrap import run_bootstrap
from entry.deploy.module.kafka.deploy_kafka_application import DeployKafkaApplication
from util.runtime_environment_util import resolve_value_from_environment_variables


def test_init_builds_application_from_environment(monkeypatch):
    # Arrange
    TEST_S3_SENTIMENT_MODEL_URI = "s3://test-bucket/test-root/sentiment-model/"
    TEST_KAFKA_BOOTSTRAP_SERVERS = "localhost:9092"
    environment_values = {
        "S3_SENTIMENT_MODEL_URI": TEST_S3_SENTIMENT_MODEL_URI,
        "KAFKA_BOOTSTRAP_SERVERS": TEST_KAFKA_BOOTSTRAP_SERVERS,
    }

    monkeypatch.setattr(
        deploy_module,
        resolve_value_from_environment_variables.__name__,
        lambda key: environment_values[key],
    )

    # Act
    application = DeployKafkaApplication()

    # Assert
    assert application.s3_sentiment_model_uri == TEST_S3_SENTIMENT_MODEL_URI
    assert application.kafka_bootstrap_servers == TEST_KAFKA_BOOTSTRAP_SERVERS
    assert application.bootstrap_config is deploy_module.LOCAL_BOOTSTRAP_CONFIG


def test_run_executes_validation_bootstrap_and_kafka_application_in_order(monkeypatch):
    # Arrange
    application = DeployKafkaApplication.__new__(DeployKafkaApplication)
    application.s3_sentiment_model_uri = "s3://test-bucket/test-root/sentiment-model/"
    application.kafka_bootstrap_servers = "localhost:9092"
    application.bootstrap_config = Mock()

    execution_order = []

    def validate():
        execution_order.append("validate")

    def download(s3_uri, target_directory_path):
        execution_order.append("download")
        assert s3_uri == application.s3_sentiment_model_uri
        assert target_directory_path == application.bootstrap_config.sentiment_model_path

    def bootstrap(config):
        execution_order.append("bootstrap")
        assert config is application.bootstrap_config

    kafka_application = Mock()

    def build_kafka_application(bootstrap_servers):
        execution_order.append("kafka_application")
        assert bootstrap_servers == application.kafka_bootstrap_servers
        return kafka_application

    monkeypatch.setattr(
        application,
        DeployKafkaApplication._validate_environment.__name__,
        validate,
    )
    monkeypatch.setattr(deploy_module, "download_from_s3_to_directory", download)
    monkeypatch.setattr(deploy_module, run_bootstrap.__name__, bootstrap)
    monkeypatch.setattr(deploy_module, "KafkaApplication", build_kafka_application)

    # Act
    application.run()

    # Assert
    assert execution_order == ["validate", "download", "bootstrap", "kafka_application"]
    kafka_application.run.assert_called_once_with()
