# Agent 核心原理：LLM + Tool Calling 循环

> 基于 BabyAGI 项目源码，深入理解 AI Agent 的工作原理。

---

## 一、什么是 Agent？

普通聊天机器人（Chatbot）和 Agent 的区别：

```
Chatbot:  用户 → LLM → 回复文本
Agent:    用户 → LLM → 决定调用哪个工具 → 执行工具 → 结果返回 LLM → 继续推理或回复
```

**核心区别**：Agent 能"动手做事"——它能调用外部函数（工具），获取真实数据或执行真实操作。

---

## 二、核心循环图解

```
┌─────────────────────────────────────────────────────────┐
│                      Agent Loop                         │
│                                                         │
│   ┌─────────┐     ┌─────────┐     ┌──────────────┐     │
│   │         │     │         │     │              │     │
│   │  用户    │────▶│   LLM   │────▶│ 解析 tool_calls│     │
│   │  输入    │     │         │     │              │     │
│   └─────────┘     └────┬────┘     └──────┬───────┘     │
│                        │                  │             │
│                   有 tool_calls?          │ 提取函数名    │
│                   ┌────┴────┐            │ 和参数       │
│                   │         │            │             │
│                  Yes       No            ▼             │
│                   │         │     ┌──────────────┐     │
│                   │         │     │ 执行函数      │     │
│                   │         │     │ exec(code)   │     │
│                   │         │     └──────┬───────┘     │
│                   │         │            │             │
│                   │         │            ▼             │
│                   │         │     ┌──────────────┐     │
│                   │         │     │ 结果注入对话   │     │
│                   │         │     │ role: "tool" │     │
│                   │         │     └──────┬───────┘     │
│                   │         │            │             │
│                   ▼         ▼            │             │
│              ┌─────────┐                │             │
│              │ 返回回复  │◀───────────────┘             │
│              │ 给用户   │    (回到 LLM 继续推理)         │
│              └─────────┘                               │
│                                                         │
└─────────────────────────────────────────────────────────┘
```

---

## 三、逐步拆解（结合源码）

### 步骤 1：告诉 LLM 它有哪些工具（构建 Tool Schema）

Agent 首先要把可用函数的信息翻译成 LLM 能理解的格式（JSON Schema）。

**源码位置**：`babyagi/functionz/packs/default/function_calling_chat.py:74-108`

```python
# 从数据库取出函数信息
function_data = get_function_wrapper("multiply")

# 构建工具描述（JSON Schema 格式）
tool = {
    "type": "function",
    "function": {
        "name": "multiply",                          # 函数名
        "description": "Multiplies two numbers...",   # 描述——LLM 靠这个理解函数用途
        "parameters": {
            "type": "object",
            "properties": {
                "a": {"type": "integer", "description": "First number"},
                "b": {"type": "integer", "description": "Second number"}
            }
        }
    }
}
```

**关键理解**：LLM 不看代码，只看这个 JSON Schema。所以 `description` 写得好不好直接影响 LLM 能不能选对函数。

类型映射逻辑（第 17-36 行）：

```python
def map_python_type_to_json(python_type: str) -> dict:
    type_mapping = {
        "str": {"type": "string"},
        "int": {"type": "integer"},
        "float": {"type": "number"},
        "bool": {"type": "boolean"},
        "list": {"type": "array", "items": {"type": "string"}},
        "dict": {"type": "object"},
        "Any": {"type": "string"}
    }
    return type_mapping.get(python_type, {"type": "string"})
```

### 步骤 2：第一次 LLM 调用——让 LLM 做决策

把用户消息 + 工具描述一起发给 LLM，让它决定怎么处理。

**源码位置**：`function_calling_chat.py:111-118`

```python
response = litellm.completion(
    model=LLM_MODEL,
    messages=chat_context,   # 包含用户消息和对话历史
    tools=tools,             # 上一步构建的工具列表
    tool_choice="auto"       # LLM 自己决定是否调用工具
)
```

`tool_choice` 的三种模式：
- `"auto"`：LLM 自己决定（最常用）
- `"required"`：必须调用一个工具
- `"none"`：禁止调用工具（退化为普通聊天）

