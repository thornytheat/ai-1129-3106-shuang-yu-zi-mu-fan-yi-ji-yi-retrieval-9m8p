# 业务模块与边界测试

领域 `AI/ML` · 子方向 `搜索与推荐`。

## 功能模块

| 编号 | 业务子包 | 职责 | 核心文件 | 测试 |
|---|---|---|---|---|
| M1 | segment_request | 译文复用申请约束与归一化 | `src/submemory/segment_request/parsing.py` | `tests/test_segment_request.py` |
| M2 | memory_revision | 按查询时间重建版本与隔离脏行 | `src/submemory/memory_revision/mapping.py` | `tests/test_memory_revision.py` |
| M3 | alignment_candidates | 关键词和业务结构多路检索 | `src/submemory/alignment_candidates/matching.py` | `tests/test_alignment_candidates.py` |
| M4 | placeholder_protection | 业务硬约束与裁决理由 | `src/submemory/placeholder_protection/rules.py` | `tests/test_placeholder_protection.py` |
| M5 | subtitle_fit | 业务价值重排和结果摘要 | `src/submemory/subtitle_fit/scoring.py` | `tests/test_subtitle_fit.py` |
| M6 | reuse_journal | 批内守恒、基线对比与结果复核 | `src/submemory/reuse_journal/metrics.py` | `tests/test_reuse_journal.py` |
| M7 | retirement_plan | 样单回放生成下架清单、整清单试删与重审取舍 | `src/submemory/retirement_plan/service.py` | `tests/test_retirement_plan.py` |

## 风险与验证

| 编号 | 业务风险 | 处理位置 | 测试 |
|---|---|---|---|
| TRAP-45 | 全角、组合字符使查询证据偏移 | `src/submemory/segment_request/parsing.py` | `tests/test_segment_request.py::test_original_offsets` |
| TRAP-42 | 未来版本污染索引 | `src/submemory/alignment_candidates/matching.py` | `tests/test_alignment_candidates.py::test_session_uses_historical_index` |
| TRAP-25 | 同一版本冲突时任取一条 | `src/submemory/memory_revision/mapping.py` | `tests/test_memory_revision.py::test_conflicting_revisions_are_isolated` |
| TRAP-23 | 生效窗口端点双算 | `src/submemory/memory_revision/mapping.py` | `tests/test_memory_revision.py::test_exact_effective_end_belongs_to_next_window` |
| TRAP-50 | 把关键词与业务原始得分直接相加 | `src/submemory/alignment_candidates/matching.py` | `tests/test_alignment_candidates.py::test_rank_fusion_is_scale_invariant` |
| TRAP-43 | 无正例单据评估除零 | `src/submemory/reuse_journal/metrics.py` | `tests/test_reuse_journal.py::test_empty_truth_kept_as_separate_slice` |
| TRAP-53 | 回放顺序改变单据得分 | `src/submemory/reuse_journal/metrics.py` | `tests/test_reuse_journal.py::test_batch_does_not_change_short_request` |
| TRAP-61 | 下架新版后旧版重新被搜到 | `src/submemory/retirement_plan/service.py` | `tests/test_retirement_plan.py::test_trial_removal_filters_every_revision_not_just_latest` |
| TRAP-62 | 试删后在服样单无合格译文落空 | `src/submemory/retirement_plan/service.py` | `tests/test_retirement_plan.py::test_full_list_trial_never_empties_a_served_case` |
| TRAP-63 | 共用首选未标重审即被腾退 | `src/submemory/retirement_plan/service.py` | `tests/test_retirement_plan.py::test_shared_leader_is_flagged_for_re_review_and_system_decides` |
| TRAP-64 | 同台账重跑清单不稳定 | `src/submemory/retirement_plan/service.py` | `tests/test_retirement_plan.py::test_plan_is_deterministic_across_runs_and_input_order` |
