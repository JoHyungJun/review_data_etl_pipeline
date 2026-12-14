"""
pipeline_api_response.py
------------------------

API 배포 환경용 pipeline 실행에 필요한 response DTO 클래스 모듈
"""


from entry.deploy.common.dto.implementation.pipeline.pipeline_response import PipelineSuccessResponse, PipelineFailedResponse


class PipelineApiSuccessResponse(PipelineSuccessResponse):
    pass


class PipelineApiFailedResponse(PipelineFailedResponse):
    pass
