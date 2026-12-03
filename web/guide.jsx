import {language, t} from './i18n';
import React from 'react';
import {LanguagePicker} from './language';
const repo = 'https://github.com/forsakesoul/h3-render-studio';
function GuideLink({href, children}) {
  return <a href={href} target="_blank" rel="noreferrer">{children}</a>;
}

export default function ConnectionGuide() {
  return <main className="guide-page"><header className="guide-header"><a href="#">{t('工作室')}</a><LanguagePicker/></header><h1>{t('联机说明')}</h1><div className="connection-guide">
    <p>{t('本机工作台把素材和镜头记录保存在这台 Mac。第一次安装请从下面开始；要用云端 GPU，再配置 Google 账号。')}</p>
    <details open><summary>{t('在 Mac 上安装工作台')}</summary>
      <ol>
        <li>{t('在最新版发布页的 Assets 中下载 Source code (zip)，解压到长期使用的文件夹。下载无需登录。')}<div><GuideLink href="https://github.com/login">{t('登录 GitHub')}</GuideLink> · <GuideLink href={repo}>{t('打开仓库')}</GuideLink> · <GuideLink href={repo + '/releases/latest'}>{t('打开最新版发布页')}</GuideLink></div></li>
        <li>{t('安装 Node.js 22 或更新版本，安装包包含 npm 和 npx。连接器使用')}<code>/usr/bin/python3</code>{t('；如果这台 Mac 缺少开发工具，在终端运行')}<code>xcode-select --install</code>{t('。再运行')}<code>/usr/bin/python3 -m pip install --user Pillow</code>{t('。')}
          <div><GuideLink href="https://nodejs.org/en/download">{t('下载 Node.js')}</GuideLink> · <GuideLink href="https://developer.apple.com/xcode/resources/">{t('Apple 开发工具')}</GuideLink> · <GuideLink href="https://pillow.readthedocs.io/en/stable/installation/basic-installation.html">{t('Pillow 安装说明')}</GuideLink></div></li>
        <li>{t('本机合成 MP4 还需要 ffmpeg 和 ffprobe。已有 Homebrew 可运行')}<code>brew install ffmpeg</code>{t('。首次合成会联网下载 HyperFrames 渲染浏览器。')}<div><GuideLink href="https://brew.sh/">{t('安装 Homebrew')}</GuideLink> · <GuideLink href="https://ffmpeg.org/download.html">{t('下载 FFmpeg')}</GuideLink></div></li>
      </ol>
    </details>
    <details open><summary>{t('连接、退出与关闭服务')}</summary>
      <p>{t('在解压目录双击「安装浏览器启动器.command」。回到本页点击「启动本机工作台」，允许打开 H3 Studio Launcher；Chrome 提示访问本地网络时选择允许。看到「本机已连接」即可保存镜头。当前 macOS 用户需要能写入自己的镜头目录（默认在 ~/Code 下）。')}</p>
      <p>{t('「设置 → 返回入口」只断开当前标签页。「设置 → 关闭本机服务」会断开这台 Mac 的所有工作台连接。正在保存、传输或渲染时，请等操作完成再关闭。')}</p>
      <p>{t('连接超时可先双击「打开工作台.command」查看终端提示。移动项目或更新旧启动器后，请在新目录重新安装启动器；旧连接器仍在运行时，请先退出旧进程。')}</p>
    </details>
    <details open><summary>{t('制作第一条 MP4')}</summary>
      <p>{t('首次使用时工作区为空。网页版可直接预览界面；保存镜头、生成和导出 MP4 需要连接这台 Mac。')}</p>
      <ol>
        <li>{t('先试做样片：在终端进入解压后的工作台文件夹，运行')} <code>/usr/bin/python3 demo.py</code>{t('。这会在「工作中」创建一个两秒镜头，无需 Google 账号。')}</li>
        <li>{t('回到已连接的工作台，选择「工作中」，打开「模板库 → 套用产品短片」，选择「本地样例 · Local demo」，点击「套用模板」。')}</li>
        <li>{t('输入片头标题，可选填字幕。点击「生成 MP4」，等成片出现在预览里，再点「导出 → 下载 MP4」。')}</li>
      </ol>
      <p>{t('使用自己的图片：按下方说明配置 Drive 和 Colab，在「工作外」新建镜头，选择 PNG 首帧、填写运动提示词并保存。提交到 Drive，在 Colab 渲染并同步结果后，留在「工作外」，用同一模板导出这个镜头。')}</p>
    </details>
    <details><summary>{t('Google Drive 与 Colab · 云端渲染')}</summary>
      <ol>
        <li>{t('使用能读写任务队列和结果目录的 Google 账号。运行笔记本的账号还需能读取模型权重、执行笔记本，并有可用的 GPU 配额。本机保存和本机合成无需 Google 账号。')}<div><GuideLink href="https://accounts.google.com/">{t('登录 Google')}</GuideLink> · <GuideLink href="https://drive.google.com/drive/my-drive">{t('打开 Drive')}</GuideLink> · <GuideLink href="https://colab.research.google.com/">{t('打开 Colab')}</GuideLink></div></li>
        <li>{t('首次配置时，由有权限的 Google Cloud 项目成员启用 Drive API 并创建 OAuth 客户端。用能访问队列的账号授权 Drive 读写范围，将 OAuth 凭据存入 macOS 钥匙串。将仓库中的')}<code>config.example.json</code>{t('复制为')}<code>~/.config/colab-h3/config.json</code>{t('，填写自己的缓存文件夹和笔记本地址。笔记本侧的凭据放入自己的 Colab Secrets。')}<div><GuideLink href="https://console.cloud.google.com/apis/library/drive.googleapis.com">{t('启用 Drive API')}</GuideLink> · <GuideLink href="https://console.cloud.google.com/apis/credentials">{t('管理 OAuth 凭据')}</GuideLink> · <GuideLink href={repo + (language === 'en' ? '#drive-and-colab-first-time-setup' : '/blob/main/使用说明.md#drive-与-colab-首次配置')}>{t('钥匙串与配置步骤')}</GuideLink></div></li>
        <li>{t('在「工作外」保存镜头并点击「提交到 Drive」，提示词、图片和工作流会上传到队列。点「连接 Colab」，在自己的 GPU 笔记本完成模型准备并运行给出的执行单元，完成后点「同步结果」。关闭本机服务后，已启动的云端任务继续运行；用完 GPU 请在 Colab 的「管理会话」中释放。')}<div><GuideLink href="https://gist.github.com/forsakesoul/5b6d38a8fd1d281e547c6d1976ce23ac">{t('准备笔记本')}</GuideLink> · <GuideLink href="https://huggingface.co/MiniMaxAI/MiniMax-H3">{t('H3 模型与下载说明')}</GuideLink></div></li>
      </ol>
    </details>
    <details><summary>{t('Azure Speech · 为讲解片重新配音')}</summary>
      <p>{t('Nakama 示例已附定稿旁白。重新配音时，使用有权访问 Azure Speech 资源的账号，在本机设置资源区域和密钥；调用语音合成可能产生费用。')}</p>
      <GuideLink href="https://portal.azure.com/">{t('登录 Azure 门户')}</GuideLink> · <GuideLink href={repo + (language === 'en' ? '/tree/main/examples/intro-en' : '/tree/main/examples/nakama-project-context')}>{t('配音配置与重建示例')}</GuideLink>
    </details>
  </div></main>;
}
