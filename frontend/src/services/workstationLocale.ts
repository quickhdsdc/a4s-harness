import { ref, watch } from "vue";

export const workcellLanguage = ref<"zh" | "en">(
  localStorage.getItem("a4s.workcell.language") === "zh" ? "zh" : "en",
);
watch(
  workcellLanguage,
  (value) => {
    localStorage.setItem("a4s.workcell.language", value);
    document.documentElement.lang = value;
  },
  { immediate: true },
);
export const wording = (zh: string, en: string) =>
  workcellLanguage.value === "zh" ? zh : en;
export const localized = (value: any) =>
  value?.[workcellLanguage.value] || value?.en || "";

const text: Record<string, [string, string]> = {
  data: ["数据接入", "Data intake"],
  profileApplied: [
    "PCD 配置已应用，工艺配方与分段程序已载入并回读。",
    "PCD configuration applied; recipe and segment program loaded and read back.",
  ],
  title: ["壁板双机器人协同钻铆", "Dual-robot panel drilling & riveting"],
  subtitle: [
    "工艺配置与数字孪生工作站",
    "Process engineering & digital twin workstation",
  ],
  workstation: ["钻铆工作站", "Drilling & riveting"],
  operations: ["生产运行", "Operations"],
  floor: ["车间与 AAS", "Shop floor & AAS"],
  simulation: ["仿真模式", "Simulation"],
  connected: ["AAS 已连接", "AAS connected"],
  offline: ["连接中断", "Disconnected"],
  refresh: ["刷新数据", "Refresh data"],
  overview: ["工艺工作台", "Process workspace"],
  scenarios: ["场景与技能", "Scenarios & skills"],
  telemetry: ["趋势看板", "Trends"],
  mes: ["生产与设备", "Orders & equipment"],
  evidence: ["执行记录", "Execution records"],
  aas: ["资产模型", "Asset models"],
  digitalTwin: ["工作站孪生视图", "Workstation twin"],
  reference: [
    "示意模型 · 非实体运动轨迹",
    "Schematic model · simulated motion",
  ],
  toolRobot: ["制孔 / 铆接机器人", "Drilling / riveting robot"],
  backingRobot: ["顶紧 / 配合机器人", "Backing / support robot"],
  fixture: ["壁板工装与测量", "Panel fixture & metrology"],
  tool: ["工艺执行", "Tool-side process"],
  backing: ["反侧支撑", "Backing support"],
  process: ["工艺配方", "Process recipe"],
  drilling: ["制孔", "Drilling"],
  countersinking: ["锪窝", "Countersinking"],
  riveting: ["铆接", "Riveting"],
  recipe: ["设定值", "Setpoint"],
  actual: ["仿真运行值", "Simulated actual"],
  unit: ["单位", "Unit"],
  parameter: ["参数", "Parameter"],
  save: ["应用工艺参数", "Apply process parameters"],
  saved: [
    "参数已保存至 AAS，并完成回读",
    "Parameters saved to AAS and read back",
  ],
  discard: ["撤销修改", "Discard edits"],
  modified: ["有未保存修改", "Unsaved changes"],
  sourceNote: [
    "参考值来自选定 PCD；可编辑范围为演示约束。",
    "Reference values come from the selected PCD. Editable ranges are demo constraints.",
  ],
  modifiedRecipe: ["已修改的演示配方", "Modified demo recipe"],
  referenceRecipe: ["工艺文件参考配方", "PCD reference recipe"],
  constraints: ["演示范围", "Demo range"],
  source: ["数据依据", "Data source"],
  start: ["启动仿真", "Start simulation"],
  resume: ["继续仿真", "Resume simulation"],
  pause: ["暂停", "Pause"],
  next: ["执行下一步", "Execute next step"],
  reset: ["新一轮演示", "New simulation cycle"],
  auto: ["连续仿真", "Auto advance"],
  cycle: ["协同工序", "Cooperative sequence"],
  ready: ["就绪", "Ready"],
  running: ["执行中", "Running"],
  paused: ["已暂停", "Paused"],
  fault: ["待人工复核", "Operator review"],
  completed: ["已完成", "Completed"],
  progress: ["孔位进度", "Hole progress"],
  hole: ["孔位", "Hole"],
  done: ["已完成", "Complete"],
  pending: ["待执行", "Pending"],
  current: ["当前", "Current"],
  spindle: ["主轴转速", "Spindle speed"],
  feed: ["进给速度", "Feed rate"],
  force: ["压脚夹紧力", "Clamping force"],
  pressure: ["设备气压", "Air pressure"],
  robotStatus: ["设备状态", "Resource status"],
  standby: ["待机", "Standby"],
  simulated: ["仿真生成", "Simulated"],
  interlocks: ["执行条件", "Execution conditions"],
  guard_closed: ["防护门关闭", "Guard closed"],
  robots_ready: ["双机器人就绪", "Both robots ready"],
  fixture_locked: ["工装已锁紧", "Fixture locked"],
  pressure_ok: ["气压满足条件", "Pressure condition met"],
  tool_ok: ["刀具寿命满足条件", "Tool life condition met"],
  met: ["满足", "Met"],
  notMet: ["不满足", "Not met"],
  anomalies: ["异常演示", "Fault scenarios"],
  guard_open: ["防护门打开", "Guard open"],
  low_pressure: ["设备气压不足", "Low air pressure"],
  tool_worn: ["刀具寿命超限", "Tool life exceeded"],
  inject: ["注入异常", "Inject fault"],
  recover: ["确认复核并恢复", "Confirm review & recover"],
  faultNote: [
    "仿真已阻止后续执行。复核后恢复，再手动继续。",
    "Simulation blocked further execution. Review and recover, then resume manually.",
  ],
  none: ["无异常", "No fault"],
  assistant: ["工作站助手", "Workstation assistant"],
  assistantSub: ["设备与工艺数据助手", "Asset & process data"],
  welcome: [
    "你好，我是工作站助手。可以帮你查看工艺参数、解释双机协同条件，或定位当前异常。",
    "I can help you inspect process parameters, explain cooperative execution conditions, and investigate the current fault.",
  ],
  askParameters: [
    "有哪些工艺参数需要设置？",
    "Which process parameters need to be set?",
  ],
  askSpeed: [
    "现在钻孔的设定转速和运行转速是多少？",
    "What are the drilling setpoint and current spindle speed?",
  ],
  askState: [
    "工作站现在是什么状态？",
    "What is the current workstation state?",
  ],
  askFault: [
    "当前异常的原因是什么，如何恢复？",
    "What caused the current fault and how can I recover?",
  ],
  askPlaceholder: [
    "询问参数、设备状态或执行条件…",
    "Ask about parameters, status or conditions…",
  ],
  send: ["发送", "Send"],
  stop: ["停止回答", "Stop response"],
  thinking: ["正在读取与分析…", "Reading and analyzing…"],
  reconnect: ["重新连接助手", "Reconnect assistant"],
  agentDisconnected: ["助手未连接", "Assistant disconnected"],
  agentConnected: ["助手已连接", "Assistant connected"],
  connecting: ["正在连接…", "Connecting…"],
  toolEvidence: ["查看调用依据", "View tool evidence"],
  toolRunning: ["执行中", "Running"],
  toolFinished: ["已完成", "Completed"],
  operator: ["操作员", "Operator"],
  approve: ["批准", "Approve"],
  refuse: ["拒绝", "Refuse"],
  simulationNote: [
    "运行数据由演示模型生成；未连接实体机器人。",
    "Execution data is simulated. No physical robot is connected.",
  ],
  loading: ["正在读取工作站 AAS…", "Reading workstation AAS…"],
  retry: ["重试", "Retry"],
  unavailable: ["工作站数据不可用", "Workstation data unavailable"],
  overviewHint: [
    "选择设备查看详情，选择孔位查看加工进度。",
    "Select a resource for details or a hole to inspect its progress.",
  ],
  roles: ["角色绑定", "Role binding"],
  capability: ["所需能力", "Required capability"],
  resource: ["资源", "Resource"],
  scenario: ["场景模板", "Scenario template"],
  panel_drilling_riveting: ["壁板钻锪铆接", "Panel drilling & riveting"],
  panel_inspection: ["壁板孔质量复核", "Panel hole inspection"],
  bind: ["校验能力并应用", "Validate capabilities & apply"],
  bound: [
    "场景与角色已保存，能力匹配通过",
    "Scenario and roles saved; capability checks passed",
  ],
  scenarioHint: [
    "按角色、能力和任务依赖复用模板；应用时由后端检查资源能力。",
    "Reuse templates by role, capability and task dependency. Resource capabilities are checked on apply.",
  ],
  skillLibrary: ["可服务化技能", "Service-enabled skills"],
  preprogrammed: ["预编程 · 仿真实现", "Preprogrammed · simulated"],
  skillNote: [
    "技能契约定义角色、前置条件、预期效果和调用接口；当前演示执行工序级协同。",
    "Skill contracts describe roles, preconditions, effects and service interfaces. This demo executes cooperative process stages.",
  ],
  eventsEmpty: [
    "尚无执行记录。应用配方或启动仿真后，记录会写入 AAS。",
    "No execution records yet. Applying a recipe or starting simulation writes evidence to AAS.",
  ],
  time: ["时间", "Time"],
  action: ["操作", "Action"],
  revision: ["版本", "Revision"],
  details: ["详情", "Details"],
  trace: [
    "每次状态变化均含事件编号、时间和版本，并写入 AAS。",
    "Every state change records an event ID, timestamp and revision in AAS.",
  ],
  export: ["导出执行记录", "Export execution records"],
  modelNote: [
    "采用 IDTA 标准模型与已标注的应用剖面；钻铆专用契约使用项目扩展。",
    "Uses IDTA models and identified application profiles, with project extensions for workcell-specific contracts.",
  ],
  standard: ["标准 SMT", "Standard SMT"],
  custom: ["项目扩展 SMT", "Project SMT extension"],
  viewAas: ["在 BaSyx 中查看", "Open in BaSyx"],
  identityNote: [
    "资源为 DEMO 实例，具体机器人型号与序列号待现场核验。",
    "Resources are DEMO instances. Physical robot models and serial numbers require site verification.",
  ],
  recipeAction: ["保存工艺配方", "Save process recipe"],
  startAction: ["启动 / 继续", "Start / resume"],
  advanceAction: ["执行工序", "Execute stage"],
  pauseAction: ["暂停仿真", "Pause simulation"],
  faultAction: ["注入异常", "Inject fault"],
  recoverAction: ["复核恢复", "Review & recover"],
  resetAction: ["重置加工进度", "Reset cycle"],
  scenarioAction: ["应用场景", "Apply scenario"],
  stale: ["数据待刷新", "Data needs refresh"],
  unsavedHint: [
    "请先应用或撤销参数修改，再启动仿真。",
    "Apply or discard parameter edits before starting simulation.",
  ],
};
export const wt = (key: string) =>
  text[key]?.[workcellLanguage.value === "zh" ? 0 : 1] || key;
