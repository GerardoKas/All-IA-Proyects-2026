# Python Drum

带图形界面的鼓机（drum machine）音序器。包含 `sounds/` 中的合成音效、音频效果和模式保存。

![Python Drum](screenshot.png)

## 功能特性

- 音序器网格，带有底鼓、军鼓、踩镲、镲片、嗵鼓、rimshot、沙锤和 cowbell 的打击垫
- 使用 `pygame` 实时播放
- `audio_effects.py` 中的音频效果
- 使用 `generate_sounds.py` 生成 WAV 声音
- 在 `pattern_session.json` 中保存/加载模式

## 系统要求

- Python 3.8+
- `pygame` 和 `numpy`（见 `requirements.txt`）

## 安装

```bat
instalar-dependencias.bat
```

如果 `sounds/` 文件夹不存在，用以下命令重新生成：

```bat
python generate_sounds.py
```

## 使用方法

- 可执行文件：`PythonDrum.exe`
- 脚本：`python python_drum.py`

应用程序需要 `sounds/` 文件夹与可执行文件/脚本放在一起。

## 文件

| 文件 | 描述 |
|---|---|
| `python_drum.py` | 主音序器应用程序 |
| `audio_effects.py` | 音频效果 |
| `generate_sounds.py` | 生成 `sounds/` 中的 WAV 文件 |
| `sounds/` | WAV 音频采样 |
| `PythonDrum.exe` | 启动器可执行文件 |
| `App.ico` | 应用程序图标 |
