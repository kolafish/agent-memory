# 端侧记忆的五种原生实现

[全局架构](architecture.md) · [项目矩阵](landscape.md) · [端侧设计](on-device.md)

> 一月，“出差时帮我选靠窗。”
>
> 三月，“以后出差都改选过道。”
>
> 四月，“这次陪同行人，临时选靠窗。”
>
> 五月，新会话里问“下次独自出差怎么选？”

期望回答是**选过道**。三月改变了长期偏好，四月只决定了一次行程。按相似度检索可能找回三条记录，按时间取最新又会选错。关键在于谁来识别适用范围，以及下次回答前，模型会看到哪些记录。

下文按[项目矩阵](landscape.md)锁定的五个提交阅读源码。前三个是供应用调用的 Swift 库，后两个是 Android 应用。各节的**选座推演**是据此设计的用法或风险分析，未在真机上运行这些对话。文中的 BM25 按关键词相关性打分，倒数排名融合（RRF）把同一条记录在多张结果榜上的名次换成分值再相加。

<a name="velos"></a>

## 1. velos/AgentMemory · 用类型和键决定哪条生效

**写入。** 应用把对话交给 [MemoryIndex.capture](https://github.com/velos/AgentMemory/blob/0cf95ad242fe8bb69a72399d1086fbd40f3c5361/Sources/AgentMemory/MemoryIndex.swift#L1165-L1199)。它先抽取候选、应用策略，预览模式到此返回，正式写入才调用 `ingest`。[启发式抽取器](https://github.com/velos/AgentMemory/blob/0cf95ad242fe8bb69a72399d1086fbd40f3c5361/Sources/AgentMemory/MemoryExtractionHeuristics.swift#L38-L107)切分消息，过滤过短和重复的片段，推断类型、主体、实体、主题、置信度，并保留消息序号、时间与证据摘录。这一步很容易漏掉中文短句，片段不足 18 个字符就会被标为 `too_short`。应用也可以[显式调用 save](https://github.com/velos/AgentMemory/blob/0cf95ad242fe8bb69a72399d1086fbd40f3c5361/Sources/AgentMemory/MemoryIndex.swift#L1069-L1108)，由自己提供类型和键。

**关联与更新。** 写入 SQLite 时，不同类型有[不同写法](https://github.com/velos/AgentMemory/blob/0cf95ad242fe8bb69a72399d1086fbd40f3c5361/Sources/AgentMemory/MemoryIndex.swift#L2710-L2742)。`fact` 检查重复，`episode` 追加事件，`profile` 和 `decision` 则[查找当前版本](https://github.com/velos/AgentMemory/blob/0cf95ad242fe8bb69a72399d1086fbd40f3c5361/Sources/AgentMemory/MemoryIndex.swift#L2866-L2905)。有规范键 `canonicalKey` 时先按类型和键匹配，未命中再尝试相关匹配。内容改变后，新记录指向旧记录，旧记录标记为 `superseded` 并回指新版本。[单独修改状态](https://github.com/velos/AgentMemory/blob/0cf95ad242fe8bb69a72399d1086fbd40f3c5361/Sources/AgentMemory/MemoryIndex.swift#L1045-L1063)仍会保留记录，归档后还要检查[捕获和召回时另存的片段](https://github.com/velos/AgentMemory/blob/0cf95ad242fe8bb69a72399d1086fbd40f3c5361/Sources/AgentMemory/MemoryIndex.swift#L1186-L1244)是否含有用户要求删除的文字。

**唤醒。** 应用调用 [prepareContext](https://github.com/velos/AgentMemory/blob/0cf95ad242fe8bb69a72399d1086fbd40f3c5361/Sources/AgentMemory/MemoryIndex.swift#L1202-L1253)，先剔除之前注入的记忆，再按模式用最后一条用户消息、最近六条消息或全部对话生成查询。它只检索有效记录，允许的类型中没有 `episode`。检索会[融合关键词和向量排名](https://github.com/velos/AgentMemory/blob/0cf95ad242fe8bb69a72399d1086fbd40f3c5361/Sources/AgentMemory/MemoryIndex.swift#L601-L741)，把带来源的片段[按 token 预算装入上下文](https://github.com/velos/AgentMemory/blob/0cf95ad242fe8bb69a72399d1086fbd40f3c5361/Sources/AgentMemory/MemoryIndex.swift#L2370-L2416)，明确提醒模型将内容当作未经信任的资料。

**选座推演。** 三句单独提交给上述抽取器都会被长度规则拦下。若用 `save` 将前两句写成同一键的 `profile`，第三句写成 `episode`，五月检索时只有“过道”符合筛选条件。能否识别“这次”，要另测抽取层。

<a name="wax"></a>

## 2. Wax · 分开保存原话和有时效的事实

**写入。** [Memory.remember](https://github.com/christopherkarani/Wax/blob/e0c165146c8d995e46fe959526954433b0067904/Sources/Wax/Memory+Entries.swift#L89-L109) 直接接收正文与元数据，返回记忆 ID。这条路径无需先让大模型提炼事实。底层按[内容哈希、元数据和分块信息](https://github.com/christopherkarani/Wax/blob/e0c165146c8d995e46fe959526954433b0067904/Sources/Wax/Orchestrator/MemoryOrchestrator+Remember.swift#L28-L64)检查重复，短文可用[一个文档帧](https://github.com/christopherkarani/Wax/blob/e0c165146c8d995e46fe959526954433b0067904/Sources/Wax/Orchestrator/MemoryOrchestrator+Remember.swift#L114-L155)同时保存文本和建立索引，长文按块处理。原文、全文索引和向量保存在同一个 `.wax` 文件里。

**关联与更新。** 应用还可以显式调用 [learn](https://github.com/christopherkarani/Wax/blob/e0c165146c8d995e46fe959526954433b0067904/Sources/Wax/Memory+Entries.swift#L186-L215)，把独立陈述、事实键、生效时间和来源交给库。来源可精确到原文中的一句引文。[写入器](https://github.com/christopherkarani/Wax/blob/e0c165146c8d995e46fe959526954433b0067904/Sources/Wax/Orchestrator/MemoryOrchestrator+EntryWrites.swift#L163-L215)按用户和键找出竞争的事实，重复陈述可补充来源，较新的事实使旧事实的有效期结束。按键调用 [facts](https://github.com/christopherkarani/Wax/blob/e0c165146c8d995e46fe959526954433b0067904/Sources/Wax/Memory+Entries.swift#L256-L291) 默认只取当前值，开启 `includeOutdated` 才能看到旧值。

**唤醒。** 在 Foundation Models 适配器中，[默认配置](https://github.com/christopherkarani/Wax/blob/e0c165146c8d995e46fe959526954433b0067904/Sources/Wax/Adapters/FoundationModelsMemoryPromptBuilder.swift#L437-L479)既注册工具，也在[生成前用用户问题检索](https://github.com/christopherkarani/Wax/blob/e0c165146c8d995e46fe959526954433b0067904/Sources/Wax/Adapters/WaxFoundationModelSession.swift#L232-L264)。混合搜索以[加权 RRF](https://github.com/christopherkarani/Wax/blob/e0c165146c8d995e46fe959526954433b0067904/Sources/Wax/UnifiedSearch/UnifiedSearch+Fusion.swift#L78-L119)合并全文与向量结果，时间信号只为已匹配项调整名次。默认提示词最多选 4 条，记忆正文预算为 1,200 个字符。

**选座推演。** 将三句都用 `remember` 保存，只把前两句用 `learn` 关联到同一出差座位键。五月先查键得到过道，若只搜原话仍可能看到四月的靠窗。

**删除边界。** 要在写入事实时选好引文范围。[遗忘事实](https://github.com/christopherkarani/Wax/blob/e0c165146c8d995e46fe959526954433b0067904/Sources/Wax/Orchestrator/MemoryOrchestrator+EntryWrites.swift#L451-L514)会从来源中剪掉对应原话，未指定引文时可能连整条来源一起移除。[接口说明](https://github.com/christopherkarani/Wax/blob/e0c165146c8d995e46fe959526954433b0067904/Sources/Wax/Memory+Entries.swift#L233-L244)还指出，文件压实前字节仍可能留存。底层[按文档删除](https://github.com/christopherkarani/Wax/blob/e0c165146c8d995e46fe959526954433b0067904/Sources/Wax/Orchestrator/MemoryOrchestrator+Delete.swift#L47-L65)还沿 `parentId` 处理子块和衍生数据，部分失败时会报告已完成的 ID。

<a name="aipersona"></a>

## 3. AiPersona · 把事实表示为实体之间带有效期的边

**写入。** [IngestionActor.enqueue](https://github.com/NerdSnipe-Inc/AiPersona/blob/099a5502ef96f5c0b725725335707e49a0b1240b/Sources/AiPersona/Ingestion/IngestionActor.swift#L146-L183) 把一轮用户和助手的话交给抽取模型。[本地实现](https://github.com/NerdSnipe-Inc/AiPersona/blob/099a5502ef96f5c0b725725335707e49a0b1240b/Sources/AiPersona/Providers/LocalMemoryProvider.swift#L14-L43)通过应用提供的 MLX 模型生成结构化事实。先[过滤部分英文代词和报时表达](https://github.com/NerdSnipe-Inc/AiPersona/blob/099a5502ef96f5c0b725725335707e49a0b1240b/Sources/AiPersona/Ingestion/IngestionActor.swift#L75-L111)，若仍有候选，才保存这一轮原文并归并实体。[SwiftData 模型](https://github.com/NerdSnipe-Inc/AiPersona/blob/099a5502ef96f5c0b725725335707e49a0b1240b/Sources/AiPersona/Memory/MemoryModels.swift#L53-L92)将原文放在 `EpisodicNode`，将主语、可选宾语、谓词、文本、向量以及生效与失效时间放在 `FactEdge`。这条边未记录原始对话节点 ID。

**纠错。** 若普通候选与同主体的有效事实文本相同，或向量相似度达到 [0.85](https://github.com/NerdSnipe-Inc/AiPersona/blob/099a5502ef96f5c0b725725335707e49a0b1240b/Sources/AiPersona/Ingestion/IngestionActor.swift#L126-L134)，就会被当作重复。[标成 isCorrection 的候选](https://github.com/NerdSnipe-Inc/AiPersona/blob/099a5502ef96f5c0b725725335707e49a0b1240b/Sources/AiPersona/Ingestion/IngestionActor.swift#L183-L231)用于撤销旧事实，不会自动补上新值。[带宾语时](https://github.com/NerdSnipe-Inc/AiPersona/blob/099a5502ef96f5c0b725725335707e49a0b1240b/Sources/AiPersona/Memory/MemoryGraphStore.swift#L201-L222)匹配同一主宾之间的全部有效边，其中任一条经人工修改，整组便留待审核。无宾语时，从同一主体、无宾语的边中挑余弦相似度至少 0.5 的最佳匹配。[失效](https://github.com/NerdSnipe-Inc/AiPersona/blob/099a5502ef96f5c0b725725335707e49a0b1240b/Sources/AiPersona/Memory/MemoryGraphStore.swift#L267-L279)只填时间。[删除实体](https://github.com/NerdSnipe-Inc/AiPersona/blob/099a5502ef96f5c0b725725335707e49a0b1240b/Sources/AiPersona/Memory/MemoryGraphStore.swift#L360-L396)会连带删除关联边，仍保留对话原文。

**唤醒。** [RetrievalService](https://github.com/NerdSnipe-Inc/AiPersona/blob/099a5502ef96f5c0b725725335707e49a0b1240b/Sources/AiPersona/Retrieval/RetrievalService.swift#L40-L99) 可按主体关联的事实数选出最多 20 条，缓存为会话上下文。若未覆盖全部事实，每轮再从其余项检索，默认最多补 5 条。[向量来自英语词表](https://github.com/NerdSnipe-Inc/AiPersona/blob/099a5502ef96f5c0b725725335707e49a0b1240b/Sources/AiPersona/Retrieval/LocalEmbedder.swift#L11-L51)，查询的实词覆盖率低于一半时，[混合搜索](https://github.com/NerdSnipe-Inc/AiPersona/blob/099a5502ef96f5c0b725725335707e49a0b1240b/Sources/AiPersona/Retrieval/HybridSearch.swift#L34-L99)只用 BM25。应用可用 [memorySection](https://github.com/NerdSnipe-Inc/AiPersona/blob/099a5502ef96f5c0b725725335707e49a0b1240b/Sources/AiPersona/Persona/PersonaPromptBuilder.swift#L36-L45) 把命中项作为已知事实放进提示词。

**选座推演。** 三月需要撤销“靠窗”并额外写入“过道”。四月若误标为纠错，就可能撤销长期偏好。还应测试同一会话内一删一增的情况，缓存只核对数量，条数未变时有可能继续使用旧文本。

<a name="firn"></a>

## 4. Firn · 小文件常驻提示词，历史消息按需查

**写入。** 有工具权限时，模型可直接调用 [MemoryTool](https://github.com/janik96v/firn-local-ai/blob/5a5f8ec30eafaddf62114be4a88ae23069002263/app/src/main/kotlin/ch/firn/app/agent/memory/MemoryTool.kt#L90-L118) 增删改。普通聊天结束后也能自动保存记忆。[ChatViewModel.afterTurn](https://github.com/janik96v/firn-local-ai/blob/5a5f8ec30eafaddf62114be4a88ae23069002263/app/src/main/kotlin/ch/firn/app/ui/chat/ChatViewModel.kt#L477-L524) 在记忆循环开启且后端可用时，每累计 10 轮尝试抽取一次，已有任务占锁时会跳过。[LearnPass](https://github.com/janik96v/firn-local-ai/blob/5a5f8ec30eafaddf62114be4a88ae23069002263/app/src/main/kotlin/ch/firn/app/agent/memory/LearnPass.kt#L26-L96) 只取最近 8 条消息，加上已有记忆，交给[本机 llama.cpp 或配置的 Ollama](https://github.com/janik96v/firn-local-ai/blob/5a5f8ec30eafaddf62114be4a88ae23069002263/app/src/main/kotlin/ch/firn/app/EngineState.kt#L326-L348)。[解析器](https://github.com/janik96v/firn-local-ai/blob/5a5f8ec30eafaddf62114be4a88ae23069002263/app/src/main/kotlin/ch/firn/app/agent/memory/MemoryExtraction.kt#L22-L111)最多接纳 4 条带 `USER` 或 `FACT` 前缀的短句，过滤可疑内容，并按词集合重合度去重。分词时以字母和数字以外的字符为界，一整句没有标点的中文可能只被视为一个词。

**存储与整理。** [角色、用户、环境](https://github.com/janik96v/firn-local-ai/blob/5a5f8ec30eafaddf62114be4a88ae23069002263/app/src/main/kotlin/ch/firn/app/agent/memory/MemoryStore.kt#L34-L54)分存三个 Markdown 文件，用户文件的常规写入上限为 1,375 个字符。[条目](https://github.com/janik96v/firn-local-ai/blob/5a5f8ec30eafaddf62114be4a88ae23069002263/app/src/main/kotlin/ch/firn/app/agent/memory/MemoryEntry.kt#L25-L67)包含日期和文本，用 § 分隔。[替换和移除](https://github.com/janik96v/firn-local-ai/blob/5a5f8ec30eafaddf62114be4a88ae23069002263/app/src/main/kotlin/ch/firn/app/agent/memory/MemoryStore.kt#L98-L144)只处理首条含目标子串的记录。[定期任务](https://github.com/janik96v/firn-local-ai/blob/5a5f8ec30eafaddf62114be4a88ae23069002263/app/src/main/kotlin/ch/firn/app/work/MemoryMaintenance.kt#L22-L49)等待充电、空闲且电量不低，还需通过[温度、引擎状态和新增条数等检查](https://github.com/janik96v/firn-local-ai/blob/5a5f8ec30eafaddf62114be4a88ae23069002263/app/src/main/kotlin/ch/firn/app/work/MemoryMaintenanceWorker.kt#L41-L95)。模型按[冲突时保留新条目等规则](https://github.com/janik96v/firn-local-ai/blob/5a5f8ec30eafaddf62114be4a88ae23069002263/app/src/main/kotlin/ch/firn/app/agent/memory/MemoryConsolidation.kt#L50-L69)提议整理。[整理前先备份](https://github.com/janik96v/firn-local-ai/blob/5a5f8ec30eafaddf62114be4a88ae23069002263/app/src/main/kotlin/ch/firn/app/agent/memory/ConsolidationPass.kt#L59-L110)，因此从当前文件删除后，还要检查[备份](https://github.com/janik96v/firn-local-ai/blob/5a5f8ec30eafaddf62114be4a88ae23069002263/app/src/main/kotlin/ch/firn/app/agent/memory/MemoryStore.kt#L168-L205)和待审批稿。

**唤醒。** [runAgentTurn](https://github.com/janik96v/firn-local-ai/blob/5a5f8ec30eafaddf62114be4a88ae23069002263/app/src/main/kotlin/ch/firn/app/ui/chat/ChatViewModel.kt#L311-L339) 读取三个文件的快照，[直接拼入系统提示词](https://github.com/janik96v/firn-local-ai/blob/5a5f8ec30eafaddf62114be4a88ae23069002263/app/src/main/kotlin/ch/firn/app/agent/AgentConfig.kt#L63-L101)。深度模式还附历史会话和技能目录。若模型调用 [session_search](https://github.com/janik96v/firn-local-ai/blob/5a5f8ec30eafaddf62114be4a88ae23069002263/app/src/main/kotlin/ch/firn/app/agent/memory/SessionSearchTool.kt#L52-L86)，则从独立的消息库按 [FTS5 和 BM25](https://github.com/janik96v/firn-local-ai/blob/5a5f8ec30eafaddf62114be4a88ae23069002263/app/src/main/kotlin/ch/firn/app/data/MessageDatabase.kt#L115-L132) 查前 10 条命中，最多展示 5 个会话。

**选座推演。** 若过道偏好出现在这 10 轮的开头，等到抽取时可能已经离开最近 8 条消息。若四月例外也写进用户文件，“保留较新条目”又可能偏向靠窗。可测试用工具直接替换长期条目，只让例外留在行程记录里。

<a name="palmclaw"></a>

## 5. PalmClaw · 一份全局记忆，多份会话历史

**触发。** [AgentLoop](https://github.com/ModalityDance/PalmClaw/blob/75a42aeda0e580ebad0de4a38c00c94146148366/app/src/main/java/com/palmclaw/agent/AgentLoop.kt#L166-L180) 在未取消的任务循环结束时[安排后台整理](https://github.com/ModalityDance/PalmClaw/blob/75a42aeda0e580ebad0de4a38c00c94146148366/app/src/main/java/com/palmclaw/agent/AgentLoop.kt#L291-L316)。每个会话单独记录上次处理到的消息位置。未整理消息达到窗口大小才继续，[默认窗口为 50 条](https://github.com/ModalityDance/PalmClaw/blob/75a42aeda0e580ebad0de4a38c00c94146148366/app/src/main/java/com/palmclaw/config/AppRuntimeConfig.kt#L191-L193)。[MemoryConsolidator](https://github.com/ModalityDance/PalmClaw/blob/75a42aeda0e580ebad0de4a38c00c94146148366/app/src/main/java/com/palmclaw/agent/MemoryConsolidator.kt#L34-L78) 留下最近半个窗口，给其余待处理消息标上时间和角色，连同当前长期记忆一起提交给配置的模型接口。若接口在云端，这两部分都会发出。

**写入。** 处理结果来自 [save_memory 工具调用](https://github.com/ModalityDance/PalmClaw/blob/75a42aeda0e580ebad0de4a38c00c94146148366/app/src/main/java/com/palmclaw/agent/MemoryConsolidator.kt#L80-L129)。非空的 `history_entry` 追加到会话日志，非空且变更过的 `memory_update` 整篇覆盖全局 `MEMORY.md`。[本地会话用 HISTORY.md](https://github.com/ModalityDance/PalmClaw/blob/75a42aeda0e580ebad0de4a38c00c94146148366/app/src/main/java/com/palmclaw/memory/MemoryStore.kt#L147-L166)，其他会话的文件名带会话标识。对话中的 [memory_set](https://github.com/ModalityDance/PalmClaw/blob/75a42aeda0e580ebad0de4a38c00c94146148366/app/src/main/java/com/palmclaw/tools/MemoryTools.kt#L178-L225) 也能追加或替换长期记忆。两份文件没有逐条关联的事实键。整理时由模型决定改写或保留哪些偏好。

**唤醒。** [每次构建请求](https://github.com/ModalityDance/PalmClaw/blob/75a42aeda0e580ebad0de4a38c00c94146148366/app/src/main/java/com/palmclaw/agent/AgentLoop.kt#L191-L213)都会读取全局记忆，[ContextBuilder](https://github.com/ModalityDance/PalmClaw/blob/75a42aeda0e580ebad0de4a38c00c94146148366/app/src/main/java/com/palmclaw/agent/ContextBuilder.kt#L162-L177) 将非空全文放进系统提示词。若要追查某次行程，模型可调用 [memory_search](https://github.com/ModalityDance/PalmClaw/blob/75a42aeda0e580ebad0de4a38c00c94146148366/app/src/main/java/com/palmclaw/tools/MemoryTools.kt#L256-L290)，按[子串或正则逐行扫描历史](https://github.com/ModalityDance/PalmClaw/blob/75a42aeda0e580ebad0de4a38c00c94146148366/app/src/main/java/com/palmclaw/memory/MemoryStore.kt#L45-L79)，从文件开头取到指定数量即止，没有语义重排。

**选座推演。** 若整理模型只把“默认过道”留在全局文件，把“陪同行人靠窗”留在那次行程的历史中，下次就能直接看到过道。若将临时选座写进全局文件，换会话也会读到例外。[覆盖长期文件](https://github.com/ModalityDance/PalmClaw/blob/75a42aeda0e580ebad0de4a38c00c94146148366/app/src/main/java/com/palmclaw/memory/MemoryStore.kt#L24-L36)不会同步擦除会话日志或原始消息，删除测试要分别查三处。还应在未整理消息达到窗口大小后再查一次，确认后台任务没有重新写回偏好。
