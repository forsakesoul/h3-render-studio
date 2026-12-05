# H3 Studio

English | [简体中文](README.zh-CN.md)

Turn H3-generated shots into publishable short films. Log your renders in a local workbench, apply a template, and compose the MP4 on your own machine.

![Illustration: H3 Studio overview](docs/images/hero-banner.webp)

*Illustration, not a product screenshot.*

![H3 Studio workbench](examples/intro-en/render.webp)

## Intro video

[![Watch the English H3 Studio intro](docs/h3-studio-intro-en.png)](docs/h3-studio-intro-en.mp4)

Follow one shot from the render log to a finished MP4, with English narration and on-screen captions over the English workbench. [English MP4](docs/h3-studio-intro-en.mp4) · [English subtitles](docs/h3-studio-intro-en.srt) · [Watch in Mandarin](README.zh-CN.md#介绍视频) · [Rebuild the English film](examples/intro-en/README.md)

[Rebuild the 49-second Nakama demo from its editable scenes, narration and captions (Chinese)](examples/nakama-project-context/README.md)

## What it does

- **Render log**: Two workspaces, outside work (`github`) and inside work (`work`). Each task keeps its prompt, reference images, parameters, and output status.
- **Apply the product-promo template**: Pick a finished shot in the template library, fill in the title shared by the opening and closing, and optionally add one line of shot caption. The original shot file is never modified. For narrated explainers, time the captions to the recorded speech before wrapping the shot. Shift a separate SRT by the 1.5-second opening when delivering it with the wrapped film. [Caption workflow (Chinese)](使用说明.md#给产品讲解片配音和字幕)
- **Compose MP4 locally**: Compositions are built on your machine with a pinned [HyperFrames](https://github.com/heygen-com/hyperframes) release (0.8.123). Each run creates its own project directory.
- **Template library**: Lists the available templates and "My films". Older films are marked as such.

| Template library | Template detail | Title and caption |
| --- | --- | --- |
| ![Template library](examples/intro-en/library.webp) | ![Template detail](examples/intro-en/detail.webp) | ![Title and caption fields](examples/intro-en/edit.webp) |

## How it works

**Where your media goes.** Vercel serves the workbench page. Choose a PNG, JPEG, WebP, GIF or BMP for either reference frame (up to 8 MiB and 24 megapixels). The browser converts non-PNG images locally, using the first frame for GIFs and animated WebP images and reducing dimensions if the PNG exceeds 8 MiB. Saving writes the PNG to your Mac. To preview a video, your browser reads it from the local connector at `127.0.0.1:18766`. Video inspection and MP4 export also run on your Mac. None of these actions uploads your images or videos to Vercel.

Choosing **Submit to Drive** sends the job’s PNG reference frames, prompt and workflow directly from your Mac to your configured Google Drive queue for Colab rendering. The input package contains no MP4.

```mermaid
flowchart LR
  B["Browser workbench<br/>(static page)"] -- "pairing token" --> C["Local connector<br/>agent.py · 127.0.0.1:18766"]
  C -- "compose" --> H["HyperFrames<br/>local MP4"]
  C -- "Drive queue" --> D[("Google Drive")]
  D <--> N["Colab GPU notebook<br/>ComfyUI + H3"]
```

- The browser workbench is a static page. Its [React](https://github.com/react/react) code in `web/` is bundled with [esbuild](https://github.com/evanw/esbuild).
- The local connector `agent.py` listens on `127.0.0.1:18766`. It reads and writes local workspaces, runs local composition, and proxies Google Drive sync.
- Remote rendering runs on your own Colab GPU notebook. The notebook runs [ComfyUI](https://github.com/Comfy-Org/ComfyUI), and tasks and results sync through a Drive queue.

### Explainers (motion-use · Colab CPU)

With a local [motion-use](https://github.com/leeguooooo/motion-use) project, run `/usr/bin/python3 explainer.py <project> --submit` to queue it in the Personal Drive queue. Choose **Connect explainer Colab** in Settings and run the supplied cell on a high-RAM CPU runtime: it reads `AZURE_SPEECH_KEY` from Colab Secrets for narration, renders, applies linear loudness normalization (no pumping noise on the voice), two-pass encodes to about 5 MB and returns the video and cover. Choose **Sync results** to preview and download it like an H3 shot. The render scripts are pinned to an awesome-skills commit and checked by SHA-256.

## Quick start

1. [Download the macOS connector](https://github.com/forsakesoul/h3-render-studio/releases/latest/download/H3-Studio-macOS.zip), unzip it, drag **H3 Studio Launcher** into Applications and double-click it.
2. The launcher checks Python and Pillow, Node.js and npx, and FFmpeg and ffprobe. If a component is missing or incompatible, choose **Install requirements**. The private runtime is installed under your user account. Keep the launcher open until setup finishes.
3. Choose **Create sample shot**, then **Launch local studio** in the browser. Allow the launcher to open and allow local network access. Switch to **Work**, select **Template library → Apply Product Promo**, pick the sample and apply the template. Enter a title, click **Generate MP4**, then **Export → Download MP4**.

For everyday use, choose **Open studio**. The first local render needs internet access to download the rendering browser.

### Running from source

The local workbench runs on macOS. Download **Source code (zip)** under **Assets** on the [latest release page](https://github.com/forsakesoul/h3-render-studio/releases/latest).

- Python 3 with [Pillow](https://github.com/python-pillow/Pillow). The connector starts with `/usr/bin/python3`, so Pillow must be importable by that same interpreter. To verify, run `/usr/bin/python3 -c 'import PIL'`; no output means success. If it fails, run `/usr/bin/python3 -m pip install --user Pillow`. The launcher runs the same check and prints this command before exiting if Pillow is missing.
- Node.js 22 or newer, with npm and npx. The minimum version comes from the `engines.node` field of the HyperFrames 0.8.123 package (`>=22`, see its `package.json`).
- [FFmpeg](https://github.com/FFmpeg/FFmpeg) with `ffmpeg` and `ffprobe` (for example, `brew install ffmpeg`).

### Try the local Product Promo demo

1. From the repository root, create a two-second synthetic shot and open the workbench. The demo uses the local `work` workspace and needs no Drive or Colab setup.

   ```bash
   /usr/bin/python3 demo.py
   ./"Open Studio.command"
   ```

   You can also double-click `Open Studio.command` in Finder. On first run it builds the frontend, starts the connector, and opens the paired workbench in your browser.
2. Switch to `Work work`, open `Template library`, select `Apply Product Promo`, choose `本地样例 · Local demo`, and click `Apply template`.
3. Enter a title and click `Generate MP4`. Once the preview shows the film, choose `Export` → `Download MP4`.

Optional: double-click `Install Launcher.command` to register a macOS launcher that starts the connector in the background and opens the workbench in the same production tab. Run the installer again when upgrading an older launcher and stop any older connector before retrying.

The Drive and Colab queue is used only for the `github` (outside work) workspace. The `work` (inside work) workspace supports only local saving and opening folders.

The first time you generate a film, HyperFrames downloads a headless Chromium build (about 90 MB, into `~/.cache/hyperframes/`). On a slow connection, you can run `npx --yes hyperframes@0.8.123 browser ensure` first.

Choose English or 简体中文 on the start page, in Settings or in the connection guide. The studio initially follows the browser language. For setup links and account permissions, open the [connection guide](https://h3-render-studio.vercel.app/#guide). For more Drive and Colab details, see [使用说明.md](使用说明.md) (Chinese).

## Drive and Colab first-time setup

This step is needed only for the Drive and Colab features in the `github` (outside work) workspace. Saving or opening tasks locally, and composing a product-promo film on your machine, do not need it.

1. Create the config folder and copy the example: `mkdir -p ~/.config/colab-h3 && cp config.example.json ~/.config/colab-h3/config.json`. Then fill in the fields: `keychain.service` and `keychain.account` name the Keychain item and can be anything you like; `drive_cache_url` is the link to your Drive cache folder; `notebook_url` is the link to your Colab notebook.
2. Store the OAuth credentials in the Keychain. The credentials are a JSON object with `client_id`, `client_secret`, and `refresh_token`. To obtain them, create an OAuth client in a Google Cloud project, grant the Drive scope (`drive`), and obtain a refresh token. Enter the JSON interactively so it does not stay in your shell history: `security add-generic-password -U -s '<service>' -a '<account>' -w`, then paste the JSON when prompted. `<service>` and `<account>` must match the values in `config.json`.
3. Verify: start the workbench, open a task in the `github` workspace, and click "Connect to Colab". A "Colab notebook cell" code box means it worked. This step reads the Keychain and accesses the Drive queue folder, so receiving the code confirms that the credentials, folder, and notebook settings are all usable.

## Templates and third-party sources

The "product promo" template is adapted from the product-promo example in HeyGen [HyperFrames](https://github.com/heygen-com/hyperframes) and [OpenMotion](https://github.com/nexu-io/openmotion). The upstream [LICENSE](templates/product-promo/LICENSE) is kept in the template directory, and the changes are described in [NOTICE.md](templates/product-promo/NOTICE.md). For the full list of third-party components, external services, and video sources, see [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

## Privacy and security

- The connector listens only on `127.0.0.1` and does not accept LAN connections.
- The business API requires the pairing token, which is regenerated each time the connector starts.
- When the connector calls HyperFrames, telemetry and update checks are disabled (`HYPERFRAMES_NO_TELEMETRY=1`, `DO_NOT_TRACK=1`, `HYPERFRAMES_NO_UPDATE_CHECK=1`).
- Drive credentials are read from the Keychain by the local connector and are never written to the repo.

## Development and testing

```bash
cd web && npm ci && npm run build       # build the frontend into web/dist/
cd .. && python3 -m unittest test_workspaces test_promo
```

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
- [lencx's Colab preparation gist](https://gist.github.com/lencx/46cc7be77b89ea1d4667b18938b432e3) and the pinned colab-h3 runner in [forsakesoul/awesome-skills](https://github.com/forsakesoul/awesome-skills): the notebook and runner sources for remote rendering. See [使用说明.md](使用说明.md) and `worker.py`.
- [motion-use](https://github.com/leeguooooo/motion-use): used to make the intro video.
- [image-use](https://github.com/leeguooooo/image-use): generated the README illustration.
- [chrome-use](https://github.com/leeguooooo/chrome-use): browser automation used during development and verification.
