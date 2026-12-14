# 云端开发与本地衔接

更新：2026-12-14。该目录对应公开仓库 `quickhdsdc/a4s-harness`，应用源码是 `a4s/`。它与独立的 `quickhdsdc/AgenticSimEngineering` 仓库分别维护。

## 当前更新

- 工作站新增 IDTA 02011-1-1 BoM 模板与实例，明确工作站、R1、R2、工装的资产标识及 HasPart 关系。入库保持增量与幂等，保留已有配方、执行状态和历史。
- 工作站 Agent 使用稳定的 AAS idShort 发现当前实例，通过子模型和 BoM 引用读取信息；工作站身份在后续消息与审批回复中持续生效。语义模型描述组成，现有执行服务仍使用其配置的资源 ID。
- `aas-agent-integration/` 提供独立安装的 AAS CLI 接入、Skills 和可选 stdio MCP 服务，复用本仓库 CLI。配置与边界见该目录的[英文](../aas-agent-integration/README.md)和[中文](../aas-agent-integration/README.zh-CN.md)说明。
- 钻铆工步、遥测和技能为演示仿真；接口声明不等于已连接真实设备。已采集数据与仿真数据须按来源区分。

## 本地私有状态

源码同步保留 `.env`、`.env.openmes`、服务凭据、`work/` 下的记录与缓存、私有参考资料和原始录屏在本机。2026-12-14 的当前首页首位影片为 `agentic-factory-digital-twin-world-model-en.mp4`（2:36）：重新录制关联 AgenticEngineering 运行时的真实三维 Aircraft Twin，以 “Agentic Factory Digital Twin as an Explicit Industrial World Model” 定调，AAS 为语义中心。片中包括原生 CAD、工厂 DES、机器人模型检查、MES/OPC UA 查询及审批后的虚拟技能；结尾明确标注仿真后端架构。该影片替换此前误用的 A4S 二维工作站演示入口，不能将两个运行时混为一谈。Festo 和 AAS 接入仍分别使用英文公开版；设备、网络及案例标识均按公开范围处理。公开文件仅为最终影片、字幕、海报和 GIF，带 IPA 标识，无语音；剪辑工程、运行配置、私有源文档和简历不发布。

云端需配置自己的模型、AAS 与 MES Secrets，不从本机配置复制凭据到仓库。根目录 `.env.example` 仅说明变量名。`VITE_*` 会进入浏览器，只放可公开的接口地址和前端配置。Docker 卷、模型会话、ledger 与演示运行状态通过受控渠道另行管理，Git 不同步这些内容。

## 安装与启动

使用 Python 3.12 和 Node.js，按[本地教程](tutorial.md)安装依赖。Linux 云端可在仓库根目录执行：

```bash
python -m venv .venv
.venv/bin/python -m pip install -e '.[ui,mes,opc,documents,dev]'
npm ci --prefix frontend
.venv/bin/a4s-serve --host 127.0.0.1 --port 8000
```

另一个终端运行 `npm run dev --prefix frontend`。本项目 API 与 Vite 分别运行；不要直接套用其他仓库的单端口静态服务配置。

在云平台转发私有端口。把前端 `VITE_APP_BACKEND_URL` 设为转发后的 API 地址，后端 `A4S_CORS_ORIGINS` 设为转发后的前端 origin；均须在相应进程启动前设置。若容器代理要求监听所有网卡，再使用 `--host 0.0.0.0`，仍保持转发访问私有。

工作站需要可用的 AAS/BaSyx 服务和已入库模板，见[工作站指南](drilling-riveting-workstation.md)及 [BaSyxMinimal](../BaSyxMinimal/README.md)。配置模型凭据后才可运行真实 Agent；无需修改模型提供器来显示预设回答。Windows 本地继续使用 `start.cmd --skip-mes` 或已配置的完整 `start.cmd`，保持已有 Docker 数据卷。

## 验证与已知问题

本轮主 Python 测试：1193 通过、8 失败、127 项 integration 未选入。8 项失败都在未改动的 `tests/test_festo_demo.py`，测试夹具使用 `order_a`，当前路由读取 `order`；该问题在本次修改前已记录，不能声称全套通过。前端 46 项测试和生产构建通过。详细本地检查记录在 `work/temp/github-sync-20261213/`，不提交。

runtime 与接入包 wheel 已构建并在独立环境安装；BoM JSON、工作站身份模块、Skills 与空的隔离配置文件均可读取。接入包的 13 项测试通过，包含真实 CLI 子进程和 stdio MCP 协议（对接可丢弃的本地测试 AAS 服务，不是外部设备验收）。本轮未重新启动现场系统或进行物理设备验证。

后续改动至少运行根目录 `python -m pytest tests -q`、`npm test --prefix frontend` 和 `npm run build --prefix frontend`，并检查相关页面。接入包测试使用其独立安装环境，命令见接入包 README。涉及打包时检查实际安装的 wheel 及 JSON/Skill 资源；涉及外部服务时另行验证，保留模拟与物理验证的区别。

## 同步回本地

云端用独立分支开发，审核差异及敏感内容后提交，合入 `main`。本地在工作树干净、当前分支为 `main` 时：

```bash
git fetch origin
git diff --name-status HEAD..origin/main
git pull --ff-only origin main
```

随后更新本项目依赖和前端构建，复查受影响功能。存在分叉或本地修改时先保存并合并；保留原有 `.env`、运行记录和卷，避免使用 `reset --hard` 或 `clean -fdx` 覆盖私有状态。
