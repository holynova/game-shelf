# 游匣 Gamefolio

Windows 本地游戏管理器。选择安装目录后，通过封面启动游戏，查看小黑盒评分或 Steam 好评率。空间分析可定位占用大的目录并查找未安装游戏的分卷包。网页使用示例库，桌面版首次启动时请添加自己的游戏目录。

Gamefolio is a Windows game library. Add folders, launch games from their covers, look up ratings, and locate large installations or archived downloads. The interactive web preview uses sample data.

![游匣示例游戏库 / Interactive gallery](./assets/screenshot.png)

[下载 Windows x64 / Download](https://github.com/holynova/game-shelf/releases/latest) · [在线体验 / Cloudflare Demo](https://game-shelf.xiaosang.cc/) · [GitHub Repo](https://github.com/holynova/game-shelf)

<img src="./assets/qr.png" width="150" alt="扫码打开在线示例库">

## 使用 / Run locally

Windows 10 1903 及以上、Windows 11 的 Intel/AMD 64 位电脑可运行离线安装版。双击 `Gamefolio-版本-Windows-x64-Setup.exe`，完成后在开始菜单打开「游匣 Gamefolio」。安装包自带 Python 和微软 WebView2 离线安装器，已有 WebView2 时会跳过安装。需要系统的 .NET Framework 4.8 或更高版本。旧版用户沿用本机游戏库。联网更新评分时会查询相应游戏名。Web analytics run on the public demo only.

扫描后，尚无封面的游戏会在后台补图。游匣会去掉目录名末尾的版本号，结合启动程序名和 Unity 安装信息核对 Steam 条目，再下载游戏库封面。对于能识别的 PlayStation 安装目录，游匣会读取包内的游戏图标。自动匹配仍有遗漏时，可在游戏详情中点「更换封面」选择本地图片，自选图片优先显示。

从源码开发时需要 Windows x64、Python 3.12 和 Node.js。构建离线安装包另需 Inno Setup 6.7.4，把 ISCC.exe 加入 PATH 或通过 `-Compiler` 指定路径。

```powershell
py -3.12 -m venv .venv
.venv/Scripts/python.exe -m pip install -r requirements-desktop.txt
.venv/Scripts/python.exe -m unittest discover -s tests
./scripts/build_installer.ps1
npm ci
npm run dev
```

## 发布 / Deploy

从主分支本地构建并手动部署到 Cloudflare Workers。

```sh
npm run deploy:check
npm run deploy
```
