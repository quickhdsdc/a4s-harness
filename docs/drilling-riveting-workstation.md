# 壁板双机器人协同钻铆工作站 / Dual-robot drilling and riveting workstation

这是 a4s-harness 的工艺配置与数字孪生演示页。打开
[工作站](http://localhost:5173/#workstation)：左侧是工作站示意模型、工艺配方、执行条件和加工进度，
右侧是现有 harness 的真实 AgentLoop 对话。顶部可切换中文 / English。
原有 Operations 和 Shop floor & AAS 页面仍可通过导航进入；本次双语范围是新增工作站及公共导航。

This extension adds process configuration and an AAS-backed workcell simulation.
The assistant uses the existing harness model, tools, approval handling and ledger.
It reads current AAS values; responses are not canned demonstration text.
Localization covers the new workstation and shared navigation. Conversation history
retains its original language. Existing legacy workspaces retain their own UI text.

## 启动 / Start

在仓库根目录运行，使用已安装的 `.venv` 和前端依赖：

```powershell
start.cmd --skip-mes
```

双击 `start.cmd` 会启动完整本地应用并打开工作站；只使用钻铆工作站时，
`start.cmd --skip-mes` 不要求 OpenMES。首次安装仍需按教程安装依赖、配置 `.env`，
并准备标准模板库；如使用原版工作站状态，运行一次
`.venv/Scripts/python.exe scripts/onboard-drilling-workstation.py --upgrade` 补充上下文。

启动器可重建缺失的本地容器并沿用原 Docker 数据卷；镜像缺失时优先恢复已保留的离线包，
再由 Compose 拉取公共镜像或从本地源码构建。`.env.openmes` 必须已配置，启动时不会重置工艺或生产计划。
OpenMES 的原生启动流程可能运行待执行的迁移和基础字典种子。
默认离线包为 `work/records/colleague-release-20261008-02/images-all.tar.gz`；
可用 `A4S_DOCKER_IMAGE_ARCHIVE` 指定其他 Docker-save 包。
仅从包内导入缺失镜像，保留其他应用的镜像标签。

8000 端口被其他应用占用时，会自动选择空闲 API 端口，并统一前端、对话和项目自有的模拟技能接口。
本机启动地址记在 `work/temp/startup/service-urls.json`；以启动器打印的地址为准。
`start.cmd --backend-port 8001` 可指定优先端口，`start.cmd --check` 只检查，`--no-browser` 不打开浏览器。

`onboard-drilling-workstation.py` 只补建缺失资源，保留已有实例、配方和执行记录，并将六个项目 SMT
加入现有 `CollectionofSMTs` 的引用中。首次需要恢复现有标准模板库。
`--write-seed` 从当前标准模板重新生成初始模型文件，但仍不会覆盖运行库中的已有实例。
`--refresh-contracts` 显式更新项目自有的六个模板及配置目录/数据契约实例，回读核对；
不会替换执行状态、配方快照或标准铭牌/技术信息实例。来源复核或契约修订后使用该选项。
`--endpoint` / `--service-url` 可配置仓库地址和技能服务地址。默认分别为
`http://localhost:8081` 和 `http://localhost:8000`。

Provisioning is additive and idempotent. It does not replace existing runtime
state. The generated seed is maintained at
`BaSyxMinimal/aas/drilling-riveting-workstation.json`. The Compose configuration
loads it after the standard catalog. On a fresh repository, run the onboarding
command to register its project templates in the existing catalog.

The workstation does not require OpenMES. `--skip-mes` starts only the dependencies
needed for this demo. The existing `.env` configures the actual assistant provider;
model failures are reported and do not trigger a silent provider substitution.

## 演示路径 / Walkthrough

1. 在“工艺配方”中查看制孔、锪窝和铆接参数，修改后点击“应用工艺参数”。保存先校验范围与状态，
   再写入 AAS 并回读。页面刷新后配方仍保留。
2. 在孪生视图右上点击“播放仿真”，每 2.5 秒自动推进一步；点击“执行下一步”切换为手动推进，
   点击“暂停仿真”冻结工序与双臂姿态。双臂按孔位定位、进退刀与铆接阶段显示动作。
   浏览器隐藏或页面关闭后不再自动推进。连续推进由页面驱动，不是后台机器人控制器。
3. 进入钻孔工序，询问“现在钻孔的设定转速和运行转速是多少？”；就绪、暂停或异常状态下，
   仿真主轴运行值为 0，配方设定值仍保留。
4. 注入防护门打开、设备气压不足或刀具寿命超限。后续执行被阻止；确认复核后进入暂停，
   需要手动继续。复核按钮只恢复演示条件。
5. 在“场景与技能”中切换“壁板孔质量复核”，应用相同角色资源，可复用定位、压紧、检测、松开流程。
   不满足所需能力的角色绑定会被拒绝。现有两台机器人具备不同的末端职责，不能任意互换。
6. 在“执行记录”中查看配方变更、工序和异常事件，并导出 JSON。新一轮演示保留历史记录。
7. 直接点击孪生视图中的机器人或工装，在新页打开对应 AAS；资源标识由后端提供，主界面不展开标识说明卡。
   在“资产模型”中可查看完整实例与模板关系。

The two scenarios reuse role/capability checks and task stages. Fourteen skill
contracts cover six tool-side skills, six backing-side skills and two fixture/
inspection skills. Their HTTP Operations simulate cooperative stage completion;
they are not fourteen independently validated hardware controllers. The service
checks the stage and interlocks before invocation and records the skill in evidence.

## 参数依据与边界 / Provenance and limits

下表是最初默认配置 `PCD-AIRCRAFT-KUKA-RI-04-B.pdf` 第 1 页的参考值，已进行原 PDF 渲染核对。
当前版本还支持全部九份 PCD，见后文“PCD 解析与配置建模”。
原资料保留在用户指定目录，没有复制到公开源代码目录。

| 参数 / Parameter | 参考值 / Reference | 单位 / Unit |
| --- | ---: | --- |
| 钻孔主轴转速 / Drilling spindle speed | 9000 | r/min |
| 钻孔进给速度 / Drilling feed rate | 900 | mm/min |
| 压脚夹紧力 / Clamping force | 40 | daN |
| 锪窝主轴转速 / Countersinking speed | 1500 | r/min |
| 锪窝进给速度 / Countersinking feed | 150 | mm/min |
| 锪窝参数（参考） / Countersink reference offset | -0.23 | 原文件未注明 / Not stated |
| 锤铆时间（分段 1） / Riveting time, segment 1 | 100 | ms |
| 顶铁顶紧力 / Bucking force | 40 | daN |
| 铆枪端顶紧力矩 / Rivet-side seating torque | 14 | % |
| 设备气压 / Air pressure | 0.7 | MPa |

同页还给出孔径 4.04–4.11 mm、同轴度 ≤0.02 mm、刀具寿命 2400 孔、夹层厚度 3.2–3.6 mm、
刀具 `D4.06_10_D10_71.5` 和紧固件 `NAS1097KE5-5`。

The adjustable input bounds are authored demonstration constraints, not values
specified by the PCD or certified operating envelopes. Editing a nominal marks
the recipe as `demo_modified`. Telemetry, interlocks, measured hole diameter
(4.075 mm), positioning error (0.008 mm), twelve-hole geometry and motion are
simulated. Specific robot models and real serial numbers are not established by
the supplied evidence; identities are explicitly marked DEMO.

This is an event-driven process twin with an authored SVG equipment schematic.
It has no CAD/kinematic calibration, collision solver, robot SDK, PLC connection
or physical measurement stream. Real-time control and safety interlocks remain
future adapter work in the original control systems. The demo does not establish
TRL 5 or physical process quality metrics.

## AAS 模型 / AAS model

资源命名空间为 `urn:a4s:drilling-riveting:`，运行状态只从 AAS 读取，无本地 JSON 回退。

| 对象 / Object | 标识后缀 / ID suffix | 用途 / Purpose |
| --- | --- | --- |
| 机器人类型模板 / Robot type | `type:robot` | Type shell; standard SMT and project template references |
| 工作站 / Workstation | `cell:01` | Aggregate instance |
| 制孔铆接机器人 / Tool robot | `asset:r1:01` | DEMO KUKA tool-side instance, derived from robot type |
| 顶紧机器人 / Backing robot | `asset:r2:01` | DEMO KUKA backing instance, derived from robot type |
| 工装及测量 / Fixture & metrology | `asset:fixture:01` | Auxiliary DEMO resource |

Digital Nameplate v3.0 and Technical Data v2.0 are instantiated with the existing
`aasctl.smt.instantiate` implementation from the maintained `CollectionofSMTs`.
Their standard semantic identifiers are retained. Standard metadata and published
templates are available in the [official IDTA template repository](https://github.com/admin-shell-io/submodel-templates).
No third-party standard certification is claimed.

### 工作站组成关系 / Workstation bill of materials

The robot type AAS references the scenario-specific BoM template
`urn:a4s:drilling-riveting:template:HierarchicalStructuresBoM:1:1`, copied from
IDTA 02011-1-1 with its standard semantic identifiers retained. The original
IDTA SMT keeps its official ID in `CollectionofSMTs.aasx`; the scenario template
uses a separate ID to avoid collisions across BaSyx startup packages.
The workstation instance references
`urn:a4s:drilling-riveting:sm:cell:bom:01`, instantiated from that SMT.
Its `ArcheType` is `OneDown`: the `EntryNode` identifies the workstation asset,
and three child `Entity` elements identify R1, R2 and the fixture. All are
`SelfManagedEntity` nodes whose `globalAssetId` matches the corresponding AAS's
`assetInformation.globalAssetId`. Three `HasPart` relationships point from the
entry Entity to the child Entities; no inverse `IsPartOf` duplicates are added.
Resolve each Entity to its independent AAS by matching this asset identity.

The source is the locally supplied `IDTA 02011-1-1_Template_HSEBoM.aasx`;
its SHA-256 and SDK compatibility conversions are recorded in
`a4s/machines/drilling_riveting/idta_02011_1_1.source.json`.
The original package remains unchanged. The SDK-readable copy retains template
slots and semantic IDs, adapting the XML namespace and invalid placeholder
reference types. The original Collection AASX is not rewritten by onboarding.
Onboarding adds the missing SMT/instance and shell references without replacing
existing execution, recipe, skill or capability submodels.

This hierarchy describes composition. The existing workstation runtime still
uses its configured model IDs; it does not yet discover resources through BoM.

The workstation chat has a scoped system identity as this station's intelligent
assistant. Its UI supplies the stable AAS idShort `DualRobotDrillingRivetingCell01`
instead of an instance ID. The assistant is instructed to discover the current
Instance AAS, follow its submodel and BoM references, and resolve child Entities
by asset identity. Missing or ambiguous instances must be reported rather than
guessed. This identity persists across follow-up messages and approval replies
in the same chat connection; the selected context remains in the recorded turn.

| 子模型 / Submodel | 类型 / Origin | 内容 / Content |
| --- | --- | --- |
| Nameplate × 4 | IDTA 02006 v3.0 | Identity, manufacturer and DEMO serial numbers |
| TechnicalData × 4 | IDTA 02003 v2.0 | General technical information; unknown fields remain unfilled |
| CapabilityDescription × 4 | IDTA 02020 v1.0.2 project profile | R1/R2/fixture offered capabilities; cell scenario requirements; CapabilityRealizedBy links to Operations |
| DrillingRivetingProcess | A4S project extension v1.0 | Nominals, units, provenance, demo bounds, quality references |
| WorkcellExecution | A4S project extension v1.0 | Recipe, telemetry, conditions, roles, progress, events |
| RobotSkillServices | A4S project extension v1.0 | Role, capability, implementation, conditions, effect, evidence, Operations |
| CooperativeScenario | A4S project extension v1.0 | Two scenario templates, role requirements, resource capabilities, task rules |
| ProcessConfigurationCatalog | A4S project extension v1.0 | Nine reviewed PCDs, 43 stack conditions, revisions, provenance and segmented programs |
| MultimodalDataInterfaces | A4S project extension v1.0 | Seven data contracts, supported formats and explicit implemented/reserved adapter states |

Six corresponding `kind=Template` submodels describe the project extensions.
They use the project namespace and are explicitly distinct from IDTA standards.
An additional named project profile of IDTA 02020 retains the published structure and semantic IDs for supported capability features.
The robot shells share role-scoped skill service contracts. There are 5 shells
and 25 submodels in the upgraded seed: 7 templates and 18 instances. The seed also includes
314 ConceptDescriptions; runtime evidence can introduce further described concepts.

### 标准优先、命名与概念字典（2026-11-04）

已检查用户指定的 `BaSyxMinimal/aas/CollectionofSMTs.aasx`：包含64个子模型、3021个
ConceptDescription，**不含CapabilityDescription**。原文件保持不变，SHA-256为
`0445d540604235c173bd357aed1fff42d57141c439059f15f0c60bb5eade8677`。
原始清单保存在 `work/records/aas-semantics-inventory-20261104.json`。

| 本地/官方模型 | 本项目处理 | 决策依据 |
| --- | --- | --- |
| Digital Nameplate / Technical Data | 已从本地库实例化 | 沿用身份及通用技术信息的标准字段与语义 |
| Capability Description，IDTA 02020 v1.0.2 | 从官方发布源固定版本，建立项目应用剖面及4个实例 | 本地库缺失；将所需能力、可提供能力与具体技能实现分开 |
| ProcessParameters | 本地存在，保留作为参数结构映射候选 | 本地模板采用旧的 `https://admin-shell-io/...` 标识，不能直接冒充当前02031 Type/Instance发布版；PCD适用性、分段程序及差异证据继续由项目扩展管理 |
| HandoverDocumentation | 本地存在，未用作工艺配置本体 | 文档交付元数据不能替代PCD参数、叠层适用条件和执行契约 |
| TimeSeries | 本地存在，未将大数组写入执行SM | 当前采集数据保存在样本目录/文件对象；AAS维护信号定义、单位及接入关联 |
| AssetInterfacesDescription / MappingConfiguration | 本地存在，接口连接仍按实际实现范围声明 | 不能将预留的MQTT、OPC UA或数据库配置标成已连接设备 |

能力模板来源为 [IDTA官方02020 v1.0.2发布目录](https://github.com/admin-shell-io/submodel-templates/tree/main/published/Capability%20Description/1/0/2)。
原始JSON、版本/哈希记录及CC BY 4.0许可分别保存为
`a4s/machines/drilling_riveting/idta_02020_1_0_2.json`、`idta_sources.json`、`IDTA-LICENSE.txt`，
不在运行时下载浮动版本。

`standards.py` 保留标准的 `CapabilitySet`、`CapabilityContainer`、`Capability`、
`CapabilityRelations`、`CapabilityRealizedBy` 字段与semanticId。重复集合/容器只在模板允许
`EditIdShort` 的位置命名；例如 `ProvidedCapabilities`、`holeMaking`。
三个资源实例共声明14项可提供能力，工作站实例按场景和角色声明所需能力。
能力以标准 `Capability` 表达，领域能力概念通过 `supplementalSemanticIds` 指定，
用 `Offered` / `Required` 角色区分供应与需求；不是把字符串属性改名为Capability。
14条 `CapabilityRealizedBy` 的 `first` 指向对应Capability，`second` 指向实际技能Operation；
项目技能另有反向 `capabilityReference`，模型引用可以逐段解析。
角色匹配优先读取IDTA实例中的可提供能力和场景按角色声明的所需能力，旧逗号分隔描述仅用于升级前兼容。

部署模板的标识为 `urn:a4s:drilling-riveting:template:CapabilityDescriptionProfile:1:0`，
**是IDTA标准的项目应用剖面，不冒用完整官方模板的标识**。它保留本项目使用的标准结构，
省略可选的属性约束、OCL/Operation约束与能力组合；不声称实现了这些推理能力。
官方完整模板包含未实例化的多类型列表示例及重复类型的递归qualifier，不能将其原样示例值
当作可部署实例通过当前SDK严格校验。本项目保留原始文件供核对，应用剖面不引入这些未使用占位结构。
启动器在载入新seed后会补齐该剖面到CollectionofSMTs的引用，不改写原AASX或清空目录。

命名依据 [AAS官方idShort建议](https://github.com/admin-shell-io/questions-and-answers#are-there-any-best-practices-how-to-choose-the-idshort-of-an-element)：
采用标准SMT时保留其指定idShort；自定义SME统一采用lowerCamelCase，例如
`spindleSpeed`、`profileSnapshot`、`rivetSegments`、`durationMs`。
camelCase是本项目的命名规则，不声称元模型强制所有标准字段改成小写首字母。
Submodel/Shell原有标识及标准模板中的PascalCase字段保持稳定。

`semantics.py` 对项目SME提供中英文description和稳定的semanticId，并生成可解析的
ConceptDescription。其 `embeddedDataSpecifications` 使用IEC61360，包含英文preferredName、
中英文definition、sourceOfDefinition和dataType；可测量量的单位位于
`dataSpecificationContent.unit`，而不是只靠名为unit的qualifier。
IEC61360 shortName仅在长度不超过18字符时填写，较长名称保留在preferredName中。
计数、标识、布尔值和集合不强加物理单位。单位规定遵循
[IDTA Part 3a IEC61360](https://industrialdigitaltwin.io/aas-specifications/IDTA-01003-a/v3.1/specification.html)。

| 示例SME | IEC61360单位 | 语义边界 |
| --- | --- | --- |
| spindleSpeed | r/min | 钻孔主轴转速，所在集合区分设定/观测 |
| feedRate | mm/min | 轴向进给速度 |
| clampForce / buckingForce | daN | 压脚夹紧力 / 顶铁力 |
| drillingTorque | N·m | 钻削扭矩，与控制器百分比设定区分 |
| rivetTorque / seatingTorquePct | % | 控制器百分比设定，不能标成N·m |
| durationMs / rivetTime | ms | 分段持续时间 / 首段时间 |
| airPressure | MPa | 气源压力 |
| countersinkOffset | 不声明 | 原PCD未注明单位，不擅自解释为mm |

运行事件中的 `before` / `after` 继承所在物理量的单位，使用独立的量纲概念；
事件/配置/程序段的重复条目使用通用条目概念，不为每个事件UUID创建新概念。
后续执行写入先补建新事件需要的概念，再发布执行状态。
HTTP/Python继续使用已有snake_case契约，`domain_key` 在AAS边界恢复原字段，兼容旧实例；
数据文件字段和原始PCD文本不做机械改写。PCD链接的 `aas_path` 由后端从实际元素生成，
例如 `profiles.pcd07C`；前端不再拼接旧路径。
智能体提示也说明两种字段命名，并要求依据实际AAS路径和概念单位回答。

### 保留业务值的语义升级

```powershell
.venv/Scripts/python.exe scripts/onboard-drilling-workstation.py --endpoint http://localhost:8081 --service-url http://localhost:8001 --write-seed --upgrade-semantics
```

升级前将六个项目实例及六个项目模板原文备份到 `work/records/aas-semantics-<timestamp>/before.json`。
先生成概念字典，再变更SME元数据和路径；逐文档检查并发变更并回读核对。
能力实例/应用剖面的可读名称另行备份至同目录 `capabilities-before.json`，只更新displayName，不覆盖已有能力声明。
执行批次、参数、铆接程序、进度、时间戳、版本及完整事件值保持不变，不通过reset实施迁移。
同一概念标识不得被静默改成另一单位/数据类型；这类变化须使用新概念版本。
AAS JSON/AASX导出包含主语义和supplementalSemanticIds对应概念，字典查询支持分页，
避免超过单页后导出丢失新概念。原料文档、正式样本库、MES及Docker数据卷均不参与此迁移。

语义验证记录位于 `work/records/aas-semantics-final-20261104/verification.json`：逐项检查5946个
项目模型节点、1626个带单位的量值节点，14条能力实现关系均可解析；初始seed及当前实例包通过
BaSyx SDK严格反序列化，实际工作站/机器人JSON与AASX导出包含能力补充概念，页面PCD路径及能力模型跳转通过。
字典结果还经过遍历顺序无关性测试，确保设定值与观测值不会因生成顺序不同而改变共同概念的含义。
229项相关后端回归、46项前端测试及生产构建通过。角色匹配的测试分别修改标准模型的所需能力和可提供能力，
确认两侧都参与判定，不能只靠旧字符串通过匹配。

Recipe, telemetry and event evidence are stored in a single execution submodel.
Every write checks an expected revision, validates process conditions, replaces
that document and verifies readback. A process lock supports the current local
single-worker API. This is not a distributed CAS protocol: multiple API workers
or independent direct writers require a shared lock/CAS adapter. Use the service
for execution writes; direct AAS edits bypass its invariants.

Events remain in AAS across cycle resets; web and agent actions also enter the
existing harness ledger. For extended deployments, event retention, external
time-series storage, actual controller adapters and authenticated multiuser
operation require further engineering.

## API

| Method | Route | Behavior |
| --- | --- | --- |
| GET | `/api/workstation` | Current AAS state, specification, skill contracts and stages |
| POST | `/api/workstation/actions/recipe` | Validate and persist provided parameters |
| POST | `/api/workstation/actions/start` | Start or resume the simulation |
| POST | `/api/workstation/actions/advance` | Complete the current cooperative stage |
| POST | `/api/workstation/actions/pause` | Pause the simulation |
| POST | `/api/workstation/actions/fault` | Inject `guard_open`, `low_pressure` or `tool_worn` |
| POST | `/api/workstation/actions/recover` | Record operator review; restore demo conditions |
| POST | `/api/workstation/actions/reset` | Reset cycle progress, retain recipe and evidence |
| POST | `/api/workstation/actions/scenario` | Check capabilities and bind scenario/roles |
| POST | `/api/workstation/skills/{skill}` | Validate a declared contract and execute its cooperative stage |
| WebSocket | `/ws/chat` | Existing AgentLoop, with scoped workstation context and selected response language |

All mutation requests require `expected_revision`. Stale writes return 409.
Recipe requests add `parameters`; fault requests add `fault`; scenario requests
add `scenario` and `roles`.

Example skill invocation through the existing AAS CLI (the revision must match
the current state and the skill must match the current stage):

```powershell
aas op invoke urn:a4s:drilling-riveting:sm:skills:01 position.Execute --arg expected_revision=1
```

## 验证 / Validation

```powershell
.venv/Scripts/python.exe -m pytest tests/test_drilling_workstation.py tests/test_chat.py tests/test_basyx_seed_batch.py tests/test_blueprint_discovery.py tests/test_template_catalog.py --basetemp=work/temp/pytest/drilling-check -o cache_dir=work/temp/pytest/drilling-cache -q
.venv/Scripts/python.exe scripts/validate-basyx-seeds.py
.venv/Scripts/python.exe scripts/check-drilling-workstation.py --with-agent
npm.cmd --prefix frontend test
npm.cmd --prefix frontend run build
```

Choose a fresh `--basetemp` directory when an older Windows test directory is
locked; do not remove unrelated runtime directories.

The browser check uses real local AAS/API services, writes a demo recipe, reloads
it, advances the process, verifies all three fault cases, switches language and
scenario, exports evidence, checks resource models, and tests 375/768/1024/1440px
layouts. It restores the starting recipe/scenario in a ready cycle and retains
audit events. `--with-agent` calls the actual configured model and verifies its
answer against the current spindle speed. It refuses to start over an active
simulation. Screenshots and a JSON report are saved under `work/records/`.

Backend tests cover recipe/telemetry separation, state persistence, invalid and
stale writes, condition blocking, review/resume semantics, all twelve holes,
evidence retention, AAS-sourced validation, capability mismatch, scenario reuse,
physical-mode refusal, REST skill preconditions and SDK-readable seed models.

## PCD 解析与配置建模

本轮处理用户资料目录中的全部九份 `PCD-*.pdf`，共 **38 页**：
一页有可用文本层，其余 37 页完成中英文 OCR；全部页面保留渲染图和提取结果，
关键工艺表、分段程序、刀具适用卡以及附录红框参数另做图像核对。
OCR 结果只是解析证据，不会直接生成可执行配方。结构化目录在
[`pcd_catalog.json`](../a4s/machines/drilling_riveting/pcd_catalog.json)，包含 **43 项叠层工况**。
原 PDF、扫描图、签名与 OCR 中间产物仍留在本机；未复制进源代码交付目录。

| PCD / 版本 | 正文材料组合 | 产品厚度 mm | 锪窝参考值 | 当前分段程序：时间 ms |
| --- | --- | --- | ---: | --- |
| RI-01-C | 2060-T8E30 / 2099-T83 | 2.8–3.8 | -0.22 | 锤铆100、等待300、锤铆550 |
| RI-02-B | 2060-T8E30 / 2024包铝-O-T42 | 2.87–3.8 | -0.19 | 锤铆100、等待300、锤铆600 |
| RI-03-C | 2060-T8E30 / 7075包铝-O-T62或7050-T7451 | 3.4 | -0.23 | 锤铆100、等待300、锤铆600 |
| RI-04-B | 2524-T3(ML) / 2099-T83 | 3.2–3.6 | -0.23 | 锤铆100、等待300、锤铆600 |
| RI-05-D | 2524-T3(ML) / 2024包铝-O-T42 | 2.87–3.8 | -0.28 | 锤铆100、等待300、锤铆225 |
| RI-06-B | 2524-T3(ML) / 7075包铝-O-T62或7050-T7451 | 3.4 | -0.22 | 锤铆100、等待300、锤铆400 |
| RI-07-C | 2060-T8E30 / 2024包铝-O-T42 | 3.4–5.2 | -0.38 | 13段；前12段150/300交替，末段锤铆300 |
| RI-08-D | 2060-T8E30 / 2099-T83 | 3.4–5.2 | -0.38 | 13段；前12段150/300交替，末段锤铆300 |
| RI-09-B | 2524-T3(ML) / 2099-T83 | 3.2–3.8 | -0.18 | 锤铆100、等待300、锤铆800 |

九份正文的钻孔转速9000 r/min、进给900 mm/min、夹紧力40 daN、锪窝转速1500 r/min、
锪窝进给150 mm/min、设备气压0.7 MPa相同，但**工况、锪窝参考值、紧固件、分段时间、
顶紧力矩和顶铁力并不相同**。因此不能只保存“转速、进给、铆接时间”三个通用标量。
RI-07/08 的13段中存在多次顶铁力40/10 daN切换，等待段流量为0；当前表格逐行保存这些值。
铆接时去除铆枪侧夹紧力的正文备注也体现在仿真状态转换中。

源文件中的差异以 `issues` 保留在 AAS 中。例如：

- RI-07 正文工况1的3.07 mm低于同页声明的3.4–5.2 mm产品范围。
- RI-09 五项工况的层厚之和与原表总厚度不同，产品范围与理论范围也不重叠。
  `stated_total_mm` 与 `calculated_total_mm` 分开保存，不修正原文件、不混成一个“正确值”。
- RI-04 刀具卡的紧固件和三层适用条件不同于正文；RI-07/08 刀具卡材料也不同于正文。
- RI-08 升版说明中的旧版第三段1200 ms不替代当前13段表格；后续若干列重复标注“分段4”，
  保留其行序和数值，不据此猜测实际控制器变量。
- RI-05 文件名包含KUKA，而正文标题省略KUKA，两个标识分别保存。

这些配置可供本地仿真和工艺信息查询，不代表已经消除了源文件差异或获得现场工艺放行。

复现文档解析（不修改原件）：

```powershell
.venv/Scripts/python.exe scripts/parse-drilling-documents.py --source "<资料目录>" --output work/records/pcd-review
```

需要已安装的 Tesseract 及 `chi_sim`、`eng` 语言数据，以及 Python `documents` extra。
图片型页面的版面和方向会影响 OCR；应结合原图核对，不能只搜索 OCR 字符串推断工艺值。

## AAS、后端与前端的设计思路

### 1. 语义职责与数据流

```mermaid
flowchart LR
    P[本地 PCD 与 DOCX] --> R[提取与原图核对]
    R --> C[AAS 配置目录与数据契约]
    C --> S[工作站服务]
    E[AAS 执行状态与版本证据] <--> S
    S <--> V[Vue 工艺台与数据接入页]
    A[现有 AgentLoop] --> C
    A --> E
    V --> I[样本接入 API]
    C --> I
    I --> D[SQLite 元数据与数据源配置]
    I --> F[原始文件对象]
```

AAS 管理“这些数据与技能代表什么、适用于什么工况、应按什么契约调用”。
执行子模型管理“当前选了哪份工艺文件、哪个叠层工况、当前设定与实际仿真状态是什么”。
关系数据库管理需要按批次、设备和时间查询的样本目录及接入配置，文件对象保存原始媒体。
没有把视频、音频或大数组直接塞进 AAS，也没有用前端假数据填充接入状态。

### 2. 场景模板与 PCD 配置是两种不同的复用对象

`CooperativeScenario` 描述目标、角色、所需能力和任务依赖，例如“定位→压紧→钻孔→锪窝→检测→铆接→松开”。
`ProcessConfigurationCatalog` 则以一份PDF及其版本为一项工艺配置，再列出叠层工况、标称参数、
分段程序、质量参考、源文件名、SHA-256、页码和疑点。
同一套协同流程可以绑定不同PCD配置；壁板质量复核场景也可以复用相同定位和检测能力。

UI 选择先形成预览，点击“应用工艺配置”才提交。当前配置也可重新应用，以重新载入参考参数。
就绪/完成时直接应用；存在运行/暂停进度或未保存参数时，点击后显示一次确认，取消不写状态。
确认后由 `profile` 动作携带严格布尔字段 `restart_cycle=true`，一次AAS写入完成配置、程序及新批次切换，
不依赖前端串联暂停、重置和应用请求。旧事件保留，应用事件的 `previous_execution` 保存上一轮
标识、状态、孔位进度、配置、参数和铆接程序。异常未复核时仍拒绝切换，不能借配置应用绕过复核。
切换后停止页面连续推进，新批次处于就绪状态。按钮不再因选择相同或参数未保存而无说明地禁用。
配置卡仅显示选择与应用操作；“查看原始 PCD”旁的“查看 AAS SM”打开 BaSyx，
定位 `ProcessConfigurationCatalog` 的 `profiles.<所选配置>`。子模型ID由API返回，
链接沿用当前配置的仓库和查看器地址。厚度说明、流程提示和原文差异不在工艺台显示，详情通过AAS查看。
运行、暂停或异常流程不允许中途替换PCD；完成或重置后才能应用另一配置。
未保存的参数先保留在表单中，不能被一次选择操作或后台轮询覆盖。

### 3. 选择引用与执行快照同时保留

`WorkcellExecution` 新增以下语义：

| 字段 | 作用 |
| --- | --- |
| `profile_key` / `condition_key` | 当前引用的PCD配置及叠层工况 |
| `profile_snapshot` | 应用时的配置快照：原参数、原程序、来源与疑点 |
| `parameters` / `rivet_segments` | 当前实际使用、可编辑的演示配方 |
| `execution_id` | 本轮执行标识，供事件与多模态样本关联 |
| `events[].configuration` | 当次事件对应的PCD、工况、源文件哈希及执行标识 |
| `events[].program_change` | 分段程序的变更前后值 |

保留快照是为了让目录后续修订时，已经执行过的记录仍能解释。
只存一条指向“最新PCD”的引用会丢失历史上下文；仅复制参数又无法说明原始文件与工况。
修改配方不修改原始PCD标称值，状态会变为 `demo_modified`。

首段锤铆时间、力矩、顶铁力仍与旧版标量字段兼容；后端校验它们与完整程序首段一致。
分段身份、顺序、动作类型和来源页不可通过参数表随意改写；等待段流量必须为0。
当前仿真按工序级执行整个铆接程序，并将程序写入证据；没有声称逐毫秒驱动实体铆枪。

### 4. 写入服务承担一致性检查

工艺台提交 `expected_revision`，服务读取当前AAS状态后检查版本、运行阶段、参数边界和分段约束，
在同一执行子模型中更新配方、选择上下文和事件，再读取AAS核对结果。
同进程锁用于当前单worker演示；独立客户端直接写AAS、多worker服务仍需要共享锁或CAS适配。
参数边界是演示输入约束，不能当作PCD给出的认证工艺窗口。

配置目录和数据契约为可复用的项目扩展SMT，使用项目命名空间；
铭牌与通用技术信息继续复用现有标准SMT。新字段不伪装成IDTA发布标准。
前端从API读取AAS中的配置目录和技能契约，不另维护一套PCD参数常量。
智能体也读取 `profile_snapshot`，不再把RI-04-B当作所有问题的固定参考文件。

### 5. 前端以可读性、明确提交和可调整布局为主

`WorkstationWorkspace.vue` 负责工作站状态、配方草稿和提交；
`WorkstationProfiles.vue` 负责工艺文件/工况预览；`WorkstationProgram.vue` 编辑分段表；
`WorkstationData.vue` 管理接入配置、文件样本及元数据；`WorkstationChat.vue` 复用真实Agent会话。

正文约17px、参数标签约15px、辅助信息最低14px；公共导航及旧界面的主要表单、表格、对话文字也提高字号。
`useWorkstationSplit.ts` 处理指针捕获、宽度边界、方向键、Home复位和本地宽度记忆。
分割条旁提供按钮调整，拖拽不是唯一操作方式。工作台根据**自身宽度**切换布局，
窄屏改为上下排列；大表格在各自容器内滚动，不撑出整个页面。
原“生产运行”和“车间与 AAS”的共用分栏也支持拖拽、按钮、方向键、Home复位与宽度记忆，
切换页面后重新绑定尺寸观察器。
中英文仅改变显示文本，不改变参数ID、单位、原始文件版本或已有对话内容。

## 多模态数据与数据库接入

`多模态数据格式与类型总表.docx` 的XML段落和表格已完整解析，七类契约及用途已进入
`MultimodalDataInterfaces`：

| 类别 | 当前接收格式 | 需要关注的上下文 |
| --- | --- | --- |
| 图像 | PNG | 成像条件、标定版本、工件和孔位；有图像不等于可做精确几何测量 |
| 视频及关键帧 | MP4 / PNG | 采集时刻、工序、关键帧与其他信号的时间关联 |
| 音频 | WAV | 采样率、通道数、采集时间 |
| 振动 | HDF5（.h5 / .hdf5） | 采样率、轴/通道、传感器位置、单位 |
| 机械臂状态 | Parquet / CSV / JSON / JSONL | 设备、时间、关节/位姿单位、报警及任务上下文 |
| 钻铆过程 | JSON | 转速/进给/力等单位、工序与执行批次 |
| 标注及元数据 | CSV | 标签版本、框/掩膜引用、工件、孔位和标定信息 |

### 已实现的存储与接入

- 本地SQLite持久化数据源配置、配置版本与变更记录、样本目录和关联元数据；默认位置为
  `$A4S_HOME/workstation/drilling-riveting/multimodal.sqlite3`。
- 原始文件存入同目录下 `objects/`，名称由服务生成；目录记录文件名、字节数和SHA-256。
  二进制文件不在关系表中反复复制，AAS内保存契约和接入接口。
- 文件样本上传和HTTP推送共用一个 `multipart/form-data` API，字段为 `file` 与 `metadata`（JSON）。
  JSON/JSONL/CSV检查可解析性，PNG检查图像，其他二进制格式检查容器签名；这不是完整信号分析或质量检测。
- 样本关联AAS、设备、PCD及源哈希、工况、执行ID、工件和孔位；采集时间与入库时间分开。
  采样率、单位、标定版本缺失时记录 `quality_flags`，不编造缺失值、不把缺失信息判为合格测量。
- `data_origin` 区分未声明、采集记录和仿真；人工上传本身不证明设备在线或数据已物理验证。

### 为后续接入预留的部分

外部数据库、MQTT、OPC UA可以保存关联设备、服务地址、主题或连接配置引用，但当前状态明确为
`reserved`。尚未实现这些传输适配器的连接探测、订阅、字段映射和持续同步。
数据库连接引用如 `A4S_DATA_WORKCELL_DB`，是服务器环境变量名称，不在UI或AAS中填写账号密码。
“本地数据目录已就绪”指SQLite与样本存储可用，不代表外部业务数据库或实体传感器已经连接。

这样先固定数据类别、格式、上下文与接收入口，后续设备SDK或数据库适配器只需把数据按契约送入同一入口，
不用重写工艺台。真实流式接入仍需完成时钟对齐、采样/单位映射、断线重试、标定和适用范围验证。

### 配置与新增API

| 配置项 | 含义 |
| --- | --- |
| `A4S_WORKSTATION_DOCUMENTS` | 用户原始PCD目录；下载前校验所选版本的文件哈希 |
| `A4S_WORKSTATION_DATA` | 可选，覆盖工作站SQLite与原始样本目录 |
| `A4S_WORKSTATION_UPLOAD_MAX` | 可选，上传字节数上限，默认128 MiB |

| API | 功能 |
| --- | --- |
| `POST /api/workstation/actions/profile` | 提交 `profile_key`、`condition_key`、`expected_revision`；中断已有仿真须显式 `restart_cycle=true` |
| `GET /api/workstation/profiles/{key}/document` | 查看选定原PDF，校验源哈希；不接受任意本地路径 |
| `GET /api/workstation/data` | AAS数据契约、接入配置和真实存储状态 |
| `PUT /api/workstation/data/sources/{modality}` | 按配置版本保存接入方式及资源关联 |
| `POST /api/workstation/data/ingest/{modality}` | 校验文件与元数据并持久化 |
| `GET /api/workstation/data/samples` | 按类别查询最近样本 |
| `GET /api/workstation/data/samples/{id}/content` | 读取已登记的原始文件 |

接入元数据至少包含 `profile_key`、`condition_key`、`execution_id`；
`source_revision` 应使用数据源当前版本，防止上传期间配置变化后归属到另一来源。
正常失败会清理暂存文件，数据库元数据提交使用事务；文件系统与SQLite没有分布式两阶段提交，
进程崩溃后的孤立文件对账、保留策略和外部对象存储适配属于后续工作。

## 升级与验证边界

升级会补充目录、契约与引用，并为旧RI-04-B执行状态补上上下文；已有配方、暂停位置与历史事件保留。
执行中需要先暂停。`--upgrade` 对已迁移状态重复运行不产生重复迁移。
不使用重新生成seed的初始状态覆盖正在使用的工作站实例。

```powershell
.venv/Scripts/python.exe scripts/onboard-drilling-workstation.py --upgrade --write-seed --refresh-contracts
```

新增测试：

```powershell
.venv/Scripts/python.exe -m pytest tests/test_drilling_workstation.py tests/test_workstation_profiles_data.py -q --basetemp=work/temp/pytest/workstation-v2-check
```

浏览器验收脚本 `scripts/check-drilling-workstation-v2.py` 要求一个独立的BaSyx（8091）和API（8001），
使用独立 `A4S_HOME` / 数据目录导入seed，避免重置用户当前工作站。它验证字号、拖拽及键盘调整、
宽度记忆、PCD与工况切换、13段程序保存、SQLite样本入库与重载、预留适配器状态及响应式布局。
`--with-agent` 另核对真实智能体是否读取所选RI-07-C，而不是固定回答RI-04-B。
测试最后比对主工作站状态未变化。相关截图、OCR证据、测试报告位于 `work/records/`。

2026-11-03本地验证：70项后端测试、43项前端测试和生产构建通过；独立BaSyx/API上的浏览器验收
覆盖上述七组检查（含真实Agent读取RI-07-C），无浏览器脚本错误。主工作站保持原暂停工序位置；
真实样本目录仍为0条，测试样本只进入隔离目录。此结论不包含实体设备或外部数据库连接验证。

## 采集看板、信号与样本分析

工艺台的指标默认读取采集记录，不再把执行模型的演示值当作设备当前值。
采集、记录、过期与仿真有独立状态；缺少某个信号时返回 `latest: null`，界面显示“—”。
配方设定仍留在参数表中，不补入采集曲线。原气压指标移出默认四卡，新增钻削扭矩；
“趋势看板”包括主轴、进给、钻削力/扭矩、铆接力、夹紧力和位移，另可选择气压、关节及TCP信号。
点指标展开曲线，包含真实时间轴、单位、设备、工况和采集记录，可暂停刷新。

```mermaid
flowchart LR
    X[JSON批量推送 / 样本文件] --> V[格式、来源版本、单位与时间检查]
    V --> F[原始文件 / SHA256]
    V --> T[SQLite telemetry_frames]
    A[AAS MultimodalDataInterfaces] --> V
    T --> Q[设备 + 执行ID + PCD + 工况 + 来源筛选]
    Q --> K[指标 / 曲线 / 状态事件]
    F --> P[图像视频 / 波形频谱 / 信号表]
```

`MultimodalDataInterfaces` 增加 `signals`、`state_fields` 和 `stream_contract`，
声明字段、模态、单位、输入格式及10秒实时有效期；算法中的单位换算不改变原文件。
SQLite采用增量建表，保留已有 `sources`、`source_changes`、`samples`，新增 `telemetry_frames`。
原单位与原值同时保留；例如夹紧力400 N归一化为40 daN，扭矩使用N·m，位移使用mm。
机器人角度/速度支持deg或rad显式换算，力矩只在实际输入存在时展示。
运行模式、任务状态、报警码和工序事件作为离散状态，不伪造连续数值。

### 接入API与明确格式

- `POST /api/workstation/data/stream/process`、`.../robot_state` 接收JSON批次，
  单批1–2000帧。数据源先设为HTTP推送，使用当前 `source_revision` 和对应设备。
- `GET /api/workstation/telemetry` 按 `asset`、`execution_id`、`profile_key`、
  `condition_key`、`origin` 和时间窗查询；默认取已声明为 `recorded` 的记录。
- `GET /api/workstation/data/samples/{id}/preview` 返回从原文件解码的有限预览。

下例是接口格式示意，时间、执行ID及配置版本需来自实际采集上下文：

```json
{
  "metadata": {
    "asset": "cell",
    "profile_key": "pcd_04_b",
    "condition_key": "case_1",
    "execution_id": "<current execution_id>",
    "source_revision": 1,
    "data_origin": "recorded",
    "workpiece_id": "<workpiece>",
    "hole_id": 1
  },
  "frames": [{
    "timestamp": "<ISO8601 acquisition timestamp with offset>",
    "signals": {
      "spindle_speed": {"value": 9000, "unit": "rpm"},
      "clamp_force": {"value": 400, "unit": "N"}
    }
  }]
}
```

机器人帧可带 `states: {"run_mode":"AUT","task_status":"waiting","alarm_code":0}`；
过程帧可带 `states: {"process_event":"drilling_started"}`，纯事件帧无需数值信号。
CSV/Parquet机器人记录使用 `timestamp` 或 `capture_time` 列、标准信号列名及
元数据 `units` 的JSON映射（如 `{"joint_1_angle":"rad"}`）。未给出明确映射的文件仍可存储、预览，
不猜测列含义、不投影到当前KPI。JSON/JSONL采用同一帧结构。

只在HTTP推送、声明为采集记录且采集时间距当前不超过10秒时标记 `live`。
人工上传显示 `recorded`；过期推送显示 `stale`；源配置变更后不沿用旧版本数值。
看板约2秒轮询，不是硬实时控制链路；隐藏页面停止请求，图表刷新可暂停。
每个观测关联原始样本ID、源配置版本、PCD源哈希、执行ID和可选孔位。
智能体会按用户当前选择的采集/仿真来源查询，缺数据时不能用AAS演示值回答为真实测量。

### 七类文件的可视化边界

| 类型 | 实际预览 | 时间与单位 |
| --- | --- | --- |
| PNG | 原始图像 | 保留采集与标定元数据；未实现几何标定或自动缺陷判定 |
| MP4 | 浏览器原生视频播放/拖动 | 依赖浏览器支持的编解码器；未实现RTSP或相机SDK |
| WAV | 原音频、PCM波形、加窗幅值谱 | 使用文件采样率；幅度为归一化FS，不假定声压标定 |
| HDF5 | 数值数据集/通道选择、波形；有采样率时提供频谱 | 读取数据集 `unit/units`、`sample_rate_hz`；没有采样率则用样本索引 |
| Parquet / CSV / JSON / JSONL | 数据表、数值列曲线、标准信号投影 | 有带时区时间列时使用采集时间；否则样本索引 |
| 过程JSON | 标准过程曲线与事件 | 原始时间戳及显式单位 |
| 标注CSV | 标注与元数据表、数值列 | 不把外部掩膜路径自动读取成已关联图像 |

WAV波形最多预览前60秒、8通道；频谱最多使用65536个真实样本。
HDF5限制为16个数值数据集、每集8通道、前100万行；文本预览8 MiB，表格最多显示50行、
解析1万行；曲线以极值包络缩减到约600点。原文件保持完整，可下载。
没有采样率、时间或单位时显示对应缺失，不做插值来制造信号。
归档、重放和采集来源仍由调用方声明，文件可解析不等于传感器已经标定或硬件在线。

## OpenMES工作单与设备

“生产与设备”通过 `GET /api/workstation/mes` 读取现有OpenMES产线、工作单和登记工站。
使用原 `MesClient` 和服务器环境中的凭证，浏览器不获取令牌；只执行GET查询。
数据短暂缓存5秒，页面约10秒刷新；错误时显示不可用，不生成替代工作单。
展示订单号、原产线、产品、状态、已完成/计划量和计划时间；设备按真实登记记录显示。
如果设备 `custom_fields.aas_id` 已配置，则展示该关联。

2026-11-04检查时，现有MES包含一张Festo壳体工单、一个产线，未登记设备。
这些记录保留原名称与归属，没有自动变成钻铆工单，也没有补造两台机器人登记。
后续在MES登记钻铆产线、工站和工作单并建立AAS标识关联后，同一界面可直接显示。

## 动画现状与fact_sim渲染复用评估

`WorkstationTwin.vue` 使用手工SVG设备示意；AAS执行状态驱动工序、孔位和播放/暂停。
`drillingMotion.mjs` 对示意图的两段臂杆求二维逆解，由 `requestAnimationFrame` 插值肩、肘关节，
随定位、钻孔/锪窝进给、检查退刀和铆接脉冲调整末端目标。基座保持固定，暂停和异常冻结当前姿态；
页面隐藏时停止推进动作时钟，卸载时取消动画帧；减少动态效果偏好下使用静态阶段姿态。
这只是二维示意运动，不是实际机器人关节参数、CAD、标定或碰撞仿真。原先仅活动孔位旋转，
即使工序执行中双臂也不会动；现改为双臂与工序同时可见地变化。

工艺台概览按内容高度排列：孪生视图与参数表顶部对齐，表单不再随左栏被拉高；
参数按钮紧接字段，过程数据移至下方完整一行。默认仅显示四个信号的名称、数值、单位与来源时间，
曲线和媒体详情不占常驻布局。`useWorkstationHover.ts` 提供悬停延迟预览、点击固定、Esc/外部点击关闭、
滚动重定位及视口边缘避让。浮层通过Teleport挂到工作站根节点，移动鼠标进入浮层可继续操作。
独立“趋势”页仍保留完整曲线布局。

图像、视频、音频和振动入口复用 `WorkstationSamplePreview`；样本查询同时匹配设备、执行批次、
PCD配置/工况及数据来源，避免把其他批次样本显示为当前作业数据。没有匹配样本时显示空态，
不会生成媒体或采集数值。`GET /api/workstation/data/samples` 支持这些筛选，SQLite查询使用参数绑定。
设备链接使用快照的 `resource_ids` 与当前环境AAS仓库/查看器地址生成，设备正文不展示原始URN。

已检查相邻AgenticSimEngineering项目的 `ManufacturingReplay.vue`、
`manufacturingReplay.mjs`、`public/manufacturing/viewer.html` 及
`vendor/fact-sim/js/view3d/Viewer3D.js`。其渲染子集由原项目manifest固定上游提交
`330fdd2ebfc28d1e5978c35f8a188b662fccf85e`，保留Apache-2.0声明；
本地随附的Babylon.js版本为9.29.0；Babylon/WebGL渲染器接收 `nodes/connections/works/animations` 状态，Vue维护播放时钟、
时间轴、选择及SVG Line视图，通过隔离的iframe传递显示状态。

| 可复用部分 | 对本项目的帮助 | 需要补充的适配 |
| --- | --- | --- |
| Viewer、相机、拾取和资源释放 | 可旋转的多工站/物流场景与资源选择 | 从AAS资源/布局构建渲染状态，沿用当前选择ID |
| Vue播放时钟与事件时间轴 | 统一历史事件、曲线、视频定位时间 | 采用采集时间与时区；区分仿真时间，处理时钟偏差 |
| SVG Line视图 | 跨站交接与站间关系，低开销总览 | 建立AAS站点与MES工站映射 |
| 通用设备动画 | 工位运行状态与物流回放 | 双机器人需独立关节/末端适配器、坐标标定和真实模型 |

当前采用上述二维双臂运动，没有把另一项目的DES模型或通用设备网格当作双机器人运动模型。
若加入三维视图，应保留AAS为身份/语义底座，由观测/事件适配器驱动显示；
渲染器不负责设备控制、MES调度或工艺参数写入。复用代码时须同时保留上游LICENSE/NOTICE。

2026-11-04验证：93项相关后端测试、43项前端测试及构建通过。隔离数据目录中的HTTP批次
驱动了数值变化、单位换算、趋势和事件；WAV/HDF5/Parquet/PNG/CSV文件预览与原文件核对，
生成的有效MP4经页面原生播放器解码验证；中英文及375/768/1024/1440布局已检查。
正式目录没有写入这些测试样本，现有执行状态和MES业务记录保留。

### 紧凑布局与双臂动画验证（2026-11-04）

本次相关后端55项、前端46项测试及生产构建通过。二维运动测试独立计算SVG变换后的末端位置，
验证全部12个孔位、进退刀幅度与停止插值；媒体目录测试验证批次、设备、来源和PCD筛选互不串用。
浏览器以内存工作流和隔离媒体响应验证播放自动推进、双臂运动、暂停冻结、浮层悬停/固定/关闭，
以及直接打开真实AAS查看器、中英文和375/768/1024/1440屏宽。浮层显示不改变看板高度或页面内容高度；
参数最后字段到操作按钮的间距由约274px缩短到14px。
验证记录及截图位于 `work/records/compact-workstation-20261104/`，其中测试数值和媒体属于明确隔离的响应，
不写入正式样本库，也不改变正式执行进度。
