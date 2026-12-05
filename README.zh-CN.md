# H3 Studio

[English](README.md) | 简体中文

把 H3 生成的镜头整理成可发布的短片：在本机工作台里记录渲染、套用模板、本机合成 MP4。

![插图：H3 Studio 概览](docs/images/hero-banner.webp)

*插图（Illustration），非界面截图。*

![H3 Studio 工作室](docs/screenshots/studio.png)

## 介绍视频

https://github.com/user-attachments/assets/949115cc-377c-4f86-90b7-eb192a75164b

工作台默认跟随浏览器语言，可在入口、设置或联机说明中切换中英文。

44.5 秒的介绍片使用「产品短片」模板，配有中文旁白和中文字幕。讲解片使用工作台截图、橙色标注和 FFmpeg 生成的渐变示例镜头。[下载中文配音 MP4](docs/h3-studio-intro.mp4) · [英语配音与字幕版](docs/h3-studio-intro-en.mp4) · [英文版制作记录](examples/intro-en/README.md) · [制作工具 motion-use](https://github.com/leeguooooo/motion-use)

[重建 Nakama 的 49 秒跨仓编组演示（含五幕工程、定稿旁白和逐句字幕）](examples/nakama-project-context/README.md)

## 能做什么

- **渲染记录**：工作外（github）与工作中（work）两个工作区，每个任务保存提示词、参考图、参数与成品状态。
- **套产品短片模板**：在模板库选中已完成的镜头，填写片头与片尾共用的标题，可选填一句镜头字幕；原镜头文件不会被修改。
- **本机合成 MP4**：在本机用固定版本的 [HyperFrames](https://github.com/heygen-com/hyperframes)（0.8.123）合成成片，每次生成新建一个独立工程目录。
- **模板库**：列出可用模板与「我的成片」，旧成片会标注「旧成片」。

| 模板库 | 模板详情 | 成片预览 |
| --- | --- | --- |
| ![模板库](docs/screenshots/library.png) | ![模板详情](docs/screenshots/detail.png) | ![成片预览](docs/screenshots/promo.png) |

## 工作原理

**素材会传到哪里？** Vercel 提供工作台网页。首帧和尾帧均支持 PNG、JPG/JPEG、WebP、GIF 和 BMP，每张最多 8 MiB、2400 万像素。浏览器在本机将其他格式转换为 PNG，GIF 和动态 WebP 取首帧，转换后超过 8 MiB 会缩小尺寸。保存后图片写入你的 Mac。预览视频时，浏览器从本机连接器 `127.0.0.1:18766` 读取视频。读取视频信息和导出 MP4 也在本机完成。这些操作都不会把图片或视频上传到 Vercel。

点击**「提交到 Drive」**后，本机连接器才会把该任务的 PNG 参考帧、提示词和工作流直接上传到你配置的 Google Drive 队列，供 Colab 渲染。提交的输入包不含 MP4。

```mermaid
flowchart LR
  B["浏览器工作台<br/>（静态页面）"] -- "配对令牌" --> C["本机连接器<br/>agent.py · 127.0.0.1:18766"]
  C -- "合成" --> H["HyperFrames<br/>本机 MP4"]
  C -- "Drive 队列" --> D[("Google Drive")]
  D <--> N["Colab GPU 笔记本<br/>ComfyUI + H3"]
```

- 浏览器工作台是静态页面，由 `web/` 下的 [React](https://github.com/react/react) 代码经 [esbuild](https://github.com/evanw/esbuild) 构建。
- 本机连接器 `agent.py` 监听 `127.0.0.1:18766`，负责读写本机工作区、调用本机合成，并代理与 Google Drive 的同步。
- 远程渲染在用户自己的 Colab GPU 笔记本中进行：笔记本运行 [ComfyUI](https://github.com/Comfy-Org/ComfyUI)，任务和结果经 Drive 队列同步。

### 讲解片（motion-use · Colab CPU）

本机已有 [motion-use](https://github.com/leeguooooo/motion-use) 工程时，有两种云端渲染方式：

- **一键 CLI 直跑（推荐，已安装 `google-colab-cli`）**：运行 `/usr/bin/python3 explainer.py <工程目录> --run`。脚本自动申请 Colab CPU 高 RAM 运行时，在云端安装依赖并渲染、线性响度处理、两遍压制到约 5 MB，完成后把成片、封面、分镜图和验收记录拉回「工作外」任务目录，并自动释放 Colab 运行时。
- **Drive 队列模式**：运行 `/usr/bin/python3 explainer.py <工程目录> --submit` 推入「工作外」Drive 队列，在工作台设置菜单点「连接讲解片 Colab」一键启动（检测到 `google-colab-cli` 时）或复制单元到笔记本运行。完成后点「同步结果」即可预览与下载。

H3 视频同样支持在检测到 `google-colab-cli` 时从「设置 → 连接 Colab」一键启动/查看日志/释放运行时（40 GB 模型权重与 ComfyUI 依赖全程留在云端 Drive ↔ Colab 之间，不经本机带宽），同时折叠保留手动复制笔记本单元代码作为备用。

## 快速开始

1. [下载 macOS 连接器](https://github.com/forsakesoul/h3-render-studio/releases/latest/download/H3-Studio-macOS.zip)，解压后把 **H3 Studio Launcher** 拖入「应用程序」，双击打开。
2. 启动器检查 Python 与 Pillow、Node.js 与 npx、FFmpeg 与 ffprobe。发现缺失或不兼容时，点「安装所需组件」，等待它将组件装到当前用户目录。
3. 选择「创建样例镜头」，在网页上点「启动本机工作台」，允许打开启动器并访问本地网络。切换到「工作中」，在「模板库 → 套用产品短片」选中样例，套用模板后输入标题，点「生成 MP4 → 导出 → 下载 MP4」。

平时可直接选「打开工作台」。首次本机合成需要联网下载渲染浏览器。

### 从源码运行

本机工作台运行在 macOS 上。请在[最新版发布页](https://github.com/forsakesoul/h3-render-studio/releases/latest)的 **Assets** 中下载 **Source code (zip)**。

- Python 3 与 [Pillow](https://github.com/python-pillow/Pillow)。连接器用 `/usr/bin/python3` 启动，所以 Pillow 须能被该解释器导入。验证：`/usr/bin/python3 -c 'import PIL'`，无输出即成功；缺失时运行 `/usr/bin/python3 -m pip install --user Pillow`。启动脚本会做同样的检查，缺失时会打印这条命令并退出。
- Node.js 22 或更新版本（含 npm 与 npx）。版本下限依据 HyperFrames 0.8.123 包的 `engines.node` 字段（`>=22`，见其 `package.json`）。
- [FFmpeg](https://github.com/FFmpeg/FFmpeg)，包含 `ffmpeg` 与 `ffprobe`（例如 `brew install ffmpeg`）。

### 用本地样例合成产品短片

1. 在仓库根目录生成一条两秒的测试镜头并打开工作台。样例保存在本机 `work` 工作区，无需配置 Drive 或 Colab。

   ```bash
   /usr/bin/python3 demo.py
   ./打开工作台.command
   ```

   也可以在 Finder 双击 `打开工作台.command`。首次运行会构建前端、启动连接器，并在浏览器打开已配对的工作台。
2. 切换到「工作中 work」，打开「模板库」，点「套用产品短片」，选择「本地样例 · Local demo」，再点「套用模板」。
3. 填写标题后点「生成 MP4」。预览切换到成片后，点「导出」→「下载 MP4」。

双击 `安装浏览器启动器.command` 注册 macOS 启动器。在线上入口确认打开启动器后，连接器在后台运行，工作台在当前标签页打开。升级旧版时请重装启动器，并退出仍在运行的旧连接器。

Drive 与 Colab 的队列只用于「工作外 github」工作区；「工作中 work」只支持本机保存与打开目录。

首次生成短片时，HyperFrames 会下载渲染用的无头 Chromium（约 90 MB，下载到 `~/.cache/hyperframes/`）。慢网络下可先运行 `npx --yes hyperframes@0.8.123 browser ensure`。

日常使用、Drive 与 Colab 的操作步骤见 [使用说明.md](使用说明.md)。

## Drive 与 Colab 首次配置

只有「工作外 github」的 Drive 与 Colab 功能需要这一步。本机保存或打开任务、以及「产品短片」本机合成，都不需要它。

1. 创建配置目录并复制示例：`mkdir -p ~/.config/colab-h3 && cp config.example.json ~/.config/colab-h3/config.json`，然后填写以下字段：`keychain.service` 与 `keychain.account` 是钥匙串条目的名称，可自定；`drive_cache_url` 是 Drive 缓存文件夹的链接；`notebook_url` 是你的 Colab 笔记本链接。
2. 把 OAuth 凭据写入钥匙串。凭据是一段 JSON，包含 `client_id`、`client_secret` 与 `refresh_token`。取得方式要点：在 Google Cloud 项目中创建 OAuth 客户端，授权 Drive 范围（drive），再取得 refresh token。用交互方式写入，避免 JSON 留在命令历史里：`security add-generic-password -U -s '<service>' -a '<account>' -w`，按提示粘贴 JSON。`<service>` 与 `<account>` 必须与 config.json 中的值一致。
3. 验证：启动工作台，在「工作外 github」的任务上点「连接 Colab」。出现「Colab 执行单元」代码框即成功。这一步会读取钥匙串并访问 Drive 队列文件夹，因此拿到代码说明凭据、文件夹和笔记本配置都已可用。

## 模板与第三方来源

「产品短片」模板改编自 HeyGen [HyperFrames](https://github.com/heygen-com/hyperframes) 与 [OpenMotion](https://github.com/nexu-io/openmotion) 的 product-promo。模板目录内保留上游 [LICENSE](templates/product-promo/LICENSE)，改动说明见 [NOTICE.md](templates/product-promo/NOTICE.md)。完整的第三方组件、外部服务与视频素材来源见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。

## 隐私与安全

- 连接器只监听 `127.0.0.1`，不接受局域网访问。
- 业务 API 需要配对令牌，令牌每次连接器启动重新生成。
- 连接器调用 HyperFrames 时已关闭遥测与更新检查（`HYPERFRAMES_NO_TELEMETRY=1`、`DO_NOT_TRACK=1`、`HYPERFRAMES_NO_UPDATE_CHECK=1`）。
- Drive 凭据由本机连接器从钥匙串读取，不写入仓库。

## 开发与测试

```bash
cd web && npm ci && npm run build       # 构建前端，输出 web/dist/
cd .. && python3 -m unittest test_workspaces test_promo
```

## 许可证

项目自有代码以 Apache-2.0 授权，见 [LICENSE](LICENSE)。第三方内容见上面的链接。

## 致谢

- [HeyGen HyperFrames](https://github.com/heygen-com/hyperframes)：本机合成 MP4 所用的渲染框架，产品短片模板的改编来源之一。
- [OpenMotion](https://github.com/nexu-io/openmotion)：产品短片模板结构的改编来源。
- [ComfyUI](https://github.com/Comfy-Org/ComfyUI)：在 Colab 笔记本中运行 H3 工作流。
- [MiniMax H3](https://huggingface.co/MiniMaxAI/MiniMax-H3)：镜头生成模型，发布于 Hugging Face（非 GitHub 项目）。
- [React](https://github.com/react/react)：工作台前端界面。
- [esbuild](https://github.com/evanw/esbuild)：前端打包。
- [Pillow](https://github.com/python-pillow/Pillow)：连接器读取与校验 PNG。
- [FFmpeg](https://github.com/FFmpeg/FFmpeg)：探测与校验视频，并被 HyperFrames 调用。
- [lencx 的 Colab 准备笔记本 gist](https://gist.github.com/lencx/46cc7be77b89ea1d4667b18938b432e3)，以及 [forsakesoul/awesome-skills](https://github.com/forsakesoul/awesome-skills) 中的 colab-h3 固定版本运行器：远程渲染的笔记本与运行器来源，见 [使用说明.md](使用说明.md) 与 `worker.py`。
- [motion-use](https://github.com/leeguooooo/motion-use)：制作介绍视频。
- [image-use](https://github.com/leeguooooo/image-use)：生成 README 插图。
- [chrome-use](https://github.com/leeguooooo/chrome-use)：开发与验证时的浏览器自动化。
