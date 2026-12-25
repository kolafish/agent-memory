# 02 · 现有项目把记忆系统拆成了什么？

[首页](../README.md) · [全局架构](architecture.md) · [五个端侧实现](native.md) · [四个通用框架](frameworks.md) · [端侧设计](on-device.md)

调研于 2026-12-25。先比较 13 个能管理记忆的项目，再看 4 个存储与检索组件、2 个系统产品。表内编号对应[全局图](architecture.md)。前九项的“源码”链接进入本仓库的逐步拆解，每一节都有相应版本的代码或官方说明。其余以项目公开文档为准。

## 用哪种数据作为长期依据？

| 架构 | 最重要的数据单位 | 核心操作 | 对“以后坐过道，这次坐靠窗”的处理 |
| --- | --- | --- | --- |
| 文件与常驻画像 | 一份可编辑的当前说明，另有任务日志 | 编辑文件、选择常驻范围、按需读细节 | 常驻文件写过道，靠窗只写在本次行程里 |
| 带键的事实与版本 | 一项事实及其版本、范围和依据 | 按键查找，替代旧值，限制适用范围 | 默认键是过道，当前行程的键是靠窗 |
| 追加事实与相关性检索 | 多条独立事实，带向量和元数据 | 抽取、去重、检索、重排 | 两条都可能被找出，仍需判断哪条适用于本次问题 |
| 时序图 | 来源事件、实体、带时间的关系 | 实体对齐，建立和关闭关系，回溯证据 | 把“人偏好过道”和“行程选靠窗”建成不同关系 |
| 经历与归纳 | 原始经历、证据支持的结论、可复用步骤 | 积累经历、总结模式、以反馈修订 | 记录一次例外，避免把它归纳成普遍习惯 |

这是几种可以叠加的设计。Wax 兼有原文与按键事实，Hindsight 也会把事实连成图。下表都按同一套问题展开，方便横向比较。

## 写入矩阵 · ① 采集和准入，② 提取和表达，③ 关联和更新，④ 存储与索引

