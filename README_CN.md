# BabyAGI

> [!NOTE]
> 2023 年 3 月发布的初代 BabyAGI 引入了任务规划方法来开发自主智能体。该项目已被归档并迁移至 [babyagi_archive](https://github.com/yoheinakajima/babyagi_archive) 仓库（2024 年 9 月快照）。

> [!CAUTION]
> 这是一个由从未从事过开发工作的 Yohei 构建的框架。此仓库的目的是分享想法、引发讨论，并供有经验的开发者探索实验。不适用于生产环境，请谨慎使用。

---

最新的 BabyAGI 是一个用于**自构建自主智能体**的实验性框架。早期扩展 BabyAGI 的尝试表明，构建通用自主智能体的最佳方式是构建一个能够自我构建的最简单系统。

查看[这篇 X/Twitter 介绍推文](https://x.com/yoheinakajima/status/1840678823681282228)获取简单概述。

其核心是一个全新的函数框架（**functionz**），用于从数据库中存储、管理和执行函数。它提供了基于图的结构来追踪导入、依赖函数和认证密钥，并具备自动加载和全面的日志记录功能。此外，它还附带了一个仪表盘，用于管理函数、运行更新和查看日志。

## 目录

- [快速开始](#快速开始)
- [基本用法](#基本用法)
- [函数元数据](#函数元数据)
- [函数加载](#函数加载)
- [密钥依赖](#密钥依赖)
- [执行环境](#执行环境)
  - [日志](#日志)
- [仪表盘](#仪表盘)
- [预加载函数](#预加载函数)
- [自构建智能体](#自构建智能体)
- [贡献](#贡献)
- [许可证](#许可证)

## 快速开始

快速体验仪表盘并了解其工作原理：

1. **安装 BabyAGI：**

    ```bash
    pip install babyagi
    ```

2. **导入 BabyAGI 并加载仪表盘：**

    ```python
    import babyagi

    if __name__ == "__main__":
        app = babyagi.create_app('/dashboard')
        app.run(host='0.0.0.0', port=8080)
    ```

3. **访问仪表盘：**

    打开浏览器并访问 `http://localhost:8080/dashboard` 即可使用 BabyAGI 仪表盘。

## 基本用法

首先导入 `babyagi` 并注册你的函数。以下示例展示如何注册两个函数，其中一个依赖于另一个：

```python
import babyagi

# 注册一个简单函数
@babyagi.register_function()
def world():
    return "world"

# 注册一个依赖 'world' 的函数
@babyagi.register_function(dependencies=["world"])
def hello_world():
    x = world()
    return f"Hello {x}!"

# 执行函数
print(babyagi.hello_world())  # 输出: Hello world!

if __name__ == "__main__":
    app = babyagi.create_app('/dashboard')
    app.run(host='0.0.0.0', port=8080)
```

## 函数元数据

函数可以附带元数据进行注册，以增强其功能和管理函数间的关系。以下是一个更全面的元数据使用示例：

```python
import babyagi

@babyagi.register_function(
    imports=["math"],
    dependencies=["circle_area"],
    key_dependencies=["openai_api_key"],
    metadata={
        "description": "使用 circle_area 函数计算圆柱体体积。"
    }
)
def cylinder_volume(radius, height):
    import math
    area = circle_area(radius)
    return area * height
```

**可用的元数据字段：**

- `imports`：函数所依赖的外部库列表。
- `dependencies`：此函数所依赖的其他函数列表。
- `key_dependencies`：此函数所需的密钥列表。
- `metadata["description"]`：函数功能的描述。

## 函数加载

除了使用 `register_function`，你还可以使用 `load_function` 来加载插件或函数包。BabyAGI 附带了内置函数包，你也可以通过指定文件路径加载自定义函数包。

你可以在 `babyagi/functionz/packs` 目录下找到可用的函数包。

**加载自定义函数包：**

```python
import babyagi

# 加载自定义函数包
babyagi.load_functions("path/to/your/custom_functions.py")
```

这种方式通过将相关函数组织成包，使函数的构建和管理更加便捷。

## 密钥依赖

你可以直接从代码中存储 `key_dependencies`，也可以通过仪表盘管理它们。

**从代码中存储密钥：**

```python
import babyagi

# 添加密钥
babyagi.add_key_wrapper('openai_api_key', 'your_openai_api_key')
```

**通过仪表盘添加密钥：**

进入仪表盘，使用 **add_key_wrapper** 功能安全地添加你的密钥。

## 执行环境

BabyAGI 会自动加载必要的函数包并管理它们的依赖关系，确保执行环境的无缝衔接。此外，它会记录所有活动，包括函数之间的关系，以提供全面的函数执行和依赖追踪。

### 日志

BabyAGI 实现了全面的日志系统来追踪所有函数执行及其交互。日志机制确保每次函数调用（包括其输入、输出、执行时间和任何错误）都被记录，以便监控和调试。

**主要日志功能：**

- **执行追踪：** 记录函数何时开始和结束执行，包括函数名称、参数、关键字参数和执行时间。

- **错误日志：** 捕获并记录函数执行期间发生的任何错误，提供详细的错误信息以便排查。

- **依赖管理：** 自动解析并记录函数之间的依赖关系，确保所有必需的函数和库在执行前已加载。

- **触发器日志：** 记录被触发函数的执行，详细说明哪些函数触发了其他函数及其各自的执行结果。

- **完整记录：** 维护所有函数执行的历史记录，用户可以查看过去的活动、理解函数关系并分析性能指标。

**触发器的工作原理：**

触发器是一种机制，允许特定函数在系统中响应特定事件或动作时自动执行。例如，当添加或更新函数时，触发器可以启动为该函数生成描述的操作。

触发器通过实现自动化工作流程减少手动干预，增强了 BabyAGI 的自主性。但必须谨慎管理触发器，以避免意外的递归执行或依赖函数之间的冲突。

## 仪表盘

BabyAGI 仪表盘提供了友好的用户界面，用于管理函数、监控执行和处理配置。主要功能包括：

- **函数管理：** 直接从仪表盘注册、注销和更新函数。

- **依赖可视化：** 查看和管理函数之间的依赖关系，了解它们的关系。

- **密钥管理：** 通过仪表盘界面安全地添加和管理密钥。

- **日志与监控：** 访问全面的函数执行日志，包括输入、输出和执行时间。

- **触发器管理：** 设置触发器以基于特定事件或条件自动执行函数。

**访问仪表盘：**

运行应用后，访问 `http://localhost:8080/dashboard` 即可使用 BabyAGI 仪表盘。

## 预加载函数

BabyAGI 包含两个预加载函数包：

1. **默认函数（`packs/default_functions.py`）：**
   - **函数执行：** 运行、添加、更新或获取函数及其版本。
   - **密钥管理：** 添加和获取密钥。
   - **触发器：** 添加触发器以基于其他函数执行指定函数。
   - **日志：** 获取带可选过滤条件的日志。

2. **AI 函数（`packs/ai_generator.py`）：**
   - **AI 描述与嵌入：** 自动生成函数的描述和嵌入向量。
   - **函数选择：** 根据提示查找或选择相似的函数。

## 自构建智能体

BabyAGI 包含两个实验性自构建智能体，展示框架如何帮助自构建编码智能体利用现有函数来编写新函数。

### 1. `code_writing_functions` 包中的 `process_user_input`

此函数首先判断是使用现有函数还是生成新函数。如果需要新函数，它会将其拆分为更小的可复用组件，然后组合成最终函数。

试用示例：

```python
import babyagi

babyagi.add_key_wrapper('openai_api_key', os.environ['OPENAI_API_KEY'])
babyagi.load_functions("drafts/code_writing_functions")

babyagi.process_user_input("从 ESPN 获取今日比分并发送到 test@test.com")
```

运行时，你将看到函数在终端中被生成，完成后新函数将在仪表盘中可用。

### 2. `self_build` 包中的 `self_build`

此函数接收用户描述，生成 X 个用户可能向 AI 助手提出的不同任务。每个任务由 `process_user_input` 处理，如果没有现有函数满足需求则创建新函数。

试用示例：

```python
import babyagi

babyagi.add_key_wrapper('openai_api_key', os.environ['OPENAI_API_KEY'])
babyagi.load_functions("drafts/code_writing_functions")
babyagi.load_functions("drafts/self_build")

babyagi.self_build("一家企业级 SaaS 公司的销售人员。", 3)
```

这将生成 3 个销售人员可能向 AI 助手提出的不同任务，并创建处理这些任务的函数。

*函数将被生成并存储在仪表盘中，但请注意生成的代码较为基础，可能需要改进。*

![自构建示意图](https://github.com/yoheinakajima/babyagi_staging/blob/main/self_build.png?raw=true)

**警告：** 这些草稿功能是实验性概念，可能无法按预期运行。它们需要大量改进，请谨慎使用。

## 贡献

非常欢迎贡献，但坦率地说我在管理 PR 方面做得不够好。由于我独自在业余时间（晚上和周末）开发此项目，请保持耐心，进度可能较慢。我可能会先组建一个小型核心团队，然后再与更大的群体协作。

如果你是开发者、投资者或开源之友，并且有兴趣支持我做的 AI 工作，请填写[此表单](https://forms.gle/UZLyT75HQULr8XNUA)（我有一些有趣的项目即将推出！）

## 许可证

BabyAGI 基于 MIT 许可证发布。详见 [LICENSE](LICENSE) 文件。
