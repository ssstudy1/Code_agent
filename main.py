# -*- coding: utf-8 -*-
"""
RefactorSquad 主入口模块

使用 LangGraph 构建多 Agent 协作工作流。

工作流：
分析(Analyst) -> 设计(Architect) -> 开发(Coder) -> 审查(Reviewer)
                                      ^              |
                                      |_____修复_____|

设计原则：
- 状态驱动：所有 Agent 共享 RefactorState
- 循环迭代：审查失败时回退到开发阶段
- 可追溯：每个步骤都有日志记录
"""

import sys
from typing import Dict, Any, List
from pathlib import Path

from langgraph.graph import StateGraph, END
# from langgraph.graph import Graph
from langchain_openai import ChatOpenAI

from config import get_config, setup_logging
from core.state import RefactorState, create_initial_state, get_state_summary
from core.tools import save_to_file
from agents import AnalystAgent, ArchitectAgent, CoderAgent, ReviewerAgent
from utils.logger import logger


class RefactorSquad:
    """RefactorSquad 主类

    负责初始化和执行多 Agent 协作流程。
    """

    def __init__(self, verbose: bool = False):
        """初始化 RefactorSquad

        Args:
            verbose: 是否输出详细日志
        """
        # 初始化配置和日志
        setup_logging(verbose=verbose)
        self.config = get_config()

        # 初始化 LLM
        self.llm = ChatOpenAI(
            model=self.config.llm.model,
            temperature=self.config.llm.temperature,
            max_tokens=self.config.llm.max_tokens,
            base_url=self.config.llm.base_url,
            api_key=self.config.llm.api_key
        )

        # 初始化 Agent
        self.analyst = AnalystAgent(llm=self.llm)
        self.architect = ArchitectAgent(llm=self.llm)
        self.coder = CoderAgent(llm=self.llm)
        self.reviewer = ReviewerAgent(llm=self.llm)

        # 构建工作流图
        self.graph = self._build_graph()

        logger.info("RefactorSquad 初始化完成")

    def _ensure_state(self, state: Any) -> RefactorState:
        """将 LangGraph 返回状态统一转换为 RefactorState。"""
        if isinstance(state, RefactorState):
            return state

        if isinstance(state, dict):
            try:
                # Pydantic v2
                return RefactorState.model_validate(state)
            except AttributeError:
                # Pydantic v1
                return RefactorState.parse_obj(state)

        raise TypeError(f"不支持的状态类型: {type(state)}")

    def _build_graph(self) -> StateGraph:
        """构建 LangGraph 工作流

        Returns:
            配置好的状态图
        """
        workflow = StateGraph(RefactorState)

        # 添加节点
        workflow.add_node("analyze", self._analyze)
        workflow.add_node("design", self._design)
        workflow.add_node("develop", self._develop)
        workflow.add_node("review", self._review)
        workflow.add_node("fix_develop", self._fix_develop)

        # 设置边
        workflow.set_entry_point("analyze")
        workflow.add_edge("analyze", "design")
        workflow.add_edge("design", "develop")
        workflow.add_edge("develop", "review")
        workflow.add_edge("fix_develop", "review")

        # 审查循环：失败则返回开发
        workflow.add_conditional_edges(
            "review",
            self._should_fix_review,
            {
                "fix": "fix_develop",
                "pass": END
            }
        )

        return workflow.compile()

    def _analyze(self, state: RefactorState) -> RefactorState:
        """分析阶段"""
        logger.info("[阶段] 分析")
        return self.analyst.execute(state, self.llm)

    def _design(self, state: RefactorState) -> RefactorState:
        """设计阶段"""
        logger.info("[阶段] 设计")
        return self.architect.execute(state, self.llm)

    def _develop(self, state: RefactorState) -> RefactorState:
        """开发阶段"""
        logger.info("[阶段] 开发")
        return self.coder.execute(state, self.llm)

    def _review(self, state: RefactorState) -> RefactorState:
        """审查阶段"""
        logger.info("[阶段] 审查")
        return self.reviewer.execute(state, self.llm)

    def _fix_develop(self, state: RefactorState) -> RefactorState:
        """修复开发阶段

        根据审查错误信息进行修复。
        """
        logger.info(f"[阶段] 修复开发 (错误计数: {state.coder_error_count})")

        # 检查是否超过最大重试次数
        if state.coder_error_count >= state.max_retries:
            logger.error("达到最大重试次数，终止流程")
            state.error_message = "达到最大重试次数"
            state.current_step = "max_retries_exceeded"
            return state

        # 生成错误信息
        error_info = self._generate_error_info(state)
        return self.coder.execute_fix(state, self.llm, error_info)

    def _generate_error_info(self, state: RefactorState) -> str:
        """生成错误信息摘要

        Args:
            state: 当前状态

        Returns:
            错误信息字符串
        """
        errors = []

        # 从审查结果获取错误
        if state.reviewer_status == "REJECTED":
            errors.append(f"审查拒绝: {state.reviewer_comments}")

        return "\n\n".join(errors) if errors else "未知错误"

    def _should_fix_review(self, state: RefactorState) -> str:
        """判断审查是否需要修复

        Args:
            state: 当前状态

        Returns:
            "fix" 或 "pass"
        """
        if state.reviewer_status == "REJECTED":
            logger.warning("审查拒绝，需要修复")
            return "fix"
        return "pass"

    def run(
        self,
        source_code: str,
        source_file_name: str = None,
        user_description: str = None
    ) -> RefactorState:
        """运行重构流程

        Args:
            source_code: 源代码
            source_file_name: 文件名
            user_description: 用户描述

        Returns:
            最终状态
        """
        logger.info("=" * 50)
        logger.info("开始重构任务")
        logger.info("=" * 50)

        # 创建初始状态
        initial_state = create_initial_state(
            source_code=source_code,
            source_file_name=source_file_name,
            user_description=user_description
        )

        # 执行工作流
        try:
            final_state = self._ensure_state(self.graph.invoke(initial_state))
            logger.info("重构流程完成")
            logger.info(get_state_summary(final_state))

            # 保存结果
            if final_state.refactored_code:
                logger.info("保存重构结果...")
                self._save_output(final_state)

            return final_state

        except Exception as e:
            logger.error(f"run执行失败: {e}")
            initial_state.error_message = str(e)
            return initial_state

    def _save_output(self, state: RefactorState):
        """保存输出文件

        Args:
            state: 最终状态
        """
        output_dir = Path(self.config.path.output)
        output_dir.mkdir(parents=True, exist_ok=True)

        base_name = state.source_file_name or "refactored"

        # 保存重构后的代码
        code_path = output_dir / f"{base_name}_refactored.py"
        save_to_file(state.refactored_code, str(code_path))
        logger.info(f"重构代码已保存: {code_path}")

        # 保存重构报告
        report = self._generate_report(state)
        report_path = output_dir / f"{base_name}_report.md"
        save_to_file(report, str(report_path))
        logger.info(f"重构报告已保存: {report_path}")

    def _generate_report(self, state: RefactorState) -> str:
        """生成重构报告

        Args:
            state: 最终状态

        Returns:
            报告内容
        """
        report = f"""# 重构报告

## 基本信息
- 原始文件: {state.source_file_name or '未知'}
- 审查状态: {state.reviewer_status or '未完成'}
- 最终评分: {state.reviewer_score or 'N/A'}/10

## 分析阶段
- 业务概述: {state.analysis_summary or 'N/A'}
- 发现问题: {', '.join(state.analysis_issues) if state.analysis_issues else '无'}

## 设计阶段
- 重构策略: {state.architect_strategy or 'N/A'}
- 使用库: {', '.join(state.architect_libraries) if state.architect_libraries else '无'}

## 审查意见
{state.reviewer_comments or '无'}

## 重构后代码
```python
{state.refactored_code or 'N/A'}
```
"""
        return report