export function workcellError(message: string) {
  if (workcellLanguage.value === "en") return message;
  const errors: [string, string][] = [
    ["Data source changed", "数据源配置已发生变化，请刷新后重新核对并提交。"],
    ["File format does not match", "文件格式与所选数据类别不匹配。"],
    [
      "Invalid sample metadata",
      "元数据格式不正确，请核对时间、数值与关联标识。",
    ],
    ["Invalid PNG", "PNG 文件校验失败。"],
    [
      "Invalid structured text",
      "结构化文件校验失败，请检查 JSON、JSONL 或 CSV 内容。",
    ],
    ["Data payload exceeds", "样本超过当前配置的上传大小限制。"],
    ["First-segment parameters", "首段参数与分段程序不一致，请核对后保存。"],
    [
      "Workstation data storage",
      "数据存储暂不可用，请检查数据目录和数据库连接后重试。",
    ],
    ["Unknown PCD", "无法找到工艺配置或叠层工况，请刷新后重试。"],
    [
      "transport adapter is reserved",
      "此接入方式仍为预留适配器，请使用文件样本或 HTTP 推送。",
    ],
    [
      "State changed",
      "数据已发生变化，请刷新后重试。未保存的参数仍保留在表单中。",
    ],
    ["Finish or reset", "请先完成或重置当前流程，再修改配方或角色绑定。"],
    ["Only a ready or paused", "只有就绪或暂停状态可以启动仿真。"],
    ["Start the simulation", "请先启动仿真，再执行下一工序。"],
    [
      "Interlock check failed",
      "执行条件不满足，请检查防护门、机器人、工装、气压和刀具状态。",
    ],
    ["Resolve the existing fault", "请先复核并恢复当前异常。"],
    ["Pause the cycle", "请先暂停仿真，再重置加工进度。"],
    ["Review and recover", "请先复核并恢复异常，再重置加工进度。"],
    [
      "does not provide capabilities",
      "选定资源不具备该角色所需的能力，请调整角色绑定。",
    ],
    ["Bind three distinct", "请为三个角色分别绑定不同的资源。"],
    ["demo range", "参数超出演示范围，请检查对应输入框下方的范围提示。"],
    [
      "Workstation AAS unavailable",
      "无法读取工作站 AAS，请检查 BaSyx 服务和注册状态后刷新。",
    ],
    ["AAS readback differs", "AAS 回读与提交数据不一致，请刷新后核对当前值。"],
    ["Request timeout", "请求超时，请刷新并核对当前状态。"],
    ["Failed to fetch", "连接失败，请检查后端服务后重试。"],
  ];
  return errors.find(([prefix]) => message.includes(prefix))?.[1] || message;
}
export const actionLabel = (key: string) =>
  wt(
    (
      {
        recipe: "recipeAction",
        start: "startAction",
        advance: "advanceAction",
        pause: "pauseAction",
        fault: "faultAction",
        recover: "recoverAction",
        reset: "resetAction",
        scenario: "scenarioAction",
        profile: "profileApplied",
      } as any
    )[key] || key,
  );
