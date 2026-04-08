# KGB-RAG: Knowledge Graph-based Retrieval Augmented Generation

<p align="center"><img src="image/logo.png" alt="logo" width="300"></p>

KGB-RAG 是一个基于 Neo4j 图数据库的知识图谱检索式问答系统，能够根据自然语言、图片、语音多种形式的提问，从知识图谱中获取相关实体信息，并通过知识图谱检索技术结合大模型生成回答。

## 目录

- [核心功能](#核心功能)
- [系统架构](#系统架构)
- [快速开始](#快速开始)
- [配置说明](#配置说明)
- [使用方式](#使用方式)
- [API 接口](#api 接口)
- [CLI 命令](#cli 命令)
- [扩展开发](#扩展开发)
- [项目结构](#项目结构)

## 核心功能

1. **多模态输入**: 支持文本、图片、语音多种提问方式，不同模态可组合使用
2. **多数据库支持**: 可连接 Neo4j 图数据库，支持扩展到其他图数据库或关系型数据库
3. **多模型切换**: 支持 OpenAI (GPT-4o/4/3.5)、通义千问、智谱 GLM-4 等多种大模型
4. **智能查询**: 自动抽取实体生成 Cypher 语句，准确返回图谱相关信息
5. **混合检索**: 结合图谱检索与大模型自身能力，即使问题与图谱无关也能得到答案
6. **统一 Agent**: 内置统一入口 Agent，支持 SQL/RAG/计算/文件操作等多种工具调用

## 系统架构

```
输入问题 -> 改写问题 -> 生成查询语句 -> 查询图谱 -> 格式化数据 -> 大模型生成答案 -> 输出
```

核心五组件：
- **QueryRewriter**: 利用大模型和历史上下文改写问题，使其更加准确
- **CypherGenerator**: 根据问题和 Schema 生成 Cypher 查询语句
- **CypherQuerier**: 执行图数据库查询，获取实体和关系
- **Formatter**: 格式化图数据库返回的数据
- **AnswerGenerator**: 结合问题、图谱信息和大模型生成最终答案

## 快速开始

### 1. 环境要求

- Python 3.9 - 3.11
- Neo4j 数据库 (可选，用于知识图谱检索)
- 大模型 API Key (OpenAI/通义/智谱)

### 2. 安装依赖

```bash
cd KGB-RAG
pip install -e .
```

如果无法拉取构建依赖，请使用：

```bash
pip install -e . --no-build-isolation
```

或手动安装：

```bash
pip install -r requirements.txt
```

### 3. 配置环境变量

```bash
cp .env.example .env
```

编辑 `.env` 文件，至少配置
以下配置：

```ini
# 大模型配置（必填）
OPENAI_API_BASE=http://localhost:1234/v1
OPENAI_API_KEY=sk-xxx
DEFAULT_MODEL=gpt-4o

# Neo4j 配置（可选，用于知识图谱检索）
NEO4J_URI=bolt://localhost:7687
NEO4J_USER=neo4j
NEO4J_PASSWORD=your_password
```

### 4. 启动服务

**Web UI 方式**:
```bash
streamlit run web_ui.py
```

**API 服务方式**:
```bash
python -m src.api.server
# 或
uvicorn src.api.server:app --host 0.0.0.0 --port 8765
```

**CLI 方式**:
```bash
text2sql --help
```

## 配置说明

### 环境变量列表

| 变量名 | 说明 | 默认值 |
|--------|------|--------|
| `OPENAI_API_BASE` | OpenAI 兼容 API 地址 | - |
| `OPENAI_API_KEY` | OpenAI API Key | - |
| `DEFAULT_MODEL` | 默认使用模型 | `gpt-4o` |
| `NEO4J_URI` | Neo4j 连接地址 | - |
| `NEO4J_USER` | Neo4j 用户名 | - |
| `NEO4J_PASSWORD` | Neo4j 密码 | - |
| `DATABASE_DIR` | SQLite 数据库目录 | `./test_database` |
| `DOCUMENT_DIR` | 文档目录 | `./data` |
| `LOCAL_KG_TEST_MODE` | 本地测试模式 | `false` |
| `API_HOST` | API 服务地址 | `0.0.0.0` |
| `API_PORT` | API 服务端口 | `8765` |

## 使用方式

### Web UI

启动后访问 `http://localhost:8501`，界面功能包括：
- 模型选择（GPT-4o/GPT-4/GPT-3.5/通义/智谱）
- 图片上传分析
- 历史对话轮次设置
- Cypher 查询限制调整

### API 调用

```python
import requests

# 统一对话接口
response = requests.post("http://localhost:8765/unified/chat", json={
    "question": "查询价格低于 5 元的商品",
    "history": []
})
print(response.json())

# Text-to-SQL 接口
response = requests.post("http://localhost:8765/chat", json={
    "question": "统计商品总数",
    "auto_fix": True
})
print(response.json())
```

### 图片模态

支持上传图片提问，图片会保留在会话中直到手动删除：
- 在 Web UI 左侧边栏上传图片
- 选择图片处理模型（tongyi/gpt/zhipu）
- 图片功能暂时直接与大模型对话

## API 接口

| 端点 | 方法 | 说明 |
|------|------|------|
| `/health` | GET | 健康检查 |
| `/unified/chat` | POST | 统一对话接口（支持多工具调用） |
| `/chat` | POST | Text-to-SQL 对话 |
| `/databases` | GET | 获取数据库列表 |
| `/database/switch` | POST | 切换数据库 |
| `/schema` | GET | 获取表结构 |
| `/sql/execute` | POST | 执行 SQL |
| `/rag/ingest` | POST | 扫描文档目录 |
| `/rag/stats` | GET | RAG 状态信息 |

## CLI 命令

安装后可使用以下命令：

```bash
# 查看帮助
text2sql --help

# 列出数据库
text2sql list-db

# 查看表结构
text2sql schema --db default

# 执行 SQL
text2sql exec "SELECT * FROM goods LIMIT 5" --db default

# 交互式对话
text2sql chat --db default
```

## 扩展开发

### 扩展图数据库

1. 在 `config/` 添加新数据库配置文件
2. 重写 `graph_database.py` 中的 `GraphData` 类
3. 更新 Schema 生成逻辑

### 扩展大模型

1. 在 `config/` 添加新模型配置
2. 使用 LangChain 封装模型（参考现有实现）
3. 在 `api.py` 和 `web_ui.py` 中注册新模型

### MCP 工具调用

项目支持 MCP (Model Context Protocol) 服务器：

```bash
python -m src.mcp_server.server
```

可用工具：
- `list_databases` / `switch_database`
- `get_schema` / `execute_sql`
- `rag_query`
- `calculate`
- `read_file` / `write_file` / `edit_file`

## 项目结构

```
KGB-RAG/
├── config/                 # 配置文件
│   ├── neo4j_config.py     # Neo4j 配置
│   ├── openai_config.py    # OpenAI 配置
│   ├── tongyi_config.py    # 通义配置
│   └── zhipu_config.py     # 智谱配置
├── src/                    # 核心模块
│   ├── agent/              # Agent 核心
│   │   ├── core.py         # Text2SQL Agent
│   │   ├── unified_core.py # 统一 Agent
│   │   ├── query_rewriter.py
│   │   ├── tools.py
│   │   └── prompts.py
│   ├── api/                # FastAPI 服务
│   ├── mcp_server/         # MCP 服务器
│   ├── rag/                # RAG 流水线
│   └── cli/                # CLI 工具
├── image_analyze/          # 图片分析模块
├── scripts/                # 工具脚本
├── data/                   # 文档数据目录
├── test_database/          # SQLite 测试数据库
├── image/                  # 静态图片资源
├── KGB_RAG.py              # 核心对话入口
├── module.py               # 五组件模块
├── graph_database.py       # 数据库封装
├── web_ui.py               # Streamlit 界面
├── api.py                  # API 封装层
├── pyproject.toml          # 项目配置
├── requirements.txt        # 依赖列表
└── .env.example            # 环境变量模板
```

## 许可证

MIT License

---

**进行中的工作**:
- [ ] 接入更多开源模型
- [ ] 扩展知识图谱类型
- [ ] 优化各组件性能
- [ ] 扩展图谱嵌入方式
- [ ] 增加推理功能
- [ ] Agent 功能完善
