---
name: xhs-goods-note-publisher
display_name: 小红书商品链接到图文笔记
display_name_en: XHS Goods Link to Notes
description: 从一个小红书商品链接出发，抓取商品页信息与原图，产出 3 篇差异化带货图文笔记（标题候选、正文、标签、封面文案、配图脚本、元信息），用商品原图重做 3:4 合成图（抠图、生成背景、标题字），校验字数并跑合规扫描与互查重，最后把指定的一篇上传到小红书创作者平台、停在「发布」按钮前等用户确认；当用户给出小红书商品链接要写带货笔记/出三篇笔记/用原图重做合成图/上传到小红书但先别发布时使用
description_zh: 小红书商品链接 → 3 篇差异化图文笔记 + 商品原图合成图 → 上传到小红书并停在发布前等待确认
description_en: Turn a Xiaohongshu goods link into three differentiated image-text notes plus recomposited product images, then fill the creator upload page and stop before publishing
category: marketing
version: 1.0.0
agent_created: true
---

# 小红书商品链接到图文笔记

一条链路跑完：商品链接 → 商品卡与原图 → 3 个角度笔记 → 商品原图合成图 → 上传到小红书创作者平台（**停在发布前，等用户确认**）。

## 硬性约束（先读）

- **绝不自动点「发布」**。`upload_note.py` 默认只填不发布；只有用户明确确认后才加 `--publish --xy X,Y`。
- 商品事实只来自商品页：以页面「已选」SKU 为准，其它 SKU 只能写「同系列」；材质/尺寸/比例等参数页面没写就不写。
- 不写价格、满减满赠、包邮、优惠、销量、库存；这些只做内部知情。
- 产品本体像素必须来自商品原图；AI 只生成不含产品、不含文字、不含 logo 的背景或氛围图。
- 不写「官方正品」「限量」「绝版」「升值」「闭眼入」「首选」「最」等绝对化、承诺性、催促性话术；正文要像分享、不像硬广。
- 合规扫描与查重是保守初筛，不是平台官方结论；报告头部必须带免责声明。

## 依赖

| 依赖 | 用途 | 缺失时 |
|------|------|--------|
| `web-access` 技能 + 已登录小红书的本机 Chrome | CDP 抓商品页、上传 | 先 `node <web-access>/scripts/check-deps.mjs`，`python scripts/cdp.py health` 看 `connected=true` |
| Python 3 + `pillow` + `numpy` | 抠图、合成 | `python -m pip install pillow numpy` |
| 中文字体 `msyhbd.ttc` / `msyh.ttc`（默认 `C:/Windows/Fonts`） | 图内标题字 | `compose.py --fonts-dir <dir>` |
| ImageGen 工具（可选） | 生成无产品的场景底图 | 降级为 `gradient` / `solid` 背景 |

操作站点前按 web-access 要求先向用户说明浏览器自动化风险提示。

## 流程

### 1. 抓商品

```bash
python scripts/fetch_goods.py "<商品链接>" --out .work/goods
```

- 读 `.work/goods/goods.json` 的 `page_text`：商品标题、已选规格、规格参数、店铺、售后等（价格/满赠只记录不使用）。
- 图片：`g01..gNN`，`kind=arkgoods` 为主图库（先输出），`kind=b` 为图文详情；少数详情图会下载失败（记为 `error`），主图一般完整。
- 用 Read/ViewImage 逐张看主图，确认哪张是哪个款式/角度；详情见 `references/goods-extraction.md`。
- 记下 SKU 口径：链接默认已选规格 → 笔记主体；其它款式 → 同系列对比。

### 2. 卖点卡 + 三角度 + 风格卡

- 写 `selling-points.md`：每条卖点给出「卖点 → 用户可感知利益 → 证据（来自页面/图片可见） → 适配人群 → 可宣称性（可宣称/需限定/不可宣称）」；不可宣称的词不得进正文和标题。
- 默认三个角度（可按品类替换，但三篇必须骨架不同）：
  - `01 细节控`：开箱视角讲做工、贴花、接口、材质。
  - `02 主场情怀`：讲纪念属性、赛事/人物/系列背景（只用公开事实）。
  - `03 送礼`：讲挑选礼物的顾虑、开窗盒、尺寸、摆放场景。
