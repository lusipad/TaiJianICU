# TaiJianICU

TaiJianICU 帮助中文长篇作者接着原稿写下一章。你可以在本机稿本里写作，也可以让模型分析原著、按指定的人物走向生成候选章节，再对照原文评审和修订。

当前核心体验是 Studio 工作台：它可以作为网站运行，也可以打包成 Windows / macOS 桌面应用。README 只保留用户上手、配置和开发入口；实现细节、验证记录和路线图放在 `docs/`。

## 第一次使用

打开 Studio 后，在**原创样例**卡片选择阅读即可对照阅读《雨夜追魂》的原稿和续写节选，无需模型 Key。要写自己的作品，打开**本机稿本**，导入 TXT 或直接输入文字。

| 写作环节 | 本机稿本 | Studio 模型任务 |
| --- | --- | --- |
| 打开作品 | 导入 TXT，或恢复本浏览器上次保存的稿本 | 导入原稿、打开历史任务或试看内置样例 |
| 写下一章 | 自己写续章，自动保存 | 分析原著，选定人物走向与导演约束，生成章节 |
| 评审 | 对照原稿、修订续章、记录评语 | 查看章节候选、可信报告和盲测，按修订意见重新生成 |
| 带走作品 | 导出正文或评审笔记 TXT | 从单章评审把原稿和最新章带入本机稿本 |

本机稿本一次保存一部作品。在支持离线缓存的浏览器中，首次打开网站首页或 Studio 时会准备稿本页面。进入稿本看到「本页可断网重开」后，断网再打开首页、Studio 或稿本地址都会回到稿本。清理站点数据、换浏览器或换设备前，请先导出 TXT。启用整站认证的网站可以在已打开的页内写作，重新打开仍需连接服务器。

联网后可将本机正文带入「在线续写」。确认提交后才会创建模型任务。在线任务保存在运行 Studio 的服务器，本机稿本保存在当前设备。

## 使用方式

- **网站版 · 阅读者互动大厅（`/play` 与 `/play/{work_id}`）**：面向阅读者的独立暗夜影院大厅与纯净放映室——内置《雨夜追魂》16 幕 6 章 6 重结局互动影游（约 1.45 万字，免 Key 开箱畅玩），支持舒适翻页/整章通读/逐句影游三模式、Web Audio 雨夜声景、立绘站位、线索门槛解锁真结局、3 槽位本地 S/L 存档、世界线星图回溯、第 4 项自由行动（支持读者自备临时 Key `sessionStorage` 探索）与一键下载**单文件离线可玩 HTML**。
- **网站版 · 创作工作台（`/studio` 与 `/studio/theater`）**：面向创作者的续写与制片工坊，支持声口锁死续写、盲测质检、多候选互动分岔、LibTV / 秘塔 MiniMax H3 / Google Flow (Veo) 三平台分镜制片，并支持**一键发布到阅读者大厅**。
- **桌面版**：下载 Release 里的 Windows / macOS zip，双击打开同一套网站与 Studio 工作台。
- **CLI**：开发者可以直接用 `taijianicu run`、`inspect`、`benchmark`、`benchmark-multi` 跑兼容续写和验证链路。

## 示例输出

- [《红楼梦》第81至120回独立续写](examples/hongloumeng_81_120_gpt56_sol_medium/README.md)：使用 `gpt-5.6-sol`、`medium` 推理强度生成的40回长篇实验样例。

该文件用于展示长篇续写与章节连续性能力，不是曹雪芹原作，也不是通行本后40回。

[《红楼梦》互动电影与全本阅读](docs/honglou-branches.md)共 239 幕、39 条外篇、121 处抉择和 141 种结局。启动网站，打开 `/play/honglou_dream`，点「入梦」听角色对白、看剧情。关键处穿插原创生成视频，其余段落用横竖幅剧照、字幕、合成配音和原创配乐演出。点「原文」回到相应段落。下载单文件 HTML 后，所有内置路线都能离线播放，无需模型 Key。

想先试一局，打开 `/play/honglou_dream?focus=1` 的「五折连映」。约四分钟里，从第 81 回芙蓉花畔走到第 105 回红烛前，五次选择带出十六种结局。短片和全本进度互相独立。

## 桌面版下载

最新 Release 提供 Windows 和 macOS 桌面版：

