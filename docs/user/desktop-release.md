# 桌面版下载与打包

目标用户不是开发者时，推荐使用 GitHub Release 里的桌面版：用户解压后双击应用，直接打开 TaiJianICU Studio 工作台。

## 用户使用方式

普通用户优先从 GitHub 最新 Release 下载对应平台的 zip：

| 平台 | 文件 |
| --- | --- |
| Windows x64 | `TaiJianICU-windows-x64.zip` |
| macOS Apple Silicon | `TaiJianICU-macos-arm64.zip` |
| macOS Intel | `TaiJianICU-macos-x64.zip` |

下载并解压后，Windows 双击 `TaiJianICU.exe`，macOS 双击 `TaiJianICU.app`。在 Studio 打开「本机稿本」，可以直接导入 TXT、写续章、记录评审笔记。选择「导出正文 TXT」后，在系统对话框里选择保存位置。「试看原创样例」可直接阅读应用随附的原稿和续写节选。

要使用默认云模型生成章节，再将 `.env.example` 复制成 `.env`，填写以下设置并重启应用。

```env
DEEPSEEK_API_KEY=your_deepseek_api_key
```

在「在线续写」导入原稿，等分析完成后选择人物走向，再生成章节、查看可信报告和盲测反馈。原稿片段、导演提示和评审上下文会发送到所配置的模型服务。临时填写的 Key 保留在当前页面，选向或修订时随请求提交。刷新页面后，重填原连接即可继续同一任务。

便携安装的任务、索引和产物保存在应用旁边的 `data/` 下。macOS 将应用放入「应用程序」或只读目录时，配置和数据使用 `~/Library/Application Support/TaiJianICU/`。本机稿本由内嵌浏览器保存，桌面版会记住首次使用的端口，以便下次打开同一份稿本。换设备或移动安装前，先导出正文和笔记。

macOS 当前未做签名和公证，首次打开可能需要在系统安全设置里允许运行。

## 构建方式

在开发机上运行：

```powershell
.\scripts\build-standalone.ps1
```

主要产物位置：

```text
dist/TaiJianICU.exe
dist/TaiJianICU.app
dist/.env.example
```

分发压缩包时附上 `dist/.env.example`，由使用者自行配置模型。

## 当前边界

- 本机稿本和内置试看可以断网使用。生成新章节需要运行中的模型服务。
- 桌面版不要求用户安装 Python 或运行 `pip install`。
- Studio 主线是 Revival 可信评审；旧 `taijianicu run`、`benchmark`、`benchmark-multi` CLI 仍保留兼容。
- 当前没有引入 Electron；桌面窗口使用 Qt WebEngine 嵌入现有工作台。
- 首次启动时，如端口 `8000` 被占用，应用会选择空闲端口。后续若保存的端口被占用，请先关闭另一个实例或释放该端口，以恢复同一份稿本。
- 如需固定端口，可从命令行启动：`TaiJianICU.exe standalone --port 8010`。
- 如需排障内部服务，可从命令行启动：`TaiJianICU.exe standalone --server-only`。
