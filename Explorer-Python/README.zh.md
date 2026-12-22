# Windows Explorer Clone (Python)

*Windows Explorer* 风格的文件资源管理器，使用 Python 和 **PyQt6** 编写：标签页、文件夹树、缩略图视图、详细列表、完整的文件操作，以及所有方向上的**完整拖放**。

> 注意：首次启动时它可能会**从 Internet 下载图标**并将其保存在本地。

## 功能

### 导航
- **文件夹树**（左侧面板），支持完整的拖放
- **文件视图**（右侧面板），支持多种模式
- **Breadcrumb navigation**，用于快速导航
- 按钮：**后退**、**前进**、**向上**、**主页**。
- 双击：进入文件夹 / 使用系统默认应用打开文件。

### 多重视图
- **ThumbnailView**：缩略图视图，支持完整的拖放
- **FileTreeWidget**：详细列表视图，支持可排序的列
- **TreeWidget**：可展开的文件夹树
- **快速切换**：在列表视图和缩略图之间切换

### 标签页
- **新建标签页**：`Ctrl+T`
- **关闭标签页**：`Ctrl+W`
- 每个标签页保持自己独立的导航
- 支持多个同时显示的视图

### 文件操作
- **复制** `Ctrl+C`，**剪切** `Ctrl+X`，**粘贴** `Ctrl+V`
- **删除** `Del`
- **重命名** `F2`，带改进的对话框
- **属性**，来自原生 Windows 上下文菜单
- **自动冲突处理**，使用 `get_next_available_filename()`

### 完整拖放
- **从/到 TreeWidget**：将文件拖到文件夹树
- **从/到 ThumbnailView**：在缩略图视图中完整拖放
- **从/到 FileTreeWidget**：在列表视图中拖放
- **到 BreadcrumbWidget**：将文件拖到 breadcrumb
- **外部拖放**：从 Windows Explorer 拖动文件
- **内部拖放**：在应用程序内的文件夹之间拖动
- **多选支持**：拖动多个文件
- **智能修饰键**：Ctrl 复制，不加修饰键则移动
- **视觉高亮**：拖放操作期间的反馈
- **冲突处理**：自动重命名重复文件

### 高级 UI
- **原生 Windows 上下文菜单**（完整的右键菜单）
- **背景上下文菜单**，用于空白区域，具有完整选项
- **按列排序**（名称、大小、类型、修改日期）
- **原生 Windows 图标**，使用 Shell API
- **图片缩略图**，使用 Windows Thumbnail API
- **紧凑视图**，优化以最大化利用空间
- **视觉反馈**，在所有操作期间

## 要求

- **推荐 Python 3.10+**（应在 3.8+ 上可用，但 3.10+ 可避免常见的依赖问题）。
- **PyQt6**，用于现代且原生的图形界面。
- 项目使用的（非标准）依赖项：
  - `PyQt6`（图形界面）
  - `PyQt6-sip`（PyQt6 支持）
  - `pillow`（图标加载和缩放）

## 安装（Windows）

创建并激活虚拟环境：

```bash
py -m venv .venv
.\.venv\Scripts\activate
```

安装依赖：

```bash
python -m pip install -U pip
python -m pip install PyQt6 PyQt6-sip pillow
```

## 运行

```bash
python file_explorer_pyqt6.py
```

## 首次启动（图标）

应用会尝试下载图标，并将其保存在 `file_explorer_pyqt6.py` 旁边的 `icons/` 文件夹中。

- 如果该文件夹**不存在**，请手动创建它：
  - 在 `file_explorer_pyqt6.py` 旁边创建 `icons/`
- 如果你的电脑没有 Internet，图标可能无法下载，将使用回退方案。

## 使用拖放

### 所有方向上的拖放

#### 从缩略图视图 (ThumbnailView)
1. 在缩略图视图中选择文件
2. 拖到文件夹树中的任意文件夹
3. 拖到 breadcrumb 以导航到该文件夹
4. 拖到同一视图中的另一个文件夹
5. 拖到应用程序外，以复制到桌面/Explorer

#### 从列表视图 (FileTreeWidget)
1. 在详细列表视图中选择文件
2. 拖到文件夹树中的文件夹
3. 拖到 breadcrumb
4. 拖到同一视图中的其他文件夹
5. 拖到缩略图视图以切换文件夹

#### 从文件夹树 (TreeWidget)
1. 将文件夹从树中拖到其他视图
2. 将文件从其他视图拖到树中以移动它们
3. 将文件从 Windows Explorer 拖到树中

#### 到 Breadcrumb (BreadcrumbWidget)
1. 将文件从任意视图拖到 breadcrumb
2. 文件将被移动到 breadcrumb 中选定的文件夹
3. 支持从 Windows Explorer 拖入

