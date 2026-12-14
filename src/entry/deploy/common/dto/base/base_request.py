"""
base_request.py
-------------------

배포 환경에서 애플리케이션 프로세스에 요구되는 기본 request 형태를 정의한 request DTO 관련 클래스 모듈
"""


from pydantic import BaseModel


class BaseRequest(BaseModel):
    pass