- 每个角度写：切入逻辑、主打卖点、目标人群、「依据」；无爆款数据时一律写「经验推断，无数据支撑」。
- 无账号历史样本时使用默认风格，元信息里标注「使用默认风格，未对齐账号样本」；有样本按 `references/style-card-format.md` 归纳。
- 可选：`python scripts/probe_external.py --json` 探测外部数据源；不可用就静默降级。

### 3. 写 3 篇笔记并过校验

六段固定结构见 `references/note-template.md`，正文口径与示例见 `references/workflow.md`。要点：

- 标题候选 3–4 条，每条 ≤20 字，首条为推荐标题。
- 正文 130–200 字（非空白），2–3 段，口语、克制、不喊下单；结尾一个自然提问 + 1 个 emoji。
- 话题标签 5–10 个：人物/品牌词 + 品类词 + 场景词，尽量都能在小红书联想面板搜到。
- 封面文案 2–3 条（每条 ≤20 字）；配图脚本 3–5 张，按上传顺序写 `图1（images/xx.png）画面内容：…；拍摄要点：…`——**上传顺序以这里为准**。
- 元信息写全：机型/规格、角度、使用的卖点、风格来源、数据来源声明、占位项。

校验（初稿在 `.work/drafts/`，改写后在 `.work/final/`）：

```bash
python scripts/validate_note.py .work/final/note-01-细节控.md
python scripts/compliance_scan.py .work/final/note-01-细节控.md --json
python scripts/dedupe_check.py .work/final/note-01-细节控.md .work/final/note-02-主场情怀.md .work/final/note-03-送礼.md
```

- `compliance_scan` 初稿命中项 + 语义复核（官方正品、跨品牌对比、不怕掰断、升值、绝对化、性别刻板等）合并写进 `audit-NN-<角度>.md`，改写后成品重跑扫描须 **0 命中**。
- `dedupe_check` 三组配对全过：标题相似度 ≤0.5、标签重合 ≤0.8、首句不同、骨架标记不同。
- `validate_note` 违规就改到通过，不要跳过。

### 4. 用商品原图做 3:4 合成图（1080×1440）

- 背景：用 ImageGen 生成「无产品、无文字、无 logo、无人」的 3:4 空场景（深色展台 / 夜晚书桌），或直接用 `gradient` / `solid`。提示词模板与四张套图配方见 `references/image-recipes.md`。
- 抠图内置在 `compose.py` 里（白底商品图）：按 `references/image-recipes.md` 写 `recipe.json`（背景、光晕、抠图裁剪框、缩放与位置、地面阴影、底部渐隐、文字），然后：

```bash
python scripts/compose.py recipe.json            # 输出 1080x1440 PNG
```

- 四张推荐：`01-cover`（暗场/渐变 + 人偶 + 「11cm 的周冠宇」）、`02-duo`（同系列两款并排）、`03-desk`（夜景桌面）、`04-box`（开窗盒）。图内只放主标题 + 一行规格小字，不放价格、促销词、emoji、二维码。
- 逐张 ViewImage 验收：主体无白边、无残影、不压字、脚底有落影、文字不超出安全边距。
- 把 `recipe.json` 与生成的图一起放进输出目录 `images/`；背景图放 `images/bg/` 并在元信息注明「合成图由商品原图与生成背景合成」。
- 细调参数、常见瑕疵与修法见 `references/image-recipes.md`。

### 5. 落盘成品

```bash
python scripts/pipeline_out.py --date YYYYMMDD --product <产品短名> --angle <规格短名> --filename note-01-细节控.md --input .work/final/note-01-细节控.md
```

同法写入 3 篇 note、3 篇 audit、`style-card.md`、`dedupe-report.md`；`selling-points.md` 直接写入目录。目录结构：

```
xhs-notes/<YYYYMMDD>-<产品短名>-<规格短名>/
├── note-01-细节控.md / note-02-主场情怀.md / note-03-送礼.md
├── audit-01-细节控.md / audit-02-主场情怀.md / audit-03-送礼.md
├── selling-points.md / style-card.md / dedupe-report.md
└── images/01-cover.png 02-duo.png 03-desk.png 04-box.png recipe.json
```

