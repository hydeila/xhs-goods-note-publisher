# 合成图：抠图、配方与图内文字

目标：把商品原图重做成 1080×1440（3:4）的成套图——**产品像素来自商品原图，背景可以是 AI 生成 / 纯色 / 渐变**，图上只放主标题和一行规格小字。

## 1. 分工原则

| 元素 | 来源 | 说明 |
|------|------|------|
| 产品本体 | 商品原图（`arkgoods` 主图） | 抠图后放到新背景；不改色、不重画、不 AI 重生成 |
| 背景 | ImageGen 生成的空场景 / `solid` / `gradient` | 提示词必须写：无产品、无人物、无文字、无 logo、无水印 |
| 光效/阴影/渐隐/文字 | `compose.py` | 光晕 `glow`、地面阴影 `shadow`、底部渐隐 `fade_bottom`、标题 `texts` |

ImageGen 只生成底图，约 5–10 积分/张；两张底图（暗场展台 + 夜晚书桌）就够一套图，其余用纯色/渐变。

## 2. 抠图（cutout.py 或 compose 内部调用）

白底/纯色底主图直接可用。参数与默认值：

| 参数 | 默认 | 作用 |
|------|------|------|
| `box` | 无 | 先裁出产品区域 `[l,t,r,b]`（源图像素），避免把旁边文字/另一款一起抠 |
| `thresh` | 242 | `min(R,G,B) >= thresh` 视为白底；白底不纯可降，产品白色细节被吃掉可升 |
| `shadow_band` | 0.84 | 从该高度比例往下，去掉浅灰接触影（`shadow_min=150, shadow_chroma=35`）；`0` 关闭 |
| `erode` | True | alpha 收 1px，去白边 |
| `feather` | 0.7 | 羽化 alpha，边缘不生硬 |

要点：
- 泛洪从四周边缘开始，产品内部的白色不会被挖空。
- **Pillow 的 `floodfill` 对数组生成的图不生效**——必须先 `Image.fromarray(...).copy()`（脚本里已处理，自己写时别漏）。
- 不同主图分辨率可能 800×800 或 1600×1600，`box` 要按实际像素给；记不住就按比例换算：

```python
from PIL import Image
im = Image.open(".work/goods/g03.png"); w, h = im.size
# 实测在 800×800 上 (215,55,595,592) 正好是黑盔人偶
box = (round(0.2688*w), round(0.0688*h), round(0.7438*w), round(0.7400*h))
```

单独试用抠图：

```bash
python <skill>/scripts/cutout.py .work/goods/g03.png .work/imgs/cut_black.png --box 215,55,595,592
```

## 3. ImageGen 底图提示词（实测可用）

暗场展台（封面/暗调）：

```
Empty product photography backdrop: dark matte charcoal-black studio, a low round black stone pedestal in the lower center of the frame, deep black background with a subtle neon green rim light from the left and a soft violet-purple glow from the right, faint atmospheric haze, dramatic soft spotlight from above, minimalist luxury collectible display aesthetic. Vertical 3:4 composition, the upper half is clean dark negative space for a title. No people, no text, no logos, no products, no watermark. Photorealistic, high detail.
```

夜晚书桌（场景）：

```
Empty modern desk corner at night: dark walnut desktop in the foreground with clean empty space in the center for placing a small collectible figure, a blurred computer monitor edge and warm bokeh city lights in the background, soft cool purple and green accent lighting, shallow depth of field, moody cinematic desk setup, vertical 3:4 composition, upper area calm and uncluttered. No people, no text, no logos, no products, no watermark. Photorealistic.
```

调用 ImageGen 时 `aspect_ratio: "3:4"`，输出放 `.work/bg/bg_studio.png` / `bg_desk.png`。生成后看一眼：上半区是否够空、有没有冒出文字/logo/产品；有就重生成或裁掉。`compose.py` 会 cover-fit 到 1080×1440。

## 4. recipe.json 字段