| 平台 | 下载 |
| --- | --- |
| Windows x64 | [TaiJianICU-windows-x64.zip](https://github.com/lusipad/TaiJianICU/releases/latest/download/TaiJianICU-windows-x64.zip) |
| macOS Apple Silicon | [TaiJianICU-macos-arm64.zip](https://github.com/lusipad/TaiJianICU/releases/latest/download/TaiJianICU-macos-arm64.zip) |
| macOS Intel | [TaiJianICU-macos-x64.zip](https://github.com/lusipad/TaiJianICU/releases/latest/download/TaiJianICU-macos-x64.zip) |

也可以打开 [GitHub Releases](https://github.com/lusipad/TaiJianICU/releases/latest) 查看所有版本。

## 桌面版快速开始

1. 下载并解压对应平台的 zip。
2. Windows 双击 `TaiJianICU.exe`，macOS 双击 `TaiJianICU.app`。
3. 打开本机稿本开始写作，或在 Studio 试看内置作品。
4. 要使用云模型生成章节时，再把 `.env.example` 复制成 `.env`，填写模型 Key 后重启。例如使用 DeepSeek 时填写

```env
DEEPSEEK_API_KEY=your_deepseek_api_key
```

桌面 Studio 将上传的原稿、任务和生成结果写入应用的 `data/` 目录。macOS 版本尚未签名和公证，首次打开可能需要在系统安全设置中允许运行。

## Studio 工作流

Studio 统一工作台把 **普通自动化续写（1–20 章自动连载）**、**导演精控续写（声纹分析 + 盲测评审）** 与 **互动影游分支（多候选分岔 + 声画演绎）** 融合在同一个工作台与同一部作品上，顶栏支持随时一键双模式互切：

1. `在线续写`：导入 TXT 原稿，在同一面板直接选择三种创作模式（普通自动化续写 / 导演精控续写 / 互动影游分支），设置起始章、连续章数与章节目标。
2. `工作台`：查看当前任务可信状态、下一步动作和最近结果。
3. `导演计划`：查看作者声纹/人物/伏笔，选择人物走向，编辑“现代意图 → 作品动作”的内部化约束。
4. `互动影游`（`/studio/theater`）：100vh 全视口互动影游体验——含作品书架大厅、A24 电影级章题过场、Web Audio 实时电影环境声场（雨夜/荒茶寮/江雾/破晓）与中文朗读、流式打字机字幕与剧本回放（Backlog）、纯享画面模式（快捷键 `H`）、行内正文精修、人物羁绊与线索物证档案（关键铁证解锁隐藏真结局）、《底特律》式记忆变动弹窗、第 4 选项「自由行动」、3 张 3D 倾角海报抉择卡、发光 SVG 世界线星图与结局结算卡，并原生对接 **LibTV、秘塔 MiniMax H3、Google Flow / Gemini Veo** 与本地拖拽回传。内置《雨夜追魂》完整 16 幕 6 章 6 结局互动剧本与 9 张电影级 CG/立绘，免 Key 即可完整通关。
5. `章节队列`：查看提纲候选、正文候选和章节产物。
6. `单章评审`：对照原稿和新章，分别查看模型评语、正文检查和盲测。即使检查通过，也能填写修订要求。重新生成时，模型会读取你刚评审的正文和修改意见。盲测未通过的候选稿可继续修订或带入本机，界面会标明状态。
7. `资料库`：只读查看作者声纹、人物状态、伏笔队列、世界约束和产物。
8. `设置`：配置文本模型与视觉/视频模型（生图 CG / 图生视频 I2V）的 API Endpoint、Key、模型路由和连接测试，查看数据流说明。

要接着写下一章，在评审页点「在本机修订」。工作台会保留原稿，为缺少标题的新章补上章号。在稿本中点「导出正文 TXT」，或点「带入在线任务」继续写下一章。

## API 配置

默认云端路由使用 DeepSeek。使用该路由时填写 `DEEPSEEK_API_KEY`。

```env
TAIJIAN_PLOT_MODEL=deepseek/deepseek-v4-flash
TAIJIAN_DRAFT_MODEL=deepseek/deepseek-v4-flash
TAIJIAN_STYLE_MODEL=deepseek/deepseek-v4-flash
TAIJIAN_QUALITY_MODEL=deepseek/deepseek-v4-flash
TAIJIAN_EMBEDDING_BACKEND=local-hash
```

在 Studio 的「设置」页可以检查连接状态，也可以为单次任务覆盖 API Endpoint、Key 和模型配置。页面输入的 Key 用于当前运行，不会写回服务器全局配置。

### 独立盲评

在 Studio 的「设置 → 模型路由」中分别填写正文生成模型和质检与盲评模型，对应 `TAIJIAN_DRAFT_MODEL` 和 `TAIJIAN_QUALITY_MODEL`。选择不同的实际型号。界面依据配置显示「独立盲评」或「同模型自评」。服务商的模型别名可能指向同一套权重。

写作时，模型能看到原稿、人物声口、句长、段长、对白比例和原文写法。质检会查看章节目标与修订要求。盲评只收到等长匿名片段，让评审模型指出哪一段与其余文字的文风差异最大。评审报告会记录两个模型名。

开发者可以按顺序配对两版续章，使用同一份原稿做独立对照。下例中的模型名和文件名需替换为实际可用值。

```powershell
python -m scripts.compare_continuations --source data/input/sample_novel.txt --before old1.txt old2.txt old3.txt --after new1.txt new2.txt new3.txt --writer openai/writer --judges openai/reader1 openai/reader2 --out data/benchmarks/voice
```

每组、每个评委会执行两次三选一识别和两次全文对照。识别要求两章原稿和两份续章各有至少 700 个汉字。全文对照交换 A、B 的顺序，两次都选中同一版才计为稳定胜出。逐组结果保留原始判词，`summary.json` 汇总文风、连贯性、可读性及识别次数。互换顺序的两次评判共享同一对稿件。

### 使用本机模型

先在运行 Studio 的电脑上安装模型权重，并启动兼容 OpenAI Chat Completions 的服务。把下列设置加入应用的 `.env`，将端口和 `my-model` 换成本机服务实际提供的值，再重启工作台。模型需要支持流水线使用的结构化输出。使用托管网站时，`127.0.0.1` 指向网站服务器。

```env
RUNTIME_API_BASE_URL=http://127.0.0.1:11434/v1
TAIJIAN_PLOT_MODEL=openai/my-model
TAIJIAN_DRAFT_MODEL=openai/my-model
TAIJIAN_STYLE_MODEL=openai/my-model
TAIJIAN_QUALITY_MODEL=openai/my-model
TAIJIAN_LIGHTRAG_MODEL=my-model
TAIJIAN_EMBEDDING_BACKEND=local-hash
```

如果模型服务要求认证，在 `.env` 填写 `RUNTIME_API_KEY`。在 Studio 设置中测试连接后，可用同一套导演和评审流程处理自己的原稿。

如果要把 Web 版放到公网，建议额外设置：

```env
TAIJIAN_WEB_USERNAME=admin
TAIJIAN_WEB_PASSWORD=change_me
TAIJIAN_WEB_ALLOWED_ORIGINS=https://your-domain.example
```

公网演示请注意：`data/` 是本地文件存储，免费平台重启后可能丢失，不适合保存长期创作记录。

## 本地开发

需要 Python 3.11 到 3.14。Windows 下建议使用项目内 `.venv`：

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python -m pip install -e .[dev]
copy .env.example .env
```

启动 Web/Studio：

```powershell
taijianicu web
```

默认地址：

- `http://127.0.0.1:8000`
- `http://127.0.0.1:8000/studio`

常用 CLI：

```powershell
taijianicu run --input data/input/novel.txt --chapters 1
taijianicu inspect --session-name novel
taijianicu benchmark --dataset sanguo --prefix-chapters 50 --target-chapter 51
```

构建桌面版：

```powershell
.\scripts\build-standalone.ps1
```

## 测试

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

## 文档

- [文档地图](docs/README.md)
- [桌面版下载与打包](docs/user/desktop-release.md)
- [复活路线图](docs/product/revival-roadmap.md)
- [作者复活引擎设计](docs/product/author-revival-engine-design.md)
- [当前验证状态](docs/engineering/revival-validation-status.md)

## 当前边界

- TaiJianICU 仍处于快速实验阶段，当前成功标准是 Revival 可信评审，不应把输出直接当成最终稿。
- 旧 V2 世界/规划/参考能力是辅助层，不是当前成功标准。
- AI 续写需要可用的模型服务，桌面包不含模型权重。手工写作、导出和内置样例无需模型服务。
- 公开部署适合演示，不适合长期保存用户作品。
- 详细验证命令、质量门结果和已知缺口请看 [当前验证状态](docs/engineering/revival-validation-status.md)。
