# babyagi/config.py
# 全局配置 - 修改这里的值即可影响所有 AI 调用

LLM_MODEL = "ollama/qwen2.5:7b"
LLM_API_BASE = "http://localhost:11434"
LLM_API_KEY = None  # Ollama 不需要 key，使用远程 API 时填写
