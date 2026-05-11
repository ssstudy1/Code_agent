# -*- coding: utf-8 -*-
"""
工具函数模块

提供 Agent 协作过程中需要的辅助功能：
- 文件读写
- AST 语法树解析
- 代码格式化检查
- JSON 解析

设计原则：工具函数应该是纯函数，便于测试和复用
"""

import ast
import json
import re
import tempfile
from typing import Any, Dict, List, Optional, Tuple
from pathlib import Path

from utils.logger import logger
from utils.validators import validate_source_code


def parse_json_response(text: str) -> Dict[str, Any]:
    """从 LLM 输出中解析 JSON

    LLM 可能返回带 markdown 代码块的 JSON，本函数尝试提取并解析。

    Args:
        text: LLM 原始输出

    Returns:
        解析后的字典

    Raises:
        ValueError: 无法解析 JSON
    """
    # 尝试直接解析
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    # 尝试从 markdown 代码块中提取
    patterns = [
        r'```json\s*([\s\S]*?)\s*```',  # ```json ... ```
        r'```\s*([\s\S]*?)\s*```',       # ``` ... ```
    ]

    for pattern in patterns:
        match = re.search(pattern, text)
        if match:
            json_str = match.group(1).strip()
            try:
                return json.loads(json_str)
            except json.JSONDecodeError:
                continue

    # 尝试提取 JSON 对象（不完整的 JSON）
    # 查找第一个 { 到最后一个 }
    start = text.find('{')
    end = text.rfind('}')
    if start != -1 and end != -1 and end > start:
        json_str = text[start:end+1]
        try:
            return json.loads(json_str)
        except json.JSONDecodeError as e:
            logger.error(f"JSON 解析失败: {e}, 原始文本: {text[:200]}...")
            raise ValueError(f"无法解析 JSON 响应: {text[:200]}")

    raise ValueError(f"无法从文本中提取 JSON: {text[:200]}")


def extract_code_block(text: str) -> str:
    """从文本中提取代码块

    Args:
        text: 包含代码块的文本

    Returns:
        提取出的代码内容
    """
    # 匹配 ```python 或 ``` 包裹的代码块
    pattern = r'```(?:python)?\s*([\s\S]*?)\s*```'
    match = re.search(pattern, text)

    if match:
        return match.group(1).strip()

    # 如果没有代码块，直接返回原文本
    return text.strip()


def analyze_python_ast(code: str) -> Dict[str, Any]:
    """分析 Python 代码的 AST

    提取函数、类、导入等信息，作为补充上下文。

    Args:
        code: Python 源代码

    Returns:
        包含分析结果的字典
    """
    try:
        tree = ast.parse(code)
    except SyntaxError as e:
        logger.warning(f"AST 解析失败: {e}")
        return {"error": str(e)}

    functions = []
    classes = []
    imports = []

    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef):
            args = [arg.arg for arg in node.args.args]
            functions.append({
                "name": node.name,
                "args": args,
                "line": node.lineno
            })
        elif isinstance(node, ast.ClassDef):
            methods = [
                m.name for m in node.body
                if isinstance(m, ast.FunctionDef) and not m.name.startswith('_')
            ]
            classes.append({
                "name": node.name,
                "methods": methods,
                "line": node.lineno
            })
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            else:
                names = [node.module] if node.module else []
            imports.extend(names)

    return {
        "functions": functions,
        "classes": classes,
        "imports": imports[:20]  # 限制数量
    }


def get_ast_summary(code: str) -> str:
    """获取 AST 分析的简洁摘要

    Args:
        code: Python 源代码

    Returns:
        格式化的摘要字符串
    """
    info = analyze_python_ast(code)

    if "error" in info:
        return f"AST 解析错误: {info['error']}"

    parts = []

    if info["imports"]:
        parts.append(f"导入: {', '.join(info['imports'][:5])}")

    if info["classes"]:
        class_names = [c["name"] for c in info["classes"]]
        parts.append(f"类: {', '.join(class_names)}")

    if info["functions"]:
        func_names = [f["name"] for f in info["functions"]]
        parts.append(f"函数: {', '.join(func_names)}")

    return " | ".join(parts) if parts else "无有效代码结构"


def validate_python_syntax(code: str) -> Tuple[bool, Optional[str]]:
    """验证 Python 代码语法

    Args:
        code: Python 源代码

    Returns:
        (是否有效, 错误信息)
    """
    try:
        ast.parse(code)
        return True, None
    except SyntaxError as e:
        return False, f"语法错误 at line {e.lineno}: {e.msg}"


def save_to_file(content: str, file_path: str) -> bool:
    """保存内容到文件

    Args:
        content: 文件内容
        file_path: 文件路径

    Returns:
        是否成功
    """
    try:
        path = Path(file_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding='utf-8')
        logger.info(f"文件已保存: {file_path}")
        return True
    except Exception as e:
        logger.error(f"文件保存失败: {e}")
        return False


def read_file_safe(file_path: str) -> Optional[str]:
    """安全读取文件

    Args:
        file_path: 文件路径

    Returns:
        文件内容，失败返回 None
    """
    try:
        path = Path(file_path)
        return path.read_text(encoding='utf-8')
    except Exception as e:
        logger.error(f"文件读取失败: {e}")
        return None


def create_temp_file(content: str, suffix: str = ".py") -> Optional[str]:
    """创建临时文件

    Args:
        content: 文件内容
        suffix: 文件后缀

    Returns:
        临时文件路径，失败返回 None
    """
    try:
        with tempfile.NamedTemporaryFile(
            mode='w',
            suffix=suffix,
            delete=False,
            encoding='utf-8'
        ) as f:
            f.write(content)
            return f.name
    except Exception as e:
        logger.error(f"创建临时文件失败: {e}")
        return None


def extract_language_marker(code: str) -> str:
    """从代码中提取语言标记

    Args:
        code: 源代码

    Returns:
        语言名称（默认 python）
    """
    # 检查常见的语言标记
    patterns = [
        (r'#\s*language:\s*(\w+)', 1),
        (r'```(\w+)', 1),
    ]

    for pattern, group in patterns:
        match = re.search(pattern, code, re.IGNORECASE)
        if match:
            return match.group(group).lower()

    return "python"
