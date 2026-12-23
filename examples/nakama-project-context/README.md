# 重建 Nakama 跨仓编组演示

这是 Nakama 0.0.16 中文 README 中约 49 秒的终端演示。五幕的画面、五段定稿旁白和 14 句字幕共用一条 30 fps 时间轴。可以直接用随附素材在本机重建 MP4 和 SRT。[观看发布版](https://github.com/forsakesoul/herdr-nakama/blob/f731d6f5e2e08097c24a9e3241b641e833aa0414/docs/media/nakama-project-context-zh.mp4)

## 本机重建

准备 Python 3.9–3.12（验收和重新配音用到标准库 audioop）、Node.js 22 及以上、FFmpeg 和 ffprobe。原片在 macOS 上用苹方排版。首次运行 npx 和准备渲染浏览器需要联网。以下命令从仓库根目录开始，将示例复制到新的临时目录，保留仓库中的定稿输入。

```sh
project="$(mktemp -d)"
cp -R examples/nakama-project-context/. "$project/"
cd "$project"
python3 -m venv .venv
.venv/bin/python -m pip install Pillow==11.3.0
.venv/bin/python build.py
npx --yes hyperframes@0.8.123 browser ensure
npx --yes hyperframes@0.8.123 check .
npx --yes hyperframes@0.8.123 render . --output renders/Nakama-0.0.16-4K-Azure.mp4 --fps 30 --workers 2 --crf 16
.venv/bin/python verify_export.py
```

`build.py` 读取 `assets/azure-zh/timeline.json`，生成五幕 HTML 及独立 SRT。HyperFrames 使用 HTML 引用的五段 WAV 与片头示意图合成 MP4。成片、SRT 与验收抽帧均在临时工程的 `renders/` 下。验收会完整解码 MP4，核对 3840×2160、30 fps、H.264/AAC、时间轴帧数，以及逐句音频对齐和字幕出现时机。定稿共 1463 帧，约 48.77 秒。检查字幕文案和排版时可打开抽帧图与成片。

## 修改内容或重新配音

- 修改终端演示、命令或排版时，编辑副本中的 `build.py`，重新构建、渲染和验收。若改变字幕位置，同步调整 `verify_export.py` 的画面采样区域。
- 保留原音频、只校正字幕时，编辑时间轴中的 `cues[].text`，再运行 `build.py`；画面字幕和 SRT 会一起更新。
- 修改口播时，在副本的 `make_voice.py` 中编辑五幕台词。准备自己的 Azure Speech 资源，在本机凭据管理器中配置 `AZURE_SPEECH_KEY`，并将其注入配音进程的环境。将 `AZURE_SPEECH_REGION` 设为该资源对应的区域标识，可选的 `AZURE_SPEECH_VOICE` 默认为 `zh-CN-YunxiNeural`。运行 `.venv/bin/python make_voice.py` 会向 Azure 提交台词并更新副本中的 WAV 和时间轴，可能产生语音服务费用。然后从 `build.py` 开始重新执行。直接使用随附旁白无需 Azure 账号。

## 与 H3 Studio 的关系

这个示例复用了工作台固定版本的 HyperFrames，保留定稿的五幕时间轴，直接导出讲解片。同期用 H3 生成的三段插画宣传镜头是独立交付物。需要把单个镜头再包装成带片头片尾的产品短片时，使用工作台的产品短片模板，并按模板片头时长平移独立 SRT。[工作台配音与字幕说明](../../docs/guide.zh-CN.md#给产品讲解片配音和字幕)