### 步骤 3：解析 LLM 的决策

LLM 的返回有两种情况：

**情况 A：LLM 认为需要调用工具**

```json
{
  "tool_calls": [{
    "id": "call_abc123",
    "function": {
      "name": "multiply",
      "arguments": "{\"a\": 11187, \"b\": 1829}"
    }
  }]
}
```

**情况 B：LLM 认为不需要工具，直接回复**

```json
{
  "content": "你好！有什么可以帮你的？",
  "tool_calls": []
}
```

**源码位置**：`function_calling_chat.py:124-134`

```python
response_message = response['choices'][0]['message']
tool_calls = response_message.get('tool_calls', [])
```

### 步骤 4：执行工具

当 LLM 决定调用工具时，Agent 执行对应的函数。

**源码位置**：`function_calling_chat.py:131-144`

```python
for tool_call in tool_calls:
    function_name = tool_call['function']['name']        # "multiply"
    function_args = json.loads(tool_call['function']['arguments'])  # {"a": 11187, "b": 1829}

    # 执行函数
    function_response = execute_function_wrapper(function_name, **function_args)
```

**底层执行过程**（`babyagi/functionz/core/execution.py:55-141`）：

```python
def execute(self, function_name, *args, **kwargs):
    # 1. 从数据库取出函数代码
    function_version = self.python_func.db.get_function(function_name)

    # 2. 解析依赖（其他函数、import 的库）
    local_scope = {}
    self._resolve_dependencies(function_version, local_scope, ...)

    # 3. 用 exec() 执行函数代码
    exec(function_version['code'], local_scope)

    # 4. 调用函数并返回结果
    func = local_scope[function_name]
    output = func(*args, **kwargs)
    return output
```

这是 BabyAGI 的特色——函数代码存在数据库里，运行时通过 `exec()` 执行。

### 步骤 5：把执行结果送回 LLM

工具执行完后，结果要以特定格式追加到对话中。

**源码位置**：`function_calling_chat.py:146-152`

```python
chat_context.append({
    "tool_call_id": tool_call_id,   # 对应 LLM 返回的 call id
    "role": "tool",                 # 固定为 "tool" 角色
    "name": function_name,          # 函数名
    "content": function_response    # 函数执行结果（字符串）
})
```

此时对话的完整结构：

```json
[
  {"role": "system", "content": "You are a helpful assistant."},
  {"role": "user", "content": "计算 11187 * 1829"},
  {"role": "assistant", "tool_calls": [{"function": {"name": "multiply", "arguments": "{...}"}}]},
  {"role": "tool", "name": "multiply", "content": "20461023"}
]
```

### 步骤 6：第二次 LLM 调用——生成最终回复

把包含工具结果的完整对话再次发给 LLM，让它组织最终答案。

**源码位置**：`function_calling_chat.py:155-162`

```python
second_response = litellm.completion(
    model=LLM_MODEL,
    messages=chat_context  # 包含了工具执行结果
)

assistant_response = second_response['choices'][0]['message']['content']
return assistant_response
```

LLM 可能回复：`"11187 × 1829 = 20,461,023"`

---

## 四、单轮 vs 多轮循环

### chat_with_functions（单轮，最多调一次）

```
用户 → LLM → [调用工具] → LLM → 回复
```

这是最简单的 Agent 模式，只做一次工具调用。

### react_agent（多轮循环，最多 5 轮）

**源码位置**：`babyagi/functionz/packs/drafts/react_agent.py:95-171`

```python
max_iterations = 5
iteration = 0

while iteration < max_iterations:
    iteration += 1

    # 调用 LLM
    response = litellm.completion(
        model=LLM_MODEL,
        messages=chat_context,
        tools=tools,
        tool_choice="auto"
    )

    response_message = response['choices'][0]['message']
    tool_calls = response_message.get('tool_calls', [])

    if tool_calls:
        # 执行工具，结果加入对话
        for tool_call in tool_calls:
            function_output = execute_function_wrapper(function_name, **function_args)
            chat_context.append({"role": "tool", "content": function_response})

        # continue → 回到循环顶部，再次调用 LLM
        continue
    else:
        # LLM 没有调用工具，说明任务完成，退出循环
        break
```

