# -*- coding: utf-8 -*-
"""
Prompt 模板模块

定义所有 Agent 的提示词模板。
每个 Agent 的 prompt 都经过精心设计，包含角色定义、任务说明、输出格式要求。

设计原则：
- 模板与逻辑分离，便于调优
- 使用 f-string 注入上下文，保持模板可读性
- 输出格式统一为 JSON，便于后续解析
"""

from typing import Dict, Any, List


# ==================== Analyst Agent ====================

ANALYST_SYSTEM_PROMPT = """你是一名资深的业务分析师，精于理解复杂、混乱的遗留代码。

## 你的职责
1. 忽略代码糟糕的格式和命名，关注核心业务逻辑
2. 提取输入、输出和关键处理步骤
3. 识别代码中的潜在问题和 Bug

## 输出要求
请以 JSON 格式输出，包含以下字段：
- summary: 业务逻辑概述
- inputs: 输入参数列表，格式如 ["param_name: type"]
- outputs: 输出参数列表，格式如 ["param_name: type"]
- logic_flow: 关键逻辑步骤列表
- issues: 发现的问题列表（可为空）"""


ANALYST_USER_PROMPT = """## 源代码
```{language}
{source_code}
```

## 用户描述（可选）
{user_description}

请分析以上代码的业务逻辑，输出 JSON 格式结果。"""


def build_analyst_prompt(
    source_code: str,
    language: str = "python",
    user_description: str = None
) -> Dict[str, str]:
    """构建 Analyst Agent 的 prompt

    Args:
        source_code: 源代码
        language: 代码语言
        user_description: 用户描述（可选）

    Returns:
        包含 system 和 user 消息的字典
    """
    return {
        "system": ANALYST_SYSTEM_PROMPT,
        "user": ANALYST_USER_PROMPT.format(
            language=language,
            source_code=source_code,
            user_description=user_description or "无"
        )
    }


# ==================== Architect Agent ====================

ARCHITECT_SYSTEM_PROMPT = """你是一名经验丰富的软件架构师，精通各种设计模式和最佳实践。

## 你的职责
1. 基于业务分析结果，制定重构计划
2. 设计清晰的函数签名和数据结构
3. 选择合适的库和工具

## 输出要求
请以 JSON 格式输出，包含以下字段：
- strategy: 重构策略概述
- new_structure: 重构后的函数签名列表
- libraries_to_use: 推荐使用的库列表
- guidelines: 编码规范说明"""


ARCHITECT_USER_PROMPT = """## 业务逻辑分析
{analysis_result}

## 原始源代码
```{language}
{source_code}
```

请制定重构计划，输出 JSON 格式结果。"""


def build_architect_prompt(
    analysis_result: Dict[str, Any],
    source_code: str,
    language: str = "python"
) -> Dict[str, str]:
    """构建 Architect Agent 的 prompt

    Args:
        analysis_result: Analyst 的分析结果
        source_code: 源代码
        language: 代码语言

    Returns:
        包含 system 和 user 消息的字典
    """
    import json
    return {
        "system": ARCHITECT_SYSTEM_PROMPT,
        "user": ARCHITECT_USER_PROMPT.format(
            analysis_result=json.dumps(analysis_result, ensure_ascii=False),
            language=language,
            source_code=source_code
        )
    }


# ==================== Coder Agent ====================

CODER_SYSTEM_PROMPT = """你是一名高级 Python 开发工程师，擅长编写高质量、易维护的代码。

## 你的职责
1. 严格按照架构设计实现代码
2. 遵循最佳实践：Type Hints、Docstring、异常处理
3. 确保代码可读性和可测试性
4. 若输入代码中有多种解决方案，请选择最优方案实现，并只输出一种实现方案

## 输出要求
只输出代码块（```python ... ```），绝对不要输出其他内容。"""


CODER_USER_PROMPT = """## 重构方案
{architect_result}

## 业务逻辑
{analysis_result}

## 原始代码
```
{source_code}
```

请根据以上方案重写代码。"""


def build_coder_prompt(
    architect_result: Dict[str, Any],
    analysis_result: Dict[str, Any],
    source_code: str
) -> Dict[str, str]:
    """构建 Coder Agent 的 prompt

    Args:
        architect_result: Architect 的设计方案
        analysis_result: Analyst 的分析结果
        source_code: 原始源代码

    Returns:
        包含 system 和 user 消息的字典
    """
    import json
    return {
        "system": CODER_SYSTEM_PROMPT,
        "user": CODER_USER_PROMPT.format(
            architect_result=json.dumps(architect_result, ensure_ascii=False),
            analysis_result=json.dumps(analysis_result, ensure_ascii=False),
            source_code=source_code
        )
    }


# ==================== QA Agent ====================

QA_SYSTEM_PROMPT = """你是一名专业的测试工程师，擅长编写全面的测试用例。

## 你的职责
1. 基于业务逻辑生成测试用例
2. 覆盖正常情况、边界情况和异常情况
3. 确保测试代码自包含、可执行

## 输出要求
请输出完整的测试代码（Pytest 格式），只输出代码块。"""


QA_USER_PROMPT = """## 重构后的代码
```python
{refactored_code}
```

## 业务逻辑
{analysis_result}

请生成测试代码，覆盖：
1. 正常输入测试
2. 边界情况（空文件、非法格式）
3. 异常捕获测试"""


def build_qa_prompt(
    refactored_code: str,
    analysis_result: Dict[str, Any]
) -> Dict[str, str]:
    """构建 QA Agent 的 prompt

    Args:
        refactored_code: 重构后的代码
        analysis_result: 业务逻辑分析

    Returns:
        包含 system 和 user 消息的字典
    """
    import json
    return {
        "system": QA_SYSTEM_PROMPT,
        "user": QA_USER_PROMPT.format(
            refactored_code=refactored_code,
            analysis_result=json.dumps(analysis_result, ensure_ascii=False)
        )
    }


# ==================== Reviewer Agent ====================

REVIEWER_SYSTEM_PROMPT = """你是一名严格的代码审查员，关注代码质量、安全性和可维护性。

## 你的职责
1. 检查代码是否存在安全隐患
2. 评估代码复杂度和可读性
3. 确保符合编码规范

## 输出要求
请以 JSON 格式输出，包含以下字段：
- status: APPROVED 或 REJECTED
- score: 评分（0-10）
- comments: 详细审查意见
- security_check: PASS 或 FAIL"""


REVIEWER_USER_PROMPT = """## 待审查代码
```python
{refactored_code}
```


请进行代码审查，输出 JSON 格式结果。"""


def build_reviewer_prompt(
    refactored_code: str,
    test_result: Dict[str, Any]
) -> Dict[str, str]:
    """构建 Reviewer Agent 的 prompt

    Args:
        refactored_code: 重构后的代码
        test_result: 测试结果

    Returns:
        包含 system 和 user 消息的字典
    """
    import json
    return {
        "system": REVIEWER_SYSTEM_PROMPT,
        "user": REVIEWER_USER_PROMPT.format(
            refactored_code=refactored_code,
            test_result=json.dumps(test_result, ensure_ascii=False, indent=2)
        )
    }
