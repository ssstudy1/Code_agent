# -*- coding: utf-8 -*-
"""
Agent 基类模块

定义所有 Agent 的抽象基类，包含通用功能：
- LLM 调用
- 结果解析
- 错误处理
- 日志记录

设计原则：
- 模板方法模式：定义流程骨架，子类实现具体业务逻辑
- 高内聚低耦合：通用逻辑在基类，差异化逻辑在子类
"""

from abc import ABC, abstractmethod
from typing import Any, Dict, Optional
import json

from langchain_openai import ChatOpenAI
# from langchain.schema import HumanMessage, SystemMessage
from langchain_core.messages import HumanMessage, SystemMessage

from config import get_config
from core.state import RefactorState
from core.tools import parse_json_response, extract_code_block
from utils.logger import logger


class BaseAgent(ABC):
    """Agent 抽象基类

    所有具体 Agent 都应继承此类，并实现特定的方法。
    """

    def __init__(self, name: str, model: Optional[str] = None):
        """初始化 Agent

        Args:
            name: Agent 名称
            model: 使用的模型名称，None 则使用配置默认值
        """
        self.name = name
        config = get_config()

        self.llm = ChatOpenAI(
            model=model or config.llm.model,
            temperature=config.llm.temperature,
            max_tokens=config.llm.max_tokens,
            base_url=config.llm.base_url,
            api_key=config.llm.api_key
        )

        logger.info(f"Agent [{name}] 初始化完成，使用模型: {model or config.llm.model}")

    @abstractmethod
    def build_prompt(self, state: RefactorState) -> Dict[str, str]:
        """构建 prompt

        由子类实现，构建发送给 LLM 的提示词。

        Args:
            state: 当前状态

        Returns:
            包含 system 和 user 消息的字典
        """
        pass

    @abstractmethod
    def process_output(self, output: str, state: RefactorState) -> RefactorState:
        """处理 LLM 输出

        由子类实现，解析 LLM 返回并更新状态。

        Args:
            output: LLM 原始输出
            state: 当前状态

        Returns:
            更新后的状态
        """
        pass

    def execute(self, state: RefactorState) -> RefactorState:
        """执行 Agent 任务

        模板方法：构建 prompt -> 调用 LLM -> 处理输出

        Args:
            state: 当前状态

        Returns:
            更新后的状态
        """
        logger.info(f"=== Agent [{self.name}] 开始执行 ===")

        try:
            # 1. 构建 prompt
            prompts = self.build_prompt(state)
            messages = [
                SystemMessage(content=prompts["system"]),
                HumanMessage(content=prompts["user"])
            ]

            # 2. 调用 LLM
            logger.debug(f"[{self.name}] 发送请求到 LLM...")
            response = self.llm.invoke(messages)
            raw_output = response.content
            logger.debug(f"[{self.name}] 收到 LLM 响应，长度: {len(raw_output)}")

            # 3. 处理输出
            state = self.process_output(raw_output, state)

            logger.info(f"=== Agent [{self.name}] 执行完成 ===")
            return state

        except Exception as e:
            logger.error(f"Agent [{self.name}] 执行失败: {e}")
            state.error_message = str(e)
            state.current_step = f"{self.name}_error"
            return state

    def _parse_json_output(self, raw_output: str) -> Dict[str, Any]:
        """解析 JSON 输出

        Args:
            raw_output: LLM 原始输出

        Returns:
            解析后的字典
        """
        return parse_json_response(raw_output)

    def _extract_code(self, raw_output: str) -> str:
        """提取代码块

        Args:
            raw_output: LLM 原始输出

        Returns:
            提取的代码
        """
        return extract_code_block(raw_output)


class AgentFactory:
    """Agent 工厂类

    负责创建和管理 Agent 实例。
    """

    _agents: Dict[str, BaseAgent] = {}

    @classmethod
    def register(cls, name: str, agent: BaseAgent):
        """注册 Agent

        Args:
            name: Agent 名称
            agent: Agent 实例
        """
        cls._agents[name] = agent
        logger.debug(f"Agent [{name}] 已注册")

    @classmethod
    def get(cls, name: str) -> Optional[BaseAgent]:
        """获取 Agent

        Args:
            name: Agent 名称

        Returns:
            Agent 实例，不存在返回 None
        """
        return cls._agents.get(name)

    @classmethod
    def list_agents(cls) -> list:
        """列出所有注册的 Agent"""
        return list(cls._agents.keys())