### 键盘修饰键
- **无修饰键**：移动文件（默认）
- **Ctrl + 拖动**：复制文件
- **Shift + 拖动**：移动文件（显式）

### 拖放高级技巧
- **多选**：拖动前使用 Ctrl+单击或 Shift+单击
- **整个文件夹**：拖动整个文件夹即可
- **自动冲突**：`get_next_available_filename()` 重命名重复文件
- **Visual feedback**：拖动操作期间高亮
- **Cross-application**：在此应用与 Windows Explorer 之间拖动
- **取消拖放**：在有效区域外释放以取消操作

## 上下文菜单

### 文件上下文菜单（原生 Windows）
- **与 shell32.dll 完全集成**：文件和文件夹的原生 Windows 菜单
- **标准操作**：打开、复制、剪切、粘贴、删除、重命名
- **属性**：访问原生 Windows 属性对话框
- **第三方应用程序**：杀毒软件、压缩工具等的菜单
- **在所有部件中可用**：ThumbnailView、FileTreeWidget、TreeWidget

### 背景上下文菜单 (Background)
- **New Folder**：通过名称对话框创建新文件夹
- **Paste**：从系统剪贴板粘贴文件
- **Refresh**：刷新当前视图
- **Properties**：当前目录的属性
- **Personalize**：访问 Windows 个性化设置
- **New**：包含额外创建选项的子菜单
- **在空白区域可用**：在没有文件的区域右键单击

### 技术实现
- **shell32.dll**：与 Windows Shell API 直接集成
- **ctypes**：对原生 Windows 函数的调用
- **COM Interfaces**：IContextMenu、IShellFolder
- **稳健的错误处理**：原生菜单失败时的自动回退
- **跨平台**：在 Windows 及其他操作系统上可用

## 键盘快捷键

| 快捷键 | 功能 |
|------|---------|
| Ctrl+T | 新建标签页 |
| Ctrl+W | 关闭标签页 |
| Ctrl+C | 复制 |
| Ctrl+X | 剪切 |
| Ctrl+V | 粘贴 |
| Ctrl+A | 全选 |
| Del | 删除 |
| F2 | 重命名 |
| F5 | 刷新 |
| Backspace | 上一级文件夹 |
| Alt+<- | 后退 |
| Alt+-> | 前进 |

## 架构与组件

### 主要类
- **DragDropMixin**：用于所有部件 DND 功能的共享 mixin
- **ThumbnailView**：带完整 DND 的缩略图视图
- **FileTreeWidget**：带可排序列的详细列表视图
- **TreeWidget**：带 DND 的可展开文件夹树
- **BreadcrumbWidget**：带 drop 支持的面包屑导航
- **IconProvider**：原生 Windows 图标提供程序
- **FileExplorerWindow**：主窗口和协调器

### DND 功能
- **get_next_available_filename()**：自动处理名称冲突
- **dragEnterEvent/dragMoveEvent/dropEvent**：完整的 DND 事件
- **mousePressEvent/mouseMoveEvent**：拖放开始检测
- **start_drag()**：拖动操作的初始化
- **智能修饰键**：Ctrl 复制，不加修饰键则移动

### 与 Windows 集成
- **Windows Shell API**：原生图标和完整的上下文菜单
- **IShellItemImageFactory**：图片缩略图
- **COM Interfaces**：IContextMenu、IShellFolder、IShellItemImageFactory
- **shell32.dll**：原生上下文菜单的直接集成
- **ctypes**：对原生 Windows 函数的调用
- **背景上下文菜单**：针对空白区域的特定实现
- **Recycle Bin API**：与 Windows 回收站集成
- **跨平台**：在 Windows 及其他操作系统上可用

## 项目结构

```
.
|-- file_explorer_pyqt6.py    # 主应用程序 (PyQt6) - 2500+ 行
|-- requirements.txt
|-- README.md
|-- readme.html
`-- icons/                   # 自动下载的图标
```

## Troubleshooting

### 下载图标时出错（timeout / SSL / 无 Internet）
- UI 应继续正常工作；如果你想避免它，请在联网状态下运行，或在 `icons/` 文件夹中保留之前下载的图标。

### 错误：`ModuleNotFoundError: PyQt6`
- 安装 PyQt6：

```bash
python -m pip install PyQt6 PyQt6-sip
```

### 在 Linux 上：PyQt6 问题
- 确保已安装系统依赖：

```bash
# Ubuntu/Debian
sudo apt-get install python3-pyqt6 python3-pyqt6.qtwidgets

# 或者从 pip 安装
pip install PyQt6
```

## 许可证

MIT.
