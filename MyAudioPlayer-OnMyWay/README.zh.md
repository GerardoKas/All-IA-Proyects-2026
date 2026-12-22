# MyAudioPlayer

基于 Python 的桌面音频播放器，采用深色界面。单个 `.py` 文件（约 1400 行）包含所有功能：播放、持久化列表、歌词、YouTube 视频和文件详情。

## 功能特性

- **完整播放**：播放/暂停/停止/上一个/下一个，歌曲之间自动切换
- **进度条**，显示当前/总时长和**音量控制**
- **拖放**文件或文件夹到窗口中
- **格式**：`.mp3`、`.wav`、`.ogg`、`.flac`、`.m4a`
- **持久化列表**：在会话之间自动保存（`~` 中的 JSON）
- **键盘快捷键**：空格（暂停）、↑/↓（音量 ±5）、PgUp/PgDn（上一个/下一个）
- **详情窗口**：包含标题、艺术家、日期、大小和时长的表格；可按列排序，并有按钮将排序应用到主列表
- **歌词窗口**：加载/保存 `.lrc`，在线搜索（4 个来源，带回退）和本地缓存
- **视频窗口**：在 YouTube 中搜索（按标题、艺术家、official、lyrics）
- **上下文菜单**（右键）：删除、在资源管理器中打开、全选
- **缓存**：文件元数据、歌词和窗口几何信息保存在 `~` 中

## 系统要求

- Python 3.8+（已在 3.13 上测试）
- 依赖项：`pygame`、`mutagen`、`tkinterdnd2`

## 安装

```bat
instalar-MyAudioPlayer.bat
```

安装程序：
1. 检测 Python（`py` 或 `python`）；如果不存在，则使用 **winget** 安装它（Python 3.12）
2. 在系统 Python 中安装依赖项（`pip install -r requirements.txt`）

不使用虚拟环境——所有内容都安装在全局 Python 中。

### 手动安装

```bat
pip install -r requirements.txt
```

## 使用方法

```bat
:: 选项 1：批处理（如果存在 .venv 则使用它，否则使用系统 python）
ejecuta.bat

:: 选项 2：直接运行
python audio_player.py

:: 选项 3：可执行文件（需要已安装 Python + 依赖项）
MyAudioPlayer.exe
```

> **关于 `MyAudioPlayer.exe` 的说明**：它是一个单一可执行文件（约 150 KB），内嵌了 Python 代码，并使用系统的 `pythonw.exe` 运行它。如果你修改了 `audio_player.py`，需要重新编译它。

## 项目结构

```
MyAudioPlayer-New-Version/
├── audio_player.py              # 完整应用（全部在一个文件中）
├── MyAudioPlayer.exe            # 内嵌代码的单一可执行文件
├── requirements.txt             # 依赖项
├── ejecutar.bat                 # 启动器（python 或 .venv）
├── instalar-MyAudioPlayer.bat   # Python + 依赖项安装程序
├── icono_videor.ico             # 应用程序图标
├── build_exe.spec               # PyInstaller spec（构建替代方案）
└── README.md
```

## 配置文件（位于 `~` 中）

| 文件 | 内容 |
|---|---|
| `.audio_player_playlist.json` | 列表、当前歌曲、音量、暂停位置 |
| `.audio_player_lyrics_cache.json` | 在线找到的歌词（最大约 4 MB） |
| `.audio_player_metadata_cache.json` | 文件的元数据和时长 |
| `.audio_player_geometry.json` | 窗口的大小/位置 |
| `.audio_player_details_order.json` | 详情表格的顺序 |

## 故障排除

- **没有声音**：检查是否已安装 `pygame`，以及文件是否损坏
- **没有时长/元数据**：安装 `mutagen`（`pip install mutagen`）
- **拖放不工作**：安装 `tkinterdnd2`
- **exe 无法打开**：需要 PATH 中有 Python —— 运行 `instalar-MyAudioPlayer.bat`
