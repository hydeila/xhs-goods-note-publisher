# xhs-goods-note-publisher

> 小红书商品链接 → 带货图文笔记：抓取商品页与原图，产出 3 篇差异化角度的笔记，用商品原图重做 3:4 合成图，过字数/合规/查重校验，最后把选中的一篇填进小红书创作者平台，**停在「发布」按钮前等你确认**。

一个 [WorkBuddy](https://www.workbuddy.cn/) Skill，适合「拿到一个商品链接，要出几篇不同口吻的带货笔记」的内容运营场景。

## 它能做什么

一句话触发，串起六个阶段：

1. **抓商品** — 用本机 Chrome 打开商品页，导出 `goods.json`（标题、已选 SKU、规格参数、页面可见文字）并下载主图与详情图
2. **拆卖点** — 写卖点卡（卖点 → 用户可感知利益 → 证据 → 适配人群 → 可宣称性），定 3 个角度：
   - `01 细节控`：开箱视角讲做工、贴花、接口
   - `02 主场情怀`：讲纪念属性与公开的赛事/人物背景
   - `03 送礼`：讲送礼顾虑、尺寸、摆放场景
3. **写笔记** — 每篇六段结构（标题候选 / 正文 / 话题标签 / 封面文案 / 配图脚本 / 元信息），正文 130–200 字，口语、克制、去硬广
4. **做合成图** — 商品本体只从原图抠图；背景用 ImageGen 生成无产品、无文字、无 logo 的空场景（或渐变/纯色），按 `recipe.json` 合成 1080×1440 竖图
5. **校验** — 结构字数硬校验 + 合规词表扫描（初稿命中项与语义复核写入审计报告，成品须 0 命中）+ 三篇互查重
6. **上传待确认** — 自动上传图片、填标题正文、逐个点选联想面板生成真话题标签（`data-topic`），回读核对并截图；**绝不自动点发布**，等用户确认后才按坐标点发布

## 安装

把本仓库放到 WorkBuddy 的用户级技能目录：

```bash
# 方式一：git clone
cd ~/.workbuddy/skills
git clone https://github.com/hydeila/xhs-goods-note-publisher.git

# 方式二：下载 zip 后解压，目录名为 xhs-goods-note-publisher
```

目录结构应为：

```
~/.workbuddy/skills/xhs-goods-note-publisher/
├── SKILL.md
├── README.md
├── data/
│   └── compliance-baseline.json
├── references/
│   ├── workflow.md
│   ├── goods-extraction.md
│   ├── image-recipes.md
│   ├── upload-safety.md
│   ├── note-template.md
│   ├── style-card-format.md
│   └── compliance-baseline-notes.md
└── scripts/
    ├── cdp.py
    ├── fetch_goods.py
    ├── cutout.py
    ├── compose.py
    ├── upload_note.py
    ├── validate_note.py
    ├── compliance_scan.py
    ├── dedupe_check.py
    ├── pipeline_out.py
    ├── probe_external.py
    ├── style_metrics.py
    └── constants.py
```

重启 WorkBuddy 后技能自动生效。用法：直接丢给它一个小红书商品链接，说「做一篇带货笔记 / 出三篇图文笔记 / 用原图重做合成图 / 选 02 上传但先别发布」。

## 依赖

本技能**不内置凭证**，需要以下环境：

| 依赖 | 用途 | 是否必需 |
|------|------|---------|
| [web-access](https://github.com/eze-is/web-access) 技能 + 已登录小红书的本机 Chrome（开启远程调试） | 打开商品页抓取、上传笔记（CDP 代理 `localhost:3456`） | **必需** |
| Node.js 22+ | web-access 依赖 | **必需** |
| Python 3 + `Pillow` + `numpy` | 抠图、合成、校验脚本 | **必需** |
| 中文字体 `msyhbd.ttc` / `msyh.ttc`（默认 `C:/Windows/Fonts`） | 合成图内标题字 | **必需**（可用 `--fonts-dir` 改） |
| ImageGen 工具 | 生成无产品的场景底图 | 可选，缺失时降级为渐变/纯色背景 |

依赖安装：

```bash
python -m pip install Pillow numpy
# 先确认 web-access 与 Chrome 已就绪
node <web-access>/scripts/check-deps.mjs
python scripts/cdp.py health        # 应返回 connected=true
```

## 快速开始

```bash
# 1. 抓商品（商品页文字 + 原图 → .work/goods/goods.json）
python scripts/fetch_goods.py "<小红书商品链接>" --out .work/goods

# 2. 写 3 篇笔记（.work/drafts → .work/final），逐篇校验
python scripts/validate_note.py   .work/final/note-01-细节控.md
python scripts/compliance_scan.py .work/final/note-01-细节控.md --json
python scripts/dedupe_check.py    .work/final/note-01-细节控.md .work/final/note-02-主场情怀.md .work/final/note-03-送礼.md

# 3. 合成图：写 recipe.json 后一次出图（1080×1440 PNG）
python scripts/compose.py recipe.json

# 4. 落盘到输出目录
python scripts/pipeline_out.py --date YYYYMMDD --product <产品短名> --angle <规格短名> \
       --filename note-01-细节控.md --input .work/final/note-01-细节控.md

# 5. 上传到小红书发布页（默认只填不发，保留 tab）
python scripts/upload_note.py "xhs-notes/<dir>/note-02-主场情怀.md" --dry-run
python scripts/upload_note.py "xhs-notes/<dir>/note-02-主场情怀.md" --shot "xhs-notes/<dir>/publish-02-preview.png"

# 6. 用户明确确认后，才在已填好的 tab 上点发布（xy 为底部红色按钮的视口坐标）
python scripts/upload_note.py "xhs-notes/<dir>/note-02-主场情怀.md" --click-only <target> --publish --xy X,Y
```

## 硬性约束

- **绝不自动点「发布」**：`upload_note.py` 填完即停、保留 tab；只有用户确认后才 `--publish --xy`。
- **商品事实只来自商品页**：以「已选」SKU 为准，其它款式只写「同系列」；页面没写的参数不编。
- **不写促销**：价格、满减满赠、包邮、优惠、销量、库存只做内部知情，不进正文与图片。
- **产品本体像素只来自原图**：AI 只生成无产品、无文字、无 logo 的背景/氛围图。
- **不写绝对化与承诺话术**：官方正品、限量、绝版、升值、闭眼入、首选、最……
- **合规扫描是保守初筛**：词表为非官方整理，不替代平台审核；报告须带免责声明。

## 重要提示

- 浏览器自动化操作社交平台存在**账号风控/封禁风险**，本技能已内置防护但无法完全避免，使用即表示接受该风险。
- 平台标题上限 20 字；正文建议 130–200 字；话题标签必须是「输入 `#关键词` → 点联想面板」生成的真 tag，纯文本不可点击。
- 发布按钮无文本节点，需按视口坐标点击；选择器与陷阱以 `~/.web-access/site-patterns/creator.xiaohongshu.com.md` 为准。
- 商品页默认选中哪个 SKU 因链接而异，写文案前先核对 `goods.json` 的 `page_text`。

## 文件说明

- `SKILL.md` — 7 步流程、硬性约束、脚本清单、参考文档索引
- `scripts/fetch_goods.py` — CDP 打开商品页，导出 `goods.json` 并下载主图/详情图（失败回退原链接）
- `scripts/cutout.py` — 白底抠图：泛洪去背、去灰影、收边、羽化
- `scripts/compose.py` — recipe 驱动合成：图片/纯色/渐变背景、光晕、落影、抠图或整块贴图、中文主副标题
- `scripts/upload_note.py` — 解析 note md → 上传图 → 填标题正文 → 生成真话题 → 回读校验与截图 → 停在发布前
- `scripts/cdp.py` — web-access 代理的 Python 客户端（health / new / close / eval / setFiles / screenshot / clickXY）
- `scripts/validate_note.py` / `compliance_scan.py` / `dedupe_check.py` — 结构校验 / 合规扫描 / 三篇互查重
- `scripts/pipeline_out.py` / `probe_external.py` / `style_metrics.py` / `constants.py` — 落盘命名、外部数据源探测、风格指标、常量
- `references/workflow.md` — 全流程命令串、正文口径、审计报告模板、验收清单
- `references/goods-extraction.md` — 商品页字段、SKU 口径、图片分组与抓取坑
- `references/image-recipes.md` — 抠图参数、recipe 字段、四张套图配方、底图提示词、瑕疵修法
- `references/upload-safety.md` — 发布页选择器、真话题流程、发布前确认门、发布坐标
- `references/note-template.md` / `style-card-format.md` / `compliance-baseline-notes.md` — 六段模板、风格卡格式、词表说明
- `data/compliance-baseline.json` — 合规基线词表

## License

MIT
