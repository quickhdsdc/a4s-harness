"""Project dictionary and a reversible AAS idShort boundary.

The Python/HTTP domain uses its existing keys. Project AAS elements use camelCase;
semantic identifiers carry stable source keys, so reading does not guess acronyms.
Published IDTA templates never pass through this naming transformation.
"""

from __future__ import annotations

from copy import deepcopy
import re
import time

BASE = "urn:a4s:drilling-riveting:"
IEC61360 = "https://admin-shell.io/DataSpecificationTemplates/DataSpecificationIEC61360/3/0"


def camel(name):
    parts = name.split("_")
    return parts[0][:1].lower() + parts[0][1:] + "".join(p[:1].upper() + p[1:] for p in parts[1:])


def language(zh, en):
    return [{"language": "zh", "text": zh}, {"language": "en", "text": en}]


def reference(identifier):
    return {"type": "ExternalReference", "keys": [{"type": "GlobalReference", "value": identifier}]}


# Definitions concern the quantity or information concept, not one screen label.
_TERMS = """
DrillingRivetingProcess|Reference process settings, demonstration input bounds and quality criteria for the dual-robot panel workstation.|壁板双机器人工作站的参考工艺设定、演示输入边界与质量准则。
RobotSkillServices|Invocable simulation skill contracts that realize resource capabilities through stage-checked Operations.|通过工序条件检查的Operation实现资源能力的可调用仿真技能契约。
CooperativeScenario|Reusable process goals, required role capabilities, task dependencies and resource bindings.|可复用的工艺目标、角色能力要求、任务依赖与资源绑定。
WorkcellExecution|Persisted execution state, parameter values, simulated observations and event evidence for a workcell batch.|工作站批次持久化的执行状态、参数值、仿真观测与事件证据。
ProcessConfigurationCatalog|Reviewed PCD configurations including source hashes, material applicability and segmented riveting programs.|经核对的PCD配置，包含源哈希、材料适用性与分段铆接程序。
MultimodalDataInterfaces|Data-modality contracts, canonical signal definitions, transport availability and sample storage interfaces.|数据类别契约、规范信号定义、传输可用性与样本存储接口。
position|Skill that brings the tool-side end effector to the target panel-hole position.|使刀具侧末端到达目标壁板孔位的技能。
drill|Skill that executes the drilling stage at the configured spindle speed and axial feed.|按配置主轴转速和轴向进给执行钻孔工序的技能。
countersink|Skill that executes countersinking at an existing hole using the configured settings.|按配置参数对已有孔执行锪窝的技能。
rivet|Skill that executes the selected multi-segment riveting program.|执行所选多段铆接程序的技能。
tool_check|Skill that checks tool readiness before machining.|加工前检查刀具就绪条件的技能。
retract|Skill that withdraws the tool from the workpiece.|使刀具从工件退离的技能。
align|Skill that aligns the backing end effector with the target hole.|使反侧支撑末端对准目标孔位的技能。
support|Skill that applies backing contact and support force.|施加反侧接触及支撑力的技能。
follow|Skill that coordinates backing-side movement with the tool-side robot.|使反侧机器人跟随刀具侧协同运动的技能。
buck|Skill that provides the backing-tool action during riveting.|铆接时执行顶铁支撑动作的技能。
release|Skill that releases clamping or supporting contact.|解除夹紧或支撑接触的技能。
park|Skill that returns the robot to a designated waiting position.|使机器人返回指定待机位置的技能。
inspect|Skill that obtains the hole-quality inspection result.|取得孔质量检查结果的技能。
fixture_check|Skill that checks the panel fixture readiness conditions.|检查壁板工装就绪条件的技能。
execute|Operation invoking a simulated skill after validating its process-stage and interlock conditions.|校验工序和联锁条件后调用仿真技能的Operation。
capability_reference|Model reference to the IDTA capability that this skill realizes.|指向本技能所实现的IDTA能力元素的模型引用。
panel_drilling_riveting|Reusable scenario covering positioning, clamping, drilling, countersinking, inspection, riveting and release.|覆盖定位、压紧、钻孔、锪窝、检验、铆接与松开的可复用场景。
panel_inspection|Reusable scenario covering panel positioning, clamping, inspection and release.|覆盖壁板定位、压紧、检验与松开的可复用场景。
r1|Tool-side robot resource and its declared offered capabilities.|刀具侧机器人资源及其声明的可提供能力。
r2|Backing robot resource and its declared offered capabilities.|反侧支撑机器人资源及其声明的可提供能力。
fixture|Panel fixture and metrology resource with declared readiness and inspection capabilities.|声明了就绪检查与检验能力的壁板工装及测量资源。
image|PNG raster-image ingestion contract for rivet heads, holes and panel surfaces.|铆钉头、孔口及壁板表面的PNG栅格图像接入契约。
video|Encoded process-video and keyframe ingestion contract.|编码工艺视频及关键帧的接入契约。
audio|Sampled acoustic waveform ingestion contract for drilling, riveting and background noise.|钻孔、铆接及背景噪声的采样声学波形接入契约。
vibration|Numeric accelerometer and vibration-channel ingestion contract.|加速度及振动通道数值数据的接入契约。
robot_state|Robot motion, controller-state and discrete-event ingestion contract.|机器人运动、控制器状态及离散事件的接入契约。
process|Machining parameter, force, torque and process-event ingestion contract.|加工参数、力、力矩及工艺事件的接入契约。
annotation|Labels, boxes, mask references and sample association metadata contract.|标签、检测框、掩膜引用及样本关联元数据契约。
manual_upload|Status of the operator-initiated file-upload adapter; upload does not prove a live physical connection.|操作员文件上传适配器的状态，上传不证明实体实时连接。
http_push|Status of the validated HTTP file and stream submission adapter.|经校验的HTTP文件及数据流提交适配器状态。
database|Availability of the external database adapter; reserved means configuration only.|外部数据库适配器的可用性，预留表示仅有配置入口。
mqtt|Availability of the MQTT transport adapter; reserved means configuration only.|MQTT传输适配器的可用性，预留表示仅有配置入口。
opcua|Availability of the OPC UA acquisition adapter; reserved means configuration only.|OPC UA采集适配器的可用性，预留表示仅有配置入口。
entry_thickness_mm|Thickness of the tool-entry material layer in the applicable stack condition.|适用叠层工况中进刀侧材料层的厚度。|mm
exit_thickness_mm|Thickness of the tool-exit material layer in the applicable stack condition.|适用叠层工况中出刀侧材料层的厚度。|mm
stated_total_mm|Total stack thickness stated by the source PCD, retained even when inconsistent with layer sums.|PCD原文标注的总厚度，与分层求和不一致时仍保留原值。|mm
calculated_total_mm|Arithmetic sum of the individual material-layer thicknesses.|各材料层厚度的算术和。|mm
product_stack_min_mm|Minimum product stack thickness specified by the PCD applicability range.|PCD适用范围规定的产品叠层厚度下限。|mm
product_stack_max_mm|Maximum product stack thickness specified by the PCD applicability range.|PCD适用范围规定的产品叠层厚度上限。|mm
theoretical_stack_min_mm|Lower total thickness in the theoretical stack range stated by the PCD.|PCD给出的理论叠层总厚度下限。|mm
theoretical_stack_max_mm|Upper total thickness in the theoretical stack range stated by the PCD.|PCD给出的理论叠层总厚度上限。|mm
countersink_min_mm|Minimum countersink diameter specified by the PCD quality criteria.|PCD质量准则规定的锪窝直径下限。|mm
countersink_max_mm|Maximum countersink diameter specified by the PCD quality criteria.|PCD质量准则规定的锪窝直径上限。|mm
countersink_angle_deg|Included countersink angle specified by the PCD.|PCD规定的锪窝锥角。|deg
countersink_angle_tolerance_deg|Permitted deviation of the countersink included angle.|锪窝锥角的允许偏差。|deg
burr_max_mm|Maximum permitted burr height specified by the PCD.|PCD规定的毛刺高度上限。|mm
roughness_max_um|Maximum permitted surface roughness specified by the PCD.|PCD规定的表面粗糙度上限。|µm
head_flush_min_mm|Lower permitted rivet-head flushness deviation relative to the panel surface.|铆钉头相对壁板表面的齐平度偏差下限。|mm
head_flush_max_mm|Upper permitted rivet-head flushness deviation relative to the panel surface.|铆钉头相对壁板表面的齐平度偏差上限。|mm
shop_head_min_mm|Minimum formed shop-head height specified by the PCD.|PCD规定的成形铆钉镦头高度下限。|mm
shop_head_diameter_min_mm|Minimum formed shop-head diameter specified by the PCD.|PCD规定的成形铆钉镦头直径下限。|mm
parameters|Process parameter values for the selected drilling, countersinking and riveting configuration.|所选制孔、锪窝及铆接配置的工艺参数值。
spindle_speed|Rotational speed of the drilling spindle; recipe and observed values are distinguished by their containing collection.|钻孔主轴转速，设定值与观测值由所属集合区分。|r/min
feed_rate|Axial tool feed per minute during drilling.|钻孔时刀具每分钟的轴向进给量。|mm/min
clamp_force|Normal clamping force applied by the pressure foot.|压脚施加的法向夹紧力。|daN
countersink_speed|Rotational speed of the spindle during countersinking.|锪窝时的主轴转速。|r/min
countersink_feed|Axial tool feed per minute during countersinking.|锪窝时刀具每分钟的轴向进给量。|mm/min
countersink_offset|Countersinking compensation setting transcribed from the PCD; the source does not specify its unit, so no length unit is inferred.|PCD原文的锪窝补偿设定，源文件未注明单位，不推断为长度量。
rivet_time|Duration of the first riveting segment; synchronized with the first program segment.|首段铆接持续时间，与程序第一段保持一致。|ms
bucking_force|Backing-tool contact force during riveting.|铆接时顶铁施加的接触力。|daN
rivet_torque|Rivet-side seating torque controller setting expressed as a percentage; not an absolute torque measurement.|铆枪端顶紧力矩的控制器百分比设定，并非绝对力矩测量。|%
air_pressure|Supply air pressure at the workcell pneumatic system.|工作站气动系统的供气压力。|MPa
quality|PCD quality acceptance reference values; not measured inspection results.|PCD规定的质量验收参考值，不是检测实测结果。
hole_min|Lower permitted finished-hole diameter from the selected PCD.|所选PCD的成孔直径下限。|mm
hole_max|Upper permitted finished-hole diameter from the selected PCD.|所选PCD的成孔直径上限。|mm
coaxiality_max|Maximum permitted coaxiality deviation of the hole.|孔的同轴度偏差上限。|mm
tool_life|Maximum hole count assigned to the referenced drilling tool.|参考钻头的允许加工孔数上限。
stack_min|Lower permitted total workpiece stack thickness.|工件叠层总厚度下限。|mm
stack_max|Upper permitted total workpiece stack thickness.|工件叠层总厚度上限。|mm
source|Provenance identifying the document or system from which the containing record was obtained.|包含记录的来源文档或系统溯源信息。
document|PCD document identifier and, where applicable, referenced page designation.|PCD文档标识及适用时的引用页码。
fastener|Fastener designation transcribed from the applicable PCD.|适用PCD原文给出的紧固件牌号。
tool|Tool designation transcribed from the applicable PCD.|适用PCD原文给出的刀具牌号。
material|Material designation or ordered stack material description from the PCD.|PCD给出的材料牌号或有序叠层材料说明。
equipment_reference|Equipment designation stated in the PCD; not a verified physical asset serial number.|PCD中的设备代号，并非经核验的实体设备序列号。
note|Supplementary source or applicability information for the containing record.|包含记录的补充来源或适用性说明。
role|Resource role assigned to the skill implementation in this workcell.|技能实现所绑定的工作站资源角色。
capability|Implementation-independent capability concept realized by this skill.|该技能实现的、与具体实现无关的能力概念。
stage|Process stage at which invocation of the skill is allowed.|允许调用该技能的工艺阶段。
implementation|Implementation strategy of the skill, including whether execution is simulated.|技能的实现方式，含执行是否为仿真。
preconditions|Conditions that must hold before the skill may execute.|技能执行之前必须满足的条件。
expected_effect|State transition or process effect expected after successful skill execution.|技能成功执行后预期的状态转移或工艺效果。
evidence|Evidence fields used to trace the invocation and its execution result.|用于追溯技能调用及执行结果的证据字段。
expected_revision|Execution-state revision supplied by the caller for optimistic concurrency checking.|调用者提供的执行状态版本，用于乐观并发校验。
revision|Revision of the containing execution or source record; source revisions remain authored text.|所在执行或源记录的版本，源文件版本保留原始文本。
templates|Reusable task scenarios expressed by goals, required capabilities and ordering rules.|以目标、所需能力及顺序规则描述的可复用任务场景。
goal|Intended manufacturing or inspection outcome of a reusable scenario.|可复用场景预期达到的制造或检验目标。
required_tool_capabilities|Capability identifiers required of the tool-side robot role.|刀具侧机器人角色所需的能力标识。
required_backing_capabilities|Capability identifiers required of the backing robot role.|反侧支撑机器人角色所需的能力标识。
required_inspection_capabilities|Capability identifiers required of the inspection role.|检验角色所需的能力标识。
rules|Ordered process-stage identifiers used to compose the scenario.|用于场景编排的有序工艺阶段标识。
resources|Available workcell resources and their offered capability identifiers.|工作站可用资源及其可提供能力的标识。
phase|Execution lifecycle state: ready, running, paused, fault or completed.|执行生命周期状态：就绪、运行、暂停、异常或完成。
step|Zero-based index of the active process stage; minus one means no stage is active.|当前工艺阶段的零基索引，负一表示无活动阶段。
completed_holes|Number of holes completed in the current execution batch.|当前执行批次已经完成的孔数。
total_holes|Planned number of holes in the current execution batch.|当前执行批次计划加工的孔数。
selected_hole|One-based identifier of the currently active workpiece hole.|当前活动工件孔位的一基编号。
updated_at|Time of the last execution-state change as an ISO 8601 timestamp with timezone.|执行状态最近变更的带时区ISO 8601时间。
mode|Execution origin; simulation values do not assert a physical machine observation.|执行来源，仿真值不代表实体设备观测。
profile_key|Stable application identifier of the selected PCD configuration.|所选PCD配置的稳定应用标识。
condition_key|Identifier of the selected material stack applicability condition within a PCD.|PCD中所选材料叠层适用工况的标识。
profile_snapshot|Source configuration captured when the batch was configured; preserves parameters, program and provenance.|批次配置时保存的源配置快照，含参数、程序及溯源信息。
key|Stable identifier of an entry within its containing application catalog.|条目在所属应用目录内的稳定标识。
document_heading|Heading transcribed from the source PCD.|源PCD原文的标题。
source_file|Original source-document filename without reinterpretation.|未经重新解释的原始源文档文件名。
source_sha256|SHA-256 digest of the original source-document bytes.|原始源文档字节的SHA-256摘要。
sha256|SHA-256 digest used to verify the referenced source artifact.|用于核验所引用源文件的SHA-256摘要。
page_count|Number of pages in the source document.|源文档的页数。
parameter_pages|Source pages supporting the extracted process settings.|支持所提取工艺设定的源文档页码。
review_method|Method used to transcribe and verify the source document.|转录和核对源文档所采用的方法。
entry_material|Material designation on the tool-entry side of the workpiece stack.|工件叠层进刀侧的材料牌号。
exit_material|Material designation on the tool-exit side of the workpiece stack.|工件叠层出刀侧的材料牌号。
conditions|Material stack combinations to which the PCD configuration applies.|该PCD配置适用的材料叠层组合。
index|Ordinal number assigned by the source table or containing catalog.|源表格或所属目录指定的序号。
layer_sum_consistent|Whether the sum of layer thicknesses agrees with the source stated total.|各层厚度之和是否与原文标注总厚度一致。
within_product_range|Whether the stated stack thickness falls within the PCD product thickness range.|原文叠层厚度是否处于PCD产品厚度范围内。
source_page|One-based page number supporting the containing extracted record.|支持该提取记录的源文档一基页码。
rivet_segments|Ordered riveting program, preserving active and wait segments from the selected PCD.|保留所选PCD动作段和等待段的有序铆接程序。
order|Execution order of a riveting program segment.|铆接程序段的执行顺序。
kind|Program segment type, distinguishing active riveting from a waiting interval.|区分铆接动作和等待间隔的程序段类型。
duration_ms|Duration of the containing riveting or waiting segment.|所在铆接动作段或等待段的持续时间。|ms
flow_channels|Number of enabled flow channels; zero identifies a waiting segment.|启用的流量通道数，零表示等待段。
seating_torque_pct|Controller seating-torque setting as a percentage, not torque in newton metres.|控制器顶紧力矩百分比设定，并非牛米力矩。|%
bucking_force_daN|Backing-tool force specified for the containing riveting segment.|所在铆接程序段规定的顶铁力。|daN
notes|Additional source-document notes retained for audit.|为核查保留的源文档补充说明。
zh|Chinese-language text of the containing multilingual application field.|所在多语言应用字段的中文文本。
en|English-language text of the containing multilingual application field.|所在多语言应用字段的英文文本。
issues|Source inconsistencies retained without silently merging or correcting the PCD.|保留的源文件不一致事项，不擅自合并或更改PCD。
code|Machine-readable identifier of a source discrepancy or execution event.|源数据疑点或执行事件的机器可读标识。
execution_id|Identifier separating one workcell execution batch from other batches.|区分工作站各执行批次的标识。
recipe_status|Whether current parameters match the source PCD or were changed for demonstration.|当前参数是否与PCD参考一致或经过演示修改。
fault|Currently active simulated fault requiring review before normal execution resumes.|当前需要复核才能恢复正常执行的仿真异常。
scenario|Identifier of the reusable task scenario selected for execution.|所选执行的可复用任务场景标识。
workpiece|Identifier of the workpiece associated with the execution batch.|与执行批次关联的工件标识。
telemetry|Simulated process observations associated with the current AAS execution state.|与当前AAS执行状态关联的仿真过程观测值。
position_error|Magnitude of tool positioning deviation; demonstration values are simulated.|刀具定位偏差的大小，演示值为仿真值。|mm
hole_diameter|Finished-hole diameter associated with the current inspection result.|与当前检验结果关联的成孔直径。|mm
tool_holes|Accumulated number of drilled holes assigned to the simulated tool.|分配给仿真刀具的累计已加工孔数。
interlocks|Boolean execution conditions checked before a simulated stage can run.|仿真工序执行之前检查的布尔执行条件。
guard_closed|Whether the simulated protective guard is closed.|仿真防护门是否关闭。
robots_ready|Whether both simulated robots are ready for cooperative execution.|两台仿真机器人是否已经就绪。
fixture_locked|Whether the workpiece fixture is declared locked in the simulation.|仿真中是否声明工件夹具已经锁定。
pressure_ok|Whether the simulated pneumatic supply meets the demonstration condition.|仿真气源是否满足演示条件。
tool_ok|Whether the simulated tool is within its declared demonstration life.|仿真刀具是否处于声明的演示寿命内。
roles|Binding from scenario role identifiers to available resource identifiers.|场景角色标识到可用资源标识的绑定。
tool_robot|Resource assigned to tool-side drilling and riveting tasks.|绑定刀具侧制孔与铆接任务的资源。
backing_robot|Resource assigned to backing and cooperative support tasks.|绑定反侧顶紧及协同支撑任务的资源。
inspection|Resource assigned to inspection tasks, or its implementation-independent inspection capability.|绑定检验任务的资源或与实现无关的检验能力。
events|Ordered execution evidence retained across resets and process-configuration changes.|跨重置及工艺配置变更保留的有序执行证据。
schema_version|Version of the application data contract used by this submodel.|该子模型采用的应用数据契约版本。
default_profile|PCD configuration selected when creating an initial demonstration instance.|创建初始演示实例时选用的PCD配置。
profiles|Catalog of PCD process configurations with applicability, parameters and source evidence.|含适用性、参数和源证据的PCD工艺配置目录。
modalities|Document-derived contracts for image, video, audio, vibration, robot, process and annotation data.|文档定义的图像、视频、音频、振动、机器人、过程及标注数据契约。
label|Human-readable names of the containing data contract or signal.|所在数据契约或信号的可读名称。
formats|Permitted serialization or media formats for this data modality.|该数据类别允许的序列化格式或媒体格式。
extensions|Filename extensions accepted by the data-ingestion contract.|数据接入契约接受的文件扩展名。
media_type|MIME content type declared by the data-ingestion contract.|数据接入契约声明的MIME内容类型。
data_type|Structural type of the ingested data, such as waveform or raster image.|接入数据的结构类型，例如波形或栅格图像。
description|Authored explanation of the containing signal or modality contract.|所在信号或数据类别契约的人工说明。
required_context|Context fields needed to associate a sample with an asset and execution batch.|将样本关联至资产和执行批次所需的上下文字段。
metadata_fields|Supported sample metadata, including sampling, units and calibration references.|支持的样本元数据，含采样、单位及标定引用。
adapters|Supported transport adapters and their implemented or reserved status.|支持的传输适配器及其已实现或预留状态。
signals|Signal definitions including canonical units and the owning data modality.|包含规范单位和所属数据类别的信号定义。
unit|Unit symbol declared for the containing signal; IEC61360 concepts define the quantity unit.|所在信号声明的单位符号，量的单位由IEC61360概念定义。
modality|Data-modality identifier to which the signal belongs.|该信号所属的数据类别标识。
drilling_force|Axial force exerted during drilling.|钻孔过程的轴向力。|N
drilling_torque|Measured drilling torque about the tool spindle axis.|绕刀具主轴轴线测得的钻削力矩。|N·m
riveting_force|Measured force applied during riveting.|铆接过程中测得的作用力。|N
displacement|Linear displacement measured by the process acquisition interface.|过程采集接口测得的线位移。|mm
state_fields|Discrete robot and process event fields supported by the stream contract.|流数据契约支持的离散机器人状态与工艺事件字段。
run_mode|Robot controller operating mode reported by the data source.|数据源报告的机器人控制器运行模式。
task_status|Task execution status reported by the data source.|数据源报告的任务执行状态。
alarm_code|Alarm identifier reported by the data source, without inferred diagnosis.|数据源报告的报警标识，不推断诊断结论。
process_event|Timestamped discrete event reported by the process data source.|过程数据源报告的带时间戳离散事件。
stream_contract|Schema, endpoint and limits for accepting process and robot-state frames.|接收过程及机器人状态帧的结构、端点及限制。
endpoint|HTTP route of the containing service or data-ingestion interface.|所在服务或数据接入接口的HTTP路由。
frame_fields|Fields and timestamp representation required in an accepted stream frame.|可接收流数据帧所需的字段及时间戳表示方式。
maximum_frames|Maximum number of frames accepted by one stream submission.|一次流数据提交允许的最大帧数。
live_max_age_seconds|Maximum age at which a captured reading may be labeled live.|允许将采集读数标为实时的最大时延。|s
storage|Persistence contract separating sample metadata from binary payload objects.|将样本元数据与二进制载荷分离的持久化契约。
metadata|Persistence backend used for sample metadata and source configuration.|样本元数据和数据源配置使用的持久化后端。
payloads|Storage mechanism for original sample file objects.|原始样本文件对象的存储机制。
ingestion|HTTP route used to submit a file under the modality contract.|按数据类别契约提交文件的HTTP路由。
real_device_connected|Whether the contract claims an implemented connection to a physical device.|契约是否声明已经实现实体设备连接。
id|Unique identifier of an execution evidence record.|执行证据记录的唯一标识。
action|Action that produced the containing execution evidence record.|产生所在执行证据记录的动作。
timestamp|ISO 8601 event time including timezone.|包含时区的ISO 8601事件时间。
details|Action-specific evidence describing a configuration change or process transition.|描述配置变更或工艺转移的动作特定证据。
configuration|PCD, applicability condition and batch identifiers active for an event.|事件发生时生效的PCD、适用工况及批次标识。
previous_execution|Previous batch snapshot retained when applying a process configuration.|应用工艺配置时保留的上一批次快照。
before|Value or program captured before the containing change.|所在变更发生之前保存的值或程序。
after|Value or program captured after the containing change.|所在变更发生之后保存的值或程序。
program_change|Before and after copies of a changed riveting program.|铆接程序变更前后的完整副本。
skill|Identifier of the invoked project skill contract.|所调用项目技能契约的标识。
intervention|Operator intervention required by the containing simulated fault.|所在仿真异常要求的操作员介入方式。
review|Recorded review decision used to recover a simulated fault.|用于恢复仿真异常的已记录复核决定。
hole|One-based workpiece hole identifier associated with the containing execution event.|与所在执行事件关联的工件孔位一基编号。
result|Declared outcome of the containing execution action; simulated_pass denotes a simulated result only.|所在执行动作声明的结果，simulated_pass仅表示仿真结果。
"""
TERMS = {row[0]: row[1:] for line in _TERMS.strip().splitlines() if (row := line.split("|"))}


