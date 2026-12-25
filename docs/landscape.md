# 端侧 Agent 记忆项目调研

[项目首页](../README.md) · [论文与评测](research.md) · [中文检索实验](../experiments/README.md)

调研日期为 2026-12-25。选取与个人设备直接相关或提供不同技术路线的代表项目。优先使用维护者文档、固定版本代码和论文，未逐一安装或验证断网行为。

## 用一件小事看清差别

假设一个助手听到了三句话。

> 一月，用户说“出差时帮我选靠窗的座位”。
>
> 三月，用户说“以后出差都改选过道”。
>
> 四月，用户说“把我的选座偏好删掉”。

普通搜索可能把前两句话都找出来。能维护**当前偏好**的系统，三月应该选过道。能保留**历史依据**的系统，三月还可以解释一月为何选靠窗。到了四月，系统需要按约定处理原文、提取的偏好、索引和摘要，后续后台整理也不应重新生成被删除的偏好。若用户只删除偏好、决定保留原对话，需要明确这两种数据的边界。

这几个动作分别需要检索、更新、追溯和删除能力。下面按能复用的部分来比较。

## 一、能直接研究的手机和电脑实现

### Apple 平台的三个 Swift 库

| 项目 | 做了什么 | 适合借鉴的实现 | 接入前要验证 |
| --- | --- | --- | --- |
| [velos/AgentMemory](https://github.com/velos/AgentMemory/blob/0cf95ad242fe8bb69a72399d1086fbd40f3c5361/README.md) | iOS 18+、macOS 15+。用 SQLite 和 sqlite-vec 存记忆，把语义、关键词和时间因素结合，可选 NaturalLanguage 或 Core ML | [写入新版本并标记旧版本失效](https://github.com/velos/AgentMemory/blob/0cf95ad242fe8bb69a72399d1086fbd40f3c5361/Sources/AgentMemory/MemoryIndex.swift#L2898-L2905)，[按 token 预算选择内容](https://github.com/velos/AgentMemory/blob/0cf95ad242fe8bb69a72399d1086fbd40f3c5361/Sources/AgentMemory/MemoryIndex.swift#L2389-L2415) | [规则抽取](https://github.com/velos/AgentMemory/blob/0cf95ad242fe8bb69a72399d1086fbd40f3c5361/Sources/AgentMemory/MemoryExtractionHeuristics.swift#L465-L479)包含英文偏好表达。中文的否定、改口、临时偏好需要单独测 |
| [Wax](https://github.com/christopherkarani/Wax/blob/e0c165146c8d995e46fe959526954433b0067904/README.md) | 把文本、全文索引、Core ML 向量和预写日志放进一个文件，可供 Swift 应用使用或通过 MCP 接入桌面助手。直接记一句话无需调用大模型抽取 | [删除路径](https://github.com/christopherkarani/Wax/blob/e0c165146c8d995e46fe959526954433b0067904/Sources/Wax/Orchestrator/MemoryOrchestrator+Delete.swift#L8-L22)同时考虑文档分块和检索索引，可用于设计删除回归测试 | 该路径采用软删除。应分别验证能否召回、原始字节是否留存、备份如何处理。宿主若用云端模型，召回的内容仍可能随提示词发出 |
| [AiPersona](https://github.com/NerdSnipe-Inc/AiPersona/blob/099a5502ef96f5c0b725725335707e49a0b1240b/README.md) | 为单用户聊天应用提供带时间的事实图。SwiftData 持久化，默认用系统向量和宿主提供的 MLX 模型抽取 | [人工修改保护](https://github.com/NerdSnipe-Inc/AiPersona/blob/099a5502ef96f5c0b725725335707e49a0b1240b/Sources/AiPersona/Ingestion/IngestionActor.swift#L17-L51)让与手动编辑冲突的自动纠错进入待审队列 | 接入者要提供本地模型并实现待审界面。抽取和回答可以分别配置外部模型 |

已有同名 Swift 项目 `velos/AgentMemory`。本仓库沿用 **Agent Memory**，研究范围同时覆盖桌面和移动设备，重点比较小模型能否低成本地维护可核对的长期状态。

### Android 上两种不同的运行方式

| 项目 | 手机实际承担的工作 | 需要留意的边界 |
| --- | --- | --- |
| [Firn](https://github.com/janik96v/firn-local-ai/blob/5a5f8ec30eafaddf62114be4a88ae23069002263/README.md) | 应用内用 llama.cpp 加载 GGUF，有独立的[记忆抽取与解析](https://github.com/janik96v/firn-local-ai/blob/5a5f8ec30eafaddf62114be4a88ae23069002263/app/src/main/kotlin/ch/firn/app/agent/memory/MemoryExtraction.kt)和后台整理任务 | [定期整理](https://github.com/janik96v/firn-local-ai/blob/5a5f8ec30eafaddf62114be4a88ae23069002263/app/src/main/kotlin/ch/firn/app/work/MemoryMaintenance.kt#L22-L62)要求充电、设备空闲且电量不低。用户手动触发有另一套条件。不能据此推断所有写入都延后，也没有在此测得节电比例 |
| [PalmClaw](https://github.com/ModalityDance/PalmClaw/blob/75a42aeda0e580ebad0de4a38c00c94146148366/README.md) | 在 Android 端维护会话、长期记忆、工具和任务循环，模型由用户配置 API | [整理记忆时](https://github.com/ModalityDance/PalmClaw/blob/75a42aeda0e580ebad0de4a38c00c94146148366/app/src/main/java/com/palmclaw/agent/MemoryConsolidator.kt#L57-L78)会把当前长期记忆和待处理的谈话放进模型请求。要先确认该请求实际发到哪里 |

**选型建议。** 想先把记忆工具接到一个 Mac 或 iPhone 应用，可先读 Wax 的写入与删除逻辑。想让用户改正自动提取的事实，先看 AiPersona。想知道手机何时有条件运行维护任务，先看 Firn。三处可以分开评估。

## 二、通用 Agent 框架怎样组织记忆

以下项目可提供算法或接口参考。它们对模型服务、数据库和运行时的要求不同，不能从“支持本地部署”推断能直接装进手机应用。

| 项目 | 核心办法 | 对端侧设计的启发与限制 |
| --- | --- | --- |
| [Mem0 OSS](https://github.com/mem0ai/mem0/blob/01e71093f862b7a76d83384433f7be3a955da06e/README.md#L54-L62) | 从对话自动提取可搜索的事实。所查版本把自动提取改为单次追加，旧记忆会累积 | [Python 库默认配置](https://docs.mem0.ai/open-source/overview)中向量库在本机，生成和嵌入默认使用 OpenAI。两者需分别配置。针对改口场景，要单独验证当前值的选取，自动追加和显式更新接口应分开看 |
| [Letta MemFS](https://docs.letta.com/concepts/memfs) | 根目录文件进入每轮提示词，子目录按需查阅，Git 保存历史，默认不建向量索引 | 小模型可常驻短小的用户偏好，保留原文入口。云端 Agent 的本机目录是工作副本，历史版本和同步范围也要纳入删除设计 |
| [OpenClaw](https://docs.openclaw.ai/concepts/memory) | 长期事实放在 `MEMORY.md`，每日笔记记录细节，内置检索可用 SQLite | 文件可人工检查。[向量提供方](https://docs.openclaw.ai/concepts/memory-search)、对话模型和整理时使用的备用模型要分开核对 |
| [Graphiti](https://github.com/getzep/graphiti) | 用时序图记录事实何时生效、何时失效，关联原始事件。它是 Zep 使用的开源图框架 | 适合处理“现在”和“以前”。需配置图数据库、抽取和检索模型。[本地模型说明](https://help.getzep.com/graphiti/configuration/llm-configuration)特别指出小模型可能生成错误结构 |
| [Hindsight](https://github.com/hindsightai/hindsight) | 写入时抽取实体、关系和时间，多路召回，后台把相关事实归纳为附证据的观察结果 | 可复用“结论回指原文”的设计。完整服务有数据库与模型依赖，先算每条写入需要多少次推理 |
| [LangMem](https://langchain-ai.github.io/langmem/) | 把对话中的记忆工具与后台处理分开，让应用选择何时提取和更新 | 可以并排测试即时和延迟写入。示例里的内存存储会在进程结束后丢失，跨会话需要持久化 |
| [MemOS 本地插件](https://github.com/MemTensor/MemOS/blob/main/docs/en/openclaw/local_plugin.md) | 在本机保存 SQLite 数据、轨迹和技能，结合工具结果和用户反馈，把可复用经验整理成技能 | 除了“用户喜欢什么”，还能记住“哪种做法成功过”。需检查插件所用的嵌入、生成和技能整理模型 |
| [OpenViking](https://github.com/volcengine/OpenViking) | 将记忆、资源、技能组织成目录，先看摘要和概览，再取全文 | 适合比较分层检索能否降低小模型的输入量。官方自建路径涉及服务进程、嵌入和视觉语言模型 |

## 三、哪些检索能力可以直接复用

| 组件 | 已提供的能力 | 应用仍要负责什么 |
| --- | --- | --- |
| [sqlite-memory](https://github.com/sqliteai/sqlite-memory/blob/67716690f44cc3a7b1207ea33b936c7fb26860fe/README.md) | SQLite 扩展，按 Markdown 分块，结合 FTS5 和向量检索，可通过 llama.cpp 在本地生成向量 | [延迟模式](https://github.com/sqliteai/sqlite-memory/blob/67716690f44cc3a7b1207ea33b936c7fb26860fe/README.md#L250-L265)下，新内容已保存但尚不能通过 `memory_search` 找到。需要设计“刚记下就追问”的读取路径 |
| [QMD](https://github.com/tobi/qmd) | 本地文档和笔记搜索，可单独跑关键词 BM25，也能加载向量模型和重排模型 | 可用作桌面文档检索对照。由应用决定哪些对话成为长期事实，何时作废 |
| [Memvid](https://github.com/memvid/memvid) | 用单个 `.mv2` 文件管理内容和索引，支持全文检索与可选的本机 ONNX 向量 | 本地模型要预置，云端嵌入有独立配置。复制文件时要考虑多个版本的删除一致性 |
| [Qdrant Edge](https://qdrant.tech/edge/) | 进程内向量搜索，可离线查询和按需与服务端同步，官方仍标为 Beta | 需要自己提供文本向量、事实更新规则和同步授权。要验证目标平台的绑定和升级兼容性 |

## 四、系统产品提供了哪些交互参考

- **电脑上的回看。** [Windows Recall](https://support.microsoft.com/en-us/windows/privacy/privacy-and-control-over-your-recall-experience) 在支持的 Copilot+ PC 上让用户主动开启屏幕快照，可暂停、过滤应用和网站、删除快照。若未来引入屏幕事件，采集开关和排除规则应该先于索引实现。
- **手机上的个性化。** [Samsung Personal Data Engine](https://news.samsung.com/us/your-privacy-secured-inside-tech-powering-safe-personalized-galaxy-ai-experiences/) 利用习惯和偏好支持个性化功能。该说明限定了三星原生应用的适用范围，第三方应用不能据此假设可以访问系统级个人数据。

若只需调用端侧生成模型，可分别查看 [Apple Foundation Models](https://developer.apple.com/foundation-models-framework) 和 [Google LiteRT-LM](https://developers.google.com/edge/litert-lm/android)。应用仍需决定长期记录保存多久、谁能读取、何时失效。

## 五、怎样核实一个方案真的能离线运行

用虚构信息做一次完整操作。先准备好模型文件，记录首次安装需要的网络。再断网、重启应用，依次写入偏好、换个说法追问、改口、删除，等待后台整理后重启再查。

| 检查点 | 需要看见的证据 |
| --- | --- |
| 采集和存储 | 原文、截图、转写、日志分别在哪里，哪些目录会同步或备份 |
| 写入和更新 | 抽取与冲突处理在哪个进程运行，断网时能否先保存，追问能否读到最新版 |
| 检索和回答 | 查询向量、重排、生成各用哪个模型，外部工具是否收到原文，默认与失败重试分别走哪条路径 |
| 权限和删除 | 分账号、应用或项目隔离，删除后检查原始记录、全文索引、向量、摘要和待执行任务，分开报告搜索不可见与实际清理范围 |
| 设备成本 | 把前台响应和后台整理分别计时，记录冷启动、峰值内存、耗电、发热及模型文件大小 |

以上是建议的验收方法。本文的源码核查只确认所链接版本存在对应逻辑。关于硬件开销，继续看[有实测数据的研究](research.md)。
