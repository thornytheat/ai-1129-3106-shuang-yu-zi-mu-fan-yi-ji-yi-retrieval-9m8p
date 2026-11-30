# 双语字幕翻译记忆检索的输入与排序

核对台账接入或结果异常时阅读。先固定 `as_of` 并运行主样例，再按候选 ID 核对台账条目和复核单。

## 查询单字段

`text` 保存自由检索文本，`as_of` 为必填带时区时间，`top_k` 为 1 至 30。下列字段放入 `criteria`。

| 字段 | 业务含义 | 类型 |
|---|---|---|
| `language` | 译入语言 | `text` |
| `source` | 原句 | `text` |
| `speaker` | 说话方式 | `text` |
| `duration` | 屏显毫秒 | `int` |
| `cps` | 每秒字数上限 | `int` |

## 台账与有效版本

`sample_data/译审记忆版本台账.json` 中的记录包含 `id`、`revision`、`published_at`、`effective_from`、`effective_to`、`status`、`title`、`index_text`、`group` 和 `facts`。业务事实字段为 `source`、`translation`、`locale`、`style`、`status`、`reviews`、`corrections`。

收录条件是快照时点已发布，且落在左闭右开的生效区间。区间内优先取修订号最大、发布时间最新的版本。同一修订和发布时间有冲突、或最新版本业务值不合法时隔离该标识。下架时不退回旧版。

## 召回与裁决

- 查询保留 NFKC 文本与原始字符区间映射。关键词通路与业务信号通路分别求秩，再使用倒数秩融合。各通路得分含义不同，合并以同一通路下的候选相对顺序为准。
- 编辑距离、说话意图、占位符和字幕读取速率。具体筛选与排序证据见 `rejections[].evidence`、`results[].evidence`；所有失败原因同时保留。
- 纯关键词基线也使用同一套硬约束。批量评估使用人工 0–3 级标签，NDCG、召回和精确率仅对存在正例的单据求平均，无正例单独计数。

## 内置待验场景

- **登车提示** · T-19、T-21
- **快速镜头** · T-21
- **未知字段** · 核验无放行候选

## 下架清单与试删

`GET /api/v1/retirement?quota=<条数>`（CLI：`python -m submemory.cli retire --quota <条数>`）按同一台账与同一组样单回放，给出可据此下架的 `retirement_list`。

- 清单按记忆**标识**聚合，`revisions` 列出该标识被一并下架的全部修订号；隔离行（冲突、脏数据、已下架）不进入清单。
- 贪心尽量腾够 `quota` 条，档位为：未被在服样单使用 → 单一首选 → 多单共用首选 → 仅作备选（兜底最后处理）。同一译文是多张样单首选时 `needs_re_review=true`，由系统按试删结果决定放行或拦截。
- 每加入一条都做试删，最终再对**整份清单**一次性复核：原本有合格译文（`served=true`）的样单，试删后仍须有合格命中；做不到的记忆进入 `blocked_removals` 并计入 `summary.shortfall`，不会误删。
- 试删按标识过滤该记忆的**全部台账事件**，因此下架新版不会让旧版重新进入快照；试删快照戳随清单变化。
- 输出含 `baseline_hits`、`trial_hits` 与 `plan_stamp`。同台账同样单重跑，清单顺序与命中结果保持一致，`plan_stamp` 不变；输入变化时戳变化。
