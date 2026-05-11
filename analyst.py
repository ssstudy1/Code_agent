# -*- coding: utf-8 -*-
"""
Analyst Agent 模块

业务理解专家：理解代码的业务逻辑，提取核心功能。

职责：
1. 分析原始代码，忽略糟糕的格式和命名
2. 提取输入、输出和关键处理步骤
3. 标记潜在问题和 Bug
"""

from typing import Dict, Any

from core.state import RefactorState
from core.prompts import build_analyst_prompt
from core.tools import extract_language_marker
from utils.validators import validate_analyst_output
from utils.logger import logger


class AnalystAgent:
    """业务理解专家 Agent

    负责分析遗留代码的业务逻辑，提取核心功能。
    """

    def __init__(self, llm=None):
        """初始化 Analyst Agent

        Args:
            llm: 可选的 LLM 实例，默认使用基类的初始化逻辑
        """
        self.name = "Analyst"
        self.llm = llm

    def build_prompt(self, state: RefactorState) -> Dict[str, str]:
        """构建分析 prompt

        Args:
            state: 当前状态

        Returns:
            prompt 字典
        """
        language = extract_language_marker(state.source_code)

        return build_analyst_prompt(
            source_code=state.source_code,
            language=language,
            user_description=state.user_description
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
            validated = validate_analyst_output(result)

            # 更新状态
            state.analysis_summary = validated.summary
            state.analysis_inputs = validated.inputs
            state.analysis_outputs = validated.outputs
            state.analysis_logic_flow = validated.logic_flow
            state.analysis_issues = validated.issues
            state.current_step = "analysis_done"

            logger.info(f"分析完成: {validated.summary[:50]}...")

        except Exception as e:
            logger.error(f"Analyst 输出处理失败: {e}")
            state.error_message = f"分析阶段失败: {str(e)}"
            state.current_step = "analysis_error"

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
        """执行分析任务

        Args:
            state: 当前状态
            llm: LLM 实例

        Returns:
            更新后的状态
        """
        # from langchain.schema.messages import HumanMessage, SystemMessage
        from langchain_core.messages import HumanMessage, SystemMessage

        logger.info("=== Analyst Agent 开始分析 ===")

        try:
            prompts = self.build_prompt(state)
            messages = [
                SystemMessage(content=prompts["system"]),
                HumanMessage(content=prompts["user"])
            ]

            response = llm.invoke(messages)
            logger.info(f"Analyst 原始输出:\n{response.content}\n")
            state = self.process_output(response.content, state)

            logger.info("=== Analyst Agent 分析完成 ===")
            return state

        except Exception as e:
            logger.error(f"Analyst Agent 执行失败: {e}")
            state.error_message = str(e)
            state.current_step = "analysis_error"
            return state
