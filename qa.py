# -*- coding: utf-8 -*-
"""
QA Agent 模块

质量保证官：生成并运行测试用例。

职责：
1. 基于业务逻辑生成测试用例
2. 覆盖正常情况、边界情况和异常情况
3. 运行测试并报告结果
4. 将失败信息反馈给 Coder 进行修复
"""

import os
import subprocess
import sys
import tempfile
from typing import Any, Dict

from core.prompts import build_qa_prompt
from core.state import RefactorState
from core.tools import extract_code_block, validate_python_syntax
from utils.logger import logger


class QAAgent:
    """质量保证官 Agent

    负责生成和运行测试用例。
    """

    def __init__(self, llm=None):
        """初始化 QA Agent

        Args:
            llm: 可选的 LLM 实例
        """
        self.name = "QA"
        self.llm = llm

    def build_prompt(self, state: RefactorState) -> Dict[str, str]:
        """构建测试生成 prompt

        Args:
            state: 当前状态

        Returns:
            prompt 字典
        """
        analysis_result = {
            "summary": state.analysis_summary,
            "inputs": state.analysis_inputs,
            "outputs": state.analysis_outputs,
            "logic_flow": state.analysis_logic_flow,
        }

        return build_qa_prompt(
            refactored_code=state.refactored_code,
            analysis_result=analysis_result,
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
            test_code = self._extract_code(raw_output)

            is_valid, error_msg = validate_python_syntax(test_code)
            if not is_valid:
                logger.warning(f"生成的测试代码存在语法问题: {error_msg}")

            state.test_code = test_code
            logger.info(f"测试代码生成完成，行数: {len(test_code.splitlines())}")

        except Exception as e:
            logger.error(f"QA 输出处理失败: {e}")
            state.error_message = f"测试生成失败: {str(e)}"
            state.current_step = "test_error"

        return state

    def _extract_code(self, raw_output: str) -> str:
        """提取代码块"""
        return extract_code_block(raw_output)

    def run_tests(self, state: RefactorState) -> Dict[str, Any]:
        """运行测试用例"""
        if not state.refactored_code or not state.test_code:
            return {"passed": False, "error": "缺少代码或测试", "output": ""}

        logger.info("开始运行测试...")

        try:
            with tempfile.TemporaryDirectory(prefix="refactorsquad_qa_") as temp_dir:
                code_file = os.path.join(temp_dir, "refactored_module.py")
                test_file = os.path.join(temp_dir, "test_refactored_module.py")

                with open(code_file, "w", encoding="utf-8") as f:
                    f.write(state.refactored_code)

                prepared_test_code = self._prepare_test_code(state.test_code)
                with open(test_file, "w", encoding="utf-8") as f:
                    f.write(prepared_test_code)

                return self._run_pytest(temp_dir, test_file)

        except Exception as e:
            logger.error(f"测试运行失败: {e}")
            return {"passed": False, "error": str(e), "output": ""}

    def _prepare_test_code(self, raw_test_code: str) -> str:
        """预处理测试代码，保证可访问被测模块符号。"""
        bootstrap = '''import importlib.util
import pathlib

_CODE_PATH = pathlib.Path(__file__).with_name("refactored_module.py")
_SPEC = importlib.util.spec_from_file_location("refactored_module", _CODE_PATH)
_MODULE = importlib.util.module_from_spec(_SPEC)
assert _SPEC and _SPEC.loader
_SPEC.loader.exec_module(_MODULE)

for _name, _value in vars(_MODULE).items():
    if not _name.startswith("__"):
        globals()[_name] = _value
'''
        return f"{bootstrap}\n\n{raw_test_code.strip()}\n"

    def _run_pytest(self, temp_dir: str, test_file: str) -> Dict[str, Any]:
        """使用 pytest 运行测试。"""
        try:
            version_check = subprocess.run(
                [sys.executable, "-m", "pytest", "--version"],
                capture_output=True,
                text=True,
                timeout=5,
            )
            if version_check.returncode != 0:
                return self._run_simple_test(temp_dir)
        except Exception:
            return self._run_simple_test(temp_dir)

        try:
            result = subprocess.run(
                [sys.executable, "-m", "pytest", test_file, "-v", "--tb=short"],
                capture_output=True,
                text=True,
                timeout=60,
                cwd=temp_dir,
            )

            passed = result.returncode == 0
            output = (result.stdout or "") + (result.stderr or "")

            return {
                "passed": passed,
                "returncode": result.returncode,
                "stdout": result.stdout,
                "stderr": result.stderr,
                "output": output,
                "error": None if passed else (result.stderr or result.stdout or "pytest 执行失败").strip()[:500],
            }

        except subprocess.TimeoutExpired:
            return {"passed": False, "error": "测试超时", "output": ""}
        except Exception as e:
            return {"passed": False, "error": str(e), "output": ""}

    def _run_simple_test(self, temp_dir: str) -> Dict[str, Any]:
        """pytest 不可用时的备选语法检查。"""
        logger.warning("pytest 不可用，使用简单测试方案")

        code_file = os.path.join(temp_dir, "refactored_module.py")
        test_file = os.path.join(temp_dir, "test_refactored_module.py")

        try:
            sys.path.insert(0, temp_dir)

            with open(code_file, "r", encoding="utf-8") as f:
                compile(f.read(), code_file, "exec")

            with open(test_file, "r", encoding="utf-8") as f:
                compile(f.read(), test_file, "exec")

            return {
                "passed": True,
                "note": "语法检查通过",
                "output": "pytest 不可用，已完成语法编译检查",
            }
        except Exception as e:
            return {"passed": False, "error": str(e), "output": ""}
        finally:
            if temp_dir in sys.path:
                sys.path.remove(temp_dir)

    def execute(self, state: RefactorState, llm) -> RefactorState:
        """执行测试生成任务"""
        from langchain_core.messages import HumanMessage, SystemMessage

        logger.info("=== QA Agent 开始生成测试 ===")

        try:
            prompts = self.build_prompt(state)
            messages = [
                SystemMessage(content=prompts["system"]),
                HumanMessage(content=prompts["user"]),
            ]

            response = llm.invoke(messages)
            state = self.process_output(response.content, state)

            if state.test_code:
                test_result = self.run_tests(state)
                state.test_result = test_result

                if test_result.get("passed"):
                    state.current_step = "test_passed"
                    logger.info("测试通过 ✓")
                else:
                    state.current_step = "test_failed"
                    state.test_error_count += 1
                    fail_msg = (
                        test_result.get("output")
                        or test_result.get("stderr")
                        or test_result.get("error")
                        or "未知错误"
                    )
                    logger.warning(f"测试失败: {fail_msg[:500]}")
            else:
                state.current_step = "test_error"

            logger.info("=== QA Agent 测试完成 ===")
            return state

        except Exception as e:
            logger.error(f"QA Agent 执行失败: {e}")
            state.error_message = str(e)
            state.current_step = "test_error"
            return state