def unit_for(name):
    term = TERMS.get(name)
    if term and len(term) == 3:
        return term[2]
    for suffix, unit in (("_mm", "mm"), ("_um", "µm"), ("_deg", "deg"), ("_hz", "Hz")):
        if name.endswith(suffix):
            return unit
    if re.fullmatch(r"joint_\d+_(angle|velocity|torque)", name):
        return {"angle": "deg", "velocity": "deg/s", "torque": "N·m"}[name.rsplit("_", 1)[1]]
    if re.fullmatch(r"tcp_[xyz]", name):
        return "mm"
    if re.fullmatch(r"tcp_r[xyz]", name):
        return "deg"
    return ""


def definition(name):
    if name in TERMS:
        en, zh, *_ = TERMS[name]
        return language(zh, en)
    patterns = {
        r"pcd_\d+_[a-z]": (
            "PCD工艺配置及其原始参数、适用工况和来源。",
            "PCD process configuration with authored parameters, applicability and provenance.",
        ),
        r"case_\d+": (
            "PCD中单个材料厚度组合及其适用性检查。",
            "One PCD material-thickness combination and its applicability checks.",
        ),
        r"segment_\d+": (
            "单个铆接动作或等待程序段，含顺序和源页码。",
            "One riveting or waiting program segment with ordering and source page.",
        ),
        r"event_\d+": (
            "单次执行动作的可追溯证据记录。",
            "Traceable evidence record for one execution action.",
        ),
        r"issue_\d+": (
            "为核查保留的单项源文件不一致记录。",
            "One retained source-document discrepancy for audit.",
        ),
        r"joint_\d+_.*": (
            "指定机器人关节的角度、速度或力矩及其采集定义。",
            "Angular position, velocity or torque of the identified robot joint, or its acquisition definition.",
        ),
        r"tcp_.*": (
            "工具中心点在设备声明坐标系中的位置或欧拉角分量。",
            "Tool centre point position or Euler-angle component in the coordinate system declared by the asset.",
        ),
    }
    for pattern, (zh, en) in patterns.items():
        if re.fullmatch(pattern, name):
            return language(zh, en)
    # Remaining quantity names are explicit dimensional acceptance criteria.
    words = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", name).replace("_", " ")
    return language(
        f"工作站契约中的{words}信息；具体适用范围由所属配置、资源或数据类别限定。",
        f"{words[:1].upper() + words[1:]} information in the workcell contract, scoped by the containing configuration, resource or data modality.",
    )


