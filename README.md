####  **Code_agent - 智能代码重构小组** 🔧


**功能描述**：
- 一个自动化代码重构和现代化系统
- 采用 **多Agent协作工作流**，包含4个核心Agent：
  - **Analyst（分析师）**：分析代码质量问题
  - **Architect（架构师）**：设计重构方案
  - **Coder（开发者）**：实现代码重构
  - **Reviewer（审核员）**：审查代码质量

**工作流**：
```
Analyst → Architect → Coder → Reviewer
                        ↑        ↓
                        └─ 修复 ←┘
```

**核心特性**：
- ✅ 状态驱动架构：所有Agent共享统一的 `RefactorState`
- ✅ 循环迭代机制：审查失败时自动回退到开发阶段
- ✅ 完整可追溯性：每个步骤都有详细日志记录
- ✅ 代码分析工具：支持代码质量评估和优化建议
- ✅ 自动沙箱执行：支持代码运行和测试

**主要文件**：
- `main.py` - RefactorSquad主入口
- `state.py` - 状态管理
- `tools.py` - 工具集成
- `prompts.py` - Agent提示词
等
