# 全流程操作手册

本文把一次完整实战（F1 车手人偶摆件，2026-12-27）压缩成可复用的命令序列与口径。所有脚本相对路径以**技能根目录**为基准，调用时工作目录放在项目根（产物落在 `./xhs-notes/`）。

## 0. 目录与前置

```bash
node "$HOME/.workbuddy/skills/web-access/scripts/check-deps.mjs"   # 应输出 proxy: ready
python <skill>/scripts/cdp.py health                                # 应含 "connected": true
python -c "import PIL, numpy; print(PIL.__version__, numpy.__version__)"
```

工作区临时目录：`.work/`（goods、drafts、final、bg、imgs、out_imgs），收尾时整体删除。

## 1. 抓商品

```bash
python <skill>/scripts/fetch_goods.py "<商品链接>" --out .work/goods
```

- 商品页是 SPA，直接 WebFetch/curl 拿到的是空壳；必须走 CDP（已登录）。
- 详细字段与坑见 `goods-extraction.md`。
- 把从 `page_text` 里读到的关键事实贴进后续卖点卡：标题、已选 SKU、参数、系列款式、店铺/售后（价格与满赠只记不写）。

## 2. 卖点卡 + 三角度

`selling-points.md` 建议结构：

```markdown
# 卖点卡：<商品名>（<规格>）
## 商品事实（来自商品页）
- 标题 / 已选规格 / 同系列款式 / 页面可见参数 / 包装形态 / 店铺与售后
## 卖点表
| # | 卖点 | 用户可感知利益 | 证据（页面或图片可见） | 适配人群 | 可宣称性 |
|---|------|----------------|------------------------|----------|----------|
| 1 | … | … | … | … | 可宣称 / 需限定：… / 不可宣称 |
## 三角度规划
### 01 细节控（骨架 nM-ES）
- 切入逻辑 / 主打卖点 / 目标人群 / 依据：经验推断，无数据支撑
### 02 主场情怀
### 03 送礼
## 不可写入的内容
- 价格、满赠、包邮、销量；无凭证的「官方正品」；极限词；AI 生成背景说明只写在元信息
```

三篇必须骨架互不相同（`dedupe_check.py` 会打印骨架码）：
- 细节控：从开箱第一眼切入（「拆开……我先看的是……」），重实物细节。
- 主场情怀：从时间/赛事/人物记忆切入，重纪念属性与两款对比。
- 送礼：从他人视角与挑选顾虑切入，重场景、包装、通用性。

## 3. 三篇笔记的写法口径（实战总结）

| 项 | 口径 |
|----|------|
| 语气 | 第一人称分享，像买回来自己摆着用；不写「必入/闭眼入/首选/种草」 |
| 字数 | 正文非空白 130–200 字；三段：钩子（1–2 句）+ 细节与事实（2–4 句）+ 尺寸/场景 + 一句互动提问 |
| 段落 | 段间空一行（上传后对应空段落，阅读更松） |
| emoji | 正文 1 个，放结尾，与主题相关（🏁 🧲 🎁） |
| 数字 | 只写页面有依据的数（如 11 厘米、24 号）；不写价格数字 |
| 品牌/人物 | 只写页面上可见的印字（SINGHA、KICK、Stake、索沃/商汤等），拼写以图片为准 |
| 结尾 | 一个二选一或开放问题（「你更想收白盔还是黑盔？评论区聊聊 🏁」） |
| 标题 | 首条推荐标题 ≤20 字；其余候选与推荐标题两两不同 |
| 标签 | 5–10 个，# 开头；挑能在联想面板搜到的词（人物、赛事、品类、人群、场景） |
| 禁写 | 价格/优惠/限时/赠品/包邮；官方正品；跨品牌贬低对比；不损坏承诺；升值/绝版/限量；性别刻板；「男生没有不喜欢的」这类绝对化 |
| 图内文字 | 只留主标题 + 一行规格小字；不写价格、促销词、emoji |

初稿（`.work/drafts/draft-NN-<角度>.md`）故意保留典型带货句，用于合规对照；改写后成品放 `.work/final/note-NN-<角度>.md`。两版都跑：

```bash
for f in .work/drafts/draft-*.md; do python <skill>/scripts/compliance_scan.py "$f" --json; done
for f in .work/final/note-*.md;  do python <skill>/scripts/validate_note.py "$f"; python <skill>/scripts/compliance_scan.py "$f" --json; done
python <skill>/scripts/dedupe_check.py .work/final/note-01-细节控.md .work/final/note-02-主场情怀.md .work/final/note-03-送礼.md
```

