# 上传到小红书：流程、选择器与确认门

## 0. 前置与风险提示

- 本机 Chrome 已登录小红书创作者平台（右上角能看到账号名）；`python <skill>/scripts/cdp.py health` 返回 `"connected": true`。掉线时先 `node <web-access>/scripts/check-deps.mjs`。
- 首次操作站点前向用户说明：部分平台对浏览器自动化检测严格，账号可能被风控；已做防护，但继续即视为接受。
- 发布页：`https://creator.xiaohongshu.com/publish/publish?from=homepage&target=image`（图文）；视频是 `target=video`。
- `upload_note.py` 只新开**后台 tab** 操作，不动用户已有 tab；默认跑完保持 tab 打开，便于用户核对与后续发布。

## 1. 确认门（本技能最重要的一条）

1. 填完 → 回读校验 → 截图 → 打印摘要（`target`、标题、字数、话题、`failed_tags`、截图路径）→ **停**。
2. 把摘要 + 截图给用户，明确说「尚未发布，等你确认」。
3. 用户确认后，才在同一 tab 点击发布：

```bash
python <skill>/scripts/upload_note.py "<同一 note md>" --click-only <target> --publish --xy X,Y
```

4. 成功判据：`publish()` 轮询 `location.href` 含 `/publish/success`；再开 `/new/note-manager` 看最新一条（标题 + 时间 + 图片数），并截图留证。

没有用户确认，绝不执行 `--publish` / `--click-only`。若用户自己在页面点了发布，同样算完成——之后去笔记管理页核对即可（本次实战就是用户 18:19 自己在页面点了发布，管理页出现「周冠宇的主场记忆，能摆上桌了 · 2026-12-27 18:19 · 4」）。

## 2. 页面结构与真实选择器（2026-12 实测）

| 元素 | 选择器 / 特征 |
|------|---------------|
| 图片上传 input | `input.upload-input`（`type=file`，accept 图片） |
| 标题输入框 | `input[placeholder="填写标题会有更多赞哦"]`，硬上限 20 字 |
| 正文编辑器 | `.tiptap.ProseMirror`（contenteditable，Tiptap） |
| 字数计数器 | 正文右下角形如 `204/1000` |
| 话题联想面板 | 输入 `#xxx` 后出现，项为 `.item`，文字在 `.item .name`（如 `#周冠宇`） |
| 真话题锚点 | 编辑器内 `<a class="tiptap-topic" data-topic='{"id","link","name"}'>#词<span class="content-hide">[话题]#</span></a>` |
| 底部按钮 | 左「暂存离开」，右红色「发布」（在自定义元素 `xhs-publish-btn` 的 closed shadow 内，**无文本节点**） |
| 左上「发布笔记」下拉 | 点了会「暂存离开」存草稿，**不要点** |
| 图片计数 | 传完后顶部显示 `图片编辑 N/18` |
| 内容类型声明 | 文本「添加内容类型声明」的下拉（`.declaration-control` 一类），可选「笔记含AI合成内容」 |

## 3. 各步骤的做法（upload_note.py 已封装）

**上传图片**：`POST /setFiles?target=ID {"selector":"input.upload-input","files":[...]}`，文件按 note 的 `配图` 段顺序（图1、图2……），路径转正斜杠绝对路径。等待标题框和编辑器出现且页面无「上传中」。

**标题**：必须用原生 setter，前端框架才认：

```js
const el = document.querySelector('input[placeholder="填写标题会有更多赞哦"]');
Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set.call(el, '标题');
el.dispatchEvent(new Event('input', {bubbles:true}));
el.dispatchEvent(new Event('change', {bubbles:true}));
```

**正文**：focus 编辑器 → `Range.selectNodeContents(ed); collapse(false)` → `document.execCommand('insertText', false, body)`。`\n` 会被 ProseMirror 变成新段落，`\n\n` 会多出一个空段落（即段间空行，这是想要的排版）。

**真话题**（逐个，串行）：

1. 光标折叠到编辑器末尾 `insertText(' #' + kw)`；
2. 轮询 `.item .name`，直到出现去掉 `#` 后与关键词**完全相等**（忽略大小写）的项（默认 15s，宽泛词可 `--tag-timeout 25`）；
3. 点击该项 → 轮询**编辑器范围内** `.tiptap-topic` 数量 +1（页面里另有面板镜像节点，globally 计数会多 1，别用它判断）；
4. 找不到就删掉刚插入的纯文本（不留下假 tag），记入 `failed_tags`，换近义词或 `--tags` 重试。

实战：`#周冠宇 #F1中国大奖赛 #F1周边 #索伯车队 #赛车周边 #周冠宇人偶 #F1车迷 #主场情结` 8 个全部生成真话题（1–2s 内出联想）；个别 tag 的 `link` 为空但 `id` 存在，仍可发布。

**回读校验（VERIFY_JS）**：返回 `title/titleLen`、段落数组 `paras`、去掉话题后的正文非空白字数 `bodyCharsNoSpace`、计数器 `counter`、话题数组 `topics[{name,id,link}]`。核对：标题与预期一致且 ≤20 字；非空白字数与 note 一致；话题齐全；`failed_tags` 为空。

**截图**：`/screenshot?target=ID&file=<abs png>`；偶发一次 `CDP 命令超时: Page.captureScreenshot`，重试即可。截图前 `ed.blur()` 并滚到顶部。

## 4. 找「发布」按钮坐标

- 底部红色发布按钮在 `xhs-publish-btn` 内偏右，没有文本节点，`/eval` 找不到文字；用 `/clickXY?target=ID&x=&y=` 按视口坐标点。
- 视口 1536×674 时红色按钮中心约 `(774, 627)`；更小视口（1038×563 约 `(658, 525)`）坐标会变。**以当前截图为准**：先 `/screenshot` 看红色按钮中心，再算相对视口的像素位置（截图像素 ÷ dpr）。
- 点之前确认话题联想面板已关闭（`ed.blur()` + 点击页面空白，或滚到底）。
- 误点「暂存离开」/左上「发布笔记」会进草稿箱：到草稿箱编辑该草稿重新发布，或重新填。

## 5. 常见问题

| 现象 | 处理 |
|------|------|
| 标题显示 `N/20` 变红 | 标题超 20 字；`--title` 或 `--title-index` 换一条短的 |
| 某个 tag 无联想 | 脚本已删纯文本并报 `failed_tags`；换近义词，或 `--tags` 指定可命中的词重跑 |
| 话题面板延迟 >15s | `--tag-timeout 25`（CDP 单次上限 30s，别超过 25） |
| 回读 `no editor` / 页面重置 | 页面被刷新或跳走（如路由变了）；重跑同一命令，会新开 tab 重填 |
| 已填 tab 丢了 | 重新 `upload_note.py` 再截图确认；内容未发布不影响账号 |
| `/eval` 中文乱码 | 用 Python `json.dumps(..., ensure_ascii=False)` 生成 JS 并 UTF-8 POST（脚本已如此） |
| 页面跳转带 `published=true` | 说明已经有人点过发布；去 `/new/note-manager` 核对最新一条 |
| 想标注「笔记含AI合成内容」 | 默认不选；问过用户后再到「添加内容类型声明」下拉里选 |
