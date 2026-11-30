> 本地环境准备见 [RUNNING.md](RUNNING.md)。当前执行环境不提供 Docker，不要先尝试 `docker compose`。

# 双语字幕翻译记忆检索

字幕译审通过译文复用申请核对候选。编辑距离、说话意图、占位符和字幕读取速率。

## 开始验证

```sh
docker compose up -d --build
docker compose exec -T app pytest -q
docker compose exec -T app python -m submemory.cli search primary
```

本地端口为 `18205`。查询接口为 `POST /api/v1/search`，接口清单位于 `/docs`。通过接口或 CLI 使用。

```sh
docker compose exec -T app python -m submemory.cli cases
docker compose exec -T app python -m submemory.cli search exception
docker compose exec -T app python -m submemory.cli evaluate --cutoff 5
docker compose exec -T app python -m submemory.cli retire --quota 5
```

## 输入和复核

- 使用 `GET /api/v1/cases` 获取完整查询样例。将 `request` 对象发送到搜索接口，可修改业务条件进行复盘。
- 若需使用新台账，将文件挂载到容器并执行 `python -m submemory.cli inspect 请求.json --ledger 台账.json`。
- `results` 是放行且位于截位内的候选。`alternatives` 保留同一排序中的截位外项。`rejections` 带裁决理由和证据。
- [字段及计算](docs/SPEC.md) · [模块与边界测试](docs/DEPTH.md)

| 业务模块 | 查询入口 |
|---|---|
| `segment_request` | `/api/v1/segment_request` |
| `memory_revision` | `/api/v1/memory_revision` |
| `alignment_candidates` | `/api/v1/alignment_candidates` |
| `placeholder_protection` | `/api/v1/placeholder_protection` |
| `subtitle_fit` | `/api/v1/subtitle_fit` |
| `reuse_journal` | `/api/v1/reuse_journal` |

下架清单走复核入口 `GET /api/v1/retirement?quota=<条数>`：按标识聚合全部修订、逐条试删并整单复核，保证在服样单不落空，详见 [字段及计算](docs/SPEC.md#下架清单与试删)。