```json
{
  "size": [1080, 1440],
  "output_dir": "out_imgs",
  "canvas_bg": "#101216",
  "outputs": [
    {
      "name": "01-cover",
      "background": {"type": "image", "path": "../bg/bg_studio.png", "dim": 0.12, "brightness": 1.0, "blur": 0},
      "glow": {"cx": 0.5, "cy": 0.40, "rx": 0.40, "ry": 0.30, "color": "#4a2a66", "alpha": 0.45, "blur": 110},
      "layers": [
        {"cutout": "../goods/g03.png", "box": [215, 55, 595, 592],
         "height": 624, "cx": 540, "bottom": 998, "fade_bottom": 0.06,
         "shadow": {"cx": 0.5, "cy": 0.69, "w": 0.56, "h": 0.08, "alpha": 160, "blur": 18}}
      ],
      "texts": [
        {"text": "11cm 的周冠宇", "size": 82, "x": 90, "y": 112, "color": "#ffffff", "bold": true},
        {"text": "2024 年度版 · 黑盔紫镜", "size": 34, "x": 96, "y": 232, "color": "#cfd0d8"}
      ]
    }
  ]
}
```

| 字段 | 说明 |
|------|------|
| `size` | 画布，固定 `[1080, 1440]` |
| `background.type` | `image`（`path` 相对 recipe 所在目录；`dim` 0–1 压暗、`brightness` 乘亮、`blur` 高斯模糊）/ `solid`（`color`）/ `gradient`（`colors: [top, bottom]`） |
| `glow` | 在背景上叠一层柔光：`cx,cy,rx,ry` 为画布比例，`alpha` 0–1，`blur` 像素；暗场常用来加品牌色光晕（紫 `#4a2a66`、绿 `#1f6f4a`） |
| `layers[].cutout` | 源图；支持 `box`、`thresh`、`shadow_band`、`erode` 同 cutout.py；`cutout_studio:false` 跳过灰影带处理 |
| `layers[].plain` | `true` 时不做抠图：按 `box` 裁出后整块贴入（用于开窗盒近景、透明橱窗、满幅场景图） |
| `layers[].height` | 渲染高度（px），宽度按比例；也可给 `width` |
| `layers[].cx` / `left` | 水平定位：中心 x 或左边缘 |
| `layers[].bottom` / `top` | 垂直定位：底边 y 或顶边 y |
| `layers[].fade_bottom` | 0–0.3，底部 alpha 渐隐比例，让脚底融进场景 |
| `layers[].shadow` | 先画在图层下的椭圆软影：`cx,cy` 画布比例、`w,h` 画布比例、`alpha` 0–255、`blur`；`cy` 应贴近 `bottom/H + 0.01` |
| `texts[]` | `text`（`\n` 换行）、`size`、`x`、`y`、`color`、`bold` 或 `font`（文件名/绝对路径）、`anchor`（默认 `la`）、`stroke_width`+`stroke_fill`、`line_gap` |

`python <skill>/scripts/compose.py recipe.json` 会按 recipe 位置解析相对路径，输出到 `output_dir`（默认 `out_imgs`）。可加 `--out` 覆盖输出目录、`--fonts-dir` 指定字体目录。

## 5. 四张套图（起点参数，按实际图微调）

**01-cover｜封面**：AI 暗场展台背景 + 主推色人偶 + 主标题
- 背景 `image: bg_studio.png`，`glow` 紫光（`#4a2a66`, alpha 0.45–0.55, blur 110）或绿光
- 图层：`g03.png`，`box [215,55,595,592]`，`height 624`，`cx 540`，`bottom 998`，`fade_bottom 0.06`，`shadow {cy:0.69, w:0.56, h:0.08, alpha 160, blur 18}`
- 文字：主标题 82px bold 在 (90,112)；副标题 34px `#cfd0d8` 在 (96,232)

