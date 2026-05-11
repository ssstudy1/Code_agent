# -*- coding: utf-8 -*-
"""
LangGraph 状态定义模块

定义多 Agent 协作流程中传递的状态数据结构。
使用 Pydantic 模型确保类型安全和数据验证。

设计原则：
- 所有 Agent 共享同一状态，清晰定义每个阶段的字段
- 状态转换遵循：分析 -> 设计 -> 开发 -> 测试 -> 审查 -> 交付
"""

from typing import Any, Dict, List, Optional, Literal
from pydantic import BaseModel, Field
from utils.logger import logger


class RefactorState(BaseModel):
    """重构流程全局状态

    本状态在所有 Agent 之间共享，记录整个重构流程的上下文。
    字段按流程阶段分组，便于追踪和调试。
    """

    # ==================== 初始化阶段 ====================
    source_code: str = Field(default="", description="原始源代码")
    source_file_name: Optional[str] = Field(default=None, description="原始文件名")
    user_description: Optional[str] = Field(default=None, description="用户提供的功能描述")

    # ==================== 分析阶段 (Analyst) ====================
    analysis_summary: Optional[str] = Field(default=None, description="业务逻辑概述")
    analysis_inputs: List[str] = Field(default_factory=list, description="输入参数")
    analysis_outputs: List[str] = Field(default_factory=list, description="输出参数")
    analysis_logic_flow: List[str] = Field(default_factory=list, description="逻辑流程")
    analysis_issues: List[str] = Field(default_factory=list, description="发现的问题")

    # ==================== 设计阶段 (Architect) ====================
    architect_strategy: Optional[str] = Field(default=None, description="重构策略")
    architect_structure: List[str] = Field(default_factory=list, description="新函数结构")
    architect_libraries: List[str] = Field(default_factory=list, description="依赖库")
    architect_guidelines: Optional[str] = Field(default=None, description="编码规范")

    # ==================== 开发阶段 (Coder) ====================
    refactored_code: Optional[str] = Field(default=None, description="重构后的代码")
    coder_error_count: int = Field(default=0, description="编码错误计数（用于重试）")

    # ==================== 测试阶段 (QA) ====================
    test_code: Optional[str] = Field(default=None, description="生成的测试代码")
    test_result: Optional[Dict[str, Any]] = Field(default=None, description="测试结果")
    test_error_count: int = Field(default=0, description="测试失败计数（用于重试）")

    # ==================== 审查阶段 (Reviewer) ====================
    reviewer_status: Optional[Literal["APPROVED", "REJECTED"]] = Field(default=None, description="审查状态")
    reviewer_score: Optional[float] = Field(default=None, description="评分")
    reviewer_comments: Optional[str] = Field(default=None, description="审查意见")
    reviewer_security: Optional[Literal["PASS", "FAIL"]] = Field(default=None, description="安全检查")

    # ==================== 元数据 ====================
    current_step: str = Field(default="init", description="当前流程步骤")
    error_message: Optional[str] = Field(default=None, description="错误信息")
    max_retries: int = Field(default=3, description="最大重试次数")

    class Config:
        """Pydantic 配置"""
        arbitrary_types_allowed = True


def create_initial_state(
    source_code: str,
    source_file_name: Optional[str] = None,
    user_description: Optional[str] = None
) -> RefactorState:
    """创建初始状态

    Args:
        source_code: 源代码内容
        source_file_name: 源代码文件名
        user_description: 用户描述（可选）

    Returns:
        初始化后的状态对象
    """
    logger.info(f"创建重构任务，文件: {source_file_name}")
    return RefactorState(
        source_code=source_code,
        source_file_name=source_file_name,
        user_description=user_description,
        current_step="init"
    )


def get_state_summary(state: RefactorState) -> str:
    """获取状态摘要（用于调试）

    Args:
        state: 当前状态

    Returns:
        格式化的状态摘要
    """
    return f"""
    ===== RefactorSquad 状态摘要 =====
    阶段: {state.current_step}
    文件: {state.source_file_name}
    分析: {'✓' if state.analysis_summary else '○'}
    设计: {'✓' if state.architect_strategy else '○'}
    代码: {'✓' if state.refactored_code else '○'}
    测试: {'✓' if state.test_result else '○'}
    审查: {state.reviewer_status or '○'}
    =================================
    """
