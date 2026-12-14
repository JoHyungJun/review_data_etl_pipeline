"""
pipeline.py
-----------

Kafka 배포 환경용 pipeline record 관련 consumer 실행 모듈
"""


import logging

from kafka import (
    KafkaConsumer,
    KafkaProducer,
)

from core.base.pipeline.base_process_pipeline import BaseProcessPipeline
from core.config.constant.schema_constants import COMMON
from core.config.model.config_registry import ConfigRegistry
from domain.export.export import Export
from entry.deploy.common.dto.implementation.pipeline.pipeline_response import (
    PipelineResult,
    PipelineStatus,
    PipelineSuccessResponse,
    PipelineFailedResponse,
)
from entry.deploy.module.kafka.adapter.kafka_config_adapter import KafkaConfigAdapter
from entry.deploy.module.kafka.dto.pipeline.pipeline_kafka_request import PipelineKafkaRequest
from entry.deploy.module.kafka.dto.pipeline.pipeline_kafka_response import (
    PipelineKafkaSuccessResponse,
    PipelineKafkaFailedResponse,
)
from entry.environment import Environment
from error.config import ConfigNotAvailableError
from factory.pipeline.pipeline_builder import export_pipeline_builder
from util.logging_util import (
    run_with_logging,
    logging_error_event,
)


def run_pipelines(
        bootstrap_servers: str,
        request_topic: str,
        response_topic: str,
        group_id: str,
) -> None:
    """
    파이프라인 전체 실행부 Kafka consumer runner

    동작 방식
    - 파이프라인 비즈니스 로직 실행 시 반환되는 정상적인 결과 혹은 에러 내용을 담은 결과 response 를 모두 produce
    - Kafka 연결, 실행 등의 관련 에러일 경우 raise

    주의 사항
    - 해당 메서드는 Kafka 관련 에러가 아닌 비즈니스 로직 중 발생하는 결과 혹은 에러에 대한 내용 response 를 모두 produce 하므로,
      이에 대해 consume 호출부가 DTO 에 따라 해석과 처리에 대한 책임을 가짐

    :param bootstrap_servers: Kafka bootstrap server 정보 str
    :param request_topic: pipeline 관련 consume 대상 record topic str
    :param response_topic: pipeline 관련 produce 대상 record topic str
    :param group_id: pipeline 관련 record group id str
    :return: 없음
    """

    # Kafka init
    consumer = None
    producer = None

    try:
        consumer = KafkaConsumer(
            request_topic,
            bootstrap_servers=bootstrap_servers,
            group_id=group_id,
            enable_auto_commit=False,
            auto_offset_reset="earliest",
            value_deserializer=lambda value: value.decode("utf-8"),
        )

        producer = KafkaProducer(
            bootstrap_servers=bootstrap_servers,
            acks="all",
            retries=3,
            value_serializer=lambda value: value.encode("utf-8"),
        )

    # 초기화 중 발생한 에러에 대해선 비즈니스 로직을 수행하지 않고 상위로 전파
    except Exception as init_exception:
        logging_error_event(
            exception_instance=init_exception,
            log_message="While initializing Kafka",
            log_message_detail=str(init_exception),
            log_metadata={
                "process": "run_pipelines",
                "consumer_topic": request_topic,
                "consumer_group_id": group_id,
            },
        )

        if consumer is not None:
            consumer.close()

        if producer is not None:
            producer.close()

        raise

    # business logic
    # consume
    try:
        for record in consumer:
            request = None

            try:
                request = PipelineKafkaRequest.model_validate_json(record.value)
                response = run_pipelines_from_kafka_request(request)

            # 개별 record 비즈니스 로직 실행 시 발생할 수 있는 예외 처리
            except Exception as business_exception:
                logging_error_event(
                    exception_instance=business_exception,
                    log_message="While processing Kafka record",
                    log_message_detail=str(business_exception),
                    log_metadata={
                        "job_id": request.job_id if request else None,
                        "process": "run_pipelines",
                        "consumer_topic": record.topic,
                        "consumer_partition": record.partition,
                        "consumer_offset": record.offset,
                    },
                )

                response = PipelineKafkaFailedResponse(
                    job_id=request.job_id if request is not None else None,
                    payload=PipelineFailedResponse(
                        message=f"consumer_topic={record.topic}, record_partition={record.partition}, record_offset={record.offset}: "
                                f"Detected unexpected error while running pipeline - "
                                f"{str(business_exception)}"
                    )
                )

            # produce
            producer.send(
                topic=response_topic,
                value=response.model_dump_json(),
            ).get(timeout=10)

            # commit
            consumer.commit()

    # Kafka 관련 (produce, consume, commit) 로직 실행 시 발생할 수 있는 예외 처리
    except Exception as e:
        logging_error_event(
            exception_instance=e,
            log_message="While running Kafka",
            log_message_detail=str(e),
            log_metadata={
                "process": "run_pipelines",
                "consumer_topic": request_topic,
                "producer_topic": response_topic,
                "consumer_group_id": group_id,
            },
        )
        raise

    finally:
        if consumer is not None:
            consumer.close()

        if producer is not None:
            producer.close()


