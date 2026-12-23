# H3 Studio 使用指南

[English](guide.md) | 简体中文 · [返回首页](../README.zh-CN.md)

## 启动与日常使用

安装 Node.js（含 npm）后，在这台 Mac 上双击 `打开工作台.command`。它在回环地址启动本机连接器并打开本机托管的工作台。首次双击仓库根目录的「安装浏览器启动器.command」注册 macOS 启动器。以后即使连接器已关闭，也可以从线上入口点击「启动本机工作台」，并在 Chrome 提示时允许打开 H3 Studio Launcher。线上入口会在后台启动连接器，并在发起点击的标签页打开工作台。首次连接请允许 Chrome 访问本地网络。更新旧版启动器或移动项目后，请重新运行安装程序；若旧连接器仍在运行，请先在其终端按 Ctrl+C 退出。GitHub 仓库访问权用于取得源码，Vercel 项目权限用于管理部署，浏览器启动依据本机安装状态。启动脚本会构建 React 页面。也可在 web 目录执行 `npm ci && npm run build`，然后直接打开 `dist/index.html` 预览空白工作台。打开「设置 → 关闭本机服务」并确认，连接器会释放本机端口，所有标签页随即失去连接。若正在保存、同步或渲染，请等操作结束后重试。「返回入口」只断开当前标签页。

