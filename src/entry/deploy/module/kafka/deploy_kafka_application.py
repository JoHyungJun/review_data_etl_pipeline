"""
deploy_kafka_application.py
---------------------------

Kafka 배포 애플리케이션 실행 관련 클래스 모듈

Kafka 배포 환경 필수 세팅 검증 및 bootstrap 수행 후 발행된 프로세스 실행
"""
import logging

from kafka import KafkaAdminClient

from config.constant.common.name_constants import SRC_DIRECTORY_NAME
from config.constant.common.path_constants import BASE_DIRECTORY_PATH
from core.common.bootstrap import run_bootstrap
from entry.deploy.module.kafka.kafka_application import KafkaApplication
from factory.bootstrap.config.local import LOCAL_BOOTSTRAP_CONFIG
from util.logging_util import logging_error_event
from util.runtime_environment_util import resolve_value_from_environment_variables
from util.s3_util import download_from_s3_to_directory


class DeployKafkaApplication:

    S3_SENTIMENT_MODEL_URI_ENVIRONMENT_KEY = "S3_SENTIMENT_MODEL_URI"

    KAFKA_BOOTSTRAP_SERVERS_ENVIRONMENT_KEY = "KAFKA_BOOTSTRAP_SERVERS"

    def __init__(self):
        # bootstrap을 위한 데이터 경로 정보를 환경변수에서 추출
        self.s3_sentiment_model_uri = resolve_value_from_environment_variables(
            self.S3_SENTIMENT_MODEL_URI_ENVIRONMENT_KEY
        )

        self.kafka_bootstrap_servers = resolve_value_from_environment_variables(
            self.KAFKA_BOOTSTRAP_SERVERS_ENVIRONMENT_KEY
        )

        # 현재 배포 시 path 관련 규칙
        #   - sentiment model 은 S3 에 있으며, 최초 bootstrap 시 S3 경로에서 컨테이너로 가져와야 함
        #   - log 관련 파일 들은 컨테이너 내부에 저장되며, 저장 경로는 local 의 구조를 따름
        self.bootstrap_config = LOCAL_BOOTSTRAP_CONFIG

    def _validate_environment(self) -> None:
        """
        Kafka 배포 환경 구동에 필수적인 사항을 검증한다.

        동작 방식:
        - 프로젝트 구조 검증
        - Kafka 연결 등 외부 연결 검사

        :return: 없음
        """

        # 프로젝트 구조 검증
        root_directory = BASE_DIRECTORY_PATH

        deploy_required_directories = {
            SRC_DIRECTORY_NAME,
        }

        missing_directories = {
            directory_name
            for directory_name in deploy_required_directories
            if not (root_directory / directory_name).is_dir()
        }

        if missing_directories:
            missing_directory_names = ", ".join(
                sorted(missing_directories)
            )

            raise RuntimeError(
                "배포 환경에 필요한 디렉토리가 존재하지 않습니다. : "
                f"{missing_directory_names}"
            )

        # Kafka 연결 검증
        admin_client = KafkaAdminClient(
            bootstrap_servers=self.kafka_bootstrap_servers,
            client_id="deploy-health-check",
            request_timeout_ms=5000,
        )

        try:
            admin_client.describe_cluster()

            logging.info(f"[SUCCESS] process=_validate_environment: "
                         f"Kafka health check completed successfully")

        except Exception as e:
            logging_error_event(
                exception_instance=e,
                log_message="While checking Kafka health",
                log_message_detail=str(e),
            )
            raise

        finally:
            admin_client.close()

    def run(self) -> None:
        """
        Kafka 배포 환경 실행 진입 메서드.

        동작 방식
        - 배포 환경 관련 필수부 검증
        - 배포 환경 관련 bootstrap 수행

        :return: 없음
        """

        # validate
        self._validate_environment()

        # Bootstrap 준비
        download_from_s3_to_directory(
            s3_uri=self.s3_sentiment_model_uri,
            target_directory_path=self.bootstrap_config.sentiment_model_path,
        )

        run_bootstrap(self.bootstrap_config)

        KafkaApplication(
            bootstrap_servers=self.kafka_bootstrap_servers
        ).run()
