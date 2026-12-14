"""
kafka_config_adapter.py
-----------------------

BaseSectionBasedConfigAdapter 형태의 외부 설정값 Kafka 로부터 데이터를 추출하여
dict[str, Section] 구조로 반환하는 클래스 모듈
"""


from typing import Any

from pydantic import BaseModel

from core.base.adapter.base_section_based_config_adapter import BaseSectionBasedConfigAdapter
from core.config.constant.schema_constants import COMMON
from core.config.model.config_base_section_option import Section, Option
from entry.deploy.module.kafka.dto.pipeline.pipeline_kafka_request import PipelineKafkaRequest


class KafkaConfigAdapter(BaseSectionBasedConfigAdapter):

    @classmethod
    def load_to_section_based_dict(
            cls,
            source: dict[str, Any],
    ) -> dict[str, Section]:
        """
        dict 포맷으로 request 요청된 Kafka record 에 작성된 설정값 load 및
        Section-based 구조의 dict 으로 반환

        해당 메서드의 목적은 dict 형태의 Kafka record 데이터를
        Section-based 구조로 변환하여 범용적으로 사용하려는 것에 있음

        동작 방식
        - 최상위 key 는 Section key
        - 최상위 value 는 dict 만 허용
        - 하위 key 는 Option key
        - 하위 value 는 단순 값만 허용
        - Option의 value 는 str 혹은 None 만 허용
        - dict, list 형태의 중첩 데이터는 무시
        - 2 depth 만의 데이터만 저장

        :param source: request 요청된 Kafka record dict
        :return: 파싱된 Section 명이 key 가 되는 dict[str, Section]
        """

        section_based_dict: dict[str, Section] = {}

        for section_name, options_dict in source.items():

            # Section 은 dict 만 허용
            if not isinstance(options_dict, dict):
                continue

            section_name = str(section_name)
            section = Section(section_name)

            for option_name, option_value in options_dict.items():

                # 2 depth 초과 데이터 무시
                if isinstance(option_value, (dict, list)):
                    continue

                section.add_option(
                    Option(
                        key=str(option_name),
                        value=(
                            None
                            if option_value is None
                            else str(option_value)
                        ),
                    )
                )

            section_based_dict[section_name] = section

        return section_based_dict


    @classmethod
    def load_pipeline_request_to_section_based_dict(
            cls,
            source: PipelineKafkaRequest,
    ) -> dict[str, Section]:
        """
        PipelineKafkaRequest 포맷으로 request 요청된 Kafka record 에 작성된 설정값 load 및
        Section-based 구조의 dict 으로 반환

        record 는 반드시 해당 메서드의 파싱 로직 포맷대로 작성되어야 함

        주의 사항
        - common_config 는 COMMON Section 으로 변환
        - configs 는 전달된 Section-based configuration 구조로 변환
        - 그 외 추가 변수는 {key (변수명): dict[key, value]} 데이터를
          각각 Section key, Option key, Option value 으로 취급하고 변환
        - Option 의 value 는 문자열로 변환하며, None 은 그대로 유지함
        - 동일한 key 의 데이터가 존재할 경우, 최초 이후의 데이터는 무시

        :param source: request 요청된 API 객체 PipelineKafkaRequest
        :return: 파싱된 Section 명이 key 가 되는 dict[str, Section]
        """

        kafka_dict = {}

        payload = source.payload
        common_config = payload.common_config
        configs = payload.configs

        common_section = Section(COMMON.SECTION_KEY)

        # common config 데이터 추출
        for option_name, option_value in common_config.model_dump().items():
            common_section.add_option(
                Option(
                    key=option_name,
                    value=(
                        None
                        if option_value is None
                        else str(option_value)
                    ),
                )
            )

        kafka_dict[COMMON.SECTION_KEY] = common_section

        # configs 데이터 추출
        for section_name, options_dict in configs.items():

            # 이미 존재하는 key 와 동일한 key 의 데이터가 들어왔을 경우 무시
            section_name = str(section_name)
            if section_name in kafka_dict:
                continue

            section = Section(section_name)

            for option_name, option_value in options_dict.items():
                section.add_option(
                    Option(
                        key=str(option_name),
                        value=(
                            None
                            if option_value is None
                            else str(option_value)
                        ),
                    )
                )

            kafka_dict[section_name] = section

        # 추가 변수 데이터 추출
        for field_name in type(payload).model_fields.keys():
            field_value = getattr(payload, field_name)

            # common config / configs 를 제외한 변수 순회
            if field_value is common_config or field_value is configs:
                continue

            # 이미 존재하는 key 와 동일한 key 의 데이터가 들어왔을 경우 무시
            if field_name in kafka_dict:
                continue

            # 객체 형태일 경우 dump
            if isinstance(field_value, BaseModel):
                field_value = field_value.model_dump()

            # dict 형태가 아닌 데이터의 경우 무시
            if not isinstance(field_value, dict):
                continue

            section = Section(field_name)
            for option_name, option_value in field_value.items():
                section.add_option(
                    Option(
                        key=str(option_name),
                        value=(
                            None
                            if option_value is None
                            else str(option_value)
                        ),
                    )
                )
            kafka_dict[field_name] = section

        return kafka_dict
