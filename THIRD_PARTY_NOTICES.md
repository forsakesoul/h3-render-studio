# 第三方组件声明

本文件只列出本项目实际使用或分发的第三方内容。「随仓库分发」指源码或文件入库；「随导出工程分发」指「套用产品短片模板」生成的工程目录内容。OpenMotion 应用本身未被使用或分发，这里只引用其中的 product-promo 模板来源。

## 随项目分发或改编的内容

| 项目 | 用途 | 版本或 commit | 来源 | 许可证 | 是否随仓库分发 | 是否随导出工程分发 |
| --- | --- | --- | --- | --- | --- | --- |
| lencx 笔记本中的 `VIDEO_TEMPLATE` | H3 镜头的 ComfyUI 工作流，以 `template.json` 随项目提供 | 修订 `2558e87` | [lencx 原始 Gist](https://gist.github.com/lencx/46cc7be77b89ea1d4667b18938b432e3/2558e87a65345ca128f2de5f83656e385b1c975f) | 作者明确同意在 H3 Render Studio 的 Apache-2.0 发布中包含此工作流。[作者回复](https://gist.github.com/lencx/46cc7be77b89ea1d4667b18938b432e3?permalink_comment_id=6503772#gistcomment-6503772) | 是 | 否 |
| OpenMotion `template-library/product-promo` | 产品短片模板结构的改编来源 | commit `8a739a791350d5c050796758c1bb61e3b31aef4a` | https://github.com/nexu-io/openmotion | Apache-2.0（上游仓库 LICENSE） | 是，以改编版存放于 `templates/product-promo/` | 是，改编版与 `LICENSE`、`NOTICE.md` 一并导出 |
| HeyGen HyperFrames `registry/examples/product-promo` | 同上，改编的直接来源 | commit `3baf81f9a92615507f76fe8de33e489034ee77ec` | https://github.com/heygen-com/hyperframes | Apache-2.0（上游仓库 LICENSE） | 是，以改编版存放于 `templates/product-promo/` | 是 |

HeyGen HyperFrames 的该 commit 没有此示例的 NOTICE 文件；OpenMotion 的 `template-library/NOTICE.md`（同一 pin）覆盖 Product Promo 等示例，其中仍适用于本改编的归属已转载到 `templates/product-promo/NOTICE.md`。OpenMotion 追加的 GSAP、Inter 字体、海报，以及其保留的上游示例图片（artwork）未随本项目分发。改编细节见 `templates/product-promo/NOTICE.md`。模板目录内的 `LICENSE` 保持上游原文（含 HeyGen 附文）；项目根目录 `LICENSE` 为 Apache-2.0 官方标准全文。

## 随构建产物分发的前端依赖

| 项目 | 用途 | 版本或 commit | 来源 | 许可证 | 是否随仓库分发 | 是否随导出工程分发 |
| --- | --- | --- | --- | --- | --- | --- |
| React 19.3.1、React DOM 19.3.1、scheduler 0.28.0 | 被 esbuild 打包进前端构建产物 `web/dist/studio.js`，由本机连接器与 Vercel 静态站点提供给浏览器 | 见 `web/package-lock.json` | npm；GitHub：https://github.com/react/react（`facebook/react` 跳转至此规范仓库） | MIT（三个包的 LICENSE 文件内容相同，版权 Meta Platforms, Inc. and affiliates） | 否（不入库；`web/dist/` 被忽略，由 `npm run build` 生成） | 否 |

`web/package.json` 的 build 脚本把 `node_modules/react/LICENSE` 的完整 MIT 文本作为 `/*! … */` 注释置于 `dist/studio.js` 开头，因此随 studio.js 分发的内容内嵌 MIT 全文。三个包的 LICENSE 文件内容相同，只需一份。

## 介绍视频与 README 截图（随仓库分发）

| 项目 | 用途 | 版本或 commit | 来源 | 许可证 | 是否随仓库分发 | 是否随导出工程分发 |
| --- | --- | --- | --- | --- | --- | --- |
| 介绍视频 `docs/h3-studio-intro.mp4` 与封面 `docs/h3-studio-intro.png` | README 中的中文配音介绍片，由 motion-use 制作的讲解片经本工具「产品短片」模板包装 | 讲解片由 motion-use 0.28.0 渲染 | 本项目制作 | 自制画面随本仓库 Apache-2.0；合成旁白见下文 | 是 | 否 |
| 界面截图 `docs/screenshots/*.png` | README 与介绍片中的真实界面截图，取自临时 HOME 下的测试数据 | 1600×1000 | 本项目自有界面 | 随本仓库 Apache-2.0 | 是 | 否 |
| 演示镜头（介绍片内的渐变画面） | 讲解片中的示例镜头 | 4 秒，由 ffmpeg `gradients` 滤镜生成 | 本项目生成，无外部素材 | 随本仓库 Apache-2.0 | 是（仅以成片形式包含） | 否 |
| Noto Sans SC（中文字形） | 介绍片中的字幕与标题，由 motion-use 内置子集烧录进画面 | motion-use 0.28.0 随包字体 | 上游 Noto Sans SC 字体（来源以随包许可文件为准） | SIL Open Font License 1.1（随包 `OFL-NotoSansSC.txt`） | 否（仅字形以成片形式包含，不分发字体文件） | 否 |
| README 配图 `docs/images/hero-banner.webp` | README 顶部插图（图注为 "Illustration"，非界面截图） | image-use 0.35.0；后端 web（用户本人的 ChatGPT 订阅）；原图 1672×941，已转为 WebP | 本项目生成；工具 https://github.com/leeguooooo/image-use | 由第三方服务生成，其使用与再分发条件以 OpenAI 服务条款为准；本项目不对其另行授予 Apache-2.0 许可 | 是 | 否 |

包装层（「产品短片」模板）的标题字体为本机系统字体 PingFang SC，缺失时回退到 sans-serif；成片以栅格像素输出。中文旁白由 Microsoft Azure Speech 使用 zh-CN-YunxiNeural 合成，使用与再分发适用 Microsoft Azure 服务条款，本项目不对该旁白另行授予 Apache-2.0 许可。motion-use 0.28.0 仅用于制作，按 MIT 许可证发布。[motion-use](https://github.com/leeguooooo/motion-use)

OpenAI 使用条款的「内容所有权」说明，在法律允许的范围内，输出归用户所有。[OpenAI 使用条款](https://openai.com/zh-Hans-CN/policies/row-terms-of-use/)

## 构建与运行依赖（不随仓库分发）

| 项目 | 用途 | 版本或 commit | 来源 | 许可证 | 是否随仓库分发 | 是否随导出工程分发 |
| --- | --- | --- | --- | --- | --- | --- |
| HyperFrames CLI | 本机合成 MP4（`npx --yes hyperframes@0.8.123`，运行时下载） | 0.8.123 | npm `hyperframes`；GitHub：https://github.com/heygen-com/hyperframes | Apache-2.0（包内 `package.json` 声明） | 否 | 否 |
| HyperFrames 下载的无头 Chromium（chrome-headless-shell） | 渲染浏览器，首次运行下载到用户缓存 `~/.cache/hyperframes/` | 随 HyperFrames 0.8.123 下载 | HyperFrames 下载源（未核实具体 URL） | Chromium 项目许可证（BSD 类）；随包许可文件本次未核对 | 否 | 否 |
| esbuild | 前端构建 | 0.28.2 | npm（`web/package-lock.json`）；GitHub：https://github.com/evanw/esbuild | MIT（包内 `package.json` 声明） | 否 | 否 |
| Pillow | 本机连接器读取与校验 PNG | 11.3.0 | PyPI；GitHub：https://github.com/python-pillow/Pillow | HPND（`dist-info/licenses` 随包文件） | 否 | 否 |
| FFmpeg / ffprobe | 本机探测与校验视频，并被 HyperFrames 调用 | 用户自行安装（本机为 9.0.2，构建含 `--enable-gpl --enable-version3 --enable-libx264`） | 用户自行安装，例如 Homebrew；GitHub：https://github.com/FFmpeg/FFmpeg | 取决于用户所装构建；本机构建按 GPL-3.0-or-later 对待 | 否 | 否 |
| PingFang SC | 标题字体，导出工程以 `src: local("PingFang SC")` 引用 | macOS 系统字体 | Apple 系统自带 | Apple 系统字体许可条款 | 否（不分发字体文件） | 否（仅 local() 引用） |

## 外部服务、软件与模型（不分发，仅调用或引用）

| 项目 | 用途 | 版本或 commit | 来源 | 许可证 | 是否随仓库分发 | 是否随导出工程分发 |
| --- | --- | --- | --- | --- | --- | --- |
| Google Colab 与 Google Drive API | 远程渲染队列与结果同步 | 不适用 | Google | 以 Google 服务条款为准 | 否 | 否 |
| ComfyUI | 在 Colab 中运行 H3 工作流 | 不适用（由 Colab 笔记本安装） | https://github.com/Comfy-Org/ComfyUI | GPL-3.0（GitHub 仓库许可证，已核实） | 否 | 否 |
| MiniMax H3 模型与权重 | 镜头生成模型，由用户 Drive 中的权重使用 | 不适用 | Hugging Face `MiniMaxAI/MiniMax-H3` | 以模型发布方条款为准（https://huggingface.co/MiniMaxAI/MiniMax-H3/blob/main/LICENSE，本次未核实条款内容） | 否 | 否 |
| 个人 fork 的准备笔记本与 colab-h3 运行器 | 仅在使用指南中作为链接引用，不随仓库分发 | 见使用指南中的固定链接 | GitHub Gist 与 awesome-skills：https://gist.github.com/forsakesoul/5b6d38a8fd1d281e547c6d1976ce23ac（个人 fork 准备笔记本）；https://gist.github.com/lencx/46cc7be77b89ea1d4667b18938b432e3（上游原文）；https://github.com/forsakesoul/awesome-skills（colab-h3 固定版本运行器） | 未核实 | 否 | 否 |

## Nakama 跨仓编组演示素材

示例的五段中文 WAV 是使用 Microsoft Azure AI Speech 合成的定稿旁白，音色为 zh-CN-YunxiNeural。Azure 服务的使用适用微软的服务条款。示例中的终端编组图取自 Nakama 项目的中文使用演示，随附的是单张示意帧。字体由渲染机器提供。[Nakama 中文使用演示](https://github.com/forsakesoul/herdr-nakama/blob/f731d6f5e2e08097c24a9e3241b641e833aa0414/docs/media/nakama-usage-zh.mp4) · [Azure AI Speech](https://azure.microsoft.com/products/ai-services/ai-speech)

## 英文介绍片

英文介绍片使用本项目英文工作台的操作截图，画面中的镜头与文案为合成演示素材，开场渐变由 FFmpeg 生成。八段英语旁白使用 Microsoft Azure Speech 的 en-US-JennyNeural 标准音色合成。仓库随片提供用于重建的 WAV；语音的使用与再分发适用 Microsoft Azure 服务条款，本项目不对旁白另行授予 Apache-2.0 许可。[英文版制作与重建说明](https://github.com/forsakesoul/h3-render-studio/blob/main/examples/intro-en/README.md)