**ReAct 模式的循环**：

```
┌──────────────────────────────────────────────┐
│  Iteration 1:                                │
│    LLM: "我需要先查询天气数据"                     │
│    → 调用 get_weather("北京")                   │
│    → 结果: {"temp": 15, "condition": "晴"}     │
│                                              │
│  Iteration 2:                                │
│    LLM: "天气是15度晴天，我再查一下空气质量"        │
│    → 调用 get_air_quality("北京")              │
│    → 结果: {"aqi": 45, "level": "优"}          │
│                                              │
│  Iteration 3:                                │
│    LLM: "现在我有了所有信息，可以回答了"            │
│    → 不调用工具，直接回复                         │
│    → "北京今天15度晴天，空气质量优"                │
└──────────────────────────────────────────────┘
```

**防重复调用机制**（react_agent.py:136-140）：

```python
if any(
    call['function_name'] == function_name and call['arguments'] == function_args
    for call in function_call_history
):
    function_response = "已经调用过，请换个方式。"
```

---

## 五、完整数据流总结

以你在 Dashboard Chat 输入 "计算 11187 * 1829" 为例：

```
1. 前端（chat.html）
   │
   │  POST /api/execute/chat_with_functions
   │  body: { chat_history: [...], available_function_names: "gpt_call, multiply" }
   │
   ▼
2. API 路由（api/__init__.py:57-77）
   │  g.functionz.executor.execute("chat_with_functions", **params)
   │
   ▼
3. 执行引擎（execution.py:55-141）
   │  从 DB 取出 chat_with_functions 的代码
   │  解析依赖：get_function_wrapper, execute_function_wrapper
   │  exec() 执行代码
   │
   ▼
4. chat_with_functions 函数内部
   │  a. 从 DB 取 multiply 的参数定义，构建 tool schema
   │  b. 第一次 LLM 调用：用户消息 + tools
   │  c. LLM 返回：调用 multiply(a=11187, b=1829)
   │  d. 执行 multiply → 返回 20461023
   │  e. 结果注入对话
   │  f. 第二次 LLM 调用：生成最终回复
   │
   ▼
5. 返回前端，显示在聊天窗口
```

---

## 六、关键概念速查表

| 概念 | 说明 | 源码位置 |
|------|------|---------|
| Tool Schema | 函数的 JSON Schema 描述，告诉 LLM 有什么工具 | function_calling_chat.py:81-92 |
| tool_choice | 控制 LLM 是否必须调用工具 | function_calling_chat.py:117 |
| tool_calls | LLM 返回的函数调用决策 | function_calling_chat.py:124 |
| exec() | BabyAGI 执行数据库中代码的方式 | execution.py:122 |
| _resolve_dependencies | 加载函数的依赖和 import | execution.py:22-48 |
| ReAct Loop | 推理-行动循环，多次调工具直到完成 | react_agent.py:95-168 |
| 触发器 | 函数执行完后自动触发其他函数 | execution.py:217-245 |

---

## 七、从 BabyAGI 看所有 Agent 的通用模式

BabyAGI 的实现虽然简单，但包含了所有 Agent 的核心要素：

| 通用要素 | BabyAGI 实现 | Claude Code 实现 | LangGraph 实现 |
|---------|-------------|-----------------|---------------|
| 工具描述 | 手动构建 JSON Schema | 系统提示中定义 | Pydantic 自动推导 |
| LLM 决策 | litellm.completion(tools=) | Claude API tool_use | ChatModel.bind_tools() |
| 工具执行 | exec() + DB | 沙盒环境 | 直接 Python 调用 |
| 循环控制 | while + max_iterations | 自动循环 | StateGraph 节点 |
| 状态管理 | chat_history 列表 | 自动压缩的上下文 | State 状态对象 |
| 错误处理 | try/except 返回错误 | 重试 + 用户确认 | fallback 节点 |

**掌握这个模式后，你可以理解任何 Agent 框架**——它们只是在工具管理、编排方式、错误处理上做了不同的工程选择。
