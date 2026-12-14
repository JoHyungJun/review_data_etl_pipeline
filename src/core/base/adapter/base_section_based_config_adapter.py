"""
base_section_based_config_adapter.py
------------------------------------

외부 파일에 작성된 설정값 파싱을 위한 추상 클래스 모듈

외부 설정 파일 (INI, Excel, API 등) 로부터 설정 데이터를 load 하여
프로젝트 설정값 관리 표준 구조 (Dict[str, Section]) 로 변환하기 위한 추상화 인터페이스를 제공

주의 사항
- 해당 프로젝트는 비즈니스 로직에 직접 영향을 끼치는, 외부 파일에서 명시되는 설정값에 대해
  Section-based dict 구조 (str: Section: Option - OptionValue) 를 사용하고 있으며,

  따라서 외부 파일에 접근하여 설정값을 가져오는 클래스는
  반드시 해당 클래스를 상속받고 규격에 맞게 dict 를 반환하여 ConfigRegistry 를 구성해야 함
"""


from abc import ABC, abstractmethod
from typing import Any

from core.config.model.config_base_section_option import Section


class BaseSectionBasedConfigAdapter(ABC):

    @classmethod
    @abstractmethod
    def load_to_section_based_dict(cls, source: Any) -> dict[str, Section]:
        """
        외부 설정값 load 및 Section-based 구조의 dict 으로 반환
        
        해당 메서드는 외부 설정값 데이터 load + Section-based 구조의 dict 를 반환하는 책임을 가지며,
        이는 명세된 외부와의 통신 포맷을 해석하고 전처리하여 애플리케이션의 Section-based 규칙에 맞게 변환하는 목적

        해당 메서드가 반환하는 Section-based dict 는 ConfigRegistry 에서 활용됨

        :param source: 파싱 대상 외부 설정값 load 에 활용할 기준 Any
        :return: 파싱된 Section 명이 key 가 되는 Dict[str, Section]
        """
        pass
