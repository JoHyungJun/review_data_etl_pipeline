"""
pipeline_kafka_config.py
------------------------

Kafka 배포 환경용 pipeline 실행에 필요한 config 명세 상수 클래스 모듈
"""


class PipelineKafkaConfig:
    REQUEST_TOPIC = "pipeline-request"
    RESPONSE_TOPIC = "pipeline-response"
    CONSUMER_GROUP_ID = "pipeline-group_id"