**02-duo｜同系列对比**：纯色米白 + 双款合影
- 背景 `solid #f1ece4`；图层用双款干净图 `g08.png`（整图抠图，`height 900`，`cx 540`，`bottom 1280`，`fade_bottom 0`，`shadow {cy:0.90, w:0.60, h:0.03, alpha:45, blur:20}`）——顶部留出约 380px 放文字
- 文字：主标题「中国站 × 年度版」76px bold 在 (84,96)，副标题「同一赛季的两种周冠宇」34px `#5b5147` 在 (90,212)
- 也可改为两张单品抠图并排（各自 `cx` 约 300 / 780，`height` 约 660，`bottom` 对齐），左白盔右黑盔，脚下各给一层浅影

**03-desk｜场景**：AI 夜晚书桌背景 + 人偶立在桌面
- 背景 `image: bg_desk.png`（`dim 0.05`）；图层 `height 560–640`，`cx` 放右侧三分线（约 640–700），`bottom` 落在桌面透视位（约 1080–1120），`shadow` 压扁（`h 0.05`、`alpha 120`、`blur 14`）
- 文字：主标题「桌面新搭子」76px bold 在 (84,100)，副标题「放屏幕旁边，刚刚好」34px 在 (90,206)

**04-box｜开窗盒**：浅灰绿纯色 + 包装盒近景
- 背景 `solid #dfe6e2`；开窗盒是透明橱窗+满幅近景，**不要抠图**：图层用 `plain: true` 整块贴入（如 `g09.png`，`height 900`，`cx 540`，`bottom 1290`，无 shadow）
- 文字：主标题「不拆盒也好看」78px bold 在 (88,104)，副标题「11cm · 周冠宇人偶」34px 在 (92,214)；深色/绿色包装上文字用 `#ffffff` 或加 `stroke_width: 2`

## 6. 图内文字规范

- 每张最多两行：主标题（72–86px，`bold: true`，`#ffffff` 或深色 `#1e1e1e`）+ 一行规格/说明（30–36px，次级色 `#cfd0d8` / `#5b5147`）。
- 左对齐，左边距 84–96px，顶部 96–120px；浅色背景用深色字，暗背景用白字。
- 不放价格、促销、店铺名、二维码、emoji、品牌 logo 水印；不写「最/第一/正品」。
- 文字不要压住产品：先摆图层，再把文字放在上方留白区；必要时降低 `height` 或下移 `bottom`。

## 7. 瑕疵与修法

| 现象 | 修法 |
|------|------|
| 产品边缘一圈白边/毛刺 | `thresh` 在 238–246 试；确保 `erode` 开启；`box` 收紧避开背景杂色 |
| 底部拖着一片灰影 | 调低 `shadow_band`（0.82–0.80）或提高 `shadow_min` 到 160；场景图人偶再靠 `fade_bottom` 融底 |
| 产品上的白色部件被抠掉 | `thresh` 提到 246–250；或 `box` 只截产品，别包含大片白底渐变 |
| 抠图缺角/边缘被吃 | 背景不是纯白（有渐变或反光）→ 改 `box` 紧贴产品，或换一张纯净主图 |
| 人物/产品下方空了一块 | `shadow.cy` 设成 `bottom/1440 + 0.01` 左右，阴影才会贴脚 |
| 字体显示成方块 | 指定中文字体：`--fonts-dir` 或 recipe 里 `font: "msyhbd.ttc"` |
| 字压住产品 | 文字 `y` 上移，或 `height` 减 40–60、`bottom` 下移 |
| 输出图不是 1080×1440 | 检查 `size` 与背景图比例（`image` 会自动 cover 裁切） |
| 透明开窗盒/玻璃/浅色产品抠出破洞或发黑 | 泛洪会把窗内白底和浅色印花一起挖掉 → 别抠图，图层加 `"plain": true` 按 `box` 整块贴，或直接把原图当 `background` |
| 生成背景太花/有假文字 | 重新生成并在提示词里加 `no text, no logos`；或对该背景加 `blur`、`dim` |
