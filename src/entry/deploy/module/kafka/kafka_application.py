"""
kafka_application.py
--------------------

Kafka record (group) 별 consumer 병렬 멀티스레드 실행 orchestration 모듈
"""


from functools import partial
from threading import Thread

from entry.deploy.module.kafka.config.pipeline.pipeline_kafka_config import PipelineKafkaConfig
from entry.deploy.module.kafka.runner.pipeline import run_pipelines


class KafkaApplication:

    def __init__(
        self,
        bootstrap_servers: str,
    ) -> None:
        self.bootstrap_servers = bootstrap_servers

    def run(self) -> None:
        threads = [
            Thread(
                target=partial(
                    run_pipelines,
                    bootstrap_servers=self.bootstrap_servers,
                    request_topic=PipelineKafkaConfig.REQUEST_TOPIC,
                    response_topic=PipelineKafkaConfig.RESPONSE_TOPIC,
                    group_id=PipelineKafkaConfig.CONSUMER_GROUP_ID,
                ),
                name="pipeline-runner",
            ),
        ]

        for thread in threads:
            thread.start()

        for thread in threads:
            thread.join()
