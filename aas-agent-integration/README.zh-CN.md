# A4S AAS：Codex / Claude Code 集成包

[English](README.md) | 简体中文

把现有 `aas` CLI 和 DPP generation、bulk editing 两个工作流提供给外部 agent。
该目录是独立 Python 适配包，依赖同版本 `a4s-harness`，复用原 CLI；没有复制 CLI
业务代码，也不需要启动 A4S Web UI 或 A4S agent loop。需要可访问的 AAS/BaSyx 服务。

提供本地 **stdio MCP** 和可安装的 **Agent Skills**。本版本没有远程 HTTP MCP 服务。
MCP 客户端启动进程，无需单独监听端口。用户添加 MCP 即可读取工作流；安装 Skills
可进一步让 Codex / Claude Code 按任务自动发现它们。

## 1. 安装

Python 3.11–3.14。在仓库根目录创建独立环境，以下以 Windows PowerShell 为例：

```powershell
python -m venv aas-agent-integration/.venv
$py = (Resolve-Path aas-agent-integration/.venv/Scripts/python.exe).Path
& $py -m pip install . ./aas-agent-integration
```

Linux/macOS 使用 `.venv/bin/python` 和 `.venv/bin/a4s-aas-mcp`。开发时可分别使用
`pip install -e .` 和 `pip install -e ./aas-agent-integration`。

无需将整个研究目录交给最终用户。维护者可构建两个 wheel 和安装说明：

```powershell
& $py -m pip install build==1.2.2.post1
& $py aas-agent-integration/scripts/build_bundle.py
```

输出到本目录 `dist/bundle/`，并生成 `dist/a4s-aas-agent-0.1.0.zip`，包括 A4S runtime wheel、适配器 wheel、中英文 README、接入
配置示例、许可证、来源说明和 SHA256 清单。这是在线安装包：第三方依赖安装时下载。
在解压后的 bundle 目录中，最终用户执行：

```powershell
python -m venv .venv
.venv/Scripts/python.exe -m pip install --find-links . a4s-aas-agent==0.1.0
```

A4S runtime wheel 包含现有 Python 包，不是重新裁剪的独立 AAS SDK；不含根目录
`.env`、研究记录、前端、数据库或 BaSyx 模板部署。用户连接自己的服务；DPP 所需
IDTA 模板需预先导入并能通过 `aas smt list` 发现。bundle 生成工具检查 wheel 的文件
边界，但不替代依赖/上游材料的许可审查。

## 2. 接入 Codex

替换以下服务地址和绝对路径。`8081` 仅是示例，以自己的部署为准。

```powershell
$mcp = (Resolve-Path aas-agent-integration/.venv/Scripts/a4s-aas-mcp.exe).Path
codex mcp add aas --env A4S_AAS_ENDPOINT=http://127.0.0.1:8081 --env A4S_AAS_SSL_VERIFY=true -- $mcp --workspace C:/aas-workspace --allow-writes
codex mcp list
```

也可以合并 [examples/codex.config.toml](examples/codex.config.toml) 到本机
`~/.codex/config.toml`。长批次可提高示例中的 `tool_timeout_sec`。

## 3. 接入 Claude Code

```powershell
$mcp = (Resolve-Path aas-agent-integration/.venv/Scripts/a4s-aas-mcp.exe).Path
claude mcp add --transport stdio --scope user --env A4S_AAS_ENDPOINT=http://127.0.0.1:8081 --env A4S_AAS_SSL_VERIFY=true aas -- $mcp --workspace C:/aas-workspace --allow-writes
claude mcp list
```

在 Claude Code 中用 `/mcp` 查看连接。若按项目共享配置，将
[examples/claude.mcp.json](examples/claude.mcp.json) 的内容合并到目标项目 `.mcp.json`，
替换路径；只提交不含凭据的配置。客户端可能需要重新加载或开启新会话。

上面的示例开启 AAS 写入，支持 DPP 创建和批量编辑。去掉 `--allow-writes` 即为
仓库只读模式：仍可生成本地实体/计划/快照，以及运行 CLI 支持的 dry-run。

## 4. 安装两个 Skills

安装到用户实际使用的项目，例如 `C:/my-aas-project`：

```powershell
$skills = (Resolve-Path aas-agent-integration/.venv/Scripts/a4s-aas-skills.exe).Path
& $skills --client codex --project C:/my-aas-project
& $skills --client claude --project C:/my-aas-project
```

分别写入 `.agents/skills/aas-{dpp-generation,bulk-editing}/SKILL.md` 和
`.claude/skills/aas-{dpp-generation,bulk-editing}/SKILL.md`。已有同名目录时退出并保留
原文件。安装器只写目标项目 Skills，不修改用户 MCP 配置。删除新增的 Skill 目录
即可卸载。在 Codex 可用 `$aas-dpp-generation`，在 Claude Code 可用
`/aas-dpp-generation`；两个客户端也可根据任务自动选择。

不安装 Skills 也能用：让 agent 调用 `aas_skill("dpp-generation")` 或
`aas_skill("bulk-editing")` 读取相同流程。MCP 不会把 Skill 自动安装到客户端磁盘。

## 5. 用户怎么用

给 Codex / Claude Code 的 DPP 请求示例：

> 使用 AAS MCP 为 aas-workspace 中的 supplier.pdf 创建产品护照。先发现可用模板，
> 根据文档选择模板，保留每个字段的来源和单位，缺失值留空。创建后验证并报告必填缺口。

批量编辑请求示例：

