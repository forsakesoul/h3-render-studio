<div align="center">

# H3 Studio

[![Release](https://img.shields.io/github/v/release/forsakesoul/h3-render-studio)](https://github.com/forsakesoul/h3-render-studio/releases/latest)
[![CI](https://github.com/forsakesoul/h3-render-studio/actions/workflows/ci.yml/badge.svg)](https://github.com/forsakesoul/h3-render-studio/actions/workflows/ci.yml)
[![License](https://img.shields.io/github/license/forsakesoul/h3-render-studio)](LICENSE)

English | [简体中文](README.zh-CN.md)

**Turn H3-generated shots into publishable short films. Log your renders in a local workbench, apply a template, and compose the MP4 on your own machine.**

[Quick start](#quick-start) · [Guide](docs/guide.md) · [Download the macOS connector](https://github.com/forsakesoul/h3-render-studio/releases/latest)

</div>

![Illustration: H3 Studio overview](docs/images/hero-banner.webp)

*Illustration, not a product screenshot.*

## Intro video

[![Watch the English H3 Studio intro](docs/h3-studio-intro-en.png)](docs/h3-studio-intro-en.mp4)

Follow one shot from the render log to a finished MP4, with English narration and on-screen captions over the English workbench. [English MP4](docs/h3-studio-intro-en.mp4) · [English subtitles](docs/h3-studio-intro-en.srt) · [Watch in Mandarin](README.zh-CN.md#介绍视频) · [Rebuild the English film](examples/intro-en/README.md)

[Rebuild the 49-second Nakama demo from its editable scenes, narration and captions (Chinese)](examples/nakama-project-context/README.md)

## What it does

<table>
<tr>
<td width="45%" valign="middle">

### Render log

Two workspaces, Personal (`github`) and Work (`work`). Each task keeps its prompt, reference images, parameters and output status.

</td>
<td width="55%">
<img src="examples/intro-en/studio.webp" alt="Render history: Personal and Work workspaces with one saved shot" width="100%">
</td>
</tr>
<tr>
<td width="45%" valign="middle">

### Template library

Lists the available templates and "My films". Older films are marked as such.

</td>
<td width="55%">
<img src="examples/intro-en/library.webp" alt="Template library with the Product Promo card" width="100%">
</td>
</tr>
<tr>
<td width="45%" valign="middle">

### Apply the product-promo template

Pick a finished shot, fill in the title shared by the opening and closing, and optionally add one line of shot caption. The original shot file is never modified. For narrated explainers, time the captions to the recorded speech before wrapping the shot, and shift a separate SRT by the 1.5-second opening. [Caption workflow](docs/guide.md#add-narration-and-subtitles-to-a-product-explainer)

</td>
<td width="55%">
<img src="examples/intro-en/detail.webp" alt="Choosing a shot and applying the template" width="100%">
<img src="examples/intro-en/edit.webp" alt="Title and shot caption fields" width="100%">
</td>
</tr>
<tr>
<td width="45%" valign="middle">

### Compose MP4 locally

Compositions are built on your machine with a pinned [HyperFrames](https://github.com/heygen-com/hyperframes) release (0.8.123). Each run creates its own project directory.

</td>
<td width="55%">
<img src="examples/intro-en/export.webp" alt="Export menu: Generate MP4 and Download MP4" width="100%">
</td>
</tr>
</table>

## Where your media goes

Vercel serves the workbench page. Choose a PNG, JPEG, WebP, GIF or BMP for either reference frame (up to 8 MiB and 24 megapixels). The browser converts non-PNG images locally, using the first frame for GIFs and animated WebP images and reducing dimensions if the PNG exceeds 8 MiB. Saving writes the PNG to your Mac. To preview a video, your browser reads it from the local connector at `127.0.0.1:18766`. Video inspection and MP4 export also run on your Mac. None of these actions uploads your images or videos to Vercel.

**H3 shots are uploaded only when you choose Submit to Drive.** The upload is that job's PNG reference frames, prompt and workflow, sent to your configured Google Drive queue for Colab rendering. It contains no MP4. The explainer command and one-click Colab start upload more (for explainers the whole project package, which may include audio and video; possibly a speech service key or a short-lived Drive access token); see [Privacy and security](docs/guide.md#privacy-and-security). The Work workspace cannot submit.

```mermaid
flowchart LR
  B["Browser workbench<br/>(static page)"] -- "pairing token" --> C["Local connector<br/>agent.py · 127.0.0.1:18766"]
  C -- "compose" --> H["HyperFrames<br/>local MP4"]
  C -- "Drive queue" --> D[("Google Drive")]
  D <--> N["Colab GPU notebook<br/>ComfyUI + H3"]
```

- The connector listens only on `127.0.0.1` and does not accept LAN connections.
- The business API requires the pairing token, which is regenerated each time the connector starts.
- Drive credentials are read from the Keychain only by the local connector and are never written to the repo.

## Quick start

You need macOS. Your first film needs no Google account.

1. [Download the macOS connector](https://github.com/forsakesoul/h3-render-studio/releases/latest/download/H3-Studio-macOS.zip), unzip it, drag **H3 Studio Launcher** into Applications and double-click it.
2. The launcher checks Python and Pillow, Node.js and npx, and FFmpeg and ffprobe. If a component is missing or incompatible, choose **Install requirements**; components are downloaded from conda-forge into your user account. Keep the launcher open until setup finishes.
3. Choose **Create sample shot**, then **Launch local studio** in the browser. Allow the launcher to open and allow local network access. Switch to **Work**, select **Template library → Apply Product Promo**, pick the sample, apply the template and enter a title. The first render downloads a rendering browser of about 90 MB, which can take more than 30 minutes on a slow connection. Click **Generate MP4**, then **Export → Download MP4**. The original shot file is not changed.

For everyday use, choose **Open studio**. To run from source, see the [guide](docs/guide.md#running-from-source).

## Support and limits

| Item | Notes |
|---|---|
| System | The local workbench runs on macOS |
| Drive and Colab | Personal (`github`) workspace only; needs [first-time setup](docs/guide.md#drive-and-colab-first-time-setup) |
| Explainer command, one-click Colab start | Run from the main source; not in the v0.0.1 connector or source archive |
| Templates | Product Promo is the available one; rotated shots and non-square pixels are not supported yet |

## Drive and Colab first-time setup

See the steps in the [guide](docs/guide.md#drive-and-colab-first-time-setup).

## Documentation

| Document | Contents |
|---|---|
| [Guide](docs/guide.md) | Running from source, cloud rendering, explainers, first-time setup, privacy, development |
| [Third-party notices](THIRD_PARTY_NOTICES.md) | Components, external services and media sources |

## Templates and third-party sources

The "product promo" template is adapted from the product-promo example in HeyGen [HyperFrames](https://github.com/heygen-com/hyperframes) and [OpenMotion](https://github.com/nexu-io/openmotion). The upstream [LICENSE](templates/product-promo/LICENSE) is kept in the template directory, and the changes are described in [NOTICE.md](templates/product-promo/NOTICE.md). For the full list of third-party components, external services, and video sources, see [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

## License

The project's own code is licensed under Apache-2.0; see [LICENSE](LICENSE). Third-party content is covered by the links above.

## Acknowledgements

- [HeyGen HyperFrames](https://github.com/heygen-com/hyperframes): the rendering framework behind local MP4 composition, and one of the sources of the product-promo template.
- [OpenMotion](https://github.com/nexu-io/openmotion): the source of the product-promo template structure.
- [ComfyUI](https://github.com/Comfy-Org/ComfyUI): runs the H3 workflow in the Colab notebook.
- [MiniMax H3](https://huggingface.co/MiniMaxAI/MiniMax-H3): the shot-generation model, published on Hugging Face (not a GitHub project).
- [React](https://github.com/react/react): the workbench frontend.
- [esbuild](https://github.com/evanw/esbuild): frontend bundling.
- [Pillow](https://github.com/python-pillow/Pillow): reads and checks PNG files in the connector.
- [FFmpeg](https://github.com/FFmpeg/FFmpeg): probes and checks video, and is called by HyperFrames.
- [lencx's Colab preparation gist](https://gist.github.com/lencx/46cc7be77b89ea1d4667b18938b432e3) and the pinned colab-h3 runner in [forsakesoul/awesome-skills](https://github.com/forsakesoul/awesome-skills): the notebook and runner sources for remote rendering. See the [guide](docs/guide.md) and `worker.py`.
- [motion-use](https://github.com/leeguooooo/motion-use): used to make the intro video.
- [image-use](https://github.com/leeguooooo/image-use): generated the README illustration.
- [chrome-use](https://github.com/leeguooooo/chrome-use): browser automation used during development and verification.
