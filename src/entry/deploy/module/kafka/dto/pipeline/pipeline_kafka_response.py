"""
pipeline_kafka_response.py
--------------------------

Kafka 배포 환경용 pipeline 실행에 필요한 response DTO 클래스 모듈
"""


from enum import Enum
from typing import Literal, Optional

from pydantic import BaseModel

from entry.deploy.common.dto.implementation.pipeline.pipeline_response import PipelineSuccessResponse, PipelineFailedResponse


class KafkaProcessStatus(str, Enum):
    SUCCESS = "SUCCESS"
    FAILED = "FAILED"


class BasePipelineKafkaResponse(BaseModel):
    job_id: Optional[str]
    status: KafkaProcessStatus


class PipelineKafkaSuccessResponse(BasePipelineKafkaResponse):
    status: Literal[KafkaProcessStatus.SUCCESS] = KafkaProcessStatus.SUCCESS
    payload: PipelineSuccessResponse


class PipelineKafkaFailedResponse(BasePipelineKafkaResponse):
    status: Literal[KafkaProcessStatus.FAILED] = KafkaProcessStatus.FAILED
    payload: PipelineFailedResponse