> 使用 AAS MCP 清理指定资产 TechnicalData 子模型中的空 Property，保留 0 和 false。
> 先保存完整快照并列出候选路径，再执行批量删除，验证结果并报告失败或未执行项。

| MCP 工具 | 用途 |
| --- | --- |
| `aas_help(topic)` | 从当前 CLI 解析器取得命令帮助和能力清单，同时报告工作目录、写入模式 |
| `aas_cli(argv)` | 参数数组调用 CLI，自动增加 `--json`；无需传 `aas` 可执行文件名 |
| `aas_batch(commands)` | 预检查所有参数后顺序执行 1–50 条命令，失败后停止，逐条返回结果 |
| `aas_skill(name)` | 读取打包的 DPP 或批量编辑流程 |
| `aas_snapshot(submodel_id, output)` | 保存完整 submodel JSON 到新文件，供筛选、对比和备份 |
| `aas_artifact(action, path, ...)` | 分页读取或创建工作目录内的文本/JSON 文件，保留已有文件 |
| `aas_extract(kind, source, output, ...)` | 调用原 `a4s extract`，从工作目录文档生成实体文件 |

例如 `aas_cli` 参数为 `{"argv":["shell","list"]}`。
批量调用为 `{"commands":[["set","<sm-id>","A","24"],["set","<sm-id>","B","42"]]}`。
通过 `aas_help(["set"])` 或 `aas_help(["smt","instantiate"])` 查询真实语法。
MCP 工具名在不同客户端可能带 server 前缀。

## 6. 配置与行为边界

| 配置 | 用途 |
| --- | --- |
| `A4S_AAS_ENDPOINT` | 必填，目标 AAS repository URL |
| `A4S_AAS_TOKEN` | 可选，BaSyx/AAS 服务 bearer token |
| `A4S_AAS_SSL_VERIFY=true` | 启用 AAS TLS 证书校验；示例显式开启 |
| `A4S_SMT_ENDPOINT` | 模板源服务，与写入目标分开；默认使用目标服务 |
| `--workspace` | 必填，文档、实体、计划、快照和索引目录 |
| `--allow-writes` | 允许 AAS repository 创建、修改、删除；默认关闭 |
| `--timeout` | 单条子进程执行超时秒数，默认 120；长 PDF 提取可调大 |

适配器从 MCP 进程环境取得配置，并阻止 CLI 隐式读取仓库 `.env`。命令内不能覆盖
目标或模板源 endpoint；由操作者在服务配置中指定。文件参数约束在 workspace 内，
但该适配器不是操作系统沙箱，CLI 可使用继承的网络和进程权限。直接在终端使用
`aas` 时，其配置和权限规则仍由 CLI 自身决定。

`aas_extract`、`index/find/match` 中的模型/向量功能使用 A4S 自己的 provider 配置；
Codex / Claude Code 登录不向这些子命令提供 API 凭据。可在本机环境配置，例如
`A4S_PROVIDER=openai`、`OPENAI_API_KEY`、`A4S_MODEL`，embedding 则按原 A4S
retrieval 配置。Azure/Anthropic 使用原 A4S 配置，Anthropic 还需安装相应 extra。
文档提取可能将内容发送到配置的模型服务。也可以由宿主 agent 直接提取和映射，再
使用 `set` 批量写入，避免另开模型调用。文件位于运行 MCP 的机器上。

批量操作顺序执行且不具备事务或自动回滚。同一 MCP 进程内串行化执行，其他客户端
仍可并发修改 AAS。失败/超时后先读取实际状态，尤其列表删除后索引会变化。
`ok=false` 包括 CLI JSON 中的验证/填充失败，退出码 0 本身不足以证明成功。
输出有长度限制，结果标注 `truncated`；超长 stdout 保存在 `output_artifact`，单批
响应正文超过预算时保存在 `result_artifact`，使用 `aas_artifact` 分页读取。单条输出
截断时无法确认完整结果，批次会停下；读取完整结果并检查状态后再继续。

当前适配器覆盖 AAS 建模，不开放 `op` 和 `opc` 命令。它没有运行 Harness 的
approval gate 或 ledger；客户端授权和服务启动时的写入开关是这一版本的控制边界。
CLI `populate` 成功后还可能清理空属性/集合，使用前应查看计划、保存快照；只需
精确字段更新时选 `set`。DPP 模板完整性和元模型验证不等于法规合规认证。

## 7. 验证与来源

维护者在独立环境中运行：

```powershell
& $py -m pip install pytest==9.1.0
& $py -m pytest -c aas-agent-integration/pyproject.toml aas-agent-integration/tests
```

测试使用本地模拟 AAS HTTP 服务和真实 MCP stdio 握手/工具调用，不连接生产设备，
不消耗模型 API。真实供应商文档的模型提取和物理设备不在这些测试的覆盖范围内。

原始代码/工作流来源为 [A4S](https://github.com/quickhdsdc/a4s-harness)。两个 Skill
改编自 `a4s/skills/dpp-generation` 和 `a4s/skills/bulk-editing`；对外版本加入 MCP
参数、当前 JSON 形状、批量失败恢复和完整快照流程。适配器采用根目录相同的
非商业研究许可证，见 [LICENSE](LICENSE) 和 [LICENSING.md](LICENSING.md)。

官方接入文档：[Codex MCP](https://developers.openai.com/codex/mcp)、
[Codex Skills](https://developers.openai.com/codex/skills)、
[Claude Code MCP](https://code.claude.com/docs/en/mcp)、
[Claude Code Skills](https://code.claude.com/docs/en/skills)、
[MCP stdio](https://modelcontextprotocol.io/specification/2025-11-25/basic/transports)。
