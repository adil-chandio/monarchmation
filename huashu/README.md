# huashu-art-motion (vendored) — 中文/English quickstart

This folder is a **vendored copy** of [alchaincyf/huashu-art-motion](https://github.com/alchaincyf/huashu-art-motion)
(MIT for code & docs; fonts under OFL; 花叔 character frames NOT MIT — demo only).
Upstream code is unmodified; added for sandbox use: `scripts/engine/huashu-run.js` (Node + skia-canvas runner),
`build-previews.sh`, and the upstream overview images in `assets/`.

## 快速开始 / Quick start

```sh
# 1. deps (uv is preferred upstream; plain venv works too)
python3 -m venv .venv && . .venv/bin/activate
pip install playwright imageio-ffmpeg
playwright install chromium          # needs cdn.playwright.dev reachable

# 2a. 参数化片段（一个 JSON → 一段精确时长的动画段）
cd scripts && python engine/render.py \
    --spec engine/examples/t3_finance_chart.json --out ../out/finance.mp4

# 2b. 艺术风格单场景抽帧（梵高）
cd scripts && python engine/render.py --solo 09_postimp --stills 0.3,1.2 --out ../out/stills

# 2c. 整片（艺术史速通 16 时代）
cd scripts && python engine/render.py --out ../out/art.mp4

# 3. 验收 + 交付（render 之后）
python qa.py --spec engine/examples/t3_finance_chart.json --out ../out/qa
python deliver.py ../out/finance.mp4 --spec engine/examples/t3_finance_chart.json --out output/
```

`ffmpeg` must be on PATH (`imageio-ffmpeg` ships one). Upstream uses `uv run --with playwright python ...`;
any python with playwright installed works.


## 无 Chromium 渲染（本仓库的做法） / headless without a browser

上游 `render.py` 需要 Playwright 下载 Chromium。这个 sandbox 里 CDN 被拦，所以加了一个
**Node + skia-canvas** 的运行器，接口和上游一致，画的是同一份未修改的引擎代码：

```sh
cd huashu && npm i                      # skia-canvas（原生 Skia，能读 WOFF 字体）
export FFMPEG=$(python -c "import imageio_ffmpeg;print(imageio_ffmpeg.get_ffmpeg_exe())")

cd scripts/engine
# 参数化片段（8 种语法）
node huashu-run.js --spec examples/t3_finance_chart.json --out ../../../previews/grammars/t3.mp4
# 整片（35 风格速通 / 语法示范片）
node huashu-run.js --film gallery --out ../../../previews/films/gallery.mp4
node huashu-run.js --film demos/y1_kurzgesagt --out ../../../previews/films/y1.mp4
# 单风格 3 秒片段（id 来自 eras_gallery.js）
node huashu-run.js --film gallery --solo 34_shadowpuppet --from 0 --to 2.5 --no-counter --out sp.mp4
# 静帧 / GIF
node huashu-run.js --spec examples/y1_kurzgesagt.json --png 1,3.5 --out stills/
node huashu-run.js --spec examples/y3_whiteboard.json --gif y3.gif --gif-width 640
```

一键全量：`bash build-previews.sh [--gif]` → 输出到仓库根的 `previews/`。

**已知差异**（相对 Chromium 版）：先只做了画布/字体/图片/DOM shim；`ctx.filter`（模糊类后期）在
skia-canvas 里不生效，所以重度模糊的镜头会比原版锐一点；`render.py` 的 QA/`qa.py` 要 numpy
读数，还没接。语法片段、scenes、转场、相机、字体排版都已在本地验证。

| 文件 | 作用 |
|---|---|
| `scripts/engine/huashu-run.js` | 无浏览器运行器（spec / film / solo / stills / gif） |
| `build-previews.sh` | 批量出样片到 `previews/` |
| `assets/` | 上游总览图（35 风格总览、9 语法总览、长卷总览） |

## 目录

| path | what |
|---|---|
| `SKILL.md` | agent 的入口（分档、镜头表、制作流程） |
| `references/09-视频动画语法.md` | 9 种解说语法的总目录＋选型表＋spec 契约 |
| `references/动画语法/*.md` | 9 张语法卡（t1…t3, y1…y6） |
| `references/风格配方/INDEX.md` | 36 种风格的状态／材质／转场／短板总表 |
| `references/风格配方/NN_*.md` | 每种风格一张卡 |
| `references/镜头语言.md`, `镜头表模板.md` | 运镜与分镜方法 |
| `scripts/engine/render.py` | 逐帧渲染（Playwright + ffmpeg） |
| `scripts/engine/clips/*.js` | 8 个参数化片段（t1 t2 t3 y1 y2 y3 y4 y5） |
| `scripts/engine/scenes/*.js` | 55 个艺术风格场景（Canvas 纯代码绘制） |
| `scripts/engine/lib/*.js` | 24 个库：motion / camera / diagram / typo / chart / ui / collage / media / toon / palettes / finish … |
| `scripts/qa.py`, `film_gate.py`, `deliver.py` | 质检、防幻灯片门禁、交付 |
| `scripts/engine/huashu-run.js` | (added) headless runner: spec / film / solo / stills / gif |

## 沙箱渲染 / when Chromium is not available

Upstream is fully offline-capable apart from the browser binary; every frame is drawn by code.
Use `scripts/engine/huashu-run.js` (Node + skia-canvas) — see the section above.
