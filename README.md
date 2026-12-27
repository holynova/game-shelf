# 游匣 Gamefolio

Windows 本地游戏管理器。选择安装目录后，通过封面启动游戏，查看小黑盒评分或 Steam 好评率。空间分析可定位占用大的目录并查找未安装游戏的分卷包。网页使用示例库，桌面版首次启动时请添加自己的游戏目录。

Gamefolio is a Windows game library. Add folders, launch games from their covers, look up ratings, and locate large installations or archived downloads. The interactive web preview uses sample data.

![游匣示例游戏库 / Interactive gallery](./assets/screenshot.png)

[下载轻量版 / Online · 16.7 MiB](https://github.com/holynova/game-shelf/releases/download/v1.0.4/Gamefolio-1.0.4-Windows-x64-Online-Setup.exe) · [完整离线包 / Offline · 299.2 MiB](https://github.com/holynova/game-shelf/releases/download/v1.0.4/Gamefolio-1.0.4-Windows-x64-Setup.exe) · [在线体验 / Cloudflare Demo](https://game-shelf.xiaosang.cc/) · [GitHub Repo](https://github.com/holynova/game-shelf)

<img src="./assets/qr.png" width="150" alt="扫码打开在线示例库">

## 使用 / Run locally

Windows 10 1903 及以上、Windows 11 的 Intel/AMD 64 位电脑可运行离线安装版。双击 `Gamefolio-版本-Windows-x64-Setup.exe`，完成后在开始菜单打开「游匣 Gamefolio」。安装包自带 Python 和微软 WebView2 离线安装器，已有 WebView2 时会跳过安装。需要系统的 .NET Framework 4.8 或更高版本。旧版用户沿用本机游戏库。联网更新评分时会查询相应游戏名。Web analytics run on the public demo only.

轻量安装包的文件名以 `-Online-Setup.exe` 结尾，同样自带 Python。已有受支持版本的 WebView2 时可离线安装，缺少或版本过旧时会通过微软引导程序联网补装。在无法联网且缺少 WebView2 的电脑上，请使用完整离线包。

### 桌面版游戏库更新 / Library refresh · v1.0.4

启动时先显示上次保存的游戏库，后台扫描期间可以搜索、收藏和启动游戏。首次添加目录时需要等扫描找到游戏。旧版已有缓存的用户升级后会在首次打开时后台更新一次。

- 距上次全库扫描满 6 小时后，下次启动时自动刷新。一直开着窗口不会定时重扫。
- 如果上次有目录离线，保留该目录的游戏。6 小时内再次启动只重试离线目录。
- 新装游戏后，点「目录管理 → 重新扫描」即可立即更新。关闭目录管理窗口后扫描会继续。

「目录管理」中可查看扫描进度，包括当前目录、已访问的文件夹、候选 EXE 和已识别的游戏数。扫描完成后，封面会在后台逐张补齐，列表上方会显示剩余数量。游匣会结合目录名、启动程序名和 Unity 安装信息核对 Steam 条目，也会读取可识别的 PlayStation 游戏包图标。自动匹配仍有遗漏时，可以在游戏详情中点「更换封面」，自选图片优先显示。

Gamefolio opens your saved library first. You can search, favorite and launch games while it scans in the background. The first launch after upgrading from v1.0.3 refreshes the library. After that, a full refresh runs at startup when the previous scan is at least six hours old. Earlier launches retry only offline folders, keeping their cached games visible. To find a new installation immediately, choose **目录管理 → 重新扫描**. You can close the dialog while the scan runs.

### 从源码构建 / Build from source

从源码开发时需要 Windows x64、Python 3.12 和 Node.js。构建离线安装包另需 Inno Setup 6.7.4，把 ISCC.exe 加入 PATH 或通过 `-Compiler` 指定路径。

```powershell
py -3.12 -m venv .venv
.venv/Scripts/python.exe -m pip install -r requirements-desktop.txt
.venv/Scripts/python.exe -m unittest discover -s tests
.venv/Scripts/python.exe scripts/package_desktop.py --ui-only --public
.venv/Scripts/python.exe tests/smoke_background.py
./scripts/build_installer.ps1
./scripts/build_installer.ps1 -Online
npm ci
npm run dev
```

## 发布 / Deploy

从主分支本地构建并手动部署到 Cloudflare Workers。

```sh
npm run deploy:check
npm run deploy
```
