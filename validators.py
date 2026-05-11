# -*- coding: utf-8 -*-
"""
数据校验模块

提供各类数据校验功能，确保各 Agent 之间传递的数据格式正确。
设计原则：高内聚，每个校验函数专注单一职责。
"""

from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field, ValidationError, field_validator
from loguru import logger


class AnalystOutput(BaseModel):
    """Analyst Agent 输出数据模型"""
    summary: str = Field(..., description="业务逻辑概述")
    inputs: List[str] = Field(..., description="输入参数列表")
    outputs: List[str] = Field(..., description="输出参数列表")
    logic_flow: List[str] = Field(..., description="逻辑流程步骤")
    issues: List[str] = Field(default_factory=list, description="发现的问题")

    @field_validator("inputs", "outputs", "logic_flow")
    @classmethod
    def check_not_empty(cls, v: List[str]) -> List[str]:
        if not v:
            raise ValueError("列表不能为空")
        return v


class ArchitectOutput(BaseModel):
    """Architect Agent 输出数据模型"""
    strategy: str = Field(..., description="重构策略")
    new_structure: List[str] = Field(..., description="新函数结构列表")
    libraries_to_use: List[str] = Field(default_factory=list, description="依赖库")
    guidelines: str = Field(..., description="编码规范")


class ReviewerOutput(BaseModel):
    """Reviewer Agent 输出数据模型"""
    status: str = Field(..., description="审查状态 APPROVED/REJECTED")
    score: float = Field(..., ge=0, le=10, description="评分 0-10")
    comments: str = Field(..., description="审查意见")
    security_check: str = Field(..., description="安全检查结果 PASS/FAIL")


class TestResult(BaseModel):
    """测试结果模型"""
    passed: bool = Field(..., description="是否通过")
    total_tests: int = Field(..., ge=0, description="总测试数")
    passed_tests: int = Field(..., ge=0, description="通过测试数")
    failed_tests: int = Field(default=0, ge=0, description="失败测试数")
    error_message: Optional[str] = Field(default=None, description="错误信息")


def validate_analyst_output(data: Dict[str, Any]) -> AnalystOutput:
    """校验 Analyst Agent 输出

    Args:
        data: 原始输出数据

    Returns:
        校验后的模型实例

    Raises:
        ValidationError: 数据格式错误
    """
    try:
        return AnalystOutput(**data)
    except ValidationError as e:
        logger.error(f"Analyst 输出校验失败: {e}")
        raise


def validate_architect_output(data: Dict[str, Any]) -> ArchitectOutput:
    """校验 Architect Agent 输出

    Args:
        data: 原始输出数据

    Returns:
        校验后的模型实例
    """
    try:
        return ArchitectOutput(**data)
    except ValidationError as e:
        logger.error(f"Architect 输出校验失败: {e}")
        raise


def validate_reviewer_output(data: Dict[str, Any]) -> ReviewerOutput:
    """校验 Reviewer Agent 输出

    Args:
        data: 原始输出数据

    Returns:
        校验后的模型实例
    """
    try:
        status = data.get("status", "").upper()
        if status not in ("APPROVED", "REJECTED"):
            raise ValueError(f"无效的审查状态: {status}")
        data["status"] = status

        security = data.get("security_check", "").upper()
        if security not in ("PASS", "FAIL"):
            raise ValueError(f"无效的安全检查结果: {security}")
        data["security_check"] = security

        return ReviewerOutput(**data)
    except ValidationError as e:
        logger.error(f"Reviewer 输出校验失败: {e}")
        raise


def validate_source_code(code: str) -> bool:
    """校验源代码格式基本正确

    Args:
        code: 源代码字符串

    Returns:
        是否通过基本校验
    """
    if not code or not code.strip():
        logger.warning("源代码为空")
        return False

    # 检查基本语法特征
    # 1. 检查括号匹配
    for char in ['()', '[]', '{}']:
        open_count = code.count(char[0])
        close_count = code.count(char[1])
        if open_count != close_count:
            logger.warning(f"括号 {char} 不匹配: 开 {open_count}, 闭 {close_count}")
            return False

    return True