@run_with_logging(
    lambda request: {
        "shopping_mall_name": request.payload.common_config.shopping_mall_name,
        "export_id": request.payload.common_config.export_id.get_export_id(),
    }
)
def run_pipelines_from_kafka_request(
        request: PipelineKafkaRequest
) -> PipelineKafkaSuccessResponse:
    """
    Kafka record 로 처리되는 실제 비즈니스 로직 작성 부

    동작 방식
    - 파이프라인 개별 실행에 대한 정상 처리 및 처리 중 발생하는 에러에 대하여
      구분하지 않고 결과를 모두 DTO 포맷에 맞춰 반환

    주의 사항
    - 해당 메서드 실행 중 발생할 수 있는 자체적인 예외 처리의 책임은 호출부가 책임을 가짐
    - 해당 메서드는 파이프라인 비즈니스 로직 실행 시 반환되는 정상적인 결과 혹은 에러 내용을 모두
      PipelineKafkaSuccessResponse DTO 에 담아 반환하므로,
      이에 대해 해당 메서드의 호출부가 해석과 처리에 대한 책임을 가짐

    :param request: Kafka pipeline 관련 request DTO PipelineKafkaRequest
    :return: response 응답할 Kafka record 객체 PipelineKafkaSuccessResponse
    """

    request_payload = request.payload

    config_registry = ConfigRegistry(
        section_based_config_dict=KafkaConfigAdapter.load_pipeline_request_to_section_based_dict(request)
    )

    export_id = config_registry.get_value(
        section_key=COMMON.SECTION_KEY,
        option_name=COMMON.EXPORT_ID,
    )
    export = Export.from_id(export_id)

    pipelines: list[BaseProcessPipeline] = export_pipeline_builder(
        export=export,
        config_registry=config_registry,
        environment=Environment.DEPLOY,
    )

    results: list[PipelineResult] = []

    for pipeline in pipelines:
        try:
            pipeline.run_pipeline()

            results.append(
                PipelineResult(
                    platform=pipeline.get_platform().get_platform_eng_name(),
                    status=PipelineStatus.SUCCESS,
                    message="Pipeline execution completed successfully",

                    final_output_path=str(pipeline.get_final_output_path()),
                )
            )

        except ConfigNotAvailableError as e:
            logging.warning(
                f"[SKIP] platform={pipeline.get_platform().get_platform_eng_name()}: "
                f"Some values are not defined in config registry - {str(e)}"
            )

            results.append(
                PipelineResult(
                    platform=pipeline.get_platform().get_platform_eng_name(),
                    status=PipelineStatus.SKIPPED,
                    message="Some required configuration is not available",

                    final_output_path=None,
                )
            )

        except Exception as e:
            logging_error_event(
                exception_instance=e,
                log_message="While running pipeline",
                log_message_detail=str(e),
                log_metadata={
                    "process": "pipeline_kafka_logic",
                    "platform": pipeline.get_platform().get_platform_eng_name(),
                },
            )

            results.append(
                PipelineResult(
                    platform=pipeline.get_platform().get_platform_eng_name(),
                    status=PipelineStatus.FAILED,
                    message=f"Detected unexpected error while running pipeline - {str(e)}",

                    final_output_path=None,
                )
            )

    return PipelineKafkaSuccessResponse(
        job_id=request.job_id,
        payload=PipelineSuccessResponse(
            message="Pipeline request completed successfully",

            shopping_mall_name=request_payload.common_config.shopping_mall_name,
            export_id=export_id,

            start_date=request_payload.common_config.start_date,
            start_time=request_payload.common_config.start_time,

            end_date=request_payload.common_config.end_date,
            end_time=request_payload.common_config.end_time,

            datas=results,
        )
    )
