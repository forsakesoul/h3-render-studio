property studioURL : "https://h3-render-studio.vercel.app"

on localized(en, zh)
    if user locale of (system info) starts with "zh" then return zh
    return en
end localized

on runner()
    return "/bin/zsh " & quoted form of POSIX path of (path to resource "runtime.zsh")
end runner

on ready()
    set commandLine to my runner()
    set missing to do shell script commandLine & " check"
    if missing is "" then return true
    set installLabel to my localized("Install requirements", "安装所需组件")
    set cancelLabel to my localized("Cancel", "取消")
    display dialog (my localized("Missing or incompatible: ", "缺少组件或版本不兼容：") & missing & return & my localized("Download these components from conda-forge into your user account? Setup opens a browser page with live progress and may take several minutes. Keep the app open.", "从 conda-forge 下载这些组件并安装到当前用户目录？安装进度会在浏览器中显示，可能需要几分钟，请保持应用打开。")) buttons {cancelLabel, installLabel} default button installLabel cancel button cancelLabel
    try
        with timeout of 3600 seconds
            do shell script commandLine & " install"
        end timeout
    on error
        activate
        display alert (my localized("Setup could not finish", "组件安装未完成")) message (my localized("Check your network and disk space, then reopen the launcher to retry. For details, open ~/Library/Logs/H3 Studio/setup.log in Finder.", "请检查网络和磁盘空间，再重新打开启动器重试。可在访达查看 ~/Library/Logs/H3 Studio/setup.log。"))
        return false
    end try
    activate
    return true
end ready

on run
    if not my ready() then return
    set sampleLabel to my localized("Create sample shot", "创建样例镜头")
    set openLabel to my localized("Open studio", "打开工作台")
    set cancelLabel to my localized("Cancel", "取消")
    set choice to button returned of (display dialog (my localized("Ready. Open the studio, or create a two-second sample in the Work workspace first.", "准备就绪。你可以直接打开工作台，也可以先在「工作中」创建一个两秒样例镜头。")) buttons {cancelLabel, sampleLabel, openLabel} default button openLabel cancel button cancelLabel)
    if choice is sampleLabel then do shell script (my runner()) & " demo"
    do shell script "/usr/bin/open " & quoted form of studioURL
end run

on open location requestedURL
    set prefix to "h3studio://launch/"
    if requestedURL does not start with prefix or length of requestedURL is not (length of prefix) + 32 then return
    set nonce to text ((length of prefix) + 1) thru -1 of requestedURL
    repeat with c in characters of nonce
        considering case
            if "0123456789abcdef" does not contain (c as text) then return
        end considering
    end repeat
    if not my ready() then return
    do shell script (my runner()) & " launch " & quoted form of nonce & " </dev/null >/dev/null 2>&1 &"
end open location
