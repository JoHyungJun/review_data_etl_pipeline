from datetime import date, time
from threading import Thread
from uuid import uuid4

import pytest
from kafka import KafkaAdminClient, KafkaConsumer, KafkaProducer
from kafka.admin import NewTopic

import entry.deploy.module.kafka.runner.pipeline as pipeline_module
from entry.deploy.common.dto.implementation.pipeline.pipeline_response import PipelineSuccessResponse
from entry.deploy.module.kafka.dto.pipeline.pipeline_kafka_response import PipelineKafkaSuccessResponse


TEST_BOOTSTRAP_SERVERS = "localhost:9092"


class SingleRecordKafkaConsumer:
    def __init__(self, consumer):
        self.consumer = consumer

    def __iter__(self):
        yield next(iter(self.consumer))

    def commit(self):
        self.consumer.commit()

    def close(self):
        self.consumer.close()


def test_run_pipelines_consumes_request_and_produces_mocked_response(monkeypatch, request):
    # Arrange
    unique_id = uuid4().hex
    request_topic = f"test-pipeline-request-{unique_id}"
    response_topic = f"test-pipeline-response-{unique_id}"
    group_id = f"test-pipeline-group-{unique_id}"
    job_id = f"test-job-{unique_id}"

    try:
        admin_client = KafkaAdminClient(
            bootstrap_servers=TEST_BOOTSTRAP_SERVERS,
            client_id=f"test-admin-{unique_id}",
            request_timeout_ms=5000,
        )
    except Exception as exception:
        pytest.skip(f"Local Kafka broker is not available: {exception}")

    try:
        admin_client.create_topics(
            new_topics=[
                NewTopic(name=request_topic, num_partitions=1, replication_factor=1),
                NewTopic(name=response_topic, num_partitions=1, replication_factor=1),
            ],
            validate_only=False,
        )
    finally:
        admin_client.close()

    def delete_test_topics():
        cleanup_admin_client = KafkaAdminClient(
            bootstrap_servers=TEST_BOOTSTRAP_SERVERS,
            client_id=f"test-cleanup-{unique_id}",
            request_timeout_ms=5000,
        )
        try:
            cleanup_admin_client.delete_topics(
                topics=[request_topic, response_topic],
                timeout_ms=5000,
            )
        finally:
            cleanup_admin_client.close()

    request.addfinalizer(delete_test_topics)

    request_value = (
        "{"
        f'"job_id":"{job_id}",'
        '"payload":{'
        '"common_config":{'
        '"shopping_mall_name":"test_mall",'
        '"export_id":"vreview",'
        '"start_date":"2026-01-01",'
        '"start_time":"00:00:00",'
        '"end_date":"2026-01-02",'
        '"end_time":"23:59:59"'
        '},'
        '"configs":{}'
        "}"
        "}"
    )

    expected_response = PipelineKafkaSuccessResponse(
        job_id=job_id,
        payload=PipelineSuccessResponse(
            message="Pipeline request completed successfully",
            shopping_mall_name="test_mall",
            export_id="vreview",
            start_date=date(2026, 1, 1),
            start_time=time(0, 0),
            end_date=date(2026, 1, 2),
            end_time=time(23, 59, 59),
            datas=[],
        ),
    )

    def return_mock_response(request):
        assert request.job_id == job_id
        return expected_response

    monkeypatch.setattr(
        pipeline_module,
        "run_pipelines_from_kafka_request",
        return_mock_response,
    )

    original_kafka_consumer = KafkaConsumer

    def build_single_record_consumer(*args, **kwargs):
        kwargs["consumer_timeout_ms"] = 30000
        return SingleRecordKafkaConsumer(original_kafka_consumer(*args, **kwargs))

    monkeypatch.setattr(pipeline_module, "KafkaConsumer", build_single_record_consumer)

    producer = KafkaProducer(
        bootstrap_servers=TEST_BOOTSTRAP_SERVERS,
        value_serializer=lambda value: value.encode("utf-8"),
    )
    producer.send(request_topic, request_value).get(timeout=10)
    producer.close()

    runner_errors = []

    def run_pipeline_runner():
        try:
            pipeline_module.run_pipelines(
                bootstrap_servers=TEST_BOOTSTRAP_SERVERS,
                request_topic=request_topic,
                response_topic=response_topic,
                group_id=group_id,
            )
        except Exception as exception:
            runner_errors.append(exception)

    runner_thread = Thread(target=run_pipeline_runner, daemon=True)
    runner_thread.start()

    # Act
    response_consumer = KafkaConsumer(
        response_topic,
        bootstrap_servers=TEST_BOOTSTRAP_SERVERS,
        group_id=f"{group_id}-response",
        auto_offset_reset="earliest",
        enable_auto_commit=False,
        consumer_timeout_ms=30000,
        value_deserializer=lambda value: value.decode("utf-8"),
    )

    try:
        response_record = next(iter(response_consumer))
    finally:
        response_consumer.close()

    runner_thread.join(timeout=10)

    # Assert
    assert not runner_thread.is_alive(), "Kafka runner did not finish after processing one request"
    assert runner_errors == []
    assert PipelineKafkaSuccessResponse.model_validate_json(response_record.value) == expected_response

