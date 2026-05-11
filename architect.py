# -*- coding: utf-8 -*-
"""
Architect Agent 模块

重构架构师：制定重构策略和技术方案。

职责：
1. 基于业务分析结果，制定重构计划
2. 设计新函数签名和数据结构
3. 选择合适的库和工具
4. 定义编码规范
"""

from typing import Dict, Any

from core.state import RefactorState
from core.prompts import build_architect_prompt
from core.tools import extract_language_marker
from utils.validators import validate_architect_output
from utils.logger import logger


class ArchitectAgent:
    """重构架构师 Agent

    负责制定重构策略和技术方案。
    """

    def __init__(self, llm=None):
        """初始化 Architect Agent

        Args:
            llm: 可选的 LLM 实例
        """
        self.name = "Architect"
        self.llm = llm

    def build_prompt(self, state: RefactorState) -> Dict[str, str]:
        """构建设计 prompt

        Args:
            state: 当前状态

        Returns:
            prompt 字典
        """
        # 构建分析结果摘要
        analysis_result = {
            "summary": state.analysis_summary,
            "inputs": state.analysis_inputs,
            "outputs": state.analysis_outputs,
            "logic_flow": state.analysis_logic_flow,
            "issues": state.analysis_issues
        }

        language = extract_language_marker(state.source_code)

        return build_architect_prompt(
            analysis_result=analysis_result,
            source_code=state.source_code,
            language=language
        )

    def process_output(self, raw_output: str, state: RefactorState) -> RefactorState:
        """处理 LLM 输出，更新状态

        Args:
            raw_output: LLM 原始输出
            state: 当前状态

        Returns:
            更新后的状态
        """
        try:
            # 解析 JSON 输出
            result = self._parse_json_output(raw_output)

            # 校验输出格式
            validated = validate_architect_output(result)

            # 更新状态
            state.architect_strategy = validated.strategy
            state.architect_structure = validated.new_structure
            state.architect_libraries = validated.libraries_to_use
            state.architect_guidelines = validated.guidelines
            state.current_step = "design_done"

            logger.info(f"设计完成: 策略={validated.strategy[:30]}...")
            logger.debug(f"新结构: {validated.new_structure}")

        except Exception as e:
            logger.error(f"Architect 输出处理失败: {e}")
            state.error_message = f"设计阶段失败: {str(e)}"
            state.current_step = "design_error"

        return state

    def _parse_json_output(self, raw_output: str) -> Dict[str, Any]:
        """解析 JSON 输出

        Args:
            raw_output: LLM 原始输出

        Returns:
            解析后的字典
        """
        from core.tools import parse_json_response
        return parse_json_response(raw_output)

    def execute(self, state: RefactorState, llm) -> RefactorState:
        """执行设计任务

        Args:
            state: 当前状态
            llm: LLM 实例

        Returns:
            更新后的状态
        """
        # from langchain.schema import HumanMessage, SystemMessage
        from langchain_core.messages import HumanMessage, SystemMessage

        logger.info("=== Architect Agent 开始设计 ===")

        try:
            prompts = self.build_prompt(state)
            messages = [
                SystemMessage(content=prompts["system"]),
                HumanMessage(content=prompts["user"])
            ]

            response = llm.invoke(messages)
            logger.info(f"Architect 原始输出:\n{response.content}\n")
            state = self.process_output(response.content, state)

            logger.info("=== Architect Agent 设计完成 ===")
            return state

        except Exception as e:
            logger.error(f"Architect Agent 执行失败: {e}")
            state.error_message = str(e)
            state.current_step = "design_error"
            return state
