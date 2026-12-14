"""
pipeline_kafka_request.py
-----------------------

kafka 배포 환경용 pipeline 실행에 필요한 request DTO 클래스 모듈
"""


from pydantic import BaseModel

from entry.deploy.common.dto.implementation.pipeline.pipeline_request import PipelineRequest


class PipelineKafkaRequest(BaseModel):
    job_id: str
    payload: PipelineRequest
