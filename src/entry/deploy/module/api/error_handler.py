"""
error_handler.py
----------------

FastAPI 환경 및 애플리케이션 실행에서 발생할 수 있는 예외를
공통 포맷의 HTTP API response 로 변환하는 global error handler 관련 함수 모음 모듈
"""


from fastapi import Request, status
from fastapi.responses import JSONResponse

from entry.deploy.module.api.dto.pipeline.pipeline_api_response import PipelineApiFailedResponse
from error.api import ExternalScrapingApiAuthenticationExpiredError


def external_scraping_api_authentication_expired_error_handler(
    request: Request,
    e: ExternalScrapingApiAuthenticationExpiredError,
) -> JSONResponse:

    return JSONResponse(
        status_code=status.HTTP_401_UNAUTHORIZED,
        content=PipelineApiFailedResponse(
            message=f"External scraping API authentication has expired - {str(e)}",
        ).model_dump(mode="json"),
    )


def value_error_handler(
    request: Request,
    e: ValueError,
) -> JSONResponse:

    return JSONResponse(
        status_code=status.HTTP_400_BAD_REQUEST,
        content=PipelineApiFailedResponse(
            message=f"Invalid external configuration value - {str(e)}",
        ).model_dump(mode="json"),
    )


def default_error_handler(
    request: Request,
    e: Exception,
) -> JSONResponse:

    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content=PipelineApiFailedResponse(
            message="Internal server error",
        ).model_dump(mode="json"),
    )
