<div align="center">

# H3 Studio

[![版本](https://img.shields.io/github/v/release/forsakesoul/h3-render-studio)](https://github.com/forsakesoul/h3-render-studio/releases/latest)
[![CI](https://github.com/forsakesoul/h3-render-studio/actions/workflows/ci.yml/badge.svg)](https://github.com/forsakesoul/h3-render-studio/actions/workflows/ci.yml)
[![许可证](https://img.shields.io/github/license/forsakesoul/h3-render-studio)](LICENSE)

[English](README.md) | 简体中文

**把 H3 生成的镜头整理成可发布的短片：在本机工作台里记录渲染、套用模板、本机合成 MP4。**

[快速开始](#快速开始) · [使用指南](docs/guide.zh-CN.md) · [下载 macOS 连接器](https://github.com/forsakesoul/h3-render-studio/releases/latest)

</div>

![插图：H3 Studio 概览](docs/images/hero-banner.webp)

*插图（Illustration），非界面截图。*

## 介绍视频

https://github.com/user-attachments/assets/949115cc-377c-4f86-90b7-eb192a75164b

工作台默认跟随浏览器语言，可在入口、设置或联机说明中切换中英文。

44.5 秒的介绍片使用「产品短片」模板，配有中文旁白和中文字幕。讲解片使用工作台截图、橙色标注和 FFmpeg 生成的渐变示例镜头。[下载中文配音 MP4](docs/h3-studio-intro.mp4) · [英语配音与字幕版](docs/h3-studio-intro-en.mp4) · [英文版制作记录](examples/intro-en/README.md) · [制作工具 motion-use](https://github.com/leeguooooo/motion-use)

[重建 Nakama 的 49 秒跨仓编组演示（含五幕工程、定稿旁白和逐句字幕）](examples/nakama-project-context/README.md)

## 能做什么

<table>
<tr>
<td width="45%" valign="middle">

### 渲染记录

工作外（github）与工作中（work）两个工作区，每个任务保存提示词、参考图、参数与成品状态。

</td>
<td width="55%">
<img src="docs/screenshots/studio.png" alt="工作台：左侧渲染记录，中间预览，下方时间轴" width="100%">
</td>
</tr>
<tr>
<td width="45%" valign="middle">

### 模板库

列出可用模板与「我的成片」，旧成片会标注「旧成片」。

</td>
<td width="55%">
<img src="docs/screenshots/library.png" alt="模板库：产品短片模板与我的成片" width="100%">
</td>
</tr>
<tr>
<td width="45%" valign="middle">

### 套产品短片模板

在模板库选中已完成的镜头，填写片头与片尾共用的标题，可选填一句镜头字幕；原镜头文件不会被修改。

</td>
<td width="55%">
<img src="docs/screenshots/detail.png" alt="模板详情：选择镜头并套用模板" width="100%">
</td>
</tr>
<tr>
<td width="45%" valign="middle">

### 本机合成 MP4

在本机用固定版本的 [HyperFrames](https://github.com/heygen-com/hyperframes)（0.8.123）合成成片，每次生成新建一个独立工程目录。

</td>
<td width="55%">
<img src="docs/screenshots/promo.png" alt="生成完成后的工作台：预览区显示本机成片" width="100%">
</td>
</tr>
</table>

## 素材会传到哪里

Vercel 提供工作台网页。首帧和尾帧均支持 PNG、JPG/JPEG、WebP、GIF 和 BMP，每张最多 8 MiB、2400 万像素。浏览器在本机将其他格式转换为 PNG，GIF 和动态 WebP 取首帧，转换后超过 8 MiB 会缩小尺寸。保存后图片写入你的 Mac。预览视频时，浏览器从本机连接器 `127.0.0.1:18766` 读取视频。读取视频信息和导出 MP4 也在本机完成。这些操作都不会把图片或视频上传到 Vercel。

**H3 镜头：点「提交到 Drive」才上传**，内容是该任务的 PNG 参考帧、提示词和工作流，传到你配置的 Google Drive 队列供 Colab 渲染，不含 MP4。讲解片命令和一键启动 Colab 会另外上传内容（讲解片是整个工程包，可能含音视频；还可能传语音服务密钥或短期的 Drive 访问令牌），见[隐私与安全](docs/guide.zh-CN.md#隐私与安全)。「工作中」区不能提交。

```mermaid
flowchart LR
  B["浏览器工作台<br/>（静态页面）"] -- "配对令牌" --> C["本机连接器<br/>agent.py · 127.0.0.1:18766"]
  C -- "合成" --> H["HyperFrames<br/>本机 MP4"]
  C -- "Drive 队列" --> D[("Google Drive")]
  D <--> N["Colab GPU 笔记本<br/>ComfyUI + H3"]
```

- 连接器只监听 `127.0.0.1`，不接受局域网访问。
- 业务 API 需要配对令牌，令牌每次连接器启动重新生成。
- Drive 凭据只由本机连接器从钥匙串读取，不写入仓库。

## 快速开始

需要 macOS。首次出片不需要 Google 账号。

1. [下载 macOS 连接器](https://github.com/forsakesoul/h3-render-studio/releases/latest/download/H3-Studio-macOS.zip)，解压后把 **H3 Studio Launcher** 拖入「应用程序」，双击打开。
2. 启动器检查 Python 与 Pillow、Node.js 与 npx、FFmpeg 与 ffprobe。发现缺失或不兼容时，点「安装所需组件」，组件从 conda-forge 下载到当前用户目录。安装完成前保持启动器打开。
3. 选择「创建样例镜头」，在网页上点「启动本机工作台」，允许打开启动器并访问本地网络。切换到「工作中」，在「模板库 → 套用产品短片」选中样例，套用模板后输入标题。首次生成要联网下载约 90 MB 的渲染浏览器，慢网络下可能超过 30 分钟。点「生成 MP4 → 导出 → 下载 MP4」。原镜头文件不会被修改。

平时可直接选「打开工作台」。从源码运行见[使用指南](docs/guide.zh-CN.md#从源码运行)。

## 支持范围与限制

| 项目 | 说明 |
|---|---|
| 系统 | 本机工作台运行在 macOS |
| Drive 与 Colab | 只用于「工作外 github」工作区，需要[首次配置](docs/guide.zh-CN.md#drive-与-colab-首次配置) |
| 讲解片命令、一键启动 Colab | 需从 main 源码运行，v0.0.1 连接器和源码包不含 |
| 模板 | 目前可用的是「产品短片」；旋转或非方形像素的镜头暂不支持 |

## Drive 与 Colab 首次配置

步骤见[使用指南](docs/guide.zh-CN.md#drive-与-colab-首次配置)。

## 文档

| 文档 | 内容 |
|---|---|
| [使用指南](docs/guide.zh-CN.md) | 源码运行、云端渲染、讲解片、首次配置、隐私、开发与测试 |
| [第三方声明](THIRD_PARTY_NOTICES.md) | 组件、外部服务与素材来源 |

## 模板与第三方来源

「产品短片」模板改编自 HeyGen [HyperFrames](https://github.com/heygen-com/hyperframes) 与 [OpenMotion](https://github.com/nexu-io/openmotion) 的 product-promo。模板目录内保留上游 [LICENSE](templates/product-promo/LICENSE)，改动说明见 [NOTICE.md](templates/product-promo/NOTICE.md)。完整的第三方组件、外部服务与视频素材来源见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。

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
- [lencx 的 Colab 准备笔记本 gist](https://gist.github.com/lencx/46cc7be77b89ea1d4667b18938b432e3)，以及 [forsakesoul/awesome-skills](https://github.com/forsakesoul/awesome-skills) 中的 colab-h3 固定版本运行器：远程渲染的笔记本与运行器来源，见[使用指南](docs/guide.zh-CN.md)与 `worker.py`。
- [motion-use](https://github.com/leeguooooo/motion-use)：制作介绍视频。
- [image-use](https://github.com/leeguooooo/image-use)：生成 README 插图。
- [chrome-use](https://github.com/leeguooooo/chrome-use)：开发与验证时的浏览器自动化。