def domain_key(node):
    """Read both old snake_case AAS models and the enriched camelCase version."""
    name = node.get("idShort", "")
    for key in node.get("semanticId", {}).get("keys", []):
        identifier = key.get("value", "")
        if identifier.startswith(BASE + "concept:"):
            original = identifier.rsplit(":", 1)[1]
            if original not in (
                "eventEntry",
                "segmentEntry",
                "caseEntry",
                "profileEntry",
                "issueEntry",
            ):
                return original
    for prefix, original in (
        ("event", "event_"),
        ("segment", "segment_"),
        ("case", "case_"),
        ("issue", "issue_"),
    ):
        if re.fullmatch(prefix + r"\d+", name):
            return original + name[len(prefix) :]
    match = re.fullmatch(r"pcd(\d+)([A-Z])", name)
    if match:
        return "pcd_" + match[1] + "_" + match[2].lower()
    return name


def children(node):
    for key in ("submodelElements", "value", "statements", "annotations"):
        if isinstance(node.get(key), list):
            yield from (x for x in node[key] if isinstance(x, dict) and "modelType" in x)
    for key in ("inputVariables", "outputVariables", "inoutputVariables"):
        for variable in node.get(key, []):
            yield variable["value"]


def enrich(node, context=()):
    """Enrich owned project elements without changing their decoded domain values."""
    name = domain_key(node)
    is_submodel = node.get("modelType") == "Submodel"
    if not is_submodel:
        node["idShort"] = camel(name)
        node.setdefault("description", definition(name))
        if node.get("modelType") != "Operation":
            semantic_name = name
            for pattern, generic in (
                (r"event_\d+", "eventEntry"),
                (r"segment_\d+", "segmentEntry"),
                (r"case_\d+", "caseEntry"),
                (r"pcd_\d+_[a-z]", "profileEntry"),
                (r"issue_\d+", "issueEntry"),
            ):
                if re.fullmatch(pattern, name):
                    semantic_name = generic
            kind = node.get("modelType")
            category = "group" if kind == "SubmodelElementCollection" else "term"
            if kind == "Property":
                vt = node.get("valueType")
                if vt in ("xs:int", "xs:double", "xs:float", "xs:long"):
                    quantity = (
                        name
                        if unit_for(name)
                        else next((p for p in reversed(context) if unit_for(p)), "")
                        if name in ("before", "after", "value", "nominal", "min", "max")
                        else ""
                    )
                    unit = unit_for(quantity)
                    category = (
                        ("quantity-" + quantity)
                        if unit
                        else "integer"
                        if vt in ("xs:int", "xs:long")
                        else "real"
                    )
                else:
                    category = "boolean" if vt == "xs:boolean" else "text"
            node["semanticId"] = reference(BASE + "concept:" + category + ":" + semantic_name)
    else:
        node.setdefault("description", definition(name))
    for child in children(node):
        enrich(child, context + (name,))
    return node


