# -*- coding: utf-8 -*-
"""
Reviewer Agent 模块

代码审查员：进行最终代码审查。

职责：
1. 检查代码安全性（SQL 注入、硬编码密钥等）
2. 评估代码复杂度和可读性
3. 检查是否符合编码规范
4. 给出评分和修改建议
"""

from typing import Dict, Any

from core.state import RefactorState
from core.prompts import build_reviewer_prompt
from utils.validators import validate_reviewer_output
from utils.logger import logger


class ReviewerAgent:
    """代码审查员 Agent

    负责代码审查和质量评估。
    """

    def __init__(self, llm=None):
        """初始化 Reviewer Agent

        Args:
            llm: 可选的 LLM 实例
        """
        self.name = "Reviewer"
        self.llm = llm

    def build_prompt(self, state: RefactorState) -> Dict[str, str]:
        """构建审查 prompt

        Args:
            state: 当前状态

        Returns:
            prompt 字典
        """
        # 构建测试结果摘要
        test_result = {
            "passed": state.test_result.get("passed", False) if state.test_result else False,
            "output": state.test_result.get("output", "")[:500] if state.test_result else ""
        }

        return build_reviewer_prompt(
            refactored_code=state.refactored_code or "",
            test_result=test_result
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
            validated = validate_reviewer_output(result)

            # 更新状态
            state.reviewer_status = validated.status
            state.reviewer_score = validated.score
            state.reviewer_comments = validated.comments
            state.reviewer_security = validated.security_check

            if validated.status == "APPROVED":
                state.current_step = "review_passed"
                logger.info(f"审查通过 ✓ 评分: {validated.score}/10")
            else:
                state.current_step = "review_rejected"
                logger.warning(f"审查拒绝 ✗ 评分: {validated.score}/10")

            logger.debug(f"审查意见: {validated.comments}")

        except Exception as e:
            logger.error(f"Reviewer 输出处理失败: {e}")
            state.error_message = f"审查阶段失败: {str(e)}"
            state.current_step = "review_error"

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

    def check_security(self, code: str) -> Dict[str, Any]:
        """静态安全检查

        快速检查明显的安全问题。

        Args:
            code: 待检查代码

        Returns:
            检查结果
        """
        issues = []

        # 检查硬编码密钥
        import re
        patterns = [
            (r'password\s*=\s*["\'].+["\']', "可能存在硬编码密码"),
            (r'api[_-]?key\s*=\s*["\'].+["\']', "可能存在硬编码 API Key"),
            (r'secret\s*=\s*["\'].+["\']', "可能存在硬编码密钥"),
            (r'token\s*=\s*["\'].+["\']', "可能存在硬编码 Token"),
        ]

        for pattern, msg in patterns:
            if re.search(pattern, code, re.IGNORECASE):
                issues.append(msg)

        # 检查 SQL 注入风险
        if re.search(r'execute\s*\(\s*["\'].*%s', code):
            issues.append("可能存在 SQL 注入风险")

        # 检查命令执行风险
        if re.search(r'os\.system\s*\(|subprocess\.\w+\s*\(\s*os\.environ', code):
            issues.append("可能存在命令注入风险")

        return {
            "passed": len(issues) == 0,
            "issues": issues
        }

    def execute(self, state: RefactorState, llm) -> RefactorState:
        """执行审查任务

        Args:
            state: 当前状态
            llm: LLM 实例

        Returns:
            更新后的状态
        """
        # from langchain.schema import HumanMessage, SystemMessage
        from langchain_core.messages import HumanMessage, SystemMessage

        logger.info("=== Reviewer Agent 开始审查 ===")

        try:
            # 1. 快速静态安全检查
            if state.refactored_code:
                security_check = self.check_security(state.refactored_code)
                if not security_check["passed"]:
                    logger.warning(f"静态安全检查发现问题: {security_check['issues']}")

            # 2. LLM 审查
            prompts = self.build_prompt(state)
            messages = [
                SystemMessage(content=prompts["system"]),
                HumanMessage(content=prompts["user"])
            ]

            response = llm.invoke(messages)
            logger.info(f"Reviewer 原始输出:\n{response.content}\n")
            state = self.process_output(response.content, state)

            logger.info("=== Reviewer Agent 审查完成 ===")
            return state

        except Exception as e:
            logger.error(f"Reviewer Agent 执行失败: {e}")
            state.error_message = str(e)
            state.current_step = "review_error"
            return state