def main():
    """主函数"""
    import argparse

    parser = argparse.ArgumentParser(description="RefactorSquad - 智能代码重构工具")
    parser.add_argument("file", help="源代码文件路径")
    parser.add_argument("-d", "--description", help="代码功能描述", default=None)
    parser.add_argument("-v", "--verbose", action="store_true", help="详细日志")
    parser.add_argument("-o", "--output", help="输出目录", default=None)

    args = parser.parse_args()

    # 读取源代码
    source_file = Path(args.file)
    

    if not source_file.exists():
        print(f"文件不存在: {args.file}")
        sys.exit(1)

    source_code = source_file.read_text(encoding='utf-8')

    # 初始化并运行
    squad = RefactorSquad(verbose=args.verbose)

    # 可选：设置输出目录
    if args.output:
        squad.config.path.output = args.output

    # 执行重构
    state = squad.run(
        source_code=source_code,
        source_file_name=source_file.name,
        user_description=args.description
    )


    # 输出结果摘要
    print("\n" + "=" * 50)
    print("重构完成")
    print("=" * 50)
    print(f"状态: {state.current_step}")
    print(f"审查: {state.reviewer_status or '未完成'}")
    print(f"评分: {state.reviewer_score or 'N/A'}/10")

    if state.error_message:
        print(f"错误: {state.error_message}")


if __name__ == "__main__":
    main()