- `compliance_scan.py --json` 命中项：`hits[].matched / category / line`；成品须 `hit_count == 0`。
- `dedupe_check.py` 退出码 0 才通过；输出标题相似度、标签重合度、骨架码。
- 初稿命中常客：`最/第一/独家/顶级/无敌/绝对/限量/首选`、`200块`（价格数字模式）、`限时/优惠`（促销词）。

## 4. audit 报告模板（每篇一份）

````markdown
# 审计报告：note-NN-<角度>.md

> 本报告为基于词表与语义规则的保守初筛，不等于平台官方审核结论；基线词表为非官方整理，仅供发布前自查参考。
> 基线词表版本：<version>（扫描输出转录，基线更新日期 <updated>）

- 审计对象：draft-NN-<角度>.md（初稿）→ 改写后成品见文末
- 扫描方式：compliance_scan.py（基线词表 v<version> + 用户词表 N 词）＋ 逐句语义复核合并去重

## 五元组审计表

| 原文片段 | 风险类型 | 等级 | 改写建议 | 改写后句子 |
|---|---|---|---|---|
| …（脚本命中：最） | 极限词与绝对化表述 | 高 | … | … |
| 促销类拦截记录 | 价格与促销表述 | — | — | 未命中 |

## 审计小结

初稿脚本命中 N 处（…）；语义复核新增 M 项（…）。合计 K 项全部改写，改写后成品已重跑扫描：基线词表 <version> 命中 0 处，用户词表 0 词。

语义复核记录：<逐项说明为何判定风险、如何改写；正文非空白字数由上一版 A 字压缩至 B 字>

## 改写后成品（可直接使用）

<成品全文>

## 复核记录

- 改写后成品已重跑 compliance_scan.py：基线词表命中 0 处，用户词表 0 词。
- 改写后成品已通过 validate_note.py 六段结构与字数硬校验（占位符 0 处）。
- 本报告为保守初筛，不替代平台官方审核；发布前请以平台当时规则为准。
````

## 5. 合成图与命名

- 背景（ImageGen）生成后放 `.work/bg/bg_*.png`；合成输出 `.work/out_imgs/NN-<name>.png`。
- 四张建议命名与用途：`01-cover.png`（封面：单品 + 主标题）、`02-duo.png`（同系列两款并排）、`03-desk.png`（场景）、`04-box.png`（包装）。
- 复制进 `xhs-notes/<dir>/images/`，同时把 `recipe.json` 放进去；配方与参数见 `image-recipes.md`。
- 每张 1080×1440 PNG；生成后必须逐张 ViewImage 验收。

## 6. 落盘

```bash
S=<skill>/scripts/pipeline_out.py
# 目录第三段由 --angle 传入（填规格/款式短名，如 年度版）
for fn in note-01-细节控.md note-02-主场情怀.md note-03-送礼.md \
          audit-01-细节控.md audit-02-主场情怀.md audit-03-送礼.md \
          style-card.md dedupe-report.md; do
  python "$S" --date YYYYMMDD --product <产品短名> --angle <规格短名> --filename "$fn" --input ".work/final/$fn"
done
# selling-points.md 直接写入目录；images/ 用 cp 复制
```

短名规则：不含空格与 `/`，≤12 字符（`pipeline_out.py` 会校验）。产品短名取「人物+品类」（如 `周冠宇人偶`），规格短名取规格/款式（如 `年度版`）。

## 7. 上传与确认

见 `upload-safety.md`。核心：`upload_note.py <note.md> --shot <预览图>` → 回读摘要给用户 → 用户确认后才 `--publish --xy X,Y`。

## 8. 验收清单

- [ ] goods.json 中已选 SKU 已确认，正文口径一致
- [ ] 3 篇 note：`validate_note.py` 通过；`compliance_scan.py` 0 命中；`dedupe_check.py` 三组通过
- [ ] 3 篇 audit 均含免责声明、五元组表、改后成品与复核记录
- [ ] 4 张图 1080×1440，逐张看过：无白边、无残影、文字不压产品
- [ ] images/ 内有图 + recipe.json；元信息写了「合成图由商品原图与生成背景合成」
- [ ] 价格、满赠、包邮等未出现在任何成品文本与图片中
- [ ] 上传后回读：标题 ≤20 字、正文与标签齐全、failed_tags 为空、截图已存
- [ ] 未点发布；等待用户确认；用户确认后才 `--publish --xy`
- [ ] `.work/` 已清理；每日日志已追加
