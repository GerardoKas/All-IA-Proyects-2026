# Py-Lector-Hexadecimal

带图形界面的十六进制查看器。该项目包含同一工具的三种版本：

| 文件 | 语言 | 说明 |
|---|---|---|
| `hexviewer.py` | Python + Tkinter | 原始版本，支持拖放 |
| `VisorHexadecimal.exe` | C# / WinForms | 使用 `csc.exe` 编译（.NET Framework 4） |
| `VisorHexadecimalC.exe` | C / Win32 API | 使用 `gcc` + `windres` 编译 |
| `HexViewer.cs` | C# | .NET exe 的源代码 |
| `hexviewer.c` + `hexviewer.rc` | C | C exe 的源代码 |
| `icono-lector-hexaxedecimal.ico` | — | 两个 exe 使用的图标 |

## 功能

- 打开文件（Ctrl+O、按钮、Python 版本中的拖放，或将其作为参数传入）
- 以十六进制粘贴数据
- 带偏移量的 hex + ASCII 视图，列数可配置（8–32）
- 以 hex 或 ASCII 复制所选内容，复制光标处的字节（Ctrl+C）
- 以十六进制（`0x…`）或十进制"跳转到偏移量"
- 滚动时分页加载（通过流式传输支持大文件）
- 带进度、大小和选区的状态栏

## 环境要求

- **Python**：Python 3.8+ 及 Tkinter（包含在 python.org 官方安装程序中）
- **C# 版本**：.NET Framework 4 的 `csc.exe`（`C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe`）
- **C 版本**：`gcc` 和 `windres`（MinGW，例如 Strawberry Perl 或 MSYS2/MinGW-w64）

## 安装依赖项

在 Windows 上运行：

```
dependencies-installer.bat
```

或手动运行：

```
pip install -r requirements.txt
```

## 使用

### Python 版本

```
python hexviewer.py [archivo]
```

### 可执行文件

```
VisorHexadecimal.exe [archivo]
VisorHexadecimalC.exe [archivo]
```

## 编译可执行文件

### C# (csc.exe)

```
C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe /nologo /target:winexe /platform:anycpu /out:VisorHexadecimal.exe /win32icon:icono-lector-hexaxedecimal.ico /r:System.Windows.Forms.dll /r:System.Drawing.dll HexViewer.cs
```

### C (gcc + windres)

```
windres -i hexviewer.rc -o hexviewer_res.o -O coff
gcc -O2 -o VisorHexadecimalC.exe hexviewer.c hexviewer_res.o -mwindows -luser32 -lgdi32 -lcomdlg32
```

## 已知限制

- C 版本没有拖放功能（需要 OLE `IDropTarget`），且仅限约 2 GB 的文件。
- C# 版本使用流式处理，没有实际大小限制。
