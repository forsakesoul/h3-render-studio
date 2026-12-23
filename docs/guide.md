# H3 Studio guide

English | [简体中文](guide.zh-CN.md) · [Back to the README](../README.md)

## Starting and everyday use

Install Node.js (with npm), then double-click `Open Studio.command` on this Mac. It starts the local connector on the loopback address and opens the workbench it serves. Double-click `Install Launcher.command` in the repository root once to register a macOS launcher. After that, even with the connector stopped, you can click "Launch local studio" on the hosted page and allow H3 Studio Launcher to open when Chrome asks. The hosted page starts the connector in the background and opens the workbench in the tab you clicked from. On the first connection, allow Chrome to access the local network. After updating an old launcher or moving the project, run the installer again; if an old connector is still running, press Ctrl+C in its terminal first. Access to the GitHub repository is what gets you the source, Vercel project permissions are for managing deployments, and browser launch depends on what is installed on this Mac. The start script builds the React page. You can also run `npm ci && npm run build` in the `web` folder and open `dist/index.html` to preview an empty workbench. Open "Settings → Stop local service" and confirm to release the local port; every tab then loses its connection. If something is saving, syncing or rendering, wait for it to finish and retry. "Return to start" only disconnects the current tab.

Choose English or 简体中文 on the start page, in Settings or in the connection guide. The studio initially follows the browser language. For setup links and account permissions, open the [connection guide](https://h3-render-studio.vercel.app/#guide).

### Running from source

The local workbench runs on macOS. Download **Source code (zip)** under **Assets** on the [latest release page](https://github.com/forsakesoul/h3-render-studio/releases/latest).

- Python 3 with [Pillow](https://github.com/python-pillow/Pillow). The connector starts with `/usr/bin/python3`, so Pillow must be importable by that same interpreter. To verify, run `/usr/bin/python3 -c 'import PIL'`; no output means success. If it fails, run `/usr/bin/python3 -m pip install --user Pillow`. The launcher runs the same check and prints this command before exiting if Pillow is missing.
- Node.js 22 or newer, with npm and npx. The minimum version comes from the `engines.node` field of the HyperFrames 0.8.123 package (`>=22`, see its `package.json`).
- [FFmpeg](https://github.com/FFmpeg/FFmpeg) with `ffmpeg` and `ffprobe` (for example, `brew install ffmpeg`).

> The explainer command (`explainer.py`) and one-click Colab start were added after v0.0.1. Neither the v0.0.1 connector nor its source archive contains them. To use them, run from the [main branch source](https://github.com/forsakesoul/h3-render-studio/archive/refs/heads/main.zip).

### Try the local Product Promo demo

1. From the repository root, create a two-second synthetic shot and open the workbench. The demo uses the local `work` workspace and needs no Drive or Colab setup.

   ```bash
   /usr/bin/python3 demo.py
   ./"Open Studio.command"
   ```

   You can also double-click `Open Studio.command` in Finder. On first run it builds the frontend, starts the connector, and opens the paired workbench in your browser.
2. Switch to `Work work`, open `Template library`, select `Apply Product Promo`, choose `本地样例 · Local demo`, and click `Apply template`.
3. Enter a title and click `Generate MP4`. Once the preview shows the film, choose `Export` → `Download MP4`.

The Drive and Colab queue is used only for the Personal (`github`) workspace. The Work (`work`) workspace supports only local saving and opening folders.

The first film downloads a rendering browser; see [Apply the product-promo template](#apply-the-product-promo-template) for the size, the wait and how to fetch it in advance.

## Saving shots and rendering in the cloud

1. Choose the Work (`work`) or Personal (`github`) workspace, pick a PNG, JPG/JPEG, WebP, GIF or BMP reference image, enter a prompt and save. The workspaces are stored in `~/Code/work/h3-renders` and `~/Code/github/h3-renders`. Each task keeps its own reference frames, parameters, workflow and input package.
2. Click "Submit to Drive" on the task row. This uploads **that task's prompt, images and workflow** to your personal Drive queue. The Work workspace supports only local saving and opening folders. The local connector reads the Drive credentials from the Keychain; Colab keeps using the notebook's own Secrets.
3. Click "Connect to Colab". In your own GPU notebook, run the configuration, Drive connection, model directory, integrity, Drive support and video template definition cells. Choose Restore from Drive to enable the connection. Put the supplied code in a new cell and run it. It only takes tasks from the selected workspace, and each task is first claimed in Drive so two runtimes do not consume it twice. The first run may need to restore about 40 GB of weights from your own Drive.
4. The task page syncs once a minute; you can also choose "Sync results". A finished film is shown as saved only after both the PNG and the MP4 pass the Drive MD5 check. Media does not pass through Vercel. Closing the page does not stop Colab inference that has started. The listener stops after the queue has been idle for two minutes; a dedicated GPU still has to be released under Colab's "Manage sessions".
5. If the runtime is lost, the interface may keep showing the last "running" state. Check your active Colab sessions, the Drive results folder and the claim record before deciding to create a new task; the current version does not spend compute again on its own.

The backend uses [ComfyUI](https://github.com/Comfy-Org/ComfyUI), a [personal fork of the preparation notebook](https://gist.github.com/forsakesoul/5b6d38a8fd1d281e547c6d1976ce23ac) and the [pinned colab-h3 runner](https://github.com/forsakesoul/awesome-skills/blob/1d144ced6b90e0b16e02d6bca6a6412d8ceb9d3e/colab-h3/scripts/render_colab.py). The preparation notebook is based on [lencx's original](https://gist.github.com/lencx/46cc7be77b89ea1d4667b18938b432e3/2558e87a65345ca128f2de5f83656e385b1c975f).

You can set an alias for the work directory in `work-directory.local` next to the connector. Enter only a directory name under `~/Code`; the setting stays on this Mac. The root of the Vercel static site is `web`, and the local connector needs Python 3 and Pillow.

Native inference sizes are 672 × 448 and 736 × 416. When you choose 720p, 1080p or 1440 × 960, Colab upscales the video and cover with FFmpeg's Lanczos filter after native rendering, then archives and syncs the chosen size; widescreen is cropped slightly around the center, and the audio track and frame rate are kept. After updating, reload the cell generated by the workbench in Colab.

## How it works

- The browser workbench is a static page. Its [React](https://github.com/react/react) code in `web/` is bundled with [esbuild](https://github.com/evanw/esbuild).
- The local connector `agent.py` listens on `127.0.0.1:18766`. It reads and writes local workspaces, runs local composition, and proxies Google Drive sync.
- Remote rendering runs on your own Colab GPU notebook. The notebook runs [ComfyUI](https://github.com/Comfy-Org/ComfyUI), and tasks and results sync through a Drive queue.

The frontend uses React, and esbuild outputs static HTML, JS and CSS. The same build is used locally and on Vercel. Shot editing is handled by ShotEditor, sign-in and workspace selection by the app entry, and every local request goes through connector.js. Knowledge base search or Skill change review added later can reuse the workspace and pairing flow, with permission checks still enforced by the connector.

## Drive and Colab first-time setup

This step is needed only for the Drive and Colab features in the Personal (`github`) workspace. Saving or opening tasks locally, and composing a product-promo film on your machine, do not need it.

1. Create the config folder and copy the example: `mkdir -p ~/.config/colab-h3 && cp config.example.json ~/.config/colab-h3/config.json`. Then fill in the fields: `keychain.service` and `keychain.account` name the Keychain item and can be anything you like; `drive_cache_url` is the link to your Drive cache folder (the connector takes its last path segment as the folder ID); `notebook_url` is the link to your Colab notebook.
2. Store the OAuth credentials in the Keychain. The credentials are a JSON object with `client_id`, `client_secret`, and `refresh_token`. To obtain them, create an OAuth client in a Google Cloud project, grant the Drive scope (`drive`), and obtain a refresh token. Enter the JSON interactively so it does not stay in your shell history: `security add-generic-password -U -s '<service>' -a '<account>' -w`, then paste the JSON when prompted. `<service>` and `<account>` must match the values in `config.json`.
3. Verify: start the workbench, open a task in the Personal workspace, and click "Connect to Colab". A "Colab notebook cell" code box means it worked. This step reads the Keychain and accesses the Drive queue folder, so receiving the code confirms that the credentials, folder, and notebook settings are all usable.

### One-click Colab start

Requires running from the main source; not in v0.0.1. When `google-colab-cli` is detected, you can start the H3 worker, follow its log and release the runtime from "Settings → Connect to Colab". The roughly 40 GB of model weights and the ComfyUI dependencies stay in the cloud between Drive and Colab and do not use your bandwidth. Copying the notebook cell by hand is still available, collapsed, as a fallback.

### Explainers (motion-use · Colab CPU)

Requires running from the main source; not in v0.0.1. With a local [motion-use](https://github.com/leeguooooo/motion-use) project there are two ways to render in the cloud:

- **Direct CLI run (recommended, needs `google-colab-cli`)**: run `/usr/bin/python3 explainer.py <project> --run`. The script requests a high-RAM Colab CPU runtime, installs dependencies and renders there, applies linear loudness normalization (no pumping noise on the voice), two-pass encodes to about 5 MB, brings the film, cover, storyboard and verification record back to the Personal task folder, and releases the runtime.
- **Drive queue**: run `/usr/bin/python3 explainer.py <project> --submit` to queue it in the Personal Drive queue, then choose "Connect explainer Colab" in Settings to start with one click (when `google-colab-cli` is detected) or copy the cell into a notebook. When it finishes, choose "Sync results" to preview and download it. Loudness handling and encoding are the same as above.

If narration is missing: `--run` defaults to `--tts auto`, which uses Azure when `AZURE_SPEECH_KEY` is set on this Mac and Kokoro-82M otherwise. In Drive queue mode, run the supplied cell on a high-RAM CPU runtime; it uses Azure when `AZURE_SPEECH_KEY` is in Colab Secrets and Kokoro-82M otherwise. The render scripts are pinned to an awesome-skills commit and checked by SHA-256.

## Apply the product-promo template

To try it for the first time, run the [local demo](#try-the-local-product-promo-demo). The demo only creates one test shot in Work.

In the template library, click "Product Promo", choose a shot whose output has been synced, and click "Apply template ✦" to open the editor. You can change the opening and closing title and optionally add one line of shot caption. The clips and the shot stay as they are, and the original shot file is not changed.
"Generate MP4" composes the MP4 on your machine with the pinned HyperFrames 0.8.123. It needs Node.js 22 or newer (with npx) and FFmpeg (with ffprobe).
The first run prepares the rendering browser on its own: it downloads HyperFrames' headless Chromium into your user cache (usually `~/.cache/hyperframes/`), about 90 MB compressed, which can take more than 30 minutes on a slow connection.
On a slow connection you can run `npx --yes hyperframes@0.8.123 browser ensure` in a terminal first, then return to the workbench to generate. An interrupted download has to start over; it does not resume.
Make sure the launcher can find Node.js, npx, ffmpeg and ffprobe; the page shows installation hints when they are missing.
Rotated shots and shots with non-square pixels are not supported yet. Each successful run adds a separate
`product-promo-…` project under the shot folder, containing editable HTML, a copy of the shot, the MP4 and `promo.json` (title, caption, duration, size). "My films" in the template library lists these projects; a project without `promo.json` is shown as "Legacy film". The browser can play or download the same film directly.

### Add narration and subtitles to a product explainer

The template's "shot caption" shows one sentence over the whole shot. For a narrated walkthrough, finish the line-by-line narration, subtitles and command layout in the explainer project first. The workbench picks material from synced shots, and an explainer laid out on its own can also be delivered directly. H3-generated illustrations can be used as shot material; lay out small terminal text again on the final canvas and check it at the actual playback width.

- Time each sentence to the actual narration, and generate both the on-screen subtitles and an editable SRT from the same timeline. After exporting, turn off the player's subtitles to check the text is still visible, and check for overlap in the scene with the longest command and the densest explanation.
- The template adds a 1.5-second opening before the shot and a 1-second ending after it. Burned-in subtitles move with the picture. When delivering a separate SRT for the whole film, add 1.5 seconds to every start and end time, then check the first and last sentences. The opening and ending lengths follow the template version in use.
- Record the final MP4, its SRT and the project version in the same batch. To reuse a brand voice, record the language, speech service and voice name; keep service keys in your own credential configuration.

The [Nakama team example](../examples/nakama-project-context/README.md) (Chinese) contains a rebuildable five-scene explainer, the final narration, the subtitle timeline and the acceptance commands for the film.

## Privacy and security

Video preview, video inspection and MP4 export all run on your Mac. The actions below send content off your Mac, and only the Personal (`github`) workspace can submit or start Colab:

- **"Submit to Drive" on an H3 shot**: uploads that task's PNG reference frames, prompt and workflow to your Google Drive queue. No MP4.
- **"Submit to Drive" on an explainer, or `explainer.py --submit`**: uploads the whole project package to the Drive queue, which may include audio and video (`out`, `review`, `node_modules`, `.git` and hidden files are skipped; limit 20 MiB).
- **`explainer.py --run`**: sends the project package straight to Colab, with the same skipped directories and 20 MiB limit as above; if narration is missing and `AZURE_SPEECH_KEY` is set on this Mac, the key is sent too.
- **One-click Colab start**: sends the runner scripts and a short-lived Drive access token to the Colab runtime, never the refresh token or client secret; for explainers it also sends `AZURE_SPEECH_KEY` if the connector's environment has it.

Also:

- When the connector calls HyperFrames, telemetry and update checks are disabled (`HYPERFRAMES_NO_TELEMETRY=1`, `DO_NOT_TRACK=1`, `HYPERFRAMES_NO_UPDATE_CHECK=1`).
- Drive credentials are read from the Keychain by the local connector and are never written to the repo.

## Development and testing

```bash
cd web && npm ci && npm run build       # build the frontend into web/dist/
cd .. && python3 -m unittest test_workspaces test_promo
```

## License

The project's own code is licensed under Apache-2.0; see [LICENSE](../LICENSE). Third-party components and external services are listed in [THIRD_PARTY_NOTICES.md](../THIRD_PARTY_NOTICES.md). The promo template is adapted from the product-promo of HeyGen HyperFrames and OpenMotion; see [NOTICE.md](../templates/product-promo/NOTICE.md) for sources and changes.
