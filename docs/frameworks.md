# 四种记忆架构如何处理一次改口

[全局架构](architecture.md) · [项目矩阵](landscape.md) · [端侧设计](on-device.md)

> ① 「出差帮我选靠窗。」
>
> ② 「以后出差改选过道。」
>
> ③ 「这次陪同行人，临时选靠窗。」
>
> ④ 换个会话问「下次独自出差怎么选？」

预期答案是**过道**。②修改了长期默认值，③只约束一趟行程。只看出现频率或最后一次选择，都会选靠窗。以下流程据 2026-12-25 核对的源码和文档整理。每节的“选座推演”都在举例说明可能的表示和失败方式，未用这四句话实际跑过模型。

<a name="mem0"></a>

## Mem0 Python OSS · 从消息追加事实，再按相关性取回

**数据如何组织？** 一条记忆有独立 ID、向量和[附带字段](https://github.com/mem0ai/mem0/blob/01e71093f862b7a76d83384433f7be3a955da06e/mem0/memory/main.py#L1028-L1041)。其中 `data` 是事实文本，`text_lemmatized` 用于关键词匹配，另存文本哈希、创建和更新时间。用户、Agent 或会话标识限定检索范围。[默认配置](https://docs.mem0.ai/open-source/overview)把向量存进本机 Qdrant，[SQLite 的两张表](https://github.com/mem0ai/mem0/blob/01e71093f862b7a76d83384433f7be3a955da06e/mem0/memory/storage.py#L102-L147)分别记录变更历史和消息。实体记录还可[关联多个记忆 ID](https://github.com/mem0ai/mem0/blob/01e71093f862b7a76d83384433f7be3a955da06e/mem0/memory/main.py#L1100-L1114)。

**谁决定写什么？** 应用调用 `Memory.add`。普通对话的[自动抽取路径](https://github.com/mem0ai/mem0/blob/01e71093f862b7a76d83384433f7be3a955da06e/mem0/memory/main.py#L881-L964)先按范围取回最近的消息和向量最相似的旧记忆，各取至多 10 条，再把新消息、旧上下文与自定义指令交给模型，一次生成待追加的事实。这条路径只做新增，不自动覆盖或删除旧记录。代码[比对本批及已召回记录的文本哈希](https://github.com/mem0ai/mem0/blob/01e71093f862b7a76d83384433f7be3a955da06e/mem0/memory/main.py#L1007-L1034)去重。设置 `infer=False` 会跳过抽取，逐条嵌入非系统消息。

**何时读出？** 应用在回答前调用 `search`，再[选取结果放进提示词](https://docs.mem0.ai/core-concepts/how-it-works)。[候选集来自向量检索](https://github.com/mem0ai/mem0/blob/01e71093f862b7a76d83384433f7be3a955da06e/mem0/memory/main.py#L1651-L1701)，记录通过语义分门槛后，系统才会按可用信号[叠加 BM25 关键词分和实体加分](https://github.com/mem0ai/mem0/blob/01e71093f862b7a76d83384433f7be3a955da06e/mem0/utils/scoring.py#L94-L139)。仅命中关键词的记录不能靠加分进入候选集。测试时可开启 `explain=True` 查看三项分数。

**选座推演。** 三句话可能成为三条独立事实。即使第三条只涉及本次行程，它和“下次出差选什么座位”的语义也很接近。检索分数无法指定哪条是长期默认值。应用可以保存默认偏好的 ID，遇到②时[显式更新](https://github.com/mem0ai/mem0/blob/01e71093f862b7a76d83384433f7be3a955da06e/mem0/memory/main.py#L1829-L1847)，把③限定在本次行程。[单条删除](https://github.com/mem0ai/mem0/blob/01e71093f862b7a76d83384433f7be3a955da06e/mem0/memory/main.py#L2116-L2142)会移除向量并尝试解除实体关联，旧文本仍写入删除历史。彻底遗忘还需处理历史和消息。

<a name="graphiti"></a>

## Graphiti · 给事实标出生效和失效时间

**数据如何组织？** 处理这类对话涉及两类[节点](https://github.com/getzep/graphiti/blob/25279ec4ce3bb15c31adfd3bcd4f37093de8c099/graphiti_core/nodes.py#L103-L125)。事件 `EpisodicNode` 记录来源、原文和参考时间，实体 `EntityNode` 记录名称、摘要和属性。两个实体之间的[事实边 `EntityEdge`](https://github.com/getzep/graphiti/blob/25279ec4ce3bb15c31adfd3bcd4f37093de8c099/graphiti_core/edges.py#L56-L107)带关系名、事实文本、向量及支持它的事件 ID 列表 `episodes`。边上有两套时间。`valid_at`、`invalid_at` 说明事实在现实中何时成立、何时结束，`created_at`、`expired_at` 说明系统何时写入、何时标记失效。

**如何处理改口？** 应用把选中的消息或文档交给 [`add_episode`](https://github.com/getzep/graphiti/blob/25279ec4ce3bb15c31adfd3bcd4f37093de8c099/graphiti_core/graphiti.py#L1539-L1624)。系统参考之前的事件和指定的实体类型，抽取实体、匹配已有节点，再抽取关系。模型参与[识别重复和矛盾的事实](https://github.com/getzep/graphiti/blob/25279ec4ce3bb15c31adfd3bcd4f37093de8c099/graphiti_core/utils/maintenance/edge_operations.py#L929-L1028)。若新旧事实矛盾且时间区间重叠，[时间处理函数](https://github.com/getzep/graphiti/blob/25279ec4ce3bb15c31adfd3bcd4f37093de8c099/graphiti_core/utils/maintenance/edge_operations.py#L804-L839)可用新事实的开始时间结束旧事实。两条边都保存在图数据库里，所以仍能回答“在改口前我喜欢坐哪里”。

**何时读出？** 宿主调用 [`search`](https://github.com/getzep/graphiti/blob/25279ec4ce3bb15c31adfd3bcd4f37093de8c099/graphiti_core/graphiti.py#L2046-L2086)，指定图分区，默认搜索事实边。[关键词与向量余弦检索](https://github.com/getzep/graphiti/blob/25279ec4ce3bb15c31adfd3bcd4f37093de8c099/graphiti_core/search/search_config.py#L243-L257)的结果按倒数排名融合（RRF），多路靠前的候选得分更高。给出起始节点还可做图遍历。要查当前偏好，宿主应按查询时点设置[时间过滤条件](https://github.com/getzep/graphiti/blob/25279ec4ce3bb15c31adfd3bcd4f37093de8c099/graphiti_core/search/search_filters.py#L44-L54)。例如对起始时间已知的边，保留已生效、终点为空或尚未到期的记录。再把适用的事实和出处交给回答模型。

**选座推演。** ②可结束“用户偏好靠窗”这条边，开启“用户偏好过道”。若把③表达为“这趟行程选靠窗”，两者可以共存。若抽取成全局改口，即使按时间过滤，也会漏掉被误判失效的偏好。[删除原始事件](https://github.com/getzep/graphiti/blob/25279ec4ce3bb15c31adfd3bcd4f37093de8c099/graphiti_core/graphiti.py#L2359-L2377)时，仍有其他来源支持的边会保留。

<a name="letta"></a>

## Letta MemFS · 用文件位置决定哪些记忆每轮都读

**数据如何组织？** 一个 Agent 拥有一个 Git 记忆库。按 [MemFS 的文件约定](https://docs.letta.com/concepts/memfs)，记忆用路径定位，正文是 Markdown。新版[文件头校验](https://github.com/letta-ai/letta-code/blob/9c4e6183070fceca94b12008d170bab47823ef87/src/memory-frontmatter.ts#L8-L54)区分两种文件。普通笔记在 YAML 头里写 `name` 和 `description`，目录索引 `MEMORY.md` 不带文件头。目录与索引表达资料间的联系，提交记录保存历次编辑。不同应用可在正文里写自己的模板。文件头没有统一的偏好字段或有效期字段。

**谁负责整理？** [主 Agent](https://docs.letta.com/configuration/memory) 判断哪些内容值得长期保存，用户也能用 `/remember` 明确要求记住。Agent 选择文件、编辑并提交。还可以配置后台子 Agent 在完成一定步数或压缩上下文后复查近期对话，在独立的 Git 工作区整理记忆。Git 可显示变更并处理文件冲突，哪句话取代哪句话仍取决于编辑者。

**何时读出？** [根目录文件](https://docs.letta.com/concepts/memfs#memory-structure)每轮进入系统提示词。带独立索引的子目录只在需要时由 Agent 沿目录提示查找、读入。默认用文件搜索和读取工具。若想在大量笔记里按语义检索，可以加装 MemFS Search 扩展，用 QMD 给记忆目录建立索引。对话历史另有独立的搜索入口。常驻文件越长，每轮占用的上下文越多。

**选座推演。** ①在根目录 `human.md` 写下出差偏好，②把同一行改成过道，③只记入 `trips/april.md`。④即使没有触发文件搜索，也能看到过道。若 Agent 误把③写成根目录的默认偏好，下次就可能用错。用户可检查提交差异来追查错误。只删当前文件，旧偏好还可能留在 Git 历史、对话和[云端同步副本](https://docs.letta.com/concepts/memfs#versioning-and-synchronization)中。

<a name="hindsight"></a>

## Hindsight · 把原始事实与归纳出的结论分开保存

**数据如何组织？** 每个记忆库（bank）内，[事实](https://github.com/hindsightai/hindsight/blob/fc7ea87f381ddba852e4038da6d8fb1539415ec7/hindsight-api-slim/hindsight_api/engine/retain/types.py#L379-L423)有文本、类型、向量、事件起止时间、提及时间、实体和原文分块 ID。[外部世界及用户的事实](https://github.com/hindsightai/hindsight/blob/fc7ea87f381ddba852e4038da6d8fb1539415ec7/hindsight-docs/docs/developer/retain.md#L54-L68)记为 `world`，Agent 自己的经历记为 `experience`。[后台生成的观察结论](https://github.com/hindsightai/hindsight/blob/fc7ea87f381ddba852e4038da6d8fb1539415ec7/hindsight-api-slim/hindsight_api/engine/consolidation/consolidator.py#L1-L13)属于 `observation`，用 `source_memory_ids` 回指证据，保留支持数量和修订历史。常用的 [PostgreSQL 部署](https://github.com/hindsightai/hindsight/blob/fc7ea87f381ddba852e4038da6d8fb1539415ec7/hindsight-docs/docs/developer/storage.md#L3-L15)把向量、全文索引和关系放在同一数据库。

**如何形成结论？** 应用调用 `retain`，输入内容和说话人等上下文。默认先分块，再由模型筛选重要事实，可用 [`retain_mission`](https://github.com/hindsightai/hindsight/blob/fc7ea87f381ddba852e4038da6d8fb1539415ec7/hindsight-docs/docs/developer/retain.md#L284-L311)限定关注内容。系统[匹配实体并按时间、语义和因果关系关联事实](https://github.com/hindsightai/hindsight/blob/fc7ea87f381ddba852e4038da6d8fb1539415ec7/hindsight-docs/docs/developer/retain.md#L85-L134)。后台整理任务比对新证据与已有结论，决定新建或修订，改口时可在结论中[保留变化过程](https://github.com/hindsightai/hindsight/blob/fc7ea87f381ddba852e4038da6d8fb1539415ec7/hindsight-docs/docs/developer/observations.mdx#L107-L140)。

**何时读出？** 应用调用 [`recall`](https://github.com/hindsightai/hindsight/blob/fc7ea87f381ddba852e4038da6d8fb1539415ec7/hindsight-docs/docs/developer/retrieval.md#L29-L108)，系统同时检索语义、关键词和图关系，识别出时间条件时还会查对应时间窗。[用 RRF 合并各路排名后，可用交叉编码器重排](https://github.com/hindsightai/hindsight/blob/fc7ea87f381ddba852e4038da6d8fb1539415ec7/hindsight-docs/docs/developer/retrieval.md#L217-L239)，按 token 预算截取证据，由应用拼入提示词。另一入口 [`reflect`](https://github.com/hindsightai/hindsight/blob/fc7ea87f381ddba852e4038da6d8fb1539415ec7/hindsight-docs/docs/developer/reflect.mdx#L18-L44)能自行调用工具，查看预先整理的专题摘要、观察结论和事实，带来源生成回答。

**选座推演。** 理想结论是“已从靠窗改为过道，陪同行人的这趟除外”。刚改口就追问时，后台整理可能尚未完成。应用可[一并取回原文分块](https://github.com/hindsightai/hindsight/blob/fc7ea87f381ddba852e4038da6d8fb1539415ec7/hindsight-docs/docs/developer/retrieval.md#L143-L156)，核对“以后”和“这次”的限定词是否在抽取时丢失。[删除来源](https://github.com/hindsightai/hindsight/blob/fc7ea87f381ddba852e4038da6d8fb1539415ec7/hindsight-docs/docs/developer/observations.mdx#L315-L323)会移除依赖它的观察结论，剩余证据留待下次整理。因此还要测试重新整理后，已删除的偏好会不会从别处再出现。