清理 `.work/` 临时目录；需要给用户看时用 `present_files` 呈现成品与图。

### 6. 上传到小红书（停在发布前）

```bash
python scripts/upload_note.py "xhs-notes/<dir>/note-02-主场情怀.md" --shot "xhs-notes/<dir>/publish-02-preview.png"
```

- 先 `--dry-run` 看解析结果（标题、图片顺序、标签、正文字数），确认无误再真跑。
- 脚本会：新开后台 tab → 按 `配图` 段顺序上传图片 → 填标题（第 1 条候选，可 `--title-index`）→ 填正文 → 逐个走联想面板生成真话题（`data-topic`）→ 回读校验 + 截图 → **停手不发布**，保留 tab。
- 回读核对：`title` 与预期一致且 ≤20 字；`topics` 与预期一致；`failed_tags` 为空；截图里图片、标题、正文、蓝色话题都在。
- 某个话题没有联想结果：换近义词，或 `--tags` 显式指定一组能命中的标签重跑；若 tab 内容丢失，直接重跑同一命令。
- 把回读摘要、截图、所在 tab 告知用户，请其确认。用户确认后才执行：

```bash
python scripts/upload_note.py "<同上 note.md>" --click-only <target> --publish --xy X,Y
```

（`--xy` 是截图上底部红色「发布」按钮中心的视口坐标；`--click-only` 直接在已填好的那个 tab 上点，不重新上传。）

- 发布后确认 URL 含 `/publish/success`，再到笔记管理页核对篇数 +1 与状态「审核中」。
- 可选的内容类型声明（如「笔记含AI合成内容」）默认不点；先问用户要不要加。
- 选择器、真 tag 机制与发布坐标细节见 `references/upload-safety.md`。

### 7. 收尾与汇报

- 把上传状态（已填/已确认/已发布）、截图、文件路径写进给用户的回复。
- 每日工作日志追加一条：商品、三角度、合规与查重结果、上传状态。
- 禁止只说「已完成/已保存」而不给内容摘要与路径。

## 脚本清单（均在 `scripts/`）

| 脚本 | 作用 |
|------|------|
| `cdp.py` | web-access CDP 代理（localhost:3456）的 Python 客户端：health / new / close / eval / setFiles / screenshot / clickXY |
| `fetch_goods.py` | 打开商品页，导出 `goods.json`（标题、可见文本、图片索引）并下载主图与详情图 |
| `cutout.py` | 白底抠图（泛洪去背、去灰影、1px 收边、羽化），可单独调用或由 compose 内部调用 |
| `compose.py` | 读 recipe JSON 合成 1080×1440 图：背景/光晕/阴影/抠图层/中文标题 |
| `upload_note.py` | 解析 note md → 上传图文、填标题正文、生成真话题、校验并截图；默认不发布 |
| `validate_note.py` | 六段结构、字数、数量、占位符硬校验 |
| `compliance_scan.py` | 基线词表 + 可选用户词表 + 促销/价格/导流模式扫描 |
| `dedupe_check.py` | 多篇互查重（标题相似度、标签重合、首句、骨架） |
| `pipeline_out.py` | 按命名规则把文件写入输出目录 |
| `probe_external.py` / `style_metrics.py` | 外部数据源探测 / 样本风格指标 |

平台字数上限、阈值等常量集中在 `scripts/constants.py`，词表在 `data/compliance-baseline.json`；注明「以平台当时规则为准」。

## 参考文档

- `references/workflow.md` — 全流程命令串、正文口径、audit 报告模板、验收清单。
- `references/goods-extraction.md` — 商品页能拿到什么、SKU 口径、图片分组与抓取坑。
- `references/image-recipes.md` — 抠图参数、recipe 字段、四张套图配方、底图提示词、瑕疵修法。
- `references/upload-safety.md` — 发布页选择器、真话题流程、停在发布前的确认门、发布坐标。
- `references/note-template.md` / `style-card-format.md` / `compliance-baseline-notes.md` — 六段模板、风格卡格式、词表说明。
