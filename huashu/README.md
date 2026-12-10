# huashu-art-motion (vendored) — 中文/English quickstart

This folder is a **vendored copy** of [alchaincyf/huashu-art-motion](https://github.com/alchaincyf/huashu-art-motion)
(MIT for code & docs; fonts under OFL; 花叔 character frames NOT MIT — demo only).
Nothing was modified except `make_gifs.py` added here for sandbox use.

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
| `make_gifs.py` | (added) render → GIF preview, no ffmpeg on PATH needed |

## 沙箱渲染 / dry-run preview

If Chromium cannot be downloaded (network allowlist), run:

```sh
python make_gifs.py --why      # prints exactly what is missing
```

Upstream is fully offline-capable apart from the browser binary; every frame is drawn by code.
