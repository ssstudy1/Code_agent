# -*- coding: utf-8 -*-
"""
Coder Agent 模块

全栈开发工程师：执行具体编码工作。

职责：
1. 根据架构设计重写代码
2. 遵循最佳实践（Type Hints、Docstring、异常处理）
3. 修复测试/审查阶段发现的问题
"""

from typing import Dict, Any

from core.state import RefactorState
from core.prompts import build_coder_prompt
from core.tools import extract_code_block, validate_python_syntax
from utils.logger import logger


class CoderAgent:
    """全栈开发工程师 Agent

    负责执行具体编码工作。
    """

    def __init__(self, llm=None):
        """初始化 Coder Agent

        Args:
            llm: 可选的 LLM 实例
        """
        self.name = "Coder"
        self.llm = llm

    def build_prompt(self, state: RefactorState) -> Dict[str, str]:
        """构建编码 prompt

        Args:
            state: 当前状态

        Returns:
            prompt 字典
        """
        # 构建架构结果摘要
        architect_result = {
            "strategy": state.architect_strategy,
            "new_structure": state.architect_structure,
            "libraries_to_use": state.architect_libraries,
            "guidelines": state.architect_guidelines
        }

        # 构建分析结果摘要
        analysis_result = {
            "summary": state.analysis_summary,
            "inputs": state.analysis_inputs,
            "outputs": state.analysis_outputs,
            "logic_flow": state.analysis_logic_flow,
            "issues": state.analysis_issues
        }

        return build_coder_prompt(
            architect_result=architect_result,
            analysis_result=analysis_result,
            source_code=state.source_code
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
            # 提取代码块
            code = self._extract_code(raw_output)

            # 基本语法检查
            is_valid, error_msg = validate_python_syntax(code)
            if not is_valid:
                logger.warning(f"生成的代码存在语法问题: {error_msg}")
                # 不放弃，尝试让后续阶段处理

            # 更新状态
            state.refactored_code = code
            state.current_step = "coding_done"
            state.coder_error_count += 1

            logger.info(f"编码完成，代码行数: {len(code.splitlines())}")

        except Exception as e:
            logger.error(f"Coder 输出处理失败: {e}")
            state.error_message = f"编码阶段失败: {str(e)}"
            state.current_step = "coding_error"

        return state

    def _extract_code(self, raw_output: str) -> str:
        """提取代码块

        Args:
            raw_output: LLM 原始输出

        Returns:
            提取的代码
        """
        return extract_code_block(raw_output)

    def build_fix_prompt(self, state: RefactorState, error_info: str) -> Dict[str, str]:
        """构建修复问题的 prompt

        当测试或审查失败时，使用此方法生成修复 prompt。

        Args:
            state: 当前状态
            error_info: 错误信息

        Returns:
            prompt 字典
        """
        fix_system = """你是一名高级 Python 开发工程师。

## 任务
修复以下代码中的问题。

## 要求
1. 只修改有问题的部分
2. 保持其他代码不变
3. 遵循之前的编码规范
4. 只输出代码块"""

        fix_user = f"""## 原代码
```python
{state.refactored_code}
```

## 需要修复的问题
{error_info}

请修复以上问题，只输出代码块。"""

        return {
            "system": fix_system,
            "user": fix_user
        }

    def execute(self, state: RefactorState, llm) -> RefactorState:
        """执行编码任务

        Args:
            state: 当前状态
            llm: LLM 实例

        Returns:
            更新后的状态
        """
        # from langchain.schema import HumanMessage, SystemMessage
        from langchain_core.messages import HumanMessage, SystemMessage

        logger.info("=== Coder Agent 开始编码 ===")

        try:
            prompts = self.build_prompt(state)
            messages = [
                SystemMessage(content=prompts["system"]),
                HumanMessage(content=prompts["user"])
            ]

            response = llm.invoke(messages)
            state = self.process_output(response.content, state)

            logger.info(f"编码结果：{response.content}")
            logger.info("=== Coder Agent 编码完成 ===")
            return state

        except Exception as e:
            logger.error(f"Coder Agent 执行失败: {e}")
            state.error_message = str(e)
            state.current_step = "coding_error"
            return state

    def execute_fix(self, state: RefactorState, llm, error_info: str) -> RefactorState:
        """执行修复任务

        Args:
            state: 当前状态
            llm: LLM 实例
            error_info: 错误信息

        Returns:
            更新后的状态
        """
        # from langchain.schema import HumanMessage, SystemMessage
        from langchain_core.messages import HumanMessage, SystemMessage

        logger.info(f"=== Coder Agent 开始修复 (第 {state.coder_error_count + 1} 次) ===")

        try:
            prompts = self.build_fix_prompt(state, error_info)
            messages = [
                SystemMessage(content=prompts["system"]),
                HumanMessage(content=prompts["user"])
            ]

            response = llm.invoke(messages)
            state = self.process_output(response.content, state)

            logger.info("=== Coder Agent 修复完成 ===")
            return state

        except Exception as e:
            logger.error(f"Coder Agent 修复失败: {e}")
            state.error_message = str(e)
            state.current_step = "coding_error"
            return state