| 项目 | ①② 谁选材料，保存什么 | ③ 怎样与旧记忆关联 | ④ 保存在哪里 |
| --- | --- | --- | --- |
| [velos/AgentMemory](https://github.com/velos/AgentMemory/blob/0cf95ad242fe8bb69a72399d1086fbd40f3c5361/README.md) · [源码](native.md#velos) | 调用方显式保存，或用启发式规则把消息变成画像、事实、决策、事件等 | 按类型和规范键处理重复、追加或新旧替代 | SQLite 记录与片段、关键词索引、sqlite-vec |
| [Wax](https://github.com/christopherkarani/Wax/blob/e0c165146c8d995e46fe959526954433b0067904/README.md) · [源码](native.md#wax) | `remember` 保存原话，`learn` 接收带键和来源的事实 | 长文有父子块，事实可附原文引句，同键的新事实可结束旧值 | 单个 .wax 文件，内含原文、FTS5 和向量索引 |
| [AiPersona](https://github.com/NerdSnipe-Inc/AiPersona/blob/099a5502ef96f5c0b725725335707e49a0b1240b/README.md) · [源码](native.md#aipersona) | 模型从一轮交互提取主语、谓词、宾语和纠错标记 | 实体与事实边，纠错可撤销旧边，人工编辑过的冲突待审 | SwiftData 存原文节点、实体、事实边与向量 |
| [Firn](https://github.com/janik96v/firn-local-ai/blob/5a5f8ec30eafaddf62114be4a88ae23069002263/README.md) · [源码](native.md#firn) | 工具直接写，或定期从近期消息抽取短句 | 词项重合去重，替换按子串匹配，整理任务另做归并 | 角色、用户、环境三个 Markdown 文件，历史会话有独立索引 |
| [PalmClaw](https://github.com/ModalityDance/PalmClaw/blob/75a42aeda0e580ebad0de4a38c00c94146148366/README.md) · [源码](native.md#palmclaw) | 消息累积到窗口阈值后，由配置的模型产出长期文档和历史摘要 | 整篇改写全局文件，历史按会话追加 | 全局 MEMORY.md、分会话历史与原消息 |
| [Mem0 Python OSS](https://github.com/mem0ai/mem0/blob/01e71093f862b7a76d83384433f7be3a955da06e/README.md#L54-L62) · [源码](frameworks.md#mem0) | 调用 `add`，模型提取事实，也可跳过抽取 | 哈希去重，实体关联记忆 ID。此版本自动抽取只追加，显式更新另有接口 | 默认本地 Qdrant 存向量和字段，SQLite 存消息与变更 |
| [Graphiti](https://github.com/getzep/graphiti) · [源码](frameworks.md#graphiti) | 调用 `add_episode`，抽实体和关系，保留事件依据 | 解析实体，识别矛盾，按时间关闭旧边 | 图数据库存事件、实体和关系及检索所需字段 |
| [Letta MemFS](https://docs.letta.com/concepts/memfs) · [源码](frameworks.md#letta) | 主 Agent、用户指令或后台 Agent 整理 Markdown | 路径、索引和正文组织层次，Git 跟踪变更 | Git 记忆库与本机工作副本。云端 Agent 另有托管库 |
| [Hindsight](https://github.com/hindsightai/hindsight) · [源码](frameworks.md#hindsight) | `retain` 从原文块提取外部事实和 Agent 经历 | 时间、实体、语义和因果关系，观察结论可指回多条事实 | 以 PostgreSQL 部署为例，同库保存事实、关系和检索索引 |
| [OpenClaw](https://docs.openclaw.ai/concepts/memory) | Agent 写每日笔记与精简的长期文件，压缩前可触发保存 | 由文件位置、日期和编辑内容表达长期与临时信息 | Markdown 为原文，内置搜索默认用 SQLite |
| [LangMem](https://langchain-ai.github.io/langmem/concepts/conceptual_guide/) | 应用用记忆管理器、工具或后台任务提取符合结构的记录 | 单份画像可局部修订，集合存多条事实，以命名空间隔离 | 接入 LangGraph Store 等后端，进程内示例需另配持久化 |
| [MemOS 本地插件](https://github.com/MemTensor/MemOS/blob/main/docs/en/openclaw/local_plugin.md) | 任务后收集会话、工具调用、观察和反馈 | 从轨迹归纳策略和技能，用后续执行反馈修订 | 本机 SQLite、技能包与日志 |
| [OpenViking](https://github.com/volcengine/OpenViking) | 提交会话时归档并提取 Markdown 记忆，资源和技能另行组织 | 用路径、目录层级与分层摘要关联内容 | `viking://` 逻辑目录、内容文件和语义索引，物理后端依部署而定 |

## 读取矩阵 · ⑤ 谁唤醒，⑥ 如何召回，⑦ 谁使用，⑧ 如何维护

“宿主”指集成这个库的应用。返回搜索结果和自动把内容交给回答模型是两种责任。表中最后一列也列出集成者需要补足或检验的行为。

| 项目 | ⑤ 何时查 | ⑥⑦ 如何选，如何用 | ⑧ 维护与边界 |
| --- | --- | --- | --- |
| [velos/AgentMemory](native.md#velos) | 应用调用 `prepareContext` | 按消息构造查询，融合关键词与向量排名，按 token 预算装入附出处的片段 | 当前上下文路径筛选有效类型，事件未必进入。归档后需另查原片段 |
| [Wax](native.md#wax) | 宿主按键读、工具查询，或适配器在生成前搜索 | 当前事实可直接读。原文用混合检索，适配器限制条数与长度 | 遗忘事实涉及来源引句，文档删除还要清除分块。物理回收另查 |
| [AiPersona](native.md#aipersona) | 会话预加载，每轮可追加查询 | 按实体关联数量选常驻内容，剩余项做 BM25 与向量检索，生成事实段落 | 撤销旧边与补新边是两个动作。需验证缓存失效和中文向量覆盖 |
| [Firn](native.md#firn) | 每次 Agent 调用，必要时调历史工具 | 常驻三个文件，历史用 FTS5 与 BM25 另查 | 充电、空闲等条件满足后整理。删除需考虑备份和候选稿 |
| [PalmClaw](native.md#palmclaw) | 每次构建请求，历史按需查 | 长期文件全文进提示词，历史按子串或正则逐行找 | 不同会话共享长期文件。覆盖长期文件不会清除原对话 |
| [Mem0](frameworks.md#mem0) | 宿主调用 `search` | 向量先给候选，再按关键词和实体加分。宿主选择注入哪些结果 | 应用需判断范围和旧值。删除向量后还要核对历史 |
| [Graphiti](frameworks.md#graphiti) | 宿主查询当前或历史时点 | 关键词和向量按名次融合，可用图关系扩展，宿主选择证据 | 失效仍保留历史，删除事件时需考虑其他来源 |
| [Letta MemFS](frameworks.md#letta) | 根目录常驻，子目录由 Agent 选择 | 默认以文件工具查读，语义搜索可扩展 | Git 可追踪改写，当前文件移除后还要处理历史与同步副本 |
| [Hindsight](frameworks.md#hindsight) | 宿主选 `recall` 或 `reflect` | 前者多路召回后按预算返回，后者可以继续查证并生成回答 | 后台归纳可能滞后，删除依据时要检查依赖的观察结论 |
| [OpenClaw](https://docs.openclaw.ai/concepts/memory-search) | 会话启动加载，工具按需查询 | 关键词与可用的向量结果合并，考虑时效等因素，读文件取细节 | 文件编辑与索引更新分开核对，检查嵌入与备用模型流向 |
| [LangMem](https://langchain-ai.github.io/langmem/) | 应用预读或模型主动调用工具 | 按键读画像，或在命名空间内搜索集合，将结果交给 Agent | 写入可同步或异步，持久化、更新与删除依应用配置 |
| [MemOS 本地插件](https://github.com/MemTensor/MemOS/blob/main/docs/en/openclaw/local_plugin.md) | 新任务开始前自动取回 | 在技能、轨迹与世界模型中查找，用排名融合和多样性筛选后注入 | 反馈改变经验价值和技能可靠性。移除原始轨迹后还要核查衍生技能 |
| [OpenViking](https://github.com/volcengine/OpenViking) | `find` 直接检索，`search` 可利用会话规划 | 在子树中查，依次看一句摘要、概览、全文，Agent 逐层读取 | 会话提交和整理产生新内容，删除还应核查目录摘要和索引 |

## 只需要底层组件时

下列组件主要解决第 ④、⑥ 项。上层通常还要定义哪些事实可信、哪条取代哪条、谁触发检索和如何把结果交给模型。

| 组件 | 数据组织和写入 | 检索和维护 | 不能据此确定的事 |
| --- | --- | --- | --- |
| [sqlite-memory](https://github.com/sqliteai/sqlite-memory/blob/67716690f44cc3a7b1207ea33b936c7fb26860fe/README.md) | 按 Markdown 分块，内容、哈希和分块索引存在 SQLite | FTS5 配合向量。可用本地 GGUF，[延迟嵌入时检索暂不可见](https://github.com/sqliteai/sqlite-memory/blob/67716690f44cc3a7b1207ea33b936c7fb26860fe/README.md#L250-L265) | 如何从对话辨认一次性例外 |
| [QMD](https://github.com/tobi/qmd) | 本地文档集合、路径、文本片段和索引 | 可只跑 BM25，或结合向量、排名融合及本地重排 | 哪个文件代表当前偏好，何时需要主动读取 |
| [Memvid](https://github.com/memvid/memvid) | 以含时间和元数据的不可变帧追加进 .mv2 文件 | 全文检索，可配 ONNX 向量和 HNSW 索引 | 历史事实何时失效，迁移文件后如何同步删除 |
| [Qdrant Edge](https://qdrant.tech/edge/) | 进程内分片管理向量和附加字段 | 本地搜索、按字段过滤、混合查询，可选服务端同步 | 访问范围和冲突规则如何定义。官方仍标 Beta |

## 两种系统产品与一种不同的模型架构

- [Windows Recall](https://support.microsoft.com/en-us/windows/privacy/privacy-and-control-over-your-recall-experience) 展示了如何让用户控制采集与查找。用户主动开启快照，能暂停、排除应用或站点、按需回看和删除。公开产品说明没有给出足以复现其底层索引的细节。
- [Samsung Personal Data Engine](https://news.samsung.com/us/your-privacy-secured-inside-tech-powering-safe-personalized-galaxy-ai-experiences/) 展示了系统如何利用本机习惯和偏好做个性化。官方说明限定了适用应用及开启条件，没有据此假设第三方可以读同一份画像。
- **模型内部也可以有记忆。** [Titans](https://arxiv.org/abs/2501.00663) 把神经长期记忆模块与注意力结合，在处理序列时学习历史信息。它的基本操作是更新和读取模型内部状态。要回答“哪一句话支持这条偏好、如何单独删掉它”，应用仍需要可追踪的记录。与此不同，[MemLoRA](https://arxiv.org/abs/2512.04763) 用适配器训练小模型执行提取、更新和回答操作，事实仍可单独管理。

## 如何选第一批参照实现

| 你的首要问题 | 建议放在一起看 | 做一次怎样的对照 |
| --- | --- | --- |
| 一次例外会不会覆盖默认值？ | Wax、velos、Graphiti | 同样三句话，检查原话、当前值和历史边，分别问“这次”“下次”“以前” |
| 谁决定该想起来了？ | Letta、Mem0、MemOS 本地插件 | 隐去提问中的“座位”一词，对照常驻、显式搜索、任务前自动注入 |
| 小模型抽错后能否修正？ | AiPersona、Hindsight | 先人工编辑，再提供矛盾记录，检查待审项和归纳结论 |
| 断网、低电量还能记住吗？ | Firn、PalmClaw、sqlite-memory | 写入后立刻追问，再重启和等待整理，区分落盘、可检索、能回答三个时刻 |

下一篇讨论[如何针对端侧重分配这八项职责](on-device.md)。