def concepts_for(models):
    """Materialize every project concept, with IEC61360 definitions and units."""
    concepts = {}

    def visit(node):
        for key in node.get("semanticId", {}).get("keys", []):
            identifier = key.get("value", "")
            if not identifier.startswith(BASE):
                continue
            name = domain_key(node)
            if identifier.startswith(BASE + "skill:"):
                name = identifier.removeprefix(BASE + "skill:")
            preferred = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", name).replace("_", " ")
            content = {
                "modelType": "DataSpecificationIec61360",
                "preferredName": [
                    {"language": "en", "text": preferred[:1].upper() + preferred[1:]}
                ],
                "definition": deepcopy(definition(name)),
                "sourceOfDefinition": "A4S drilling/riveting workcell project dictionary; document provenance remains on the applicable configuration.",
                "dataType": "STRING",
            }
            if ":concept:capability:" in identifier:
                content["definition"] = deepcopy(node["description"])
            short_name = camel(name)
            generic = {
                "profileEntry": ("PCD配置条目", "PCD configuration entry"),
                "caseEntry": ("材料叠层工况", "Material stack case"),
                "segmentEntry": ("铆接程序段", "Riveting program segment"),
                "eventEntry": ("执行事件", "Execution event"),
                "issueEntry": ("源文件疑点", "Source discrepancy"),
            }.get(identifier.rsplit(":", 1)[-1])
            if generic:
                content["preferredName"] = language(*generic)
                short_name = identifier.rsplit(":", 1)[-1]
            if len(short_name) <= 18:
                content["shortName"] = [{"language": "en", "text": short_name}]
            vt = node.get("valueType")
            if vt == "xs:boolean":
                content["dataType"] = "BOOLEAN"
            elif vt in ("xs:int", "xs:double", "xs:float", "xs:long"):
                quantity = (
                    identifier.split(":quantity-", 1)[-1].split(":", 1)[0]
                    if ":quantity-" in identifier
                    else name
                )
                unit = unit_for(quantity)
                content["dataType"] = (
                    "REAL_MEASURE"
                    if unit
                    else "INTEGER_COUNT"
                    if vt in ("xs:int", "xs:long")
                    else "REAL_COUNT"
                )
                if unit:
                    content["unit"] = unit
            concept = {
                "modelType": "ConceptDescription",
                "id": identifier,
                "idShort": camel(identifier.removeprefix(BASE).replace(":", "_")),
                "description": deepcopy(content["definition"]),
                "embeddedDataSpecifications": [
                    {"dataSpecification": reference(IEC61360), "dataSpecificationContent": content}
                ],
            }
            if identifier in concepts:
                old = concepts[identifier]["embeddedDataSpecifications"][0][
                    "dataSpecificationContent"
                ]
                if old.get("unit") != content.get("unit") or old["dataType"] != content["dataType"]:
                    raise ValueError("Conflicting concept semantics: " + identifier)
            else:
                concepts[identifier] = concept
        for child in children(node):
            visit(child)

    for model in sorted(models, key=lambda sm: sm.get("kind") == "Template"):
        visit(model)
    return list(concepts.values())


_CONCEPT_CACHE = {}


def ensure_concepts(client, models):
    """Publish new runtime evidence concepts before publishing their state values.

    Pure state-machine adapters may intentionally omit the dictionary surface.
    The maintained BaSyx HTTP adapter implements it. Cache only identities, with
    a short refresh period so external repository changes are observed.
    """
    if not hasattr(client, "create_concept_description"):
        return
    from a4s.aasctl.client import AasHttpError

    endpoint = (client.endpoint.base_url, client.endpoint.token)
    current = _CONCEPT_CACHE.get(endpoint)
    if current is None or time.monotonic() - current[0] > 60:
        current = (time.monotonic(), {c["id"] for c in client.list_concept_descriptions()})
        _CONCEPT_CACHE[endpoint] = current
    known = current[1]
    for concept in concepts_for(models):
        if concept["id"] in known:
            continue
        try:
            client.create_concept_description(concept)
        except AasHttpError as exc:
            if exc.status != 409:
                raise
            observed = client.get_concept_description(concept["id"])
            if observed.get("embeddedDataSpecifications") != concept["embeddedDataSpecifications"]:
                raise ValueError(
                    "Existing ConceptDescription conflicts with runtime semantics"
                ) from exc
        known.add(concept["id"])