界面默认跟随浏览器语言，可在入口页、设置或联机说明中切换中英文。账号权限和配置链接见[联机说明](https://h3-render-studio.vercel.app/#guide)。

### 从源码运行

本机工作台运行在 macOS 上。请在[最新版发布页](https://github.com/forsakesoul/h3-render-studio/releases/latest)的 **Assets** 中下载 **Source code (zip)**。

- Python 3 与 [Pillow](https://github.com/python-pillow/Pillow)。连接器用 `/usr/bin/python3` 启动，所以 Pillow 须能被该解释器导入。验证：`/usr/bin/python3 -c 'import PIL'`，无输出即成功；缺失时运行 `/usr/bin/python3 -m pip install --user Pillow`。启动脚本会做同样的检查，缺失时会打印这条命令并退出。
- Node.js 22 或更新版本（含 npm 与 npx）。版本下限依据 HyperFrames 0.8.123 包的 `engines.node` 字段（`>=22`，见其 `package.json`）。
- [FFmpeg](https://github.com/FFmpeg/FFmpeg)，包含 `ffmpeg` 与 `ffprobe`（例如 `brew install ffmpeg`）。

> 讲解片命令（`explainer.py`）和一键启动 Colab 在 v0.0.1 之后才加入，v0.0.1 的连接器和它的源码包都不含。用这两项请下载 [main 分支源码](https://github.com/forsakesoul/h3-render-studio/archive/refs/heads/main.zip)运行。

### 用本地样例合成产品短片

1. 在仓库根目录生成一条两秒的测试镜头并打开工作台。样例保存在本机 `work` 工作区，无需配置 Drive 或 Colab。

   ```bash
   /usr/bin/python3 demo.py
   ./打开工作台.command
   ```

   也可以在 Finder 双击 `打开工作台.command`。首次运行会构建前端、启动连接器，并在浏览器打开已配对的工作台。
2. 切换到「工作中 work」，打开「模板库」，点「套用产品短片」，选择「本地样例 · Local demo」，再点「套用模板」。
3. 填写标题后点「生成 MP4」。预览切换到成片后，点「导出」→「下载 MP4」。

Drive 与 Colab 的队列只用于「工作外 github」工作区；「工作中 work」只支持本机保存与打开目录。

首次生成短片要下载渲染浏览器，大小、耗时和预先下载的命令见[套用产品短片模板](#套用产品短片模板)。

## 镜头的保存与云端渲染

1. 选择「工作中 work」或「工作外 github」，选择 PNG、JPG/JPEG、WebP、GIF 或 BMP 参考图，填写提示词后保存。工作区分别落在 `~/Code/work/h3-renders` 和 `~/Code/github/h3-renders`。每个任务独立保存参考帧、参数、工作流和输入包。
2. 在任务行点击「提交到 Drive」。这会将**该任务的提示词、图片和工作流**上传到个人 Drive 队列。工作中仅支持本机保存与打开目录。Drive 凭据由本机连接器读取钥匙串，Colab 沿用笔记本自己的 Secret。
3. 点「连接 Colab」，在自己的 GPU 笔记本中执行配置、Drive 连接、模型目录、完整性、Drive 支持和视频模板定义单元。选择 Restore from Drive 启用连接。将界面给出的执行代码放入新单元并运行。它只受理选定工作区的任务，每个任务先在 Drive 中登记领取记录，避免两个运行时重复消费。首次运行可能需要从你自己的 Drive 恢复约 40 GB 的权重。
4. 任务页每分钟同步一次；也可点「同步结果」。只有 PNG 和 MP4 都通过 Drive MD5 校验才显示成品已保存。素材不经 Vercel 中转。关闭网页不会停止已经开始的 Colab 推理。队列空闲两分钟后停止监听，专用 GPU 仍需在 Colab 的「管理会话」释放。
5. 如果运行时丢失，界面可能保留最后一次「运行中」状态。核对 Colab 活动会话、Drive 的结果文件夹和领取记录，再决定是否创建新任务；当前版本不会自动重新消耗算力。

后端使用 [ComfyUI](https://github.com/Comfy-Org/ComfyUI)、[个人 fork 的准备笔记本](https://gist.github.com/forsakesoul/5b6d38a8fd1d281e547c6d1976ce23ac) 和 [colab-h3 固定版本运行器](https://github.com/forsakesoul/awesome-skills/blob/1d144ced6b90e0b16e02d6bca6a6412d8ceb9d3e/colab-h3/scripts/render_colab.py)。准备笔记本引用自 [lencx 原文](https://gist.github.com/lencx/46cc7be77b89ea1d4667b18938b432e3/2558e87a65345ca128f2de5f83656e385b1c975f)。

工作目录别名可在连接器同目录的 `work-directory.local` 单独指定。仅填写 `~/Code` 下的目录名，此配置留在本机。Vercel 的静态站点根目录为 `web`，本机连接器需要 Python 3 和 Pillow。

原生推理尺寸为 672 × 448 或 736 × 416。选择 720p、1080p 或 1440 × 960 时，Colab 在原生渲染后用 FFmpeg 的 Lanczos 滤镜放大视频与封面，再归档并同步所选尺寸；宽屏按中心轻微裁边，保留音轨与帧率。更新后需要在 Colab 重新加载工作台生成的执行单元。

## 工作原理

- 浏览器工作台是静态页面，由 `web/` 下的 [React](https://github.com/react/react) 代码经 [esbuild](https://github.com/evanw/esbuild) 构建。
- 本机连接器 `agent.py` 监听 `127.0.0.1:18766`，负责读写本机工作区、调用本机合成，并代理与 Google Drive 的同步。
- 远程渲染在用户自己的 Colab GPU 笔记本中进行：笔记本运行 [ComfyUI](https://github.com/Comfy-Org/ComfyUI)，任务和结果经 Drive 队列同步。

前端采用 React，esbuild 输出静态 HTML、JS 和 CSS。本机与 Vercel 使用同一份构建结果。镜头编辑由 ShotEditor 管理，登录和工作区选择由应用入口管理，所有本机请求经 connector.js。以后接入知识库检索或 Skill 变更审阅时可以复用工作区和配对流程，权限判断继续由连接器执行。

## Drive 与 Colab 首次配置

只有「工作外 github」的 Drive 与 Colab 功能需要这一步。本机保存或打开任务、以及「产品短片」本机合成，都不需要它。

1. 创建配置目录并复制示例：`mkdir -p ~/.config/colab-h3 && cp config.example.json ~/.config/colab-h3/config.json`。然后填写以下字段：`keychain.service` 与 `keychain.account` 是钥匙串条目的名称，可自定；`drive_cache_url` 是 Drive 缓存文件夹的链接，连接器取链接最后一段作为文件夹 ID；`notebook_url` 是你的 Colab 笔记本链接。
2. 把 OAuth 凭据写入钥匙串。凭据是一段 JSON，包含 `client_id`、`client_secret` 与 `refresh_token`。取得方式要点：在 Google Cloud 项目中创建 OAuth 客户端，授权 Drive 范围（drive），再取得 refresh token。写入时用交互方式，避免把 JSON 留在命令历史里：`security add-generic-password -U -s '<service>' -a '<account>' -w`，运行后按提示粘贴 JSON。`<service>` 与 `<account>` 必须与 config.json 中的值一致。
3. 验证：启动工作台，在「工作外 github」的任务上点「连接 Colab」。出现「Colab 执行单元」代码框即成功。这一步会读取钥匙串并访问 Drive 队列文件夹，因此拿到代码说明凭据、文件夹和笔记本配置都已可用。

### 一键启动 Colab

需从 main 源码运行，v0.0.1 不含。H3 视频同样支持在检测到 `google-colab-cli` 时从「设置 → 连接 Colab」一键启动/查看日志/释放运行时（40 GB 模型权重与 ComfyUI 依赖全程留在云端 Drive ↔ Colab 之间，不经本机带宽），同时折叠保留手动复制笔记本单元代码作为备用。

### 讲解片（motion-use · Colab CPU）

需从 main 源码运行，v0.0.1 不含。本机已有 [motion-use](https://github.com/leeguooooo/motion-use) 工程时，有两种云端渲染方式：

- **一键 CLI 直跑（推荐，已安装 `google-colab-cli`）**：运行 `/usr/bin/python3 explainer.py <工程目录> --run`。脚本自动申请 Colab CPU 高 RAM 运行时，在云端安装依赖并渲染、线性响度处理、两遍压制到约 5 MB，完成后把成片、封面、分镜图和验收记录拉回「工作外」任务目录，并自动释放 Colab 运行时。
- **Drive 队列模式**：运行 `/usr/bin/python3 explainer.py <工程目录> --submit` 推入「工作外」Drive 队列，在工作台设置菜单点「连接讲解片 Colab」一键启动（检测到 `google-colab-cli` 时）或复制单元到笔记本运行。完成后点「同步结果」即可预览与下载。响度处理与压制规格同上。

缺少配音时：`--run` 默认 `--tts auto`，本机设置了 `AZURE_SPEECH_KEY` 就用 Azure，否则用 Kokoro-82M。Drive 队列模式在高 RAM CPU 运行时中执行给出的单元，有 Colab Secrets 里的 `AZURE_SPEECH_KEY` 就用 Azure，否则用 Kokoro-82M。渲染脚本固定在 awesome-skills 的某个提交，并按 SHA-256 校验。

## 套用产品短片模板

初次使用可以先跑一遍[本地样例](#用本地样例合成产品短片)。样例只在「工作中 work」创建一条测试镜头。

在模板库点「产品短片」，选择一个已同步成品的镜头，点「套用模板 ✦」进入编辑区。编辑区可修改片头与片尾标题，可选填一句镜头字幕；片段和镜头保持原样，原镜头文件不会被改动。
「生成 MP4」会在本机使用固定版本 HyperFrames 0.8.123 合成 MP4。依赖 Node.js 22 或更新版本（含 npx）、FFmpeg（含 ffprobe）。
首次运行会先单独准备渲染浏览器：联网下载 HyperFrames 的无头 Chromium 到用户缓存（通常在 `~/.cache/hyperframes/`），约 90 MB 压缩包，慢网络下可能超过 30 分钟。
慢网络可先在终端运行 `npx --yes hyperframes@0.8.123 browser ensure`，下载完成后再回到工作台生成。下载中断后需要重新开始，不会断点续传。
请确保启动器能找到 Node.js、npx、ffmpeg 和 ffprobe；缺失时页面会显示对应的安装提示。
旋转或非方形像素的镜头暂不支持。每次成功生成后，镜头目录下都会新增独立的
`product-promo-…` 工程，内含可编辑的 HTML、镜头副本、MP4 和 `promo.json`（标题、字幕、时长、尺寸）。模板库的「我的成片」列出这些工程；工程缺少 `promo.json` 时显示为「旧成片」。浏览器可直接播放或下载同一份成片。

### 给产品讲解片配音和字幕

模板里的「镜头字幕」在整个镜头上显示同一句话。制作有旁白的操作演示时，先在讲解片工程中完成逐句配音、字幕和命令排版。工作台从已同步的镜头中选择素材，独立编排的讲解片也可以直接交付。H3 生成的插画可以作为镜头素材；小字号终端文字请在最终画布上重新排版，并按实际播放宽度检查。

- 按实际配音时长编排每一句，从同一份时间轴生成画面字幕和可编辑的 SRT。导出视频后，关闭播放器字幕检查文字是否仍可见，并在命令最长、说明最密的一幕检查遮挡。
- 模板在镜头前加 1.5 秒片头，后加 1 秒片尾。镜头内嵌的字幕随画面一起移动。另行交付整片 SRT 时，将镜头 SRT 的所有起止时间加 1.5 秒，再核对第一句和最后一句。片头、片尾的长度以所用模板版本为准。
- 把最终 MP4、对应 SRT 和工程版本记在同一批次。要复用品牌音色，记录语言、语音服务与音色名；服务密钥留在自己的凭据配置中。

[Nakama 跨仓编组示例](../examples/nakama-project-context/README.md) 包含可重建的五幕讲解片、定稿旁白、字幕时间轴和成片验收命令。

## 隐私与安全

预览视频、读取视频信息和导出 MP4 都在本机完成。下列操作会把内容传出本机，只有「工作外 github」工作区可以提交或启动 Colab：

- **H3 镜头点「提交到 Drive」**：上传该任务的 PNG 参考帧、提示词和工作流到你的 Google Drive 队列，不含 MP4。
- **讲解片点「提交到 Drive」或运行 `explainer.py --submit`**：上传整个工程包到 Drive 队列，可能含音频和视频（跳过 `out`、`review`、`node_modules`、`.git` 和隐藏文件，上限 20 MiB）。
- **`explainer.py --run`**：把工程包直接传到 Colab；跳过的目录和 20 MiB 上限同上；缺配音且本机设置了 `AZURE_SPEECH_KEY` 时，这个密钥也会传过去。
- **一键启动 Colab**：向 Colab 运行时传运行脚本和短期的 Drive 访问令牌，不传 refresh token 和 client secret；讲解片在连接器环境里设置了 `AZURE_SPEECH_KEY` 时还会传该密钥。

其他：

- 连接器调用 HyperFrames 时已关闭遥测与更新检查（`HYPERFRAMES_NO_TELEMETRY=1`、`DO_NOT_TRACK=1`、`HYPERFRAMES_NO_UPDATE_CHECK=1`）。
- Drive 凭据由本机连接器从钥匙串读取，不写入仓库。

## 开发与测试

```bash
cd web && npm ci && npm run build       # 构建前端，输出 web/dist/
cd .. && python3 -m unittest test_workspaces test_promo
```

## 许可证

项目自有代码以 Apache-2.0 授权，见 [LICENSE](../LICENSE)。第三方组件与外部服务见 [THIRD_PARTY_NOTICES.md](../THIRD_PARTY_NOTICES.md)。短片模板改编自 HeyGen HyperFrames 与 OpenMotion 的 product-promo，来源与改动见 [NOTICE.md](../templates/product-promo/NOTICE.md)。
