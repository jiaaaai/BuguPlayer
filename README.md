# 布谷播放器 BuguPlayer

**[下载最新版 · Windows x64](https://github.com/jiaaaai/BuguPlayer/releases/latest)**　·　[使用说明](docs/使用说明.txt)

适用于 Windows x64 的七键乐谱播放器。可以用本地笛声练习、试听和改谱，也可以在游戏中跟着下落式或七行谱提示手动演奏。

> [!WARNING]
> **游戏内自动演奏的原理与风险**
>
> 自动演奏会先检查前台窗口标题是否匹配，再通过 Windows 的 `SendInput` 接口，按曲谱节奏模拟按下和松开琴键。这一过程不读写游戏进程内存，不向游戏进程注入代码，也不修改游戏文件。
>
> 我自己一直在用这个功能，目前没有被封号。但这只是我的个人经历。**部分游戏禁止自动按键，仍有封号风险。请先确认游戏规则，谨慎使用。**

- **练习与播放**　支持从任意位置起播、调速、调整音量和自定义键位。自动模式按曲谱时间演奏。
- **曲谱编辑**　在七行谱上添加、移动音符或调整时长，支持撤销和重做。
- **导入与导出**　支持 TXT、MIDI 和布谷小调公开竖笛谱链接。可导出 TXT 和布谷 JSON。
- **界面语言**　简体中文和 English。

## 开始使用

便携版需要 Microsoft Edge WebView2 运行时。完整解压 Windows x64 压缩包，保留同目录的 `_internal` 和 `source`，运行 `BuguPlayer.exe`。播放器直接读取 `source` 里的 122 首曲谱，默认使用本地笛声。

便携版会请求管理员权限，请仅运行来源可信的副本。按键设置、快捷键和备份方法见[使用说明与 English Quick Start](docs/使用说明.txt)。

## 从源码运行

使用 Windows x64、Python 3.13 x64（含 Tcl/Tk）和 WebView2。在项目根目录打开 PowerShell，执行以下命令。

```powershell
python -m venv env
.\env\Scripts\python.exe -m pip install -r requirements.txt
.\env\Scripts\python.exe -B app/main.py
```

源码运行时沿用当前进程权限，直接读取和编辑 `app/source/`。该目录下的 TXT 曲谱和 `.song-details.json` 会纳入 Git 并随便携版分发，提交或打包前请核对内容及分发授权。个人偏好、布局和回收站已加入 Git 忽略列表。

## 测试与构建

```powershell
.\env\Scripts\python.exe -B -m unittest discover -v
.\build.ps1
```

构建脚本会准备虚拟环境、安装依赖并生成 `dist/BuguPlayer/`、Windows x64 便携版 ZIP 及其 SHA-256 校验文件。请将 ZIP 解压到构建目录以外使用，避免重建时影响个人数据。

第三方组件声明见 [NOTICE.txt](NOTICE.txt) 和 [Lucide 许可](app/ui/LICENSE)。

