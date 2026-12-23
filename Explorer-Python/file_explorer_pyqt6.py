#!/usr/bin/env python3
"""
Windows Explorer Clone - PyQt6 Version
File explorer with native drag and drop support using PyQt6
"""

import sys
import os
import logging
import platform
import ctypes
from ctypes import wintypes
import struct
import uuid
from pathlib import Path
import shutil
import time

APP_DIR = os.environ.get("APP_DIR") or os.path.dirname(os.path.abspath(__file__))
logging.basicConfig(
    filename=os.path.join(APP_DIR, "explorer.log"),
    filemode="w",
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
)
logging.info("Aplicacion iniciada")

import atexit as _atexit_app
import sys as _sys_app

_APP_STATE = {"fatal": False}


def _excepthook_app(exc_type, exc, tb):
    _APP_STATE["fatal"] = True
    logging.error("Error fatal no controlado", exc_info=(exc_type, exc, tb))


_sys_app.excepthook = _excepthook_app


def _log_shutdown_app():
    modo = "error fatal" if _APP_STATE["fatal"] else "cierre normal"
    logging.info(f"Aplicacion cerrada: {modo}")


_atexit_app.register(_log_shutdown_app)

# Using Windows API for recycle bin
RECYCLE_BIN_AVAILABLE = True
RECYCLE_BIN_METHOD = "windows_api"
print("Using Windows API for recycle bin")

# Try to implement Windows API for recycle bin and undo operations
if platform.system() == "Windows":
        try:
            # Windows Shell API for recycle bin
            class SHFILEOPSTRUCT(ctypes.Structure):
                _fields_ = [
                    ("hwnd", wintypes.HWND),
                    ("wFunc", wintypes.UINT),
                    ("pFrom", wintypes.LPCWSTR),
                    ("pTo", wintypes.LPCWSTR),
                    ("fFlags", wintypes.UINT),
                    ("fAnyOperationsAborted", wintypes.BOOL),
                    ("hNameMappings", wintypes.LPVOID),
                    ("lpszProgressTitle", wintypes.LPCWSTR)
                ]
            
            # Windows API for undo operations
            class UNDOTYPE(ctypes.Structure):
                _fields_ = [
                    ("type", wintypes.DWORD),
                    ("description", wintypes.LPWSTR)
                ]
            
            # Constants
            FO_DELETE = 0x0003
            FO_COPY = 0x0002
            FO_MOVE = 0x0001
            FOF_ALLOWUNDO = 0x0040
            FOF_NOCONFIRMATION = 0x0010
            FOF_SILENT = 0x0004
            FOF_NOCONFIRMMKDIR = 0x0200

            # Drive type constants
            DRIVE_UNKNOWN = 0
            DRIVE_NO_ROOT_DIR = 1
            DRIVE_REMOVABLE = 2
            DRIVE_FIXED = 3
            DRIVE_REMOTE = 4
            DRIVE_CDROM = 5
            DRIVE_RAMDISK = 6

            def get_windows_drives():
                """Get all available drives using Windows API"""
                drives = []
                
                try:
                    import ctypes
                    from ctypes import wintypes
                    
                    # Define Windows API functions
                    kernel32 = ctypes.windll.kernel32
                    
                    # Get logical drive strings
                    buffer_size = 256
                    buffer = ctypes.create_unicode_buffer(buffer_size)
                    print(f"Calling GetLogicalDriveStringsW with buffer_size={buffer_size}")
                    result = kernel32.GetLogicalDriveStringsW(buffer_size, buffer)
                    print(f"GetLogicalDriveStringsW result: {result}")
                    print(f"Buffer content: '{buffer.value}'")
                    
                    if result > 0:
                        # The buffer contains null-terminated strings, ending with double null
                        drives_list = []
                        i = 0
                        while i < buffer_size:
                            drive = ''
                            while i < buffer_size and buffer[i] != '\x00':
                                drive += buffer[i]
                                i += 1
                            if drive:
                                drives_list.append(drive)
                            else:
                                break
                            i += 1  # skip the null terminator
                        print(f"Drive strings found: {drives_list}")
                        
                        for drive in drives_list:
                            print(f"Processing drive: {drive}")
                            drive_type = kernel32.GetDriveTypeW(drive)
                            drive_name = get_drive_name(drive)
                            print(f"  Type: {drive_type}, Name: {drive_name}")
                            
                            drive_info = {
                                'letter': drive,
                                'path': drive,
                                'type': drive_type,
                                'name': drive_name
                            }
                            drives.append(drive_info)
                    else:
                        print(f"GetLogicalDriveStringsW returned 0 or negative: {result}")
                        
                except (OSError, WindowsError, RuntimeError) as e:
                    print(f"Error getting Windows drives: {e}")
                    import traceback
                    traceback.print_exc()
                    
                    print("Falling back to basic drive detection...")
                    # Fallback to basic drives
                    import string
                    for letter in string.ascii_uppercase:
                        drive_path = f"{letter}:\\"
                        if os.path.exists(drive_path):
                            print(f"Found drive via fallback: {drive_path}")
                            drives.append({
                                'letter': drive_path,
                                'path': drive_path,
                                'type': DRIVE_FIXED,
                                'name': f"Local Disk ({letter}:)"
                            })
                
                print(f"Total drives found: {len(drives)}")
                return drives
                
            def get_drive_name(drive_path):
                """Get the volume name of a drive"""
                try:
                    import ctypes
                    from ctypes import wintypes
                    
                    kernel32 = ctypes.windll.kernel32
                    
                    # Get volume information
                    volume_name_buffer = ctypes.create_unicode_buffer(256)
                    file_system_buffer = ctypes.create_unicode_buffer(256)
                    
                    result = kernel32.GetVolumeInformationW(
                        drive_path,
                        volume_name_buffer,
                        256,
                        None,
                        None,
                        None,
                        file_system_buffer,
                        256
                    )
                    
                    if result and volume_name_buffer.value:
                        return volume_name_buffer.value
                    else:
                        # Fallback to "Local Disk (X:)" format
                        drive_letter = os.path.splitdrive(drive_path)[0]
                        return f"Local Disk ({drive_letter})"
                        
                except Exception as e:
                    print(f"Error getting drive name for {drive_path}: {e}")
                    # Fallback
                    drive_letter = os.path.splitdrive(drive_path)[0]
                    return f"Local Disk ({drive_letter})"

            def send_file_to_recycle_bin(file_path):
                """Send file/folder to Windows recycle bin using native API"""
                if not os.path.exists(file_path):
                    return False
                
                # Convert to absolute path and double-null terminate
                abs_path = os.path.abspath(file_path)
                if not abs_path.endswith('\0'):
                    abs_path += '\0\0'  # Double null termination required
                
                shfileop = SHFILEOPSTRUCT()
                shfileop.hwnd = 0
                shfileop.wFunc = FO_DELETE
                shfileop.pFrom = abs_path
                shfileop.pTo = None
                shfileop.fFlags = FOF_ALLOWUNDO | FOF_NOCONFIRMATION | FOF_SILENT
                shfileop.fAnyOperationsAborted = False
                shfileop.hNameMappings = None
                shfileop.lpszProgressTitle = None
                
                result = shell32.SHFileOperationW(ctypes.byref(shfileop))
                return result == 0  # 0 = success
            
            def copy_files_windows(source_files, target_dir):
                """Copy files using Windows API with progress dialog"""
                if not source_files or not target_dir:
                    return False
                
                # Build source files string (double-null terminated)
                source_paths = '\0'.join([os.path.abspath(f) for f in source_files])
                source_paths += '\0\0'  # Double null termination
                
                # Target directory (double-null terminated)
                target_path = os.path.abspath(target_dir)
                if not target_path.endswith('\0'):
                    target_path += '\0\0'
                
                shfileop = SHFILEOPSTRUCT()
                shfileop.hwnd = 0
                shfileop.wFunc = 0x0002  # FO_COPY
                shfileop.pFrom = source_paths
                shfileop.pTo = target_path
                shfileop.fFlags = FOF_NOCONFIRMATION | FOF_NOCONFIRMMKDIR
                shfileop.fAnyOperationsAborted = False
                shfileop.hNameMappings = None
                shfileop.lpszProgressTitle = "Copiando archivos..."
                
                result = shell32.SHFileOperationW(ctypes.byref(shfileop))
                success = result == 0 and not shfileop.fAnyOperationsAborted
                
                if success:
                    # Refresh widgets after successful copy
                    _refresh_all_widgets(target_dir)
                
                return success
            
            def move_files_windows(source_files, target_dir):
                """Move files using Windows API with progress dialog"""
                if not source_files or not target_dir:
                    return False
                
                # Build source files string (double-null terminated)
                source_paths = '\0'.join([os.path.abspath(f) for f in source_files])
                source_paths += '\0\0'  # Double null termination
                
                # Target directory (double-null terminated)
                target_path = os.path.abspath(target_dir)
                if not target_path.endswith('\0'):
                    target_path += '\0\0'
                
                shfileop = SHFILEOPSTRUCT()
                shfileop.hwnd = 0
                shfileop.wFunc = 0x0001  # FO_MOVE
                shfileop.pFrom = source_paths
                shfileop.pTo = target_path
                shfileop.fFlags = FOF_NOCONFIRMATION | FOF_NOCONFIRMMKDIR
                shfileop.fAnyOperationsAborted = False
                shfileop.hNameMappings = None
                shfileop.lpszProgressTitle = "Moviendo archivos..."
                
                result = shell32.SHFileOperationW(ctypes.byref(shfileop))
                success = result == 0 and not shfileop.fAnyOperationsAborted
                
                if success:
                    # Refresh widgets after successful move
                    _refresh_all_widgets(target_dir)
                
                return success
            
            def can_undo():
                """Check if there's an undo operation available using Windows API"""
                try:
                    # Use Windows Shell API to check for undo availability
                    shell32 = ctypes.windll.shell32
                    
                    # Try to check if there's something to undo by attempting to get undo info
                    # Windows Shell maintains an internal undo stack for file operations
                    
                    # For now, we'll check if we can perform an undo operation
                    # In a full implementation, this would query IFileOperation or similar
                    
                    # Check if we can send WM_UNDO message to the shell
                    return True  # Simplified - would check actual Windows undo state
                except Exception as e:
                    print(f"Error checking undo availability: {e}")
                    return False
            
            def get_undo_description():
                """Get description of the last undoable operation"""
                try:
                    # This would query Windows Shell for the last operation description
                    # For now, we'll return a generic description based on recent operations
                    return "Deshacer última operación"
                except Exception as e:
                    print(f"Error getting undo description: {e}")
                    return "Deshacer"
            
            def undo_last_operation():
                """Undo the last file operation using Windows API"""
                try:
                    # Use Windows Shell API to perform undo
                    # We'll try multiple approaches to make undo work
                    
                    # Approach 1: Try using Windows Shell's undo functionality
                    try:
                        shell32 = ctypes.windll.shell32
                        
                        # Try to send undo command to the shell
                        # This is a simplified approach - in reality would use IFileOperation
                        
                        # Get the desktop window and send WM_UNDO message
                        user32 = ctypes.windll.user32
                        WM_UNDO = 0x0304
                        
                        # Find the desktop window
                        hwnd = user32.GetDesktopWindow()
                        if hwnd:
                            user32.SendMessageW(hwnd, WM_UNDO, 0, 0)
                            return True
                            
                    except Exception as e1:
                        print(f"Windows API undo failed: {e1}")
                    
                    # Approach 2: Try keyboard shortcut with pyautogui
                    try:
                        import pyautogui
                        import time
                        
                        # Send Ctrl+Z to trigger undo
                        pyautogui.hotkey('ctrl', 'z')
                        time.sleep(0.2)  # Wait for operation to complete
                        
                        return True
                    except ImportError:
                        print("pyautogui not available for undo operation")
                    except Exception as e2:
                        print(f"Keyboard undo failed: {e2}")
                    
                    # Approach 3: Try using Windows API to send keys
                    try:
                        # Send Ctrl+Z using Windows API
                        user32 = ctypes.windll.user32
                        
                        # Key codes
                        VK_CONTROL = 0x11
                        VK_Z = 0x5A
                        
                        # Press Ctrl
                        user32.keybd_event(VK_CONTROL, 0, 0, 0)
                        # Press Z
                        user32.keybd_event(VK_Z, 0, 0, 0)
                        # Release Z
                        user32.keybd_event(VK_Z, 0, 2, 0)
                        # Release Ctrl
                        user32.keybd_event(VK_CONTROL, 0, 2, 0)
                        
                        return True
                    except Exception as e3:
                        print(f"Windows API keyboard undo failed: {e3}")
                    
                    return False
                        
                except Exception as e:
                    print(f"Error performing undo: {e}")
                    return False
            
            RECYCLE_BIN_AVAILABLE = True
            RECYCLE_BIN_METHOD = "windows_api"
            print("Windows recycle bin API available")
            
        except Exception as e:
            print(f"Windows API not available: {e}")
            RECYCLE_BIN_AVAILABLE = False

# Global operation tracking for undo/redo
last_operation = {
    'type': None,  # 'copy', 'move', 'delete'
    'files': [],  # Original file paths before operation
    'source': '',  # Source directory
    'target': '',  # Target directory
    'timestamp': 0
}

# Global functions for undo/redo operations
def track_file_operation(operation_type, files, source='', target=''):
    """Track file operations for undo functionality"""
    global last_operation
    last_operation = {
        'type': operation_type,
        'files': files.copy() if files else [],
        'source': source,
        'target': target,
        'timestamp': time.time()
    }
    print(f"Tracked operation: {operation_type} - {len(files)} files")

def can_undo_operation():
    """Check if there's an undo operation available using Windows API"""
    global last_operation
    
    print(f"Checking undo availability...")
    print(f"Last operation type: {last_operation['type']}")
    print(f"Last operation files count: {len(last_operation['files'])}")
    print(f"Last operation timestamp: {last_operation['timestamp']}")
    
    if not last_operation['type'] or not last_operation['files']:
        print("No operation type or files to undo")
        return False
    
    # Check if the operation is recent enough (within 5 minutes)
    if time.time() - last_operation['timestamp'] > 300:
        print("Operation too old (>5 minutes)")
        return False
    
    # Check with Windows API if undo is available
    if platform.system() == "Windows" and RECYCLE_BIN_AVAILABLE:
        try:
            import ctypes
            from ctypes import wintypes
            
            # Get the main window handle
            app = QApplication.instance()
            if app and hasattr(app, 'main_window'):
                main_window = app.main_window
                hwnd = int(main_window.winId())
                
                # Check if undo is available using EM_CANUNDO message
                EM_CANUNDO = 0x00C6
                can_undo = ctypes.windll.user32.SendMessageW(hwnd, EM_CANUNDO, 0, 0)
                
                if can_undo:
                    print("Windows API confirms undo is available")
                    return True
                else:
                    print("Windows API reports no undo available")
                    # Still return True if we have a recent tracked operation
                    # as fallback for operations not tracked by Windows
                    return True
            else:
                print("No main window available for Windows API check")
                return True  # Fallback to tracked operation
                
        except Exception as e:
            print(f"Windows API undo check failed: {e}")
            return True  # Fallback to tracked operation
    
    # For non-Windows systems, rely on tracked operations
    print("Undo operation available (tracked)")
    return True

def get_undo_operation_description():
    """Get description of the last undoable operation"""
    global last_operation
    
    if not last_operation['type']:
        return "Deshacer"
    
    operation_type = last_operation['type']
    file_count = len(last_operation['files'])
    
    if operation_type == 'copy':
        if file_count == 1:
            filename = os.path.basename(last_operation['files'][0]) if last_operation['files'] else "archivo"
            return f"Deshacer copiar {filename}"
        else:
            return f"Deshacer copiar {file_count} elementos"
    elif operation_type == 'move':
        if file_count == 1:
            filename = os.path.basename(last_operation['files'][0]) if last_operation['files'] else "archivo"
            return f"Deshacer mover {filename}"
        else:
            return f"Deshacer mover {file_count} elementos"
    elif operation_type == 'delete':
        if file_count == 1:
            filename = os.path.basename(last_operation['files'][0]) if last_operation['files'] else "archivo"
            return f"Deshacer eliminar {filename}"
        else:
            return f"Deshacer eliminar {file_count} elementos"
    else:
        return "Deshacer operación"

def undo_last_file_operation():
    """Undo the last file operation using Windows Shell API"""
    global last_operation
    
    if not can_undo_operation():
        return False
    
    try:
        print("🔄 === WINDOWS SHELL API UNDO START === 🔄")
        
        if platform.system() != "Windows":
            print("  ✗ Windows Shell API undo only available on Windows")
            return False
        
        # Try Windows Shell API approach first
        try:
            import ctypes
            from ctypes import wintypes
            
            # Define COM interfaces and constants
            CLSID_FileOperation = "{947aab5f-0a5c-4c13-b4df-bfb1f3cfe2fc}"
            IID_IFileOperation = "{947aab5f-0a5c-4c13-b4df-bfb1f3cfe2fc}"
            
            # Initialize COM
            ole32 = ctypes.windll.ole32
            hr = ole32.CoInitializeEx(None, 0x2)  # COINIT_APARTMENTTHREADED
            if hr != 0 and hr != 1:  # S_OK or S_FALSE are acceptable
                print(f"  ✗ COM initialization failed: {hr}")
                return False
            
            try:
                # Create IFileOperation instance
                file_operation = ctypes.POINTER(ctypes.c_int)()
                hr = ole32.CoCreateInstance(
                    ctypes.GUID(*[int(x, 16) for x in CLSID_FileOperation.replace('{', '').replace('}', '').split('-')]),
                    None,
                    1,  # CLSCTX_INPROC_SERVER
                    ctypes.GUID(*[int(x, 16) for x in IID_IFileOperation.replace('{', '').replace('}', '').split('-')]),
                    ctypes.byref(file_operation)
                )
                
                if hr != 0:
                    print(f"  ✗ Failed to create IFileOperation: {hr}")
                    return False
                
                try:
                    # Call Undo method
                    print("  🔄 Calling Windows Shell API Undo...")
                    hr = file_operation.Undo()
                    
                    if hr == 0:  # S_OK
                        print("  ✓ Windows Shell API undo successful")
                        
                        # Clear the tracked operation after successful undo
                        last_operation = {
                            'type': None,
                            'files': [],
                            'source': '',
                            'target': '',
                            'timestamp': 0
                        }
                        
                        # Refresh the interface
                        try:
                            app = QApplication.instance()
                            if app and hasattr(app, 'main_window'):
                                main_window = app.main_window
                                if hasattr(main_window, 'refresh_all_controls'):
                                    main_window.refresh_all_controls()
                        except Exception as e:
                            print(f"  ⚠ Error refreshing controls: {e}")
                        
                        print("🔄 === WINDOWS SHELL API UNDO SUCCESS === 🔄")
                        return True
                    else:
                        print(f"  ⚠ Windows Shell API undo returned: {hr}")
                        
                        # Fall back to manual undo if Shell API fails
                        print("  🔄 Falling back to manual undo...")
                        return _manual_undo_fallback()
                        
                finally:
                    # Release COM object
                    if file_operation:
                        ole32.CoTaskMemFree(file_operation)
                        
            finally:
                # Uninitialize COM
                ole32.CoUninitialize()
                
        except Exception as e:
            print(f"  ✗ Windows Shell API error: {e}")
            print("  🔄 Falling back to manual undo...")
            return _manual_undo_fallback()
            
    except Exception as e:
        print(f"✗ Critical error in undo operation: {e}")
        import traceback
        print(f"Traceback: {traceback.format_exc()}")
        return False

def _manual_undo_fallback():
    """Manual fallback undo when Windows Shell API fails"""
    global last_operation
    
    try:
        print("🔄 === MANUAL UNDO FALLBACK START === 🔄")
        
        operation_type = last_operation['type']
        files = last_operation['files']
        source = last_operation['source']
        target = last_operation['target']
        
        print(f"Undo operation type: {operation_type}")
        print(f"Files to undo: {len(files)}")
        print(f"Source: {source}")
        print(f"Target: {target}")
        
        success_count = 0
        error_count = 0
        
        if operation_type == 'move':
            # Move files back from target to source
            print("Undoing move operation...")
            for i, file_path in enumerate(files):
                try:
                    filename = os.path.basename(file_path)
                    is_original_dir = os.path.isdir(file_path) if os.path.exists(file_path) else False
                    
                    print(f"  Processing item {i+1}: {filename}")
                    print(f"    Original path: {file_path}")
                    print(f"    Is original directory: {is_original_dir}")
                    
                    # For move operations, the file_path is the original location
                    # We need to find where it was moved to (in target directory)
                    if target:
                        # Look for the file/folder in target directory (including subdirectories)
                        target_file_path = None
                        for root, dirs, filenames in os.walk(target):
                            # First check if it's a directory
                            if filename in dirs:
                                found_path = os.path.join(root, filename)
                                if os.path.isdir(found_path):
                                    target_file_path = found_path
                                    break
                            # Then check if it's a file
                            elif filename in filenames:
                                found_path = os.path.join(root, filename)
                                if os.path.isfile(found_path):
                                    target_file_path = found_path
                                    break
                        
                        if target_file_path and os.path.exists(target_file_path):
                            # Move back to original location
                            undo_target_path = file_path  # This is the original path
                            
                            # Handle name conflicts if original location already has a file
                            final_undo_path = undo_target_path
                            counter = 1
                            while os.path.exists(final_undo_path):
                                name, ext = os.path.splitext(undo_target_path)
                                final_undo_path = f"{name} (undo {counter}){ext}"
                                counter += 1
                            
                            print(f"  🔄 Moving back: {target_file_path} → {final_undo_path}")
                            shutil.move(target_file_path, final_undo_path)
                            success_count += 1
                        else:
                            print(f"  ✗ File not found in target: {filename}")
                            error_count += 1
                    else:
                        print(f"  ✗ No target directory specified")
                        error_count += 1
                        
                except Exception as e:
                    print(f"  ✗ Error undoing move for {file_path}: {e}")
                    error_count += 1
        
        elif operation_type == 'copy':
            # Delete copied files from target
            print("Undoing copy operation...")
            for i, file_path in enumerate(files):
                try:
                    filename = os.path.basename(file_path)
                    
                    if target:
                        # Look for the file/folder in target directory
                        target_file_path = None
                        for root, dirs, filenames in os.walk(target):
                            # First check if it's a directory
                            if filename in dirs:
                                found_path = os.path.join(root, filename)
                                if os.path.isdir(found_path):
                                    target_file_path = found_path
                                    break
                            # Then check if it's a file
                            elif filename in filenames:
                                found_path = os.path.join(root, filename)
                                if os.path.isfile(found_path):
                                    target_file_path = found_path
                                    break
                        
                        if target_file_path and os.path.exists(target_file_path):
                            print(f"  🗑️ Deleting copied file: {target_file_path}")
                            if os.path.isdir(target_file_path):
                                shutil.rmtree(target_file_path)
                            else:
                                os.remove(target_file_path)
                            success_count += 1
                        else:
                            print(f"  ✗ Copied file not found: {filename}")
                            error_count += 1
                    else:
                        print(f"  ✗ No target directory specified")
                        error_count += 1
                        
                except Exception as e:
                    print(f"  ✗ Error undoing copy for {file_path}: {e}")
                    error_count += 1
        
        # Clear the tracked operation after undo
        last_operation = {
            'type': None,
            'files': [],
            'source': '',
            'target': '',
            'timestamp': 0
        }
        
        print(f"🔄 === MANUAL UNDO SUMMARY === 🔄")
        print(f"Successful operations: {success_count}")
        print(f"Failed operations: {error_count}")
        
        # Refresh the interface
        try:
            app = QApplication.instance()
            if app and hasattr(app, 'main_window'):
                main_window = app.main_window
                if hasattr(main_window, 'refresh_all_controls'):
                    main_window.refresh_all_controls()
        except Exception as e:
            print(f"Error refreshing controls: {e}")
        
        return success_count > 0
        
    except Exception as e:
        print(f"✗ Critical error in manual undo: {e}")
        import traceback
        print(f"Traceback: {traceback.format_exc()}")
        return False

from PyQt6.QtWidgets import (
    QApplication, QFileDialog, QGridLayout, QInputDialog, QLabel, QMenu, QMessageBox, QScrollArea, QSplitter, QTabWidget, QTreeWidget, QTreeWidgetItem, QListWidget, QListWidgetItem,
    QSplitter, QTabWidget, QToolBar, QStatusBar, QMenuBar, QMenu, QLabel, QLineEdit, QPushButton, QComboBox, QFrame, QScrollArea,
    QMessageBox, QDialog, QFormLayout, QDialogButtonBox, QProgressBar, QInputDialog, QHeaderView, QWidget, QVBoxLayout, QHBoxLayout, QMainWindow,
    QRubberBand, QTreeWidgetItemIterator, QStyle, QToolTip
)
from PyQt6.QtCore import (
    Qt, QDir, QFileInfo, QMimeData, QUrl, QPoint, QSize, pyqtSignal,
    QThread, pyqtSlot, QTimer, QRect, QSettings, QDataStream, QIODevice, QByteArray
)
from PyQt6.QtGui import (
    QPainter, QPen, QBrush, QColor, QAction, QDrag, QPixmap, QCursor, QIcon, QImage
)

# Validate PIL availability
try:
    from PIL import Image
    PIL_AVAILABLE = True
except ImportError:
    PIL_AVAILABLE = False
    Image = None
    print("WARNING: PIL (Pillow) not available - using Qt fallbacks for image processing")

try:
    from PIL import ImageTk
except ImportError:
    ImageTk = None

# Windows-specific imports
IS_WINDOWS = platform.system() == "Windows"

if IS_WINDOWS:
    import ctypes
    from ctypes import wintypes
    
    # Windows API functions
    shell32 = ctypes.WinDLL("shell32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)
    ole32 = ctypes.OleDLL("ole32", use_last_error=True)
    
    # Constants
    SHGFI_ICON = 0x000000100
    SHGFI_SMALLICON = 0x000000001
    SHGFI_LARGEICON = 0x000000000
    SHGFI_USEFILEATTRIBUTES = 0x000000010
    
    FILE_ATTRIBUTE_DIRECTORY = 0x00000010
    FILE_ATTRIBUTE_NORMAL = 0x00000080
    
    # Additional constants from Tkinter version
    BI_RGB = 0
    DIB_RGB_COLORS = 0
    DI_NORMAL = 0x0003

    # Windows thumbnail flags
    SIIGBF_RESIZETOFIT = 0x0000
    SIIGBF_BIGGERSIZEOK = 0x0001
    SIIGBF_MEMORYONLY = 0x0002
    SIIGBF_ICONONLY = 0x0004
    SIIGBF_THUMBNAILONLY = 0x0008
    SIIGBF_INCACHEONLY = 0x0010

    # COM / HRESULT constants
    S_OK = 0
    S_FALSE = 1
    RPC_E_CHANGED_MODE = -2147417850
    
    # Function signatures for icon conversion
    user32.GetDC.argtypes = [wintypes.HWND]
    user32.GetDC.restype = wintypes.HDC
    
    user32.ReleaseDC.argtypes = [wintypes.HWND, wintypes.HDC]
    user32.ReleaseDC.restype = ctypes.c_int
    
    user32.DrawIconEx.argtypes = [
        wintypes.HDC, ctypes.c_int, ctypes.c_int, wintypes.HICON,
        ctypes.c_int, ctypes.c_int, wintypes.UINT, wintypes.HBRUSH, wintypes.UINT
    ]
    user32.DrawIconEx.restype = wintypes.BOOL
    
    gdi32.CreateCompatibleBitmap.argtypes = [wintypes.HDC, ctypes.c_int, ctypes.c_int]
    gdi32.CreateCompatibleBitmap.restype = wintypes.HBITMAP
    
    gdi32.CreateCompatibleDC.argtypes = [wintypes.HDC]
    gdi32.CreateCompatibleDC.restype = wintypes.HDC
    
    gdi32.SelectObject.argtypes = [wintypes.HDC, wintypes.HGDIOBJ]
    gdi32.SelectObject.restype = wintypes.HGDIOBJ
    
    gdi32.DeleteDC.argtypes = [wintypes.HDC]
    gdi32.DeleteDC.restype = wintypes.BOOL
    
    gdi32.DeleteObject.argtypes = [wintypes.HGDIOBJ]
    gdi32.DeleteObject.restype = wintypes.BOOL
    
    # Define BITMAPINFO structures if not available
    class BITMAPINFOHEADER(ctypes.Structure):
        _fields_ = [
            ("biSize", wintypes.DWORD),
            ("biWidth", wintypes.LONG),
            ("biHeight", wintypes.LONG),
            ("biPlanes", wintypes.WORD),
            ("biBitCount", wintypes.WORD),
            ("biCompression", wintypes.DWORD),
            ("biSizeImage", wintypes.DWORD),
            ("biXPelsPerMeter", wintypes.LONG),
            ("biYPelsPerMeter", wintypes.LONG),
            ("biClrUsed", wintypes.DWORD),
            ("biClrImportant", wintypes.DWORD),
        ]
    
    class BITMAPINFO(ctypes.Structure):
        _fields_ = [
            ("bmiHeader", BITMAPINFOHEADER),
            ("bmiColors", wintypes.DWORD * 1)  # Placeholder
        ]
    
    class ICONINFO(ctypes.Structure):
        _fields_ = [
            ("fIcon", wintypes.BOOL),
            ("xHotspot", wintypes.DWORD),
            ("yHotspot", wintypes.DWORD),
            ("hbmMask", wintypes.HBITMAP),
            ("hbmColor", wintypes.HBITMAP),
        ]

    class BITMAP(ctypes.Structure):
        _fields_ = [
            ("bmType", wintypes.LONG),
            ("bmWidth", wintypes.LONG),
            ("bmHeight", wintypes.LONG),
            ("bmWidthBytes", wintypes.LONG),
            ("bmPlanes", wintypes.WORD),
            ("bmBitsPixel", wintypes.WORD),
            ("bmBits", ctypes.c_void_p),
        ]

    class SIZE(ctypes.Structure):
        _fields_ = [
            ("cx", ctypes.c_long),
            ("cy", ctypes.c_long),
        ]

    class GUID(ctypes.Structure):
        _fields_ = [
            ("Data1", wintypes.DWORD),
            ("Data2", wintypes.WORD),
            ("Data3", wintypes.WORD),
            ("Data4", ctypes.c_ubyte * 8),
        ]

        @classmethod
        def from_string(cls, guid_str):
            parsed = uuid.UUID(guid_str)
            value = cls()
            data = parsed.bytes_le
            value.Data1 = int.from_bytes(data[0:4], "little")
            value.Data2 = int.from_bytes(data[4:6], "little")
            value.Data3 = int.from_bytes(data[6:8], "little")
            for index, byte in enumerate(data[8:16]):
                value.Data4[index] = byte
            return value

    class IShellItemImageFactoryVtbl(ctypes.Structure):
        _fields_ = [
            ("QueryInterface", ctypes.c_void_p),
            ("AddRef", ctypes.c_void_p),
            ("Release", ctypes.c_void_p),
            ("GetImage", ctypes.c_void_p),
        ]

    class IShellItemImageFactory(ctypes.Structure):
        _fields_ = [
            ("lpVtbl", ctypes.POINTER(IShellItemImageFactoryVtbl)),
        ]

    IID_IShellItemImageFactory = GUID.from_string("bcc18b79-ba16-442f-80c4-8a59c30c463b")
    
    gdi32.CreateDIBSection.argtypes = [
        wintypes.HDC, ctypes.POINTER(BITMAPINFO), wintypes.UINT,
        ctypes.POINTER(ctypes.c_void_p), ctypes.c_void_p, wintypes.DWORD
    ]
    gdi32.CreateDIBSection.restype = wintypes.HBITMAP
    
    user32.GetIconInfo.argtypes = [wintypes.HICON, ctypes.POINTER(ICONINFO)]
    user32.GetIconInfo.restype = wintypes.BOOL
    
    class SHFILEINFOW(ctypes.Structure):
        _fields_ = [
            ("hIcon", wintypes.HICON),
            ("iIcon", ctypes.c_int),
            ("dwAttributes", wintypes.DWORD),
            ("szDisplayName", wintypes.WCHAR * 260),
            ("szTypeName", wintypes.WCHAR * 80),
        ]
    
    # Function signatures
    shell32.SHGetFileInfoW.argtypes = [
        wintypes.LPCWSTR, wintypes.DWORD, ctypes.POINTER(SHFILEINFOW),
        wintypes.UINT, wintypes.DWORD
    ]
    shell32.SHGetFileInfoW.restype = wintypes.DWORD
    
    user32.DestroyIcon.argtypes = [wintypes.HICON]
    user32.DestroyIcon.restype = wintypes.BOOL

    shell32.SHCreateItemFromParsingName.argtypes = [
        wintypes.LPCWSTR, ctypes.c_void_p, ctypes.POINTER(GUID), ctypes.POINTER(ctypes.c_void_p)
    ]
    shell32.SHCreateItemFromParsingName.restype = ctypes.HRESULT

    ole32.CoInitialize.argtypes = [ctypes.c_void_p]
    ole32.CoInitialize.restype = ctypes.HRESULT

    ole32.CoUninitialize.argtypes = []
    ole32.CoUninitialize.restype = None

    gdi32.GetObjectW.argtypes = [wintypes.HGDIOBJ, ctypes.c_int, ctypes.c_void_p]
    gdi32.GetObjectW.restype = ctypes.c_int

    gdi32.GetDIBits.argtypes = [
        wintypes.HDC, wintypes.HBITMAP, wintypes.UINT, wintypes.UINT,
        ctypes.c_void_p, ctypes.POINTER(BITMAPINFO), wintypes.UINT
    ]
    gdi32.GetDIBits.restype = ctypes.c_int

    shell32.SHParseDisplayName.argtypes = [
        wintypes.LPCWSTR, ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p),
        wintypes.DWORD, ctypes.POINTER(wintypes.DWORD)
    ]
    shell32.SHParseDisplayName.restype = ctypes.HRESULT

    shell32.SHBindToParent.argtypes = [
        ctypes.c_void_p, ctypes.POINTER(GUID), ctypes.POINTER(ctypes.c_void_p), ctypes.POINTER(ctypes.c_void_p)
    ]
    shell32.SHBindToParent.restype = ctypes.HRESULT

    user32.CreatePopupMenu.argtypes = []
    user32.CreatePopupMenu.restype = wintypes.HMENU

    user32.DestroyMenu.argtypes = [wintypes.HMENU]
    user32.DestroyMenu.restype = wintypes.BOOL

    user32.TrackPopupMenu.argtypes = [
        wintypes.HMENU, wintypes.UINT, ctypes.c_int, ctypes.c_int,
        ctypes.c_int, wintypes.HWND, ctypes.c_void_p
    ]
    user32.TrackPopupMenu.restype = wintypes.UINT

    user32.SetForegroundWindow.argtypes = [wintypes.HWND]
    user32.SetForegroundWindow.restype = wintypes.BOOL

    ole32.CoTaskMemFree.argtypes = [ctypes.c_void_p]
    ole32.CoTaskMemFree.restype = None

    TPM_RIGHTBUTTON = 0x0002
    TPM_RETURNCMD = 0x0100
    CMF_NORMAL = 0x00000000
    SW_SHOWNORMAL = 1

    class CMINVOKECOMMANDINFO(ctypes.Structure):
        _fields_ = [
            ("cbSize", wintypes.DWORD),
            ("fMask", wintypes.DWORD),
            ("hwnd", wintypes.HWND),
            ("lpVerb", ctypes.c_void_p),
            ("lpParameters", wintypes.LPCSTR),
            ("lpDirectory", wintypes.LPCSTR),
            ("nShow", ctypes.c_int),
            ("dwHotKey", wintypes.DWORD),
            ("hIcon", ctypes.c_void_p),
        ]

    class IShellFolderVtbl(ctypes.Structure):
        _fields_ = [
            ("QueryInterface", ctypes.c_void_p),
            ("AddRef", ctypes.c_void_p),
            ("Release", ctypes.c_void_p),
            ("ParseDisplayName", ctypes.c_void_p),
            ("EnumObjects", ctypes.c_void_p),
            ("BindToObject", ctypes.c_void_p),
            ("BindToStorage", ctypes.c_void_p),
            ("CompareIDs", ctypes.c_void_p),
            ("CreateViewObject", ctypes.c_void_p),
            ("GetAttributesOf", ctypes.c_void_p),
            ("GetUIObjectOf", ctypes.c_void_p),
            ("GetDisplayNameOf", ctypes.c_void_p),
            ("SetNameOf", ctypes.c_void_p),
        ]

    class IShellFolder(ctypes.Structure):
        _fields_ = [
            ("lpVtbl", ctypes.POINTER(IShellFolderVtbl)),
        ]

    class IContextMenuVtbl(ctypes.Structure):
        _fields_ = [
            ("QueryInterface", ctypes.c_void_p),
            ("AddRef", ctypes.c_void_p),
            ("Release", ctypes.c_void_p),
            ("QueryContextMenu", ctypes.c_void_p),
            ("InvokeCommand", ctypes.c_void_p),
            ("GetCommandString", ctypes.c_void_p),
        ]

    class IContextMenu(ctypes.Structure):
        _fields_ = [
            ("lpVtbl", ctypes.POINTER(IContextMenuVtbl)),
        ]

    IID_IShellFolder = GUID.from_string("000214E6-0000-0000-C000-000000000046")
    IID_IContextMenu = GUID.from_string("000214E4-0000-0000-C000-000000000046")


def _release_com_interface(interface_ptr, interface_type):
    """Release a COM interface created through ctypes."""
    if not interface_ptr or not interface_ptr.value:
        return

    try:
        interface = ctypes.cast(interface_ptr, ctypes.POINTER(interface_type))
        if interface and interface.contents and interface.contents.lpVtbl:
            release = ctypes.WINFUNCTYPE(
                ctypes.c_ulong,
                ctypes.c_void_p,
            )(interface.contents.lpVtbl.contents.Release)
            release(ctypes.cast(interface, ctypes.c_void_p))
    except (AttributeError, TypeError, OSError) as e:
        print(f"Warning: Failed to release COM interface: {e}")
    finally:
        # Ensure the interface pointer is cleared
        interface_ptr = None


def show_windows_shell_context_menu(widget, file_paths, global_pos):
    """Show the native Windows shell context menu for one or more items."""
    if not IS_WINDOWS or not file_paths:
        return False

    normalized_paths = []
    for path in file_paths:
        if path and os.path.exists(path):
            normalized_paths.append(os.path.normpath(path))

    if not normalized_paths:
        return False

    parent_dirs = {os.path.dirname(path) for path in normalized_paths}
    if len(parent_dirs) != 1:
        return False

    hwnd = int(widget.window().winId()) if widget and widget.window() else 0
    init_result = ole32.CoInitialize(None)
    should_uninitialize = init_result in (S_OK, S_FALSE)

    if init_result not in (S_OK, S_FALSE, RPC_E_CHANGED_MODE):
        return False

    pidls = []
    parent_folder_ptr = ctypes.c_void_p()
    context_menu_ptr = ctypes.c_void_p()
    hmenu = None

    try:
        for path in normalized_paths:
            pidl = ctypes.c_void_p()
            attributes = wintypes.DWORD(0)
            result = shell32.SHParseDisplayName(
                path,
                None,
                ctypes.byref(pidl),
                0,
                ctypes.byref(attributes),
            )
            if result != S_OK or not pidl.value:
                return False
            pidls.append(pidl)

        child_pidls = []
        result = shell32.SHBindToParent(
            pidls[0],
            ctypes.byref(IID_IShellFolder),
            ctypes.byref(parent_folder_ptr),
            ctypes.byref(ctypes.c_void_p()),
        )

        if result != S_OK or not parent_folder_ptr.value:
            return False

        first_child = ctypes.c_void_p()
        result = shell32.SHBindToParent(
            pidls[0],
            ctypes.byref(IID_IShellFolder),
            ctypes.byref(parent_folder_ptr),
            ctypes.byref(first_child),
        )
        if result != S_OK or not first_child.value:
            return False

        child_pidls.append(first_child.value)

        for pidl in pidls[1:]:
            temp_parent_ptr = ctypes.c_void_p()
            temp_child = ctypes.c_void_p()
            result = shell32.SHBindToParent(
                pidl,
                ctypes.byref(IID_IShellFolder),
                ctypes.byref(temp_parent_ptr),
                ctypes.byref(temp_child),
            )
            if result != S_OK or not temp_child.value:
                _release_com_interface(temp_parent_ptr, IShellFolder)
                return False

            child_pidls.append(temp_child.value)
            _release_com_interface(temp_parent_ptr, IShellFolder)

        apidl = (ctypes.c_void_p * len(child_pidls))(*child_pidls)
        parent_folder = ctypes.cast(parent_folder_ptr, ctypes.POINTER(IShellFolder))

        get_ui_object_of = ctypes.WINFUNCTYPE(
            ctypes.HRESULT,
            ctypes.c_void_p,
            wintypes.HWND,
            wintypes.UINT,
            ctypes.POINTER(ctypes.c_void_p),
            ctypes.POINTER(GUID),
            ctypes.c_void_p,
            ctypes.POINTER(ctypes.c_void_p),
        )(parent_folder.contents.lpVtbl.contents.GetUIObjectOf)

        result = get_ui_object_of(
            ctypes.cast(parent_folder, ctypes.c_void_p),
            hwnd,
            len(child_pidls),
            apidl,
            ctypes.byref(IID_IContextMenu),
            None,
            ctypes.byref(context_menu_ptr),
        )
        if result != S_OK or not context_menu_ptr.value:
            return False

        context_menu = ctypes.cast(context_menu_ptr, ctypes.POINTER(IContextMenu))

        query_context_menu = ctypes.WINFUNCTYPE(
            ctypes.HRESULT,
            ctypes.c_void_p,
            wintypes.HMENU,
            ctypes.c_uint,
            ctypes.c_uint,
            ctypes.c_uint,
            ctypes.c_uint,
        )(context_menu.contents.lpVtbl.contents.QueryContextMenu)

        invoke_command = ctypes.WINFUNCTYPE(
            ctypes.HRESULT,
            ctypes.c_void_p,
            ctypes.POINTER(CMINVOKECOMMANDINFO),
        )(context_menu.contents.lpVtbl.contents.InvokeCommand)

        hmenu = user32.CreatePopupMenu()
        if not hmenu:
            return False

        result = query_context_menu(
            ctypes.cast(context_menu, ctypes.c_void_p),
            hmenu,
            0,
            1,
            0x7FFF,
            CMF_NORMAL,
        )
        if ctypes.c_long(result).value < 0:
            return False

        user32.SetForegroundWindow(hwnd)
        command = user32.TrackPopupMenu(
            hmenu,
            TPM_RETURNCMD | TPM_RIGHTBUTTON,
            global_pos.x(),
            global_pos.y(),
            0,
            hwnd,
            None,
        )

        if command:
            invoke_info = CMINVOKECOMMANDINFO()
            invoke_info.cbSize = ctypes.sizeof(CMINVOKECOMMANDINFO)
            invoke_info.fMask = 0
            invoke_info.hwnd = hwnd
            invoke_info.lpVerb = ctypes.c_void_p(command - 1)
            invoke_info.lpParameters = None
            invoke_info.lpDirectory = None
            invoke_info.nShow = SW_SHOWNORMAL
            invoke_info.dwHotKey = 0
            invoke_info.hIcon = None

            result = invoke_command(
                ctypes.cast(context_menu, ctypes.c_void_p),
                ctypes.byref(invoke_info),
            )
            if ctypes.c_long(result).value < 0:
                return False

            if hasattr(widget, "current_path") and widget.current_path:
                QTimer.singleShot(250, lambda: widget.load_files(widget.current_path))

        return True

    except Exception as e:
        print(f"Error showing native Windows context menu: {e}")
        return False
    finally:
        if hmenu:
            user32.DestroyMenu(hmenu)

        _release_com_interface(context_menu_ptr, IContextMenu)
        _release_com_interface(parent_folder_ptr, IShellFolder)

        for pidl in pidls:
            if pidl and pidl.value:
                ole32.CoTaskMemFree(pidl)

        if should_uninitialize:
            ole32.CoUninitialize()

def show_windows_background_context_menu(widget, directory_path, global_pos):
    """Show a simple Windows-style context menu for empty space (directory background)."""
    if not IS_WINDOWS or not directory_path or not os.path.isdir(directory_path):
        return False

    try:
        import subprocess
        
        menu = QMenu(widget)
        menu.setTitle(f"Background: {os.path.basename(directory_path)}")
        
        # === New submenu ===
        new_action = QAction("New", menu)
        new_submenu = QMenu(menu)
        
        # New Folder
        new_folder_action = QAction("Folder", new_submenu)
        new_folder_action.triggered.connect(lambda: _create_new_folder_background(directory_path, widget))
        new_submenu.addAction(new_folder_action)
        
        new_submenu.addSeparator()
        
        # New Text Document
        new_text_action = QAction("Archivo de Texto", new_submenu)
        new_text_action.triggered.connect(lambda: _create_new_file_background(directory_path, ".txt", widget))
        new_submenu.addAction(new_text_action)
        
        new_action.setMenu(new_submenu)
        menu.addAction(new_action)
        
        menu.addSeparator()
        
        # === Undo (if available) ===
        if can_undo_operation():
            undo_description = get_undo_operation_description()
            undo_action = QAction(f"Deshacer {undo_description}", menu)
            undo_action.triggered.connect(lambda: undo_last_file_operation())
            menu.addAction(undo_action)
            menu.addSeparator()
        
        # === Paste (if clipboard has content) ===
        clipboard = QApplication.clipboard()
        if clipboard.mimeData().hasUrls():
            paste_action = QAction("Paste", menu)
            paste_action.triggered.connect(lambda: _paste_files_background(directory_path, widget))
            menu.addAction(paste_action)
            menu.addSeparator()
        
        # === Common Actions ===
        refresh_action = QAction("Refresh", menu)
        refresh_action.triggered.connect(lambda: _refresh_background(directory_path, widget))
        menu.addAction(refresh_action)
        
        menu.addSeparator()
        
        # === Properties ===
        properties_action = QAction("Properties", menu)
        properties_action.triggered.connect(lambda: _show_properties_background(directory_path))
        menu.addAction(properties_action)
        
        # Show the menu
        menu.exec(global_pos)
        return True

    except Exception as e:
        print(f"Error showing background context menu: {e}")
        return False


def _create_new_file_background(parent_path, extension, widget):
    """Create a new file with specified extension in the specified directory"""
    
    if extension == ".txt":
        default_name = "New Text Document.txt"
    else:
        default_name = f"New File{extension}"
    
    file_name, ok = QInputDialog.getText(widget, "New File", "Enter file name:", text=default_name)
    if ok and file_name.strip():
        file_path = os.path.join(parent_path, file_name.strip())
        try:
            if not os.path.exists(file_path):
                with open(file_path, 'w') as f:
                    if extension == ".txt":
                        f.write("")  # Empty text file
                print(f"Created new file: {file_path}")
                # Refresh the view
                if hasattr(widget, 'load_files'):
                    widget.load_files(parent_path)
                elif hasattr(widget, 'refresh'):
                    widget.refresh()
            else:
                print(f"File already exists: {file_path}")
        except Exception as e:
            print(f"Error creating file: {e}")

def _open_in_explorer(directory_path):
    """Open directory in Windows Explorer"""
    try:
        import subprocess
        subprocess.run(['explorer', directory_path])
    except Exception as e:
        print(f"Error opening Explorer: {e}")

def _open_command_prompt_here(directory_path):
    """Open Command Prompt in the specified directory"""
    try:
        import subprocess
        subprocess.run(['cmd', '/k', 'cd', '/d', directory_path], cwd=directory_path)
    except Exception as e:
        print(f"Error opening Command Prompt: {e}")

def _open_powershell_here(directory_path):
    """Open PowerShell in the specified directory"""
    try:
        import subprocess
        subprocess.run(['powershell', '-NoExit', '-Command', f'Set-Location "{directory_path}"'], cwd=directory_path)
    except Exception as e:
        print(f"Error opening PowerShell: {e}")

def _show_fallback_background_menu(widget, directory_path, global_pos):
    """Fallback PyQt menu if native menu fails"""
    try:
        import subprocess
        
        menu = QMenu(widget)
        menu.setTitle(f"Background: {os.path.basename(directory_path)}")
        
        # Add common background context menu items
        new_folder_action = QAction("New Folder", menu)
        new_folder_action.triggered.connect(lambda: _create_new_folder_background(directory_path, widget))
        menu.addAction(new_folder_action)
        
        menu.addSeparator()
        
        # === Undo (if available) ===
        if can_undo_operation():
            undo_description = get_undo_operation_description()
            undo_action = QAction(f"Deshacer {undo_description}", menu)
            undo_action.triggered.connect(lambda: undo_last_file_operation())
            menu.addAction(undo_action)
            menu.addSeparator()
        
        # Add paste action if clipboard has content
        clipboard = QApplication.clipboard()
        if clipboard.mimeData().hasUrls():
            paste_action = QAction("Paste", menu)
            paste_action.triggered.connect(lambda: _paste_files_background(directory_path, widget))
            menu.addAction(paste_action)
        
        menu.addSeparator()
        
        # Add view options
        refresh_action = QAction("Refresh", menu)
        refresh_action.triggered.connect(lambda: _refresh_background(directory_path, widget))
        menu.addAction(refresh_action)
        
        menu.addSeparator()
        
        # Add properties
        properties_action = QAction("Properties", menu)
        properties_action.triggered.connect(lambda: _show_properties_background(directory_path))
        menu.addAction(properties_action)
        
        # Add separator and more options
        menu.addSeparator()
        
        # Add Windows-specific options
        if IS_WINDOWS:
            personalize_action = QAction("Personalize", menu)
            personalize_action.triggered.connect(lambda: subprocess.run(['rundll32.exe', 'shell32.dll,Control_RunDLL', 'desk.cpl,,3']))
            menu.addAction(personalize_action)
            
            new_action = QAction("New", menu)
            new_submenu = QMenu()
            new_folder_submenu = QAction("Folder", new_submenu)
            new_folder_submenu.triggered.connect(lambda: _create_new_folder_background(directory_path, widget))
            new_submenu.addAction(new_folder_submenu)
            new_action.setMenu(new_submenu)
            menu.addAction(new_action)
        
        # Show the menu
        menu.exec(global_pos)
        return True
        
    except Exception as e:
        print(f"Error in fallback background menu: {e}")
        return False

def _create_new_folder_background(parent_path, widget):
    """Create a new folder in the specified directory"""
    from PyQt6.QtWidgets import QInputDialog
    
    folder_name, ok = QInputDialog.getText(widget, "New Folder", "Enter folder name:")
    if ok and folder_name.strip():
        folder_path = os.path.join(parent_path, folder_name.strip())
        try:
            if not os.path.exists(folder_path):
                os.makedirs(folder_path)
                print(f"Created new folder: {folder_path}")
                # Refresh the view
                if hasattr(widget, 'load_files'):
                    widget.load_files(parent_path)
                elif hasattr(widget, 'refresh'):
                    widget.refresh()
            else:
                print(f"Folder already exists: {folder_path}")
        except Exception as e:
            print(f"Error creating folder: {e}")

def _paste_files_background(target_path, widget):
    """Paste files from clipboard to target directory"""
    clipboard = QApplication.clipboard()
    mime_data = clipboard.mimeData()
    
    if mime_data.hasUrls():
        import shutil
        pasted_count = 0
        for url in mime_data.urls():
            if url.isLocalFile():
                source_path = url.toLocalFile()
                if os.path.exists(source_path):
                    try:
                        if os.path.isdir(source_path):
                            target_folder = os.path.join(target_path, os.path.basename(source_path))
                            if not os.path.exists(target_folder):
                                shutil.copytree(source_path, target_folder)
                            else:
                                print(f"Directory already exists: {target_folder}")
                                continue
                        else:
                            target_file = os.path.join(target_path, os.path.basename(source_path))
                            if not os.path.exists(target_file):
                                shutil.copy2(source_path, target_file)
                            else:
                                print(f"File already exists: {target_file}")
                                continue
                        pasted_count += 1
                        print(f"Pasted: {source_path} -> {target_path}")
                    except Exception as e:
                        print(f"Error pasting {source_path}: {e}")
        
        if pasted_count > 0:
            print(f"Successfully pasted {pasted_count} items")
            # Refresh the current widget
            if hasattr(widget, 'load_files'):
                widget.load_files(target_path)
            elif hasattr(widget, 'refresh'):
                widget.refresh()
            
            # Refresh both tree widget and file tree widget if available
            _refresh_all_widgets(target_path)

def _refresh_background(directory_path, widget):
    """Refresh the view"""
    if hasattr(widget, 'load_files'):
        widget.load_files(directory_path)
    elif hasattr(widget, 'refresh'):
        widget.refresh()

def _refresh_all_widgets(directory_path):
    """Refresh both tree widget and file tree widget"""
    try:
        # Find the main window and use the comprehensive refresh method
        app = QApplication.instance()
        if app and hasattr(app, 'main_window'):
            main_window = app.main_window
            
            # Use the new comprehensive refresh method
            if hasattr(main_window, 'refresh_all_controls'):
                main_window.refresh_all_controls()
            else:
                # Fallback to old method if refresh_all_controls doesn't exist
                print("⚠ refresh_all_controls not available, using fallback method")
                
                # Refresh tree widget (left panel)
                if hasattr(main_window, 'tree_widget') and main_window.tree_widget:
                    tree_widget = main_window.tree_widget
                    # Para TreeWidget, usar el método correcto de refresco
                    if hasattr(tree_widget, 'refresh_current'):
                        tree_widget.refresh_current()
                    elif hasattr(tree_widget, 'refresh'):
                        tree_widget.refresh()
                    # Si no hay método de refresco específico, intentar recargar el item actual
                    else:
                        current_item = tree_widget.currentItem()
                        if current_item:
                            item_path = current_item.data(0, Qt.ItemDataRole.UserRole)
                            if item_path and os.path.exists(item_path):
                                # Forzar expansión/contracción para refrescar
                                was_expanded = current_item.isExpanded()
                                tree_widget.collapseItem(current_item)
                                if was_expanded:
                                    tree_widget.expandItem(current_item)
                
                # Refresh current file list widget (right panel)
                current_list = main_window.get_current_file_list()
                if current_list:
                    if hasattr(current_list, 'load_files'):
                        current_list.load_files(directory_path)
                    elif hasattr(current_list, 'refresh'):
                        current_list.refresh()
        else:
            print("⚠ No main window available for refresh")
                    
    except Exception as e:
        print(f"Error refreshing widgets: {e}")

def _show_properties_background(dir_path):
    """Show properties dialog for directory"""
    try:
        if IS_WINDOWS:
            import subprocess
            # Use the correct rundll32 syntax for properties
            subprocess.run(['rundll32.exe', 'Shell32,ShellExec_RunDLL', 'properties', dir_path])
        else:
            print(f"Directory properties for: {dir_path}")
    except Exception as e:
        print(f"Error showing directory properties: {e}")
        # Fallback: try alternative method
        try:
            if IS_WINDOWS:
                import subprocess
                # Try using the file properties dialog
                subprocess.run(['rundll32.exe', 'Shell32,ShellExec_RunDLL', 'open', dir_path])
        except:
            print("Could not show properties dialog")


class DragDropMixin:
    """Mixin universal para drag & drop - implementación centralizada para todos los widgets"""
    
    def __init__(self, parent=None):
        """Inicializar el mixin de drag & drop"""
        print(f"=== DRAGDROP MIXIN INIT START ===")
        print(f"Initializing DragDropMixin for {self.__class__.__name__}")
        # No llamar a super().__init__() para evitar conflictos en herencia múltiple
        self.drag_target_item = None
        self.original_background = None
        self.drag_start_position = None
        print(f"=== DRAGDROP MIXIN INIT END ===")
        
        # Variables para feedback visual avanzado
        self.drag_tooltip = None
        self.drag_files_info = []
        self.drag_operation = 'move'
        
        # setup_drag_drop() será llamado por cada widget individualmente
    
    def _is_valid_mime_data(self, mime_data):
        """Validar MIME data de forma centralizada - método universal"""
        if not mime_data:
            return False
        has_urls = mime_data.hasUrls()
        has_internal = mime_data.hasFormat('application/x-qabstractitemmodeldatalist')
        return has_urls or has_internal
    
    def setup_drag_drop(self):
        """Configurar drag & drop básico - método base que puede ser sobrescrito"""
        print("=== SETUP DRAG DROP CALLED ===")
        self.setDragEnabled(True)
        self.setAcceptDrops(True)
        self.drag_start_position = None
    
    def dragEnterEvent(self, event):
        """Manejar evento de drag enter - implementación universal con validación centralizada"""
        print(f"=== {self.__class__.__name__} DRAG ENTER START ===")
        mime_data = event.mimeData()
        
        # Usar validación MIME centralizada
        if self._is_valid_mime_data(mime_data):
            print(f"{self.__class__.__name__} drag enter - accepting")
            event.acceptProposedAction()
        else:
            print(f"{self.__class__.__name__} drag enter - ignoring (invalid MIME data)")
            event.ignore()
        
        print(f"=== {self.__class__.__name__} DRAG ENTER END ===")
    
    def dragMoveEvent(self, event):
        """Manejar evento de drag move - implementación universal con feedback visual avanzado"""
        mime_data = event.mimeData()
        
        if self._is_valid_mime_data(mime_data):
            # Verificar si estamos fuera de los límites del widget
            pos = event.position().toPoint()
            widget_rect = self.rect()
            
            if not widget_rect.contains(pos):
                print(f"{self.__class__.__name__} drag move - cursor outside widget")
                self._clear_highlight()
                self._hide_drag_tooltip()
                event.ignore()
                return
            
            # Actualizar operación y cursor dinámicamente
            new_operation = self._determine_drag_operation()
            if new_operation != self.drag_operation:
                self.drag_operation = new_operation
                self._set_drag_cursor(self.drag_operation)
                
                # Actualizar tooltip si tenemos información de archivos
                if hasattr(self, 'drag_files_info') and self.drag_files_info:
                    file_paths = [info['path'] for info in self.drag_files_info]
                    tooltip_text = self._create_drag_tooltip(file_paths, self.drag_operation)
                    self._show_drag_tooltip(pos, tooltip_text)
            
            # Manejar feedback visual según el tipo de widget
            self._handle_drag_move_visual_feedback(event, pos)
            event.acceptProposedAction()
        else:
            event.ignore()
    
    def dropEvent(self, event):
        """Manejar evento de drop - implementación universal con context menu"""
        print(f"=== {self.__class__.__name__} DROP EVENT START ===")
        
        try:
            # Determinar archivos a procesar
            external_files = UniversalDragDropHandler.extract_external_files(event.mimeData())
            internal_files = []
            
            if not external_files and event.mimeData().hasFormat('application/x-qabstractitemmodeldatalist'):
                internal_files = UniversalDragDropHandler.extract_internal_files(event.mimeData())
            
            all_files = external_files if external_files else internal_files
            
            if not all_files:
                print("No valid data in drop")
                event.ignore()
                print(f"=== {self.__class__.__name__} DROP EVENT END ===")
                return
            
            print(f"Processing {len(all_files)} files")
            
            # Si es botón derecho, mostrar context menu
            if event.mouseButtons() & Qt.MouseButton.RightButton:
                self._show_drop_context_menu(event, all_files)
            else:
                # Botón izquierdo - usar operación determinada por modificadores
                operation = self._determine_drag_operation()
                success = self._handle_drop_with_files(event, all_files, operation)
                if not success:
                    event.ignore()
            
        except Exception as e:
            print(f"Error in drop event: {e}")
            import traceback
            print(f"Traceback: {traceback.format_exc()}")
            event.ignore()
        
        print(f"=== {self.__class__.__name__} DROP EVENT END ===")
    
    def _handle_drag_move_visual_feedback(self, event, pos):
        """Manejar feedback visual durante drag move - método base"""
        # Limpiar highlight anterior
        if self.drag_target_item:
            self._clear_highlight()
        
        # Verificar si estamos sobre espacio vacío
        item = self._get_item_at_position(pos)
        if not item:
            print(f"{self.__class__.__name__} drag move - over empty space")
            return
        
        # Verificar si es una carpeta válida
        if self._is_valid_drop_target(item):
            self._highlight_item(item)
            print(f"{self.__class__.__name__} drag move - highlighting target: {self._get_item_text(item)}")
        else:
            print(f"{self.__class__.__name__} drag move - skipping non-target: {self._get_item_text(item)}")
    
    def _get_item_at_position(self, pos):
        """Obtener item en posición - método base"""
        if hasattr(self, 'itemAt'):
            return self.itemAt(pos)
        elif hasattr(self, 'currentItem'):
            return self.currentItem()
        return None
    
    def _get_item_text(self, item):
        """Obtener texto del item - método base"""
        if hasattr(item, 'text'):
            if hasattr(item, 'text') and callable(item.text):
                return item.text()
            elif hasattr(item, 'text') and isinstance(item.text, str):
                return item.text
        return str(item)
    
    def _is_valid_drop_target(self, item):
        """Verificar si item es un target válido - método base"""
        try:
            # Obtener path del item
            if hasattr(item, 'data'):
                item_path = item.data(0, Qt.ItemDataRole.UserRole)
                is_dir_flag = item.data(0, Qt.ItemDataRole.UserRole + 1)
                
                # Verificar si es directorio
                if item_path and os.path.exists(item_path) and os.path.isdir(item_path):
                    return True
                elif is_dir_flag:
                    return True
            
            return False
        except:
            return False
    
    def _highlight_item(self, item):
        """Resaltar item - método base"""
        try:
            if hasattr(item, 'setBackground'):
                self.original_background = item.background(0)
                item.setBackground(0, QColor(100, 180, 255, 50))  # Azul claro semi-transparente
                self.drag_target_item = item
        except:
            pass
    
    def _clear_highlight(self):
        """Limpiar resaltado - método base"""
        try:
            if self.drag_target_item and self.original_background:
                self.drag_target_item.setBackground(0, self.original_background)
            self.drag_target_item = None
            self.original_background = None
        except:
            pass
    
    def _handle_drop_with_files(self, event, file_paths, operation=None):
        """Manejar drop con archivos - método base"""
        try:
            # Obtener directorio target
            target_dir = UniversalDragDropHandler.get_target_directory(self)
            if not target_dir:
                print("No valid target directory")
                return False
            
            # Determinar operación si no se especifica
            if operation is None:
                modifiers = QApplication.keyboardModifiers()
                operation = 'copy' if modifiers == Qt.KeyboardModifier.ControlModifier else 'move'
            
            # Ejecutar operación
            success = UniversalDragDropHandler.handle_file_operation(file_paths, target_dir, operation)
            
            if success:
                # Refrescar widgets
                UniversalDragDropHandler.refresh_after_operation(target_dir)
                event.acceptProposedAction()
                return True
            
            return False
            
        except Exception as e:
            print(f"Error handling drop with files: {e}")
            return False
    
    def _show_drop_context_menu(self, event, file_paths):
        """Mostrar menú contextual al drop con opciones de operación"""
        try:
            from PyQt6.QtCore import Qt
            
            # Crear menú contextual
            menu = QMenu(self)
            
            # Obtener directorio target
            target_dir = UniversalDragDropHandler.get_target_directory(self)
            if not target_dir:
                print("No valid target directory for context menu")
                event.ignore()
                return
            
            # Preparar texto descriptivo
            file_count = len(file_paths)
            if file_count == 1:
                filename = os.path.basename(file_paths[0])
                menu_title = f"¿Qué hacer con '{filename}'?"
            else:
                menu_title = f"¿Qué hacer con {file_count} elementos?"
            
            menu.setTitle(menu_title)
            
            # Agregar acciones
            copy_action = QAction("Copiar aquí", self)
            move_action = QAction("Mover aquí", self)
            link_action = QAction("Crear acceso directo aquí", self)
            cancel_action = QAction("Cancelar", self)
            
            menu.addAction(copy_action)
            menu.addAction(move_action)
            menu.addAction(link_action)
            menu.addSeparator()
            menu.addAction(cancel_action)
            
            # Conectar acciones
            copy_action.triggered.connect(lambda: self._execute_context_menu_operation(event, file_paths, 'copy'))
            move_action.triggered.connect(lambda: self._execute_context_menu_operation(event, file_paths, 'move'))
            link_action.triggered.connect(lambda: self._execute_context_menu_operation(event, file_paths, 'link'))
            cancel_action.triggered.connect(lambda: event.ignore())
            
            # Mostrar menú en posición del cursor
            cursor_pos = event.globalPosition().toPoint()
            action = menu.exec(cursor_pos)
            
            # Si no se seleccionó ninguna acción, ignorar el evento
            if action is None:
                event.ignore()
            
        except Exception as e:
            print(f"Error showing drop context menu: {e}")
            event.ignore()
    
    def _execute_context_menu_operation(self, event, file_paths, operation):
        """Ejecutar operación seleccionada del menú contextual"""
        try:
            print(f"Executing context menu operation: {operation}")
            success = self._handle_drop_with_files(event, file_paths, operation)
            if not success:
                event.ignore()
        except Exception as e:
            print(f"Error executing context menu operation: {e}")
            event.ignore()
    
    def startDrag(self, supported_actions):
        """Iniciar drag - método base con feedback visual avanzado"""
        print(f"=== {self.__class__.__name__} START DRAG (BASE) ===")
        
        # Obtener items seleccionados
        selected_items = self._get_selected_items()
        if not selected_items:
            print("No selected items for drag")
            return
        
        # Extraer paths
        file_paths = self._extract_file_paths_from_items(selected_items)
        if not file_paths:
            print("No valid file paths for drag")
            return
        
        # Determinar operación inicial
        self.drag_operation = self._determine_drag_operation()
        print(f"Initial drag operation: {self.drag_operation}")
        
        # Crear tooltip
        tooltip_text = self._create_drag_tooltip(file_paths, self.drag_operation)
        print(f"Drag tooltip: {tooltip_text}")
        
        # Establecer cursor según operación
        self._set_drag_cursor(self.drag_operation)
        
        # Crear drag
        drag = QDrag(self)
        mime_data = QMimeData()
        
        # Agregar URLs
        urls = [QUrl.fromLocalFile(path) for path in file_paths]
        mime_data.setUrls(urls)
        
        # Agregar datos internos si es necesario
        if self._should_generate_internal_data():
            self._add_internal_mime_data(mime_data, selected_items)
        
        drag.setMimeData(mime_data)
        
        # Configurar pixmap
        pixmap = self._create_drag_pixmap(file_paths, selected_items)
        if pixmap:
            drag.setPixmap(pixmap)
            drag.setHotSpot(QPoint(pixmap.width()//2, pixmap.height()//2))
        
        # Mostrar tooltip inicial
        cursor_pos = QCursor.pos()
        self._show_drag_tooltip(self.mapFromGlobal(cursor_pos), tooltip_text)
        
        # Ejecutar drag
        print("Executing drag...")
        drop_action = drag.exec(supported_actions)
        print(f"Drag completed with action: {drop_action}")
        
        # Ocultar tooltip y restaurar cursor
        self._hide_drag_tooltip()
        if hasattr(self, 'unsetCursor'):
            self.unsetCursor()
        
        # Manejo seguro del drop action
        try:
            if drop_action is not None:
                drop_action_value = int(drop_action.value) if hasattr(drop_action, 'value') else int(drop_action)
                print(f"Drop action value: {drop_action_value}")
            else:
                print("Drop action is None")
        except (ValueError, TypeError, AttributeError) as e:
            print(f"Error converting drop action to int: {e}")
            print(f"Drop action type: {type(drop_action)}, value: {drop_action}")
        
        print(f"=== {self.__class__.__name__} START DRAG END ===")
    
    def _get_selected_items(self):
        """Obtener items seleccionados - método base"""
        if hasattr(self, 'selectedItems'):
            return self.selectedItems()
        elif hasattr(self, 'currentItem'):
            current = self.currentItem()
            return [current] if current else []
        return []
    
    def _extract_file_paths_from_items(self, items):
        """Extraer paths de items - método base"""
        file_paths = []
        for item in items:
            try:
                if hasattr(item, 'data'):
                    file_path = item.data(0, Qt.ItemDataRole.UserRole)
                    if file_path and os.path.exists(file_path):
                        file_paths.append(file_path)
                        print(f"✓ Added to drag: {file_path}")
                    else:
                        print(f"✗ Skipped item: {file_path} (not found or invalid)")
            except Exception as e:
                print(f"Error extracting path from item: {e}")
        return file_paths
    
    def _should_generate_internal_data(self):
        """Determinar si se deben generar datos internos - método base"""
        return True  # Por defecto, generar datos internos
    
    def _add_internal_mime_data(self, mime_data, selected_items):
        """Agregar datos MIME internos - método base"""
        try:
            from PyQt6.QtCore import QDataStream, QIODevice, QByteArray
            data = QByteArray()
            stream = QDataStream(data, QIODevice.OpenMode.WriteOnly)
            
            for item in selected_items:
                # Escribir row y column
                if hasattr(self, 'indexOfTopLevelItem'):
                    row = self.indexOfTopLevelItem(item)
                elif hasattr(self, 'row'):
                    row = self.row(item)
                else:
                    row = 0
                
                stream.writeInt32(row)
                stream.writeInt32(0)
                
                # Escribir roles
                roles = {
                    Qt.ItemDataRole.DisplayRole: self._get_item_text(item),
                    Qt.ItemDataRole.UserRole: item.data(0, Qt.ItemDataRole.UserRole) if hasattr(item, 'data') else None,
                    Qt.ItemDataRole.UserRole + 1: item.data(0, Qt.ItemDataRole.UserRole + 1) if hasattr(item, 'data') else None
                }
                
                stream.writeInt32(len(roles))
                for role, value in roles.items():
                    if value is not None:
                        stream.writeInt32(int(role))
                        if isinstance(value, str):
                            stream.writeQString(value)
                        else:
                            stream.writeQString(str(value))
            
            mime_data.setData('application/x-qabstractitemmodeldatalist', data)
            print(f"Generated internal Qt data: {len(data)} bytes")
            
        except Exception as e:
            print(f"Error generating internal Qt data: {e}")
    
    def _create_drag_pixmap(self, file_paths, selected_items):
        """Crear pixmap para drag - método base"""
        try:
            if len(file_paths) == 1 and selected_items:
                # Usar icono del primer item
                item = selected_items[0]
                if hasattr(item, 'icon'):
                    icon = item.icon(0) if hasattr(item, 'icon') and callable(item.icon) else None
                    if icon and not icon.isNull():
                        return icon.pixmap(32, 32)
            
            # Fallback: pixmap azul
            from PyQt6.QtGui import QPixmap
            from PyQt6.QtCore import Qt
            pixmap = QPixmap(32, 32)
            pixmap.fill(Qt.GlobalColor.blue)
            return pixmap
            
        except Exception as e:
            print(f"Error creating drag pixmap: {e}")
            return None
    
    def _create_drag_tooltip(self, file_paths, operation='move'):
        """Crear tooltip durante drag con información de archivos y operación"""
        try:
            from PyQt6.QtCore import Qt
            
            # Preparar información de archivos
            self.drag_files_info = []
            for path in file_paths:
                filename = os.path.basename(path)
                is_dir = os.path.isdir(path)
                self.drag_files_info.append({
                    'name': filename,
                    'path': path,
                    'is_dir': is_dir
                })
            
            # Determinar texto del tooltip
            if len(file_paths) == 1:
                file_info = self.drag_files_info[0]
                operation_text = self._get_operation_text(operation)
                tooltip_text = f"{operation_text} {file_info['name']}"
            else:
                file_count = len(file_paths)
                dir_count = sum(1 for info in self.drag_files_info if info['is_dir'])
                file_count_only = file_count - dir_count
                
                operation_text = self._get_operation_text(operation)
                if dir_count > 0 and file_count_only > 0:
                    tooltip_text = f"{operation_text} {file_count_only} archivos y {dir_count} carpetas"
                elif dir_count > 0:
                    tooltip_text = f"{operation_text} {dir_count} carpetas"
                else:
                    tooltip_text = f"{operation_text} {file_count_only} archivos"
            
            return tooltip_text
            
        except Exception as e:
            print(f"Error creating drag tooltip: {e}")
            return "Arrastrando archivos..."
    
    def _get_operation_text(self, operation):
        """Obtener texto descriptivo de la operación"""
        operation_texts = {
            'move': 'Mover',
            'copy': 'Copiar',
            'link': 'Crear acceso directo de'
        }
        return operation_texts.get(operation, 'Mover')
    
    def _set_drag_cursor(self, operation='move'):
        """Establecer cursor dinámico según la operación"""
        try:
            from PyQt6.QtGui import QCursor
            from PyQt6.QtCore import Qt
            
            # Determinar cursor según operación
            if operation == 'copy':
                cursor = QCursor(Qt.CursorShape.DragCopyCursor)
            elif operation == 'link':
                cursor = QCursor(Qt.CursorShape.DragLinkCursor)
            else:  # move
                cursor = QCursor(Qt.CursorShape.DragMoveCursor)
            
            # Aplicar cursor
            if hasattr(self, 'setCursor'):
                self.setCursor(cursor)
            
            print(f"Set drag cursor for operation: {operation}")
            
        except Exception as e:
            print(f"Error setting drag cursor: {e}")
    
    def _determine_drag_operation(self):
        """Determinar operación basada en modificadores de teclado - versión refactorizada y mejorada"""
        print(f"=== DETERMINING DRAG OPERATION ===")
        
        try:
            from PyQt6.QtCore import Qt
            
            modifiers = QApplication.keyboardModifiers()
            print(f"Keyboard modifiers detected: {modifiers}")
            
            # Mapeo claro de modificadores a operaciones
            operation_map = {
                (Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.ShiftModifier): 'link',
                Qt.KeyboardModifier.ControlModifier: 'copy',
                Qt.KeyboardModifier.ShiftModifier: 'move'
            }
            
            operation = operation_map.get(modifiers, 'move')
            
            # Logging detallado de la decisión
            if operation == 'link':
                print("  → Ctrl+Shift detected: Creating shortcut/link")
            elif operation == 'copy':
                print("  → Ctrl detected: Copy operation")
            elif operation == 'move' and modifiers == Qt.KeyboardModifier.ShiftModifier:
                print("  → Shift detected: Explicit move operation")
            else:
                print("  → No modifiers: Default move operation")
            
            print(f"✓ Determined operation: {operation}")
            print("=== DRAG OPERATION DETERMINATION SUCCESS ===")
            return operation
                
        except Exception as e:
            print(f"✗ ERROR determining drag operation: {e}")
            import traceback
            print(f"Traceback: {traceback.format_exc()}")
            print("→ Falling back to default: move")
            return 'move'
    
    def _show_drag_tooltip(self, pos, tooltip_text):
        """Mostrar tooltip en posición específica"""
        try:
            from PyQt6.QtCore import QPoint
            
            # Mostrar tooltip cerca del cursor
            tooltip_pos = QPoint(pos.x() + 10, pos.y() - 10)
            QToolTip.showText(tooltip_pos, tooltip_text, self)
            
        except Exception as e:
            print(f"Error showing drag tooltip: {e}")
    
    def _hide_drag_tooltip(self):
        """Ocultar tooltip de drag"""
        try:
            QToolTip.hideText()
        except Exception as e:
            print(f"Error hiding drag tooltip: {e}")


class UniversalDragDropHandler:
    """Handler universal para drag & drop - métodos estáticos para operaciones centralizadas"""
    
    @staticmethod
    def extract_external_files(mime_data):
        """Extraer archivos externos de diferentes formatos MIME - versión mejorada"""
        external_files = []
        
        print(f"=== UNIVERSAL EXTERNAL FILES EXTRACTION START ===")
        print(f"Mime data formats: {mime_data.formats()}")
        
        # Método 1: Standard URLs format (prioridad alta)
        if mime_data.hasUrls():
            urls = mime_data.urls()
            print(f"Found {len(urls)} URLs in mime data")
            for i, url in enumerate(urls):
                local_file = url.toLocalFile()
                print(f"  URL {i}: {url.toString()} -> {local_file}")
                if local_file and os.path.exists(local_file):
                    external_files.append(local_file)
                    print(f"    ✓ Added: {local_file}")
                elif local_file:
                    print(f"    ✗ File not found: {local_file}")
        
        # Método 2: text/uri-list format (muy común)
        if mime_data.hasFormat('text/uri-list'):
            print("Processing text/uri-list format")
            try:
                uri_data = mime_data.data('text/uri-list').data()
                # Intentar diferentes codificaciones
                for encoding in ['utf-8', 'latin-1', 'cp1252']:
                    try:
                        uri_list = uri_data.decode(encoding)
                        print(f"  Successfully decoded with {encoding}")
                        break
                    except UnicodeDecodeError:
                        continue
                else:
                    print("  Could not decode URI list with any encoding")
                    uri_list = uri_data.decode('utf-8', errors='ignore')
                
                for uri in uri_list.split('\r\n'):
                    uri = uri.strip()
                    if uri and not uri.startswith('#'):  # Ignorar comentarios
                        if uri.startswith('file:///'):
                            file_path = uri[8:]  # Remove 'file:///'
                            if IS_WINDOWS:
                                file_path = file_path.replace('/', '\\')  # Convert to Windows path
                            if os.path.exists(file_path):
                                external_files.append(file_path)
                                print(f"    ✓ Added from URI list: {file_path}")
                            else:
                                print(f"    ✗ File not found: {file_path}")
                        elif uri.startswith('file://'):
                            file_path = uri[7:]  # Remove 'file://'
                            if IS_WINDOWS:
                                file_path = file_path.replace('/', '\\')
                            if os.path.exists(file_path):
                                external_files.append(file_path)
                                print(f"    ✓ Added from URI list (alt): {file_path}")
            except Exception as e:
                print(f"    Error processing URI list: {e}")
        
        # Método 3: Windows file group descriptor format (Windows Explorer)
        if IS_WINDOWS and 'application/x-file-group-descriptor' in mime_data.formats():
            print("Processing Windows file group descriptor")
            try:
                # Intentar extraer usando el método de Windows Explorer
                descriptor_data = mime_data.data('application/x-file-group-descriptor')
                if descriptor_data:
                    print(f"  Descriptor data length: {len(descriptor_data)}")
                    # El descriptor puede contener información sobre archivos
                    # Combinar con text/uri-list si está disponible
                    if mime_data.hasFormat('text/uri-list'):
                        uri_list = mime_data.data('text/uri-list').data().decode('utf-8', errors='ignore')
                        for uri in uri_list.split('\r\n'):
                            uri = uri.strip()
                            if uri and uri.startswith('file:///'):
                                file_path = uri[8:]
                                file_path = file_path.replace('/', '\\')
                                if os.path.exists(file_path):
                                    external_files.append(file_path)
                                    print(f"    ✓ Added from Windows descriptor: {file_path}")
            except Exception as e:
                print(f"    Error processing Windows descriptor: {e}")
        
        # Método 4: text/plain format (algunas aplicaciones usan esto)
        if mime_data.hasFormat('text/plain'):
            print("Processing text/plain format")
            try:
                text_data = mime_data.data('text/plain').data().decode('utf-8', errors='ignore')
                lines = text_data.split('\n')
                for line in lines:
                    line = line.strip()
                    # Buscar patrones de archivos
                    if os.path.exists(line):
                        external_files.append(line)
                        print(f"    ✓ Added from text/plain: {line}")
                    elif line.startswith('"') and line.endswith('"'):
                        # Path entre comillas
                        path = line[1:-1]
                        if os.path.exists(path):
                            external_files.append(path)
                            print(f"    ✓ Added from text/plain (quoted): {path}")
            except Exception as e:
                print(f"    Error processing text/plain: {e}")
        
        # Método 5: application/x-qt-mime-type-name (Qt internal)
        if mime_data.hasFormat('application/x-qt-mime-type-name'):
            print("Processing Qt MIME type")
            try:
                qt_data = mime_data.data('application/x-qt-mime-type-name').data()
                print(f"  Qt MIME data: {qt_data}")
            except Exception as e:
                print(f"    Error processing Qt MIME: {e}")
        
        # Eliminar duplicados
        external_files = list(dict.fromkeys(external_files))  # Preservar orden, eliminar duplicados
        
        print(f"=== UNIVERSAL EXTERNAL FILES EXTRACTION END ===")
        print(f"Total external files found: {len(external_files)}")
        for i, file_path in enumerate(external_files):
            print(f"  Final file {i}: {file_path}")
        
        return external_files
    
    @staticmethod
    def get_target_directory(widget, drop_position=None):
        """Obtener el directorio target para el drop desde cualquier widget"""
        print("=== UNIVERSAL GET TARGET DIRECTORY START ===")
        
        # Para ThumbnailView y QListWidget: verificar si hay una carpeta bajo el cursor
        if hasattr(widget, 'itemAt') and hasattr(widget, 'mapFromGlobal'):
            try:
                if drop_position:
                    # Usar la posición del drop si está disponible
                    pos = drop_position
                else:
                    # Fallback a la posición global del cursor
                    from PyQt6.QtGui import QCursor
                    pos = widget.mapFromGlobal(QCursor.pos())
                
                item = widget.itemAt(pos)
                
                if item:
                    # Obtener path del item
                    if hasattr(item, 'data'):
                        # Para QListWidget (ThumbnailView)
                        item_path = item.data(Qt.ItemDataRole.UserRole)
                        is_dir_flag = item.data(Qt.ItemDataRole.UserRole + 1)
                        
                        # Verificar si es una carpeta
                        if item_path and os.path.exists(item_path) and os.path.isdir(item_path):
                            print(f"Using folder under cursor: {item_path}")
                            return item_path
                        elif is_dir_flag:  # Flag adicional que indica que es directorio
                            print(f"Using folder (flag): {item_path}")
                            return item_path
            except Exception as e:
                print(f"Error checking item under cursor: {e}")
        
        # Intentar current_path del widget (fallback general)
        if hasattr(widget, 'current_path') and widget.current_path and os.path.exists(widget.current_path):
            print(f"Using widget current_path: {widget.current_path}")
            return widget.current_path
        
        # Intentar método específico del widget
        if hasattr(widget, 'get_drop_target_directory'):
            target = widget.get_drop_target_directory()
            if target:
                print(f"Using widget get_drop_target_directory: {target}")
                return target
        
        # Fallback: intentar obtener desde main window
        try:
            app = QApplication.instance()
            if app and hasattr(app, 'main_window'):
                main_window = app.main_window
                current_list = main_window.get_current_file_list()
                if current_list and hasattr(current_list, 'current_path'):
                    print(f"Using main window current_path: {current_list.current_path}")
                    return current_list.current_path
        except Exception as e:
            print(f"Error getting target directory: {e}")
        
        print("=== UNIVERSAL GET TARGET DIRECTORY END ===")
        return None
    
    @staticmethod
    def extract_internal_files(mime_data):
        """Extraer archivos internos del formato MIME application/x-qabstractitemmodeldatalist"""
        internal_files = []
        
        print(f"=== UNIVERSAL INTERNAL FILES EXTRACTION START ===")
        print(f"Mime data formats: {mime_data.formats()}")
        print(f"Has internal format: {mime_data.hasFormat('application/x-qabstractitemmodeldatalist')}")
        
        # Check for internal Qt data format
        if mime_data.hasFormat('application/x-qabstractitemmodeldatalist'):
            print("Processing internal Qt data format")
            try:
                data = mime_data.data('application/x-qabstractitemmodeldatalist')
                print(f"Data size: {len(data)} bytes")
                
                from PyQt6.QtCore import QDataStream, QIODevice, QByteArray
                
                stream = QDataStream(data, QIODevice.OpenModeFlag.ReadOnly)
                print("Created data stream for reading")
                
                item_count = 0
                while not stream.atEnd():
                    item_count += 1
                    print(f"  Processing item {item_count}")
                    
                    # Read row and column
                    row = stream.readInt32()
                    col = stream.readInt32()
                    print(f"    Row: {row}, Column: {col}")
                    
                    # Read number of roles
                    num_roles = stream.readInt32()
                    print(f"    Number of roles: {num_roles}")
                    
                    file_path = None
                    is_dir = None
                    display_name = None
                    
                    for role_idx in range(num_roles):
                        role = stream.readInt32()
                        value = stream.readQString()
                        print(f"      Role {role_idx}: {role} = '{value}'")
                        
                        # Look for specific roles
                        if role == int(Qt.ItemDataRole.UserRole):
                            file_path = value
                            print(f"        Found file path: {file_path}")
                        elif role == int(Qt.ItemDataRole.UserRole + 1):
                            is_dir = value
                            print(f"        Found is_dir flag: {is_dir}")
                        elif role == int(Qt.ItemDataRole.DisplayRole):
                            display_name = value
                            print(f"        Found display name: {display_name}")
                    
                    if file_path:
                        print(f"    Checking file path: {file_path}")
                        print(f"    File exists: {os.path.exists(file_path) if file_path else 'N/A'}")
                        if file_path and os.path.exists(file_path):
                            internal_files.append(file_path)
                            print(f"    ✓ Added internal file: {file_path}")
                        else:
                            print(f"    ✗ File not found or invalid: {file_path}")
                    else:
                        print(f"    ✗ No file path found in item")
                        
            except Exception as e:
                print(f"    ERROR processing internal data: {e}")
                import traceback
                print(f"    Traceback: {traceback.format_exc()}")
        else:
            print("No internal Qt data format found")
        
        print(f"=== UNIVERSAL INTERNAL FILES EXTRACTION END ===")
        print(f"Total internal files found: {len(internal_files)}")
        for i, file_path in enumerate(internal_files):
            print(f"  Internal file {i}: {file_path}")
        
        return internal_files
    
    @staticmethod
    def handle_file_operation(file_paths, target_dir, operation='move'):
        """Manejar operación de archivos (copiar/mover/enlace) - versión refactorizada y mejorada"""
        print(f"=== UNIVERSAL FILE OPERATION START (REFACTORED) ===")
        print(f"Operation: {operation}")
        print(f"Files count: {len(file_paths)}")
        print(f"Target: {target_dir}")
        
        if not file_paths or not target_dir:
            print("ERROR: Invalid parameters - no files or target directory")
            return False
        
        processed_count = 0
        successful_files = []
        errors = []
        
        try:
            import shutil
            from datetime import datetime
            
            for i, file_path in enumerate(file_paths):
                print(f"\n--- Processing file {i+1}/{len(file_paths)}: {file_path} ---")
                
                # Validar archivo fuente
                if not os.path.exists(file_path):
                    error_msg = f"Source file not found: {file_path}"
                    print(f"  ✗ {error_msg}")
                    errors.append(error_msg)
                    continue
                
                # Verificar si el archivo ya está en el directorio target
                source_dir = os.path.dirname(file_path)
                if os.path.normpath(source_dir) == os.path.normpath(target_dir):
                    print(f"  ⚠ Skipping {file_path} - already in target directory")
                    # Si todos los archivos están en el mismo directorio, retornar False para indicar que no se hizo nada
                    continue
                
                filename = os.path.basename(file_path)
                target_path = os.path.join(target_dir, filename)
                
                # Manejar conflictos de nombres
                if os.path.exists(target_path):
                    print(f"  ⚠ Name conflict detected: {target_path}")
                    target_path = UniversalDragDropHandler._get_next_available_filename(target_path)
                    print(f"  → Using new name: {target_path}")
                
                # Ejecutar operación específica
                success = False
                operation_start = datetime.now()
                
                if operation == 'copy':
                    success = UniversalDragDropHandler._copy_file(file_path, target_path)
                elif operation == 'link':
                    success = UniversalDragDropHandler._create_shortcut(file_path, target_path)
                else:  # move (default)
                    success = UniversalDragDropHandler._move_file(file_path, target_path)
                
                operation_time = (datetime.now() - operation_start).total_seconds()
                
                if success:
                    processed_count += 1
                    successful_files.append(file_path)
                    print(f"  ✓ {operation.capitalize()} completed in {operation_time:.2f}s: {file_path}")
                else:
                    error_msg = f"Failed to {operation} {file_path}"
                    print(f"  ✗ {error_msg}")
                    errors.append(error_msg)
        
        except Exception as e:
            print(f"\n✗ CRITICAL ERROR in file operation: {e}")
            import traceback
            print(f"Traceback: {traceback.format_exc()}")
            return False
        
        # Resumen final
        print(f"\n=== OPERATION SUMMARY ===")
        print(f"Total files processed: {len(file_paths)}")
        print(f"Successful operations: {processed_count}")
        print(f"Failed operations: {len(errors)}")
        if errors:
            print("Errors encountered:")
            for error in errors:
                print(f"  - {error}")
        print("=== UNIVERSAL FILE OPERATION END ===")
        
        # Track operation for undo functionality
        if successful_files and processed_count > 0:
            try:
                source_dir = os.path.dirname(successful_files[0]) if successful_files else ''
                track_file_operation(operation, successful_files, source_dir, target_dir)
                print(f"✓ Operation tracked for undo: {operation} from {source_dir} to {target_dir}")
            except Exception as e:
                print(f"⚠ Warning: Could not track operation for undo: {e}")
        
        return processed_count > 0
    
    @staticmethod
    def _copy_file(source_path, target_path):
        """Copiar archivo o directorio con manejo mejorado de errores"""
        try:
            import shutil
            print(f"    Copying: {source_path} → {target_path}")
            
            if RECYCLE_BIN_METHOD == "windows_api" and IS_WINDOWS and 'copy_files_windows' in globals():
                target_dir = os.path.dirname(target_path)
                success = copy_files_windows([source_path], target_dir)
                if success:
                    return True
                print(f"    Windows API copy failed, falling back to shutil")
            
            # Fallback a shutil
            if os.path.isdir(source_path):
                shutil.copytree(source_path, target_path, dirs_exist_ok=False)
            else:
                shutil.copy2(source_path, target_path)
            return True
            
        except Exception as e:
            print(f"    ✗ Copy failed: {e}")
            return False
    
    @staticmethod
    def _move_file(source_path, target_path):
        """Mover archivo o directorio con manejo mejorado de errores"""
        try:
            import shutil
            print(f"    Moving: {source_path} → {target_path}")
            
            if RECYCLE_BIN_METHOD == "windows_api" and IS_WINDOWS and 'move_files_windows' in globals():
                target_dir = os.path.dirname(target_path)
                success = move_files_windows([source_path], target_dir)
                if success:
                    return True
                print(f"    Windows API move failed, falling back to shutil")
            
            # Fallback a shutil
            shutil.move(source_path, target_path)
            return True
            
        except Exception as e:
            print(f"    ✗ Move failed: {e}")
            return False
    
    @staticmethod
    def _get_next_available_filename(target_path):
        """Obtener el siguiente nombre de archivo disponible"""
        base, ext = os.path.splitext(target_path)
        counter = 1
        
        while True:
            new_path = f"{base} ({counter}){ext}"
            if not os.path.exists(new_path):
                return new_path
            counter += 1
    
    @staticmethod
    def _create_shortcut(source_path, shortcut_path):
        """Crear acceso directo de Windows usando shell API - versión refactorizada y mejorada"""
        print(f"=== CREATING SHORTCUT (REFACTORED) ===")
        print(f"Source: {source_path}")
        print(f"Target: {shortcut_path}")
        
        try:
            if not os.path.exists(source_path):
                print(f"✗ Source file not found: {source_path}")
                return False
            
            if IS_WINDOWS:
                import pythoncom
                from win32com.shell import shell, shellcon
                
                # Asegurar que el shortcut tenga extensión .lnk
                if not shortcut_path.lower().endswith('.lnk'):
                    shortcut_path += '.lnk'
                    print(f"  → Added .lnk extension: {shortcut_path}")
                
                # Si el shortcut ya existe, obtener siguiente nombre disponible
                if os.path.exists(shortcut_path):
                    print(f"  ⚠ Shortcut already exists: {shortcut_path}")
                    base, ext = os.path.splitext(shortcut_path)
                    counter = 1
                    while True:
                        new_path = f"{base} ({counter}){ext}"
                        if not os.path.exists(new_path):
                            shortcut_path = new_path
                            print(f"  → Using new name: {shortcut_path}")
                            break
                        counter += 1
                
                # Crear shortcut usando Windows Shell API
                print("  Creating Windows Shell Link object...")
                shortcut = pythoncom.CoCreateInstance(
                    shell.CLSID_ShellLink,
                    None,
                    pythoncom.CLSCTX_INPROC_SERVER,
                    shell.IID_IShellLink
                )
                
                # Configurar el shortcut con validación
                print(f"  Setting shortcut path: {source_path}")
                shortcut.SetPath(source_path)
                
                # Obtener el directorio de trabajo del source
                working_dir = os.path.dirname(source_path)
                print(f"  Setting working directory: {working_dir}")
                shortcut.SetWorkingDirectory(working_dir)
                
                # Establecer descripción informativa
                source_name = os.path.basename(source_path)
                description = f"Acceso directo a {source_name}"
                print(f"  Setting description: {description}")
                shortcut.SetDescription(description)
                
                # Guardar el shortcut
                print(f"  Saving shortcut to: {shortcut_path}")
                persist_file = shortcut.QueryInterface(pythoncom.IID_IPersistFile)
                persist_file.Save(shortcut_path, 0)
                
                # Verificar que se creó correctamente
                if os.path.exists(shortcut_path):
                    print(f"✓ Successfully created shortcut: {shortcut_path}")
                    print("=== SHORTCUT CREATION SUCCESS ===")
                    return True
                else:
                    print(f"✗ Failed to create shortcut: {shortcut_path}")
                    return False
                
            else:
                # Fallback para sistemas no-Windows - crear symlink
                print("  Creating symlink (non-Windows system)...")
                if not shortcut_path.lower().endswith('.lnk'):
                    shortcut_path += '.lnk'
                    print(f"  → Added .lnk extension: {shortcut_path}")
                
                os.symlink(source_path, shortcut_path)
                print(f"✓ Created symlink: {shortcut_path}")
                print("=== SHORTCUT CREATION SUCCESS (SYMLINK) ===")
                return True
                
        except Exception as e:
            print(f"✗ ERROR creating shortcut: {e}")
            import traceback
            print(f"Traceback: {traceback.format_exc()}")
            
            # Fallback simple - crear un archivo .lnk con el path
            print("  Attempting fallback link creation...")
            try:
                if not shortcut_path.lower().endswith('.lnk'):
                    shortcut_path += '.lnk'
                
                with open(shortcut_path, 'w', encoding='utf-8') as f:
                    f.write(f"Link to: {source_path}")
                
                print(f"✓ Created fallback link: {shortcut_path}")
                print("=== SHORTCUT CREATION SUCCESS (FALLBACK) ===")
                return True
                
            except Exception as e2:
                print(f"✗ ERROR creating fallback link: {e2}")
                print("=== SHORTCUT CREATION FAILED ===")
                return False
    
    @staticmethod
    def refresh_after_operation(target_dir):
        """Refrescar widgets después de operación exitosa"""
        try:
            _refresh_all_widgets(target_dir)
        except Exception as e:
            print(f"Error refreshing widgets: {e}")


class DragDropMixin:
    """Mixin compartido para funcionalidad Drag and Drop robusta"""
    
    def setup_drag_drop(self):
        """Configurar DND básico - versión refactorizada y mejorada"""
        print(f"=== DRAG DROP SETUP START ({self.__class__.__name__}) ===")
        
        try:
            # Configuración básica de DND
            self.setDragEnabled(True)
            self.setAcceptDrops(True)
            print("  ✓ Drag enabled")
            print("  ✓ Drop enabled")
            
            # Inicializar variables de estado
            self.drag_start_position = None
            self.drag_operation = None
            self.drag_files_info = []
            self.drag_tooltip = None
            self.drag_target_item = None
            self.original_background = None
            print("  ✓ State variables initialized")
            
            # Variables específicas para rubber band (si aplica)
            if hasattr(self, 'rubber_band_selection'):
                self.rubber_band_origin = None
                self.rubber_band_rect = None
                print("  ✓ Rubber band variables initialized")
            
            print(f"✓ Drag & Drop setup completed for {self.__class__.__name__}")
            print("=== DRAG DROP SETUP SUCCESS ===")
            
        except Exception as e:
            print(f"✗ ERROR in drag drop setup: {e}")
            import traceback
            print(f"Traceback: {traceback.format_exc()}")
    
    def get_external_files_from_mime_data(self, mime_data):
        """Extraer archivos externos de diferentes formatos MIME"""
        external_files = []
        
        print(f"=== EXTERNAL FILES EXTRACTION START ===")
        print(f"Mime data formats: {mime_data.formats()}")
        
        # Standard URLs format
        if mime_data.hasUrls():
            urls = mime_data.urls()
            print(f"Found {len(urls)} URLs in mime data")
            for i, url in enumerate(urls):
                local_file = url.toLocalFile()
                print(f"  URL {i}: {url.toString()} -> {local_file}")
                if local_file and os.path.exists(local_file):
                    external_files.append(local_file)
                    print(f"    ✓ Added: {local_file}")
        
        # Windows file group descriptor format (Windows Explorer)
        elif IS_WINDOWS and 'application/x-file-group-descriptor' in mime_data.formats():
            print("Processing Windows file group descriptor")
            try:
                if mime_data.hasFormat('text/uri-list'):
                    uri_list = mime_data.data('text/uri-list').data().decode('utf-8')
                    for uri in uri_list.split('\r\n'):
                        if uri.startswith('file:///'):
                            file_path = uri[8:]  # Remove 'file:///'
                            file_path = file_path.replace('/', '\\')  # Convert to Windows path
                            if os.path.exists(file_path):
                                external_files.append(file_path)
                                print(f"    ✓ Added from URI list: {file_path}")
            except Exception as e:
                print(f"    Error processing Windows descriptor: {e}")
        
        # text/uri-list format (alternative)
        elif mime_data.hasFormat('text/uri-list'):
            print("Processing text/uri-list format")
            try:
                uri_list = mime_data.data('text/uri-list').data().decode('utf-8')
                for uri in uri_list.split('\r\n'):
                    if uri and uri.startswith('file:///'):
                        file_path = uri[8:]  # Remove 'file:///'
                        file_path = file_path.replace('/', '\\')  # Convert to Windows path
                        if os.path.exists(file_path):
                            external_files.append(file_path)
                            print(f"    ✓ Added from URI list: {file_path}")
            except Exception as e:
                print(f"    Error processing URI list: {e}")
        
        print(f"=== EXTERNAL FILES EXTRACTION END ===")
        print(f"Total external files found: {len(external_files)}")
        
        return external_files
    
    def get_target_directory_for_drop(self):
        """Obtener el directorio target para el drop - método base"""
        print("=== GET TARGET DIRECTORY START ===")
        
        # Método base - las subclases deben sobreescribir esto
        if hasattr(self, 'current_path') and self.current_path:
            print(f"Using current_path: {self.current_path}")
            return self.current_path
        
        # Fallback: intentar obtener desde main window
        try:
            app = QApplication.instance()
            if app and hasattr(app, 'main_window'):
                main_window = app.main_window
                current_list = main_window.get_current_file_list()
                if current_list and hasattr(current_list, 'current_path'):
                    print(f"Using main window current_path: {current_list.current_path}")
                    return current_list.current_path
        except Exception as e:
            print(f"Error getting target directory: {e}")
        
        print("=== GET TARGET DIRECTORY END ===")
        return None
    
    def handle_external_file_drop(self, event, external_files):
        """Manejar drop de archivos externos - implementación base"""
        print(f"=== HANDLE EXTERNAL FILE DROP START ===")
        print(f"External files: {external_files}")
        
        if not external_files:
            print("No external files to process")
            event.ignore()
            return False
        
        # Obtener directorio target
        target_dir = self.get_target_directory_for_drop()
        if not target_dir:
            print("No valid target directory")
            event.ignore()
            return False
        
        print(f"Target directory: {target_dir}")
        
        # Verificar modificadores para copiar/mover
        modifiers = QApplication.keyboardModifiers()
        print(f"Keyboard modifiers: {modifiers}")
        
        # Procesar archivos
        processed_count = 0
        try:
            for file_path in external_files:
                filename = os.path.basename(file_path)
                target_path = os.path.join(target_dir, filename)
                
                # Manejar conflictos de nombres
                if os.path.exists(target_path):
                    target_path = self._get_next_available_filename(target_path)
                
                # Realizar operación
                if modifiers == Qt.KeyboardModifier.ControlModifier:
                    # Copiar
                    print(f"Copying: {file_path} -> {target_dir}")
                    if RECYCLE_BIN_METHOD == "windows_api" and IS_WINDOWS and 'copy_files_windows' in globals():
                        success = copy_files_windows([file_path], target_dir)
                        if success:
                            processed_count += 1
                    else:
                        import shutil
                        if os.path.isdir(file_path):
                            shutil.copytree(file_path, target_path)
                        else:
                            shutil.copy2(file_path, target_path)
                        processed_count += 1
                else:
                    # Mover (default)
                    print(f"Moving: {file_path} -> {target_dir}")
                    if RECYCLE_BIN_METHOD == "windows_api" and IS_WINDOWS and 'move_files_windows' in globals():
                        success = move_files_windows([file_path], target_dir)
                        if success:
                            processed_count += 1
                    else:
                        import shutil
                        if os.path.isdir(file_path):
                            shutil.move(file_path, target_path)
                        else:
                            shutil.move(file_path, target_path)
                        processed_count += 1
                        
        except Exception as e:
            print(f"Error processing files: {e}")
            event.ignore()
            return False
        
        if processed_count > 0:
            print(f"Successfully processed {processed_count} files")
            # Refrescar widgets
            _refresh_all_widgets(target_dir)
            event.acceptProposedAction()
            print("=== HANDLE EXTERNAL FILE DROP END ===")
            return True
        else:
            print("No files were processed")
            event.ignore()
            print("=== HANDLE EXTERNAL FILE DROP END ===")
            return False
    
    def _get_next_available_filename(self, target_path):
        """Obtener el siguiente nombre de archivo disponible"""
        base, ext = os.path.splitext(target_path)
        counter = 1
        
        while True:
            new_path = f"{base} ({counter}){ext}"
            if not os.path.exists(new_path):
                return new_path
            counter += 1
        
    def mousePressEvent(self, event):
        """Handle mouse press for drag start"""
        # Llamar al método de la clase base si existe
        if hasattr(super(), 'mousePressEvent'):
            super().mousePressEvent(event)
        
        # Solo capturar para drag si no es TreeWidget (ThumbnailView ahora maneja su propio drag)
        # Nota: ThumbnailView llama explícitamente a este método cuando necesita drag
        if not isinstance(self, TreeWidget) and event.button() == Qt.MouseButton.LeftButton:
            self.drag_start_position = event.position().toPoint()
            print(f"🖱️ Set drag_start_position to: {self.drag_start_position} in {self.__class__.__name__}")
    
    def mouseMoveEvent(self, event):
        """Handle mouse move for drag detection"""
        if not (event.buttons() & Qt.MouseButton.LeftButton):
            return
            
        if not hasattr(self, 'drag_start_position') or not self.drag_start_position:
            return
            
        # Check drag distance
        current_pos = event.position().toPoint()
        drag_distance = (current_pos - self.drag_start_position).manhattanLength()
        min_distance = QApplication.startDragDistance()
        
        print(f"🖱️ Mouse move in {self.__class__.__name__}: distance={drag_distance}, min={min_distance}")
        
        if drag_distance < min_distance:
            return
            
        print(f"🖱️ Drag threshold reached in {self.__class__.__name__}")
        
        # Check if widget has its own startDrag method (like FileTreeWidget)
        if hasattr(self, 'startDrag') and callable(getattr(self, 'startDrag')):
            # Use the widget's own startDrag method for internal drag & drop
            print(f"🖱️ Using widget's own startDrag method for {self.__class__.__name__}")
            self.startDrag(Qt.DropAction.CopyAction | Qt.DropAction.MoveAction)
        else:
            # Use the mixin's start_drag method as fallback
            print(f"🖱️ Using mixin's start_drag method for {self.__class__.__name__}")
            self.start_drag()
    
    def start_drag(self):
        """Start drag operation - implementar en subclases"""
        # Validate that widget has selectedItems method
        if not hasattr(self, 'selectedItems') or not callable(getattr(self, 'selectedItems')):
            return
        
        try:
            selected_items = self.selectedItems()
        except (AttributeError, TypeError):
            return
            
        if not selected_items:
            return
            
        file_paths = []
        for item in selected_items:
            file_path = item.data(0, Qt.ItemDataRole.UserRole)
            if file_path and os.path.exists(file_path):
                file_paths.append(file_path)
        
        if not file_paths:
            return
            
        # Create drag object
        drag = QDrag(self)
        mime_data = QMimeData()
        
        # Set file URLs for drag and drop
        urls = [QUrl.fromLocalFile(path) for path in file_paths]
        mime_data.setUrls(urls)
        
        drag.setMimeData(mime_data)
        
        # Set drag pixmap
        if len(file_paths) == 1:
            pixmap = self.icon_provider.get_icon(file_paths[0], 32).pixmap(32, 32)
        else:
            pixmap = QPixmap(32, 32)
            pixmap.fill(Qt.GlobalColor.blue)
            
        drag.setPixmap(pixmap)
        drag.setHotSpot(QPoint(16, 16))
        
        # Execute drag
        drop_action = drag.exec(Qt.DropAction.CopyAction | Qt.DropAction.MoveAction)
        
        if drop_action == Qt.DropAction.IgnoreAction:
            print("Arrastre cancelado")
        else:
            action_text = "movidos" if drop_action == Qt.DropAction.MoveAction else "copiados"
            print(f"Archivos {action_text}")
            
        # Emit signal if available
        if hasattr(self, 'files_dragged'):
            self.files_dragged.emit(file_paths)
    
    def dragEnterEvent(self, event):
        """Accept drag enter events"""
        mime_data = event.mimeData()
        if mime_data.hasUrls():
            print("Drag enter - accepting everything")
            event.acceptProposedAction()
        else:
            event.ignore()
    
    def dragMoveEvent(self, event):
        """Handle drag move events"""
        mime_data = event.mimeData()
        if mime_data.hasUrls():
            event.acceptProposedAction()
        else:
            event.ignore()
    
    
    def get_drop_target_directory(self):
        """Get target directory for drop - implementar en subclases"""
        print("=== BASE get_drop_target_directory CALLED ===")
        if hasattr(self, 'current_path') and self.current_path:
            print(f"Returning current_path: {self.current_path}")
            return self.current_path
        print("No current_path available")
        return None
    
    def get_next_available_filename(self, target_path):
        """Get next available filename when there are conflicts"""
        if not os.path.exists(target_path):
            return target_path
            
        base, ext = os.path.splitext(target_path)
        
        # Check if the filename already has a number in parentheses
        import re
        pattern = r'^(.+) \((\d+)\)$'
        match = re.match(pattern, base)
        
        if match:
            # File already has a number, increment it
            original_base = match.group(1)
            current_num = int(match.group(2))
            counter = current_num + 1
            
            while True:
                new_path = f"{original_base} ({counter}){ext}"
                if not os.path.exists(new_path):
                    return new_path
                counter += 1
        else:
            # No existing number, start with (1)
            counter = 1
            
            while True:
                new_path = f"{base} ({counter}){ext}"
                if not os.path.exists(new_path):
                    return new_path
                counter += 1
    
    def _move_or_copy_file(self, source_path, target_dir, modifiers):
        """Move or copy file based on modifiers - ALWAYS use Windows API"""
        print(f"=== MOVE/COPY FILE START (MAIN WINDOW) ===")
        print(f"Called from: {type(self).__name__}")
        print(f"Source path: {source_path}")
        print(f"Target dir: {target_dir}")
        print(f"Modifiers: {modifiers}")
        print(f"Source exists: {os.path.exists(source_path)}")
        print(f"Target dir exists: {os.path.exists(target_dir)}")
        
        try:
            filename = os.path.basename(source_path)
            target_path = os.path.join(target_dir, filename)
            
            print(f"Original target path: {target_path}")
            
            # Handle filename conflicts using the new function
            target_path = self.get_next_available_filename(target_path)
            print(f"Final target path: {target_path}")
            
            # Always use Windows API for all operations (no fallback to shutil)
            if modifiers == Qt.KeyboardModifier.ControlModifier:
                # Copy with Ctrl
                print("Performing COPY operation with Windows API...")
                success = copy_files_windows([source_path], os.path.dirname(target_path))
                if success:
                    print(f"Copied via Windows API: {source_path} -> {os.path.dirname(target_path)}")
                    print(f"Copy successful - target exists: {os.path.exists(target_path)}")
                else:
                    print(f"Windows API copy failed: {source_path}")
                    return False
            elif modifiers == Qt.KeyboardModifier.ShiftModifier:
                # Move with Shift
                print("Performing MOVE operation (Shift) with Windows API...")
                success = move_files_windows([source_path], os.path.dirname(target_path))
                if success:
                    print(f"Moved via Windows API: {source_path} -> {os.path.dirname(target_path)}")
                    print(f"Move successful - source exists: {os.path.exists(source_path)}")
                    print(f"Move successful - target exists: {os.path.exists(target_path)}")
                else:
                    print(f"Windows API move failed: {source_path}")
                    return False
            else:
                # Move (default - no modifiers)
                print("Performing MOVE operation (default) with Windows API...")
                success = move_files_windows([source_path], os.path.dirname(target_path))
                if success:
                    print(f"Moved via Windows API: {source_path} -> {os.path.dirname(target_path)}")
                    print(f"Move successful - source exists: {os.path.exists(source_path)}")
                    print(f"Move successful - target exists: {os.path.exists(target_path)}")
                else:
                    print(f"Windows API move failed: {source_path}")
                    return False
                
            print("=== MOVE/COPY FILE END ===")
            
            # Refresh all views after successful operation
            print("=== CHECKING FOR REFRESH_ALL_VIEWS ===")
            print(f"Has refresh_all_views: {hasattr(self, 'refresh_all_views')}")
            if hasattr(self, 'refresh_all_views'):
                print("Calling refresh_all_views...")
                self.refresh_all_views(source_path, target_dir)
                print("refresh_all_views completed")
            else:
                print("refresh_all_views method not found")
            print("=== END CHECKING FOR REFRESH_ALL_VIEWS ===")
            
            return True
            
        except Exception as e:
            print(f"Error moving/copying {source_path}: {e}")
            print(f"Error type: {type(e).__name__}")
            print("=== MOVE/COPY FILE END (ERROR) ===")
            return False
    
    def refresh_after_drop(self):
        """Refresh after drop - implementar en subclases"""
        if hasattr(self, 'load_files') and hasattr(self, 'current_path'):
            self.load_files(self.current_path)


class IconProvider:
    """Provides file and folder icons using Windows Shell API"""
    
    def __init__(self):
        self.icon_cache = {}
        self.thumbnail_cache = {}
        self.default_icon = None
        
    def get_icon(self, file_path, size=16):
        """Get icon for file or folder"""
        if not IS_WINDOWS:
            return self._get_fallback_icon(file_path, size)
            
        cache_key = (file_path, size)
        if cache_key in self.icon_cache:
            return self.icon_cache[cache_key]
            
        try:
            file_info = QFileInfo(file_path)
            is_dir = file_info.isDir()
            
            try:
                # Get file attributes
                if is_dir:
                    attributes = FILE_ATTRIBUTE_DIRECTORY
                else:
                    attributes = FILE_ATTRIBUTE_NORMAL
                    
                flags = SHGFI_ICON | SHGFI_USEFILEATTRIBUTES
                if size <= 16:
                    flags |= SHGFI_SMALLICON
                else:
                    flags |= SHGFI_LARGEICON
                    
                shfi = SHFILEINFOW()
                result = shell32.SHGetFileInfoW(
                    file_path, attributes, ctypes.byref(shfi), 
                    ctypes.sizeof(shfi), flags
                )
                
                # Validate API call result
                if result > 0 and shfi.hIcon:
                    # Convert HICON to PIL Image, then to QPixmap
                    pil_image = self._hicon_to_pil(shfi.hIcon, size)
                    if not user32.DestroyIcon(shfi.hIcon):
                        print(f"Warning: Failed to destroy icon handle for {file_path}")
                    
                    if pil_image:
                        pixmap = self._pil_to_qpixmap(pil_image)
                        if pixmap:
                            icon = QIcon(pixmap)
                            self.icon_cache[cache_key] = icon
                            return icon
                        
            except Exception as e:
                print(f"Error processing internal Qt data: {e}")
                return
                
        except Exception as e:
            print(f"Error getting icon: {e}")
            
        return self._get_fallback_icon(file_path, size)

    def get_thumbnail(self, file_path, size=128):
        """Get a Windows-style thumbnail preview when available."""
        cache_key = (file_path, size, "thumbnail")
        if cache_key in self.thumbnail_cache:
            return self.thumbnail_cache[cache_key]

        icon = None

        if IS_WINDOWS:
            pixmap = self._get_windows_thumbnail(file_path, size)
            if pixmap and not pixmap.isNull():
                icon = QIcon(pixmap)

        if icon is None and QFileInfo(file_path).isFile():
            pixmap = self._get_image_file_thumbnail(file_path, size)
            if pixmap and not pixmap.isNull():
                icon = QIcon(pixmap)

        if icon is None:
            icon = self.get_icon(file_path, size)

        self.thumbnail_cache[cache_key] = icon
        return icon

    def _get_windows_thumbnail(self, file_path, size):
        """Get a native Windows Shell thumbnail using IShellItemImageFactory."""
        if not IS_WINDOWS or not file_path or not os.path.exists(file_path):
            return None

        init_result = ole32.CoInitialize(None)
        should_uninitialize = init_result in (S_OK, S_FALSE)

        if init_result not in (S_OK, S_FALSE, RPC_E_CHANGED_MODE):
            return None

        shell_item = ctypes.c_void_p()
        hbitmap = wintypes.HBITMAP()

        try:
            result = shell32.SHCreateItemFromParsingName(
                file_path,
                None,
                ctypes.byref(IID_IShellItemImageFactory),
                ctypes.byref(shell_item),
            )
            if result != S_OK or not shell_item.value:
                return None

            factory = ctypes.cast(shell_item, ctypes.POINTER(IShellItemImageFactory))
            get_image = ctypes.WINFUNCTYPE(
                ctypes.HRESULT,
                ctypes.c_void_p,
                SIZE,
                ctypes.c_int,
                ctypes.POINTER(wintypes.HBITMAP),
            )(factory.contents.lpVtbl.contents.GetImage)

            result = get_image(
                ctypes.cast(factory, ctypes.c_void_p),
                SIZE(size, size),
                SIIGBF_BIGGERSIZEOK | SIIGBF_THUMBNAILONLY,
                ctypes.byref(hbitmap),
            )

            if result != S_OK or not hbitmap:
                result = get_image(
                    ctypes.cast(factory, ctypes.c_void_p),
                    SIZE(size, size),
                    SIIGBF_BIGGERSIZEOK,
                    ctypes.byref(hbitmap),
                )
                if result != S_OK or not hbitmap:
                    return None

            pil_image = self._hbitmap_to_pil(hbitmap)
            if not pil_image:
                return None

            return self._pil_to_qpixmap(pil_image)

        except Exception as e:
            print(f"Error getting Windows thumbnail: {e}")
            return None
        finally:
            if shell_item.value:
                try:
                    factory = ctypes.cast(shell_item, ctypes.POINTER(IShellItemImageFactory))
                    release = ctypes.WINFUNCTYPE(
                        ctypes.c_ulong,
                        ctypes.c_void_p,
                    )(factory.contents.lpVtbl.contents.Release)
                    release(ctypes.cast(factory, ctypes.c_void_p))
                except Exception:
                    pass

            if hbitmap:
                gdi32.DeleteObject(hbitmap)

            if should_uninitialize:
                ole32.CoUninitialize()

    def _hicon_to_pil(self, hicon: "wintypes.HICON", size: int = 16):
        """Convert Windows HICON to PIL Image - from working Tkinter version"""
        if not IS_WINDOWS or not hicon or not PIL_AVAILABLE:
            return None

        hdc = gdi32.CreateCompatibleDC(0)
        if not hdc:
            return None

        try:
            bmi = BITMAPINFO()
            bmi.bmiHeader.biSize = ctypes.sizeof(BITMAPINFOHEADER)
            bmi.bmiHeader.biWidth = size
            bmi.bmiHeader.biHeight = -size  # top-down
            bmi.bmiHeader.biPlanes = 1
            bmi.bmiHeader.biBitCount = 32
            bmi.bmiHeader.biCompression = BI_RGB

            bits_ptr = ctypes.c_void_p()
            hbmp = gdi32.CreateDIBSection(hdc, ctypes.byref(bmi), DIB_RGB_COLORS, ctypes.byref(bits_ptr), 0, 0)
            if not hbmp or not bits_ptr.value:
                return None

            old = gdi32.SelectObject(hdc, hbmp)
            try:
                ok = user32.DrawIconEx(hdc, 0, 0, hicon, size, size, 0, 0, DI_NORMAL)
                if not ok:
                    return None

                buf_len = size * size * 4
                raw = ctypes.string_at(bits_ptr.value, buf_len)
                img = Image.frombuffer("RGBA", (size, size), raw, "raw", "BGRA", 0, 1)
                return img
            finally:
                if old:
                    gdi32.SelectObject(hdc, old)
                gdi32.DeleteObject(hbmp)
        finally:
            gdi32.DeleteDC(hdc)
    
    def _hbitmap_to_pil(self, hbitmap):
        """Convert Windows HBITMAP to PIL Image."""
        if not IS_WINDOWS or not hbitmap or not PIL_AVAILABLE:
            return None

        bitmap = BITMAP()
        result = gdi32.GetObjectW(hbitmap, ctypes.sizeof(bitmap), ctypes.byref(bitmap))
        if not result:
            return None

        width = bitmap.bmWidth
        height = bitmap.bmHeight

        if width <= 0 or height <= 0:
            return None

        bmi = BITMAPINFO()
        bmi.bmiHeader.biSize = ctypes.sizeof(BITMAPINFOHEADER)
        bmi.bmiHeader.biWidth = width
        bmi.bmiHeader.biHeight = -height  # top-down
        bmi.bmiHeader.biPlanes = 1
        bmi.bmiHeader.biBitCount = 32
        bmi.bmiHeader.biCompression = BI_RGB

        buffer = ctypes.create_string_buffer(width * height * 4)
        hdc = gdi32.CreateCompatibleDC(0)
        if not hdc:
            return None

        try:
            result = gdi32.GetDIBits(
                hdc,
                hbitmap,
                0,
                height,
                buffer,
                ctypes.byref(bmi),
                DIB_RGB_COLORS,
            )
            if not result:
                return None

            image = Image.frombuffer("RGBA", (width, height), buffer, "raw", "BGRA", 0, 1)
            return image.copy()
        finally:
            gdi32.DeleteDC(hdc)

    def _get_image_file_thumbnail(self, file_path, size):
        """Fallback preview for image files when Shell thumbnail is unavailable."""
        if not PIL_AVAILABLE:
            return None
            
        try:
            with Image.open(file_path) as image:
                image = image.convert("RGBA")
                resample = Image.Resampling.LANCZOS if hasattr(Image, "Resampling") else Image.LANCZOS
                image.thumbnail((size, size), resample)

                canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
                x = (size - image.width) // 2
                y = (size - image.height) // 2
                canvas.paste(image, (x, y), image)

                return self._pil_to_qpixmap(canvas)
        except Exception:
            return None

    def _pil_to_qpixmap(self, pil_image: Image.Image) -> QPixmap:
        """Convert PIL Image to QPixmap"""
        if not pil_image:
            return None
            
        # Convert PIL Image to bytes
        width, height = pil_image.size
        if pil_image.mode != "RGBA":
            pil_image = pil_image.convert("RGBA")
            
        # Create QPixmap from PIL Image
        bytes_per_line = width * 4
        qimage = QImage(pil_image.tobytes(), width, height, bytes_per_line, QImage.Format.Format_RGBA8888)
        return QPixmap.fromImage(qimage)
    
    def _create_fallback_pixmap(self, size):
        """Create a fallback pixmap when icon conversion fails"""
        pixmap = QPixmap(size, size)
        pixmap.fill(Qt.GlobalColor.transparent)
        
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        
        if size <= 16:
            # Small icon - simple design
            painter.setBrush(Qt.GlobalColor.lightGray)
            painter.setPen(Qt.GlobalColor.darkGray)
            painter.drawRect(1, 1, size-2, size-2)
        else:
            # Larger icon - more detailed
            painter.setBrush(Qt.GlobalColor.blue)
            painter.setPen(Qt.GlobalColor.black)
            painter.drawRect(2, 2, size-4, size-4)
            
        painter.end()
        return pixmap
    
    def _get_fallback_icon(self, file_path, size):
        """Fallback icon for non-Windows or error cases"""
        pixmap = QPixmap(size, size)
        pixmap.fill(Qt.GlobalColor.transparent)
        
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        
        # Simple folder/file icon
        file_info = QFileInfo(file_path)
        if file_info.isDir():
            # Draw folder
            painter.setBrush(Qt.GlobalColor.yellow)
            painter.setPen(Qt.GlobalColor.black)
            painter.drawRect(2, 4, size-4, size-6)
            painter.drawRect(0, 2, size-2, size-4)
        else:
            # Draw file
            painter.setBrush(Qt.GlobalColor.white)
            painter.setPen(Qt.GlobalColor.black)
            painter.drawRect(2, 0, size-4, size-2)
            painter.drawLine(2, 4, size-2, 4)
            
        painter.end()
        return QIcon(pixmap)


class ThumbnailView(DragDropMixin, QListWidget):
    """Custom list widget for thumbnail view con drag & drop centralizado"""
    
    files_dragged = pyqtSignal(list)
    folder_double_clicked = pyqtSignal(str)
    
    def __init__(self, parent=None):
        QListWidget.__init__(self, parent)
        # Initialize DragDropMixin
        DragDropMixin.__init__(self)
        
        # Agregar _is_valid_mime_data directamente si no existe
        if not hasattr(self, '_is_valid_mime_data'):
            print("Adding _is_valid_mime_data method directly to ThumbnailView")
            def _is_valid_mime_data_impl(mime_data):
                if not mime_data:
                    return False
                has_urls = mime_data.hasUrls()
                has_internal = mime_data.hasFormat('application/x-qabstractitemmodeldatalist')
                return has_urls or has_internal
            self._is_valid_mime_data = _is_valid_mime_data_impl
        
        self.setViewMode(QListWidget.ViewMode.IconMode)
        self.setResizeMode(QListWidget.ResizeMode.Adjust)
        self.setIconSize(QSize(128, 128))
        
        # Enable multiple selection
        self.setSelectionMode(QListWidget.SelectionMode.ExtendedSelection)
        print("ThumbnailView: Extended selection enabled for multiple file selection")
        
        # Configuración específica de thumbnails
        self.icon_provider = IconProvider()
        
        # Drag and drop configurado directamente arriba
        
        # Rubber band selection
        self.rubber_band = None
        self.rubber_band_origin = None
        self.rubber_band_selection = False
        self.rubber_band_rect = None
        
        # Habilitar tracking del mouse para rubber band
        self.setMouseTracking(True)
        
        # Drag and drop highlighting
        self.drag_target_item = None
        self.original_background = None
        self.setStyleSheet("""
            QListWidget::item {
                padding: 6px 8px 10px 8px;
                margin: 2px;
            }
        """)
        
        self.current_path = ""
        self.icon_provider = IconProvider()
        
        # Connect signals - MOVED TO __init__
        print("Connecting itemDoubleClicked signal in ThumbnailView __init__")
        self.itemDoubleClicked.connect(self.on_item_double_clicked)
        print("itemDoubleClicked signal connected successfully in __init__")
        
        # Habilitar drag y drop con configuración completa del mixin
        self.setup_drag_drop()
    
    def _create_drag_pixmap(self, file_paths, selected_items):
        """Crear pixmap para drag - específico para thumbnails"""
        try:
            if len(file_paths) == 1:
                # Usar icon provider para thumbnails
                return self.icon_provider.get_icon(file_paths[0], 32).pixmap(32, 32)
            else:
                # Múltiples archivos - pixmap azul
                from PyQt6.QtGui import QPixmap
                from PyQt6.QtCore import Qt
                pixmap = QPixmap(32, 32)
                pixmap.fill(Qt.GlobalColor.blue)
                return pixmap
        except Exception as e:
            print(f"Error creating thumbnail drag pixmap: {e}")
            return super()._create_drag_pixmap(file_paths, selected_items)
    
    def _get_item_text(self, item):
        """Obtener texto del item - específico para QListWidget"""
        return item.text()
    
    def startDrag(self, supported_actions):
        """Override startDrag para ThumbnailView - versión refactorizada y mejorada"""
        print("🖼️ === THUMBNAILVIEW START DRAG (REFACTORED) === 🖼️")
        print("🖼️🖼️🖼️ THUMBNAILVIEW START DRAG CALLED 🖼️🖼️🖼️")
        print(f"Supported actions: {supported_actions}")
        
        from datetime import datetime
        
        try:
            # Obtener y validar items seleccionados
            selected_items = self.selectedItems()
            if not selected_items:
                print("✗ No selected items for drag")
                return
            
            print(f"✓ Selected {len(selected_items)} items for drag")
            
            # Extraer y validar paths de los items
            file_paths = []
            invalid_items = []
            
            for i, item in enumerate(selected_items):
                item_path = item.data(Qt.ItemDataRole.UserRole)
                if item_path and os.path.exists(item_path):
                    file_paths.append(item_path)
                    print(f"  ✓ Item {i+1}: {item_path}")
                else:
                    invalid_path = item_path or "None"
                    invalid_items.append(f"Item {i+1}: {invalid_path}")
                    print(f"  ✗ Item {i+1}: {invalid_path} (invalid or not found)")
            
            if invalid_items:
                print(f"⚠ Warning: {len(invalid_items)} invalid items skipped")
            
            if not file_paths:
                print("✗ No valid file paths for drag")
                return
            
            print(f"✓ Valid file paths for drag: {file_paths}")
            
            # Determinar operación inicial con logging mejorado
            drag_start = datetime.now()
            self.drag_operation = self._determine_drag_operation()
            operation_time = (datetime.now() - drag_start).total_seconds()
            print(f"✓ Operation determined: {self.drag_operation} (in {operation_time:.3f}s)")
            
            # Crear tooltip con información detallada
            tooltip_start = datetime.now()
            tooltip_text = self._create_drag_tooltip(file_paths, self.drag_operation)
            tooltip_time = (datetime.now() - tooltip_start).total_seconds()
            print(f"✓ Drag tooltip created: {tooltip_text} (in {tooltip_time:.3f}s)")
            
            # Establecer cursor según operación
            cursor_start = datetime.now()
            self._set_drag_cursor(self.drag_operation)
            cursor_time = (datetime.now() - cursor_start).total_seconds()
            print(f"✓ Cursor set for {self.drag_operation} (in {cursor_time:.3f}s)")
            
            # Crear drag con configuración completa
            drag_creation_start = datetime.now()
            drag = QDrag(self)
            mime_data = QMimeData()
            
            # Agregar URLs con validación
            urls = [QUrl.fromLocalFile(path) for path in file_paths]
            mime_data.setUrls(urls)
            print(f"✓ Added {len(urls)} URLs to MIME data")
            
            # Agregar datos internos para drag dentro de la aplicación
            if self._should_generate_internal_data():
                internal_start = datetime.now()
                self._add_internal_mime_data(mime_data, selected_items)
                internal_time = (datetime.now() - internal_start).total_seconds()
                print(f"✓ Added internal MIME data (in {internal_time:.3f}s)")
            
            drag.setMimeData(mime_data)
            
            # Configurar pixmap específico para thumbnails
            pixmap_start = datetime.now()
            pixmap = self._create_drag_pixmap(file_paths, selected_items)
            if pixmap:
                drag.setPixmap(pixmap)
                drag.setHotSpot(QPoint(pixmap.width()//2, pixmap.height()//2))
                print(f"✓ Drag pixmap configured: {pixmap.width()}x{pixmap.height()}")
            else:
                print("⚠ No drag pixmap created")
            
            drag_creation_time = (datetime.now() - drag_creation_start).total_seconds()
            print(f"✓ Drag object created (in {drag_creation_time:.3f}s)")
            
            # Mostrar tooltip inicial
            cursor_pos = QCursor.pos()
            self._show_drag_tooltip(self.mapFromGlobal(cursor_pos), tooltip_text)
            
            # Ejecutar drag con medición de tiempo
            print("🚀 Executing drag operation...")
            exec_start = datetime.now()
            drop_action = drag.exec(supported_actions)
            exec_time = (datetime.now() - exec_start).total_seconds()
            print(f"✓ Drag execution completed: {drop_action} (in {exec_time:.3f}s)")
            
            # Limpieza final
            cleanup_start = datetime.now()
            self._hide_drag_tooltip()
            if hasattr(self, 'unsetCursor'):
                self.unsetCursor()
            cleanup_time = (datetime.now() - cleanup_start).total_seconds()
            print(f"✓ Cleanup completed (in {cleanup_time:.3f}s)")
            
            # Resumen final
            total_time = (datetime.now() - drag_start).total_seconds()
            print(f"\n=== DRAG SUMMARY ===")
            print(f"Total drag time: {total_time:.3f}s")
            print(f"Files dragged: {len(file_paths)}")
            print(f"Operation: {self.drag_operation}")
            print(f"Drop action: {drop_action}")
            print("=== THUMBNAILVIEW START DRAG END ===")
            
        except Exception as e:
            print(f"✗ CRITICAL ERROR in ThumbnailView startDrag: {e}")
            import traceback
            print(f"Traceback: {traceback.format_exc()}")
    
    def _determine_drag_operation(self):
        """Determinar operación basada en modificadores de teclado - versión refactorizada y mejorada"""
        print(f"=== THUMBNAILVIEW DETERMINING DRAG OPERATION ===")
        
        try:
            from PyQt6.QtCore import Qt
            
            modifiers = QApplication.keyboardModifiers()
            print(f"Keyboard modifiers detected: {modifiers}")
            
            # Mapeo claro de modificadores a operaciones
            operation_map = {
                (Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.ShiftModifier): 'link',
                Qt.KeyboardModifier.ControlModifier: 'copy',
                Qt.KeyboardModifier.ShiftModifier: 'move'
            }
            
            operation = operation_map.get(modifiers, 'move')
            
            # Logging detallado de la decisión
            if operation == 'link':
                print("  → Ctrl+Shift detected: Creating shortcut/link")
            elif operation == 'copy':
                print("  → Ctrl detected: Copy operation")
            elif operation == 'move' and modifiers == Qt.KeyboardModifier.ShiftModifier:
                print("  → Shift detected: Explicit move operation")
            else:
                print("  → No modifiers: Default move operation")
            
            print(f"✓ Determined operation: {operation}")
            print("=== THUMBNAILVIEW DRAG OPERATION DETERMINATION SUCCESS ===")
            return operation
                
        except Exception as e:
            print(f"✗ ERROR determining drag operation: {e}")
            import traceback
            print(f"Traceback: {traceback.format_exc()}")
            print("→ Falling back to default: move")
            return 'move'
    
    def _create_drag_tooltip(self, file_paths, operation='move'):
        """Crear tooltip durante drag con información de archivos y operación"""
        try:
            from PyQt6.QtCore import Qt
            
            # Preparar información de archivos
            self.drag_files_info = []
            for path in file_paths:
                filename = os.path.basename(path)
                is_dir = os.path.isdir(path)
                self.drag_files_info.append({
                    'name': filename,
                    'path': path,
                    'is_dir': is_dir
                })
            
            # Determinar texto del tooltip
            if len(file_paths) == 1:
                file_info = self.drag_files_info[0]
                operation_text = self._get_operation_text(operation)
                tooltip_text = f"{operation_text} {file_info['name']}"
            else:
                file_count = len(file_paths)
                dir_count = sum(1 for info in self.drag_files_info if info['is_dir'])
                file_count_only = file_count - dir_count
                
                operation_text = self._get_operation_text(operation)
                if dir_count > 0 and file_count_only > 0:
                    tooltip_text = f"{operation_text} {file_count_only} archivos y {dir_count} carpetas"
                elif dir_count > 0:
                    tooltip_text = f"{operation_text} {dir_count} carpetas"
                else:
                    tooltip_text = f"{operation_text} {file_count_only} archivos"
            
            return tooltip_text
            
        except Exception as e:
            print(f"Error creating drag tooltip: {e}")
            return "Arrastrando archivos..."
    
    def _get_operation_text(self, operation):
        """Obtener texto descriptivo de la operación"""
        operation_texts = {
            'move': 'Mover',
            'copy': 'Copiar',
            'link': 'Crear acceso directo de'
        }
        return operation_texts.get(operation, 'Mover')
    
    def _set_drag_cursor(self, operation='move'):
        """Establecer cursor dinámico según la operación"""
        try:
            from PyQt6.QtGui import QCursor
            from PyQt6.QtCore import Qt
            
            # Determinar cursor según operación
            if operation == 'copy':
                cursor = QCursor(Qt.CursorShape.DragCopyCursor)
            elif operation == 'link':
                cursor = QCursor(Qt.CursorShape.DragLinkCursor)
            else:  # move
                cursor = QCursor(Qt.CursorShape.DragMoveCursor)
            
            # Aplicar cursor
            if hasattr(self, 'setCursor'):
                self.setCursor(cursor)
            
            print(f"Set drag cursor for operation: {operation}")
            
        except Exception as e:
            print(f"Error setting drag cursor: {e}")
    
    def _should_generate_internal_data(self):
        """Determinar si se deben generar datos internos para drag & drop"""
        # Para ThumbnailView, siempre generar datos internos para permitir drag dentro de la aplicación
        return True
    
    def _add_internal_mime_data(self, mime_data, selected_items):
        """Agregar datos MIME internos - método base"""
        try:
            from PyQt6.QtCore import QDataStream, QIODevice, QByteArray
            data = QByteArray()
            stream = QDataStream(data, QIODevice.OpenModeFlag.WriteOnly)
            
            for item in selected_items:
                # Escribir row y column
                if hasattr(self, 'indexOfTopLevelItem'):
                    row = self.indexOfTopLevelItem(item)
                elif hasattr(self, 'row'):
                    row = self.row(item)
                else:
                    row = 0
                
                stream.writeInt32(row)
                stream.writeInt32(0)
                
                # Escribir roles
                roles = {
                    Qt.ItemDataRole.DisplayRole: self._get_item_text(item),
                    Qt.ItemDataRole.UserRole: item.data(Qt.ItemDataRole.UserRole) if hasattr(item, 'data') else None,
                    Qt.ItemDataRole.UserRole + 1: item.data(Qt.ItemDataRole.UserRole + 1) if hasattr(item, 'data') else None
                }
                
                stream.writeInt32(len(roles))
                for role, value in roles.items():
                    if value is not None:
                        stream.writeInt32(int(role))
                        if isinstance(value, str):
                            stream.writeQString(value)
                        else:
                            stream.writeQString(str(value))
            
            mime_data.setData('application/x-qabstractitemmodeldatalist', data)
            print(f"Generated internal Qt data: {len(data)} bytes")
            
        except Exception as e:
            print(f"Error generating internal Qt data: {e}")
    
    def _show_drag_tooltip(self, position, text):
        """Mostrar tooltip durante drag - implementación simple para ThumbnailView"""
        # Para ThumbnailView, no mostramos tooltip durante el drag para evitar interferencias
        pass
    
    def _hide_drag_tooltip(self):
        """Ocultar tooltip durante drag - implementación simple para ThumbnailView"""
        # Para ThumbnailView, no mostramos tooltip durante el drag para evitar interferencias
        pass
    
    def dropEvent(self, event):
        """Handle drop events for ThumbnailView"""
        print("🖼️ === THUMBNAILVIEW DROP EVENT START === 🖼️")
        print(f"Drop position: {event.position().toPoint()}")
        print(f"Mime data formats: {event.mimeData().formats()}")
        
        try:
            # Procesar el drop directamente usando el handler universal
            mime_data = event.mimeData()
            
            if not self._is_valid_mime_data(mime_data):
                print("No valid MIME data in drop")
                event.ignore()
                print("🖼️ === THUMBNAILVIEW DROP EVENT END === 🖼️")
                return
            
            # Determinar archivos a procesar
            external_files = UniversalDragDropHandler.extract_external_files(mime_data)
            internal_files = []
            
            if not external_files and mime_data.hasFormat('application/x-qabstractitemmodeldatalist'):
                internal_files = UniversalDragDropHandler.extract_internal_files(mime_data)
            
            all_files = external_files if external_files else internal_files
            
            if not all_files:
                print("No valid files in drop")
                event.ignore()
                print("🖼️ === THUMBNAILVIEW DROP EVENT END === 🖼️")
                return
            
            print(f"Processing {len(all_files)} files in ThumbnailView")
            
            # Determinar operación
            operation = 'move'  # Default operation
            if event.buttons() & Qt.MouseButton.RightButton:
                # Para botón derecho, podríamos mostrar menú contextual, pero por ahora usamos move
                operation = 'move'
            else:
                # Botón izquierdo - usar operación determinada por modificadores
                modifiers = QApplication.keyboardModifiers()
                if modifiers == Qt.KeyboardModifier.ControlModifier:
                    operation = 'copy'
                elif modifiers == Qt.KeyboardModifier.ShiftModifier:
                    operation = 'move'
                else:
                    operation = 'move'
            
            print(f"Operation: {operation}")
            
            # Manejar el drop directamente usando el handler universal
            try:
                # Obtener directorio target
                target_dir = UniversalDragDropHandler.get_target_directory(self)
                if not target_dir:
                    print("No valid target directory")
                    event.ignore()
                    print("🖼️ === THUMBNAILVIEW DROP EVENT END === 🖼️")
                    return
                
                print(f"Target directory: {target_dir}")
                
                # Ejecutar operación
                success = UniversalDragDropHandler.handle_file_operation(all_files, target_dir, operation)
                
                if success:
                    print("✓ Drop processed successfully")
                    # Refrescar widgets
                    UniversalDragDropHandler.refresh_after_operation(target_dir)
                    event.acceptProposedAction()
                else:
                    print("✗ Drop processing failed")
                    event.ignore()
                    
            except Exception as e:
                print(f"✗ Error processing drop: {e}")
                import traceback
                print(f"Traceback: {traceback.format_exc()}")
                event.ignore()
            
            print("🖼️ === THUMBNAILVIEW DROP EVENT END === 🖼️")
            
        except Exception as e:
            print(f"✗ Error in ThumbnailView dropEvent: {e}")
            import traceback
            print(f"Traceback: {traceback.format_exc()}")
            event.ignore()
    
    # Métodos para Rubber Band Selection
    def mousePressEvent(self, event):
        """Manejar presión del mouse para rubber band selection"""
        if event.button() == Qt.MouseButton.LeftButton:
            # Verificar si estamos sobre un item
            item = self.itemAt(event.position().toPoint())
            
            if not item:
                # Iniciar rubber band selection en espacio vacío
                self.rubber_band_selection = True
                self.rubber_band_origin = event.position().toPoint()
                self.rubber_band_rect = None
                
                # Limpiar selección actual si no hay modificadores
                modifiers = QApplication.keyboardModifiers()
                if not (modifiers & Qt.KeyboardModifier.ControlModifier or modifiers & Qt.KeyboardModifier.ShiftModifier):
                    self.clearSelection()
                
                print(f"Rubber band selection started at: {self.rubber_band_origin}")
            else:
                # Comportamiento normal si hay item - permitir drag normal
                self.rubber_band_selection = False
                # Llamar explícitamente al mousePressEvent de DragDropMixin para configurar drag_start_position
                DragDropMixin.mousePressEvent(self, event)
        else:
            super().mousePressEvent(event)
    
    def mouseMoveEvent(self, event):
        """Manejar movimiento del mouse para rubber band selection"""
        if self.rubber_band_selection and self.rubber_band_origin:
            # Actualizar rectángulo del rubber band
            current_pos = event.position().toPoint()
            self.rubber_band_rect = QRect(
                min(self.rubber_band_origin.x(), current_pos.x()),
                min(self.rubber_band_origin.y(), current_pos.y()),
                abs(current_pos.x() - self.rubber_band_origin.x()),
                abs(current_pos.y() - self.rubber_band_origin.y())
            )
            
            # Seleccionar items dentro del rectángulo
            self._select_items_in_rubber_band()
            
            # Forzar repintado
            self.viewport().update()
        else:
            # Permitir drag normal cuando no estamos en rubber band selection
            # Llamar explícitamente al mouseMoveEvent de DragDropMixin para el drag
            DragDropMixin.mouseMoveEvent(self, event)
    
    def mouseReleaseEvent(self, event):
        """Manejar liberación del mouse para rubber band selection"""
        if event.button() == Qt.MouseButton.LeftButton and self.rubber_band_selection:
            print(f"Rubber band selection ended")
            self.rubber_band_selection = False
            self.rubber_band_origin = None
            self.rubber_band_rect = None
            
            # Forzar repintado para limpiar el rubber band
            self.viewport().update()
        else:
            super().mouseReleaseEvent(event)
    
    def paintEvent(self, event):
        """Dibujar rubber band selection"""
        super().paintEvent(event)
        
        if self.rubber_band_selection and self.rubber_band_rect and self.rubber_band_rect.isValid():
            # Dibujar rectángulo traslúcido
            painter = QPainter(self.viewport())
            painter.setPen(QPen(QColor(100, 180, 255), 1, Qt.PenStyle.DashLine))
            painter.setBrush(QBrush(QColor(100, 180, 255, 50)))  # Azul semi-transparente
            painter.drawRect(self.rubber_band_rect)
            painter.end()
    
    def _select_items_in_rubber_band(self):
        """Seleccionar items dentro del rectángulo del rubber band - versión refactorizada y mejorada"""
        print(f"=== RUBBER BAND SELECTION START ===")
        print(f"Rubber band rect: {self.rubber_band_rect}")
        
        if not self.rubber_band_rect or not self.rubber_band_rect.isValid():
            print("✗ Invalid rubber band rectangle")
            return
        
        from datetime import datetime
        selection_start = datetime.now()
        
        try:
            # Obtener modifiers para determinar comportamiento de selección
            modifiers = QApplication.keyboardModifiers()
            is_control = modifiers & Qt.KeyboardModifier.ControlModifier
            is_shift = modifiers & Qt.KeyboardModifier.ShiftModifier
            
            print(f"Keyboard modifiers - Control: {bool(is_control)}, Shift: {bool(is_shift)}")
            
            # Items actualmente seleccionados para modo de adición (usar lista en lugar de set)
            current_selection = list(self.selectedItems())
            print(f"Current selection count: {len(current_selection)}")
            
            # Estadísticas de selección
            total_items = self.count()
            items_in_band = 0
            items_selected = 0
            items_deselected = 0
            
            for i in range(total_items):
                item = self.item(i)
                if not item:
                    continue
                
                # Obtener rectángulo del item
                item_rect = self.visualItemRect(item)
                
                # Verificar si el item intersecta con el rubber band
                if self.rubber_band_rect.intersects(item_rect):
                    items_in_band += 1
                    is_selected = item.isSelected()
                    
                    if is_control:
                        # Modo Control: toggle selección
                        if item in current_selection:
                            item.setSelected(False)
                            items_deselected += 1
                            print(f"  ✗ Item {i}: DESELECTED (Control toggle)")
                        else:
                            item.setSelected(True)
                            items_selected += 1
                            print(f"  ✓ Item {i}: SELECTED (Control toggle)")
                    elif is_shift:
                        # Modo Shift: agregar a selección
                        if not is_selected:
                            item.setSelected(True)
                            items_selected += 1
                            print(f"  ✓ Item {i}: SELECTED (Shift add)")
                    else:
                        # Modo normal: seleccionar
                        if not is_selected:
                            item.setSelected(True)
                            items_selected += 1
                            print(f"  ✓ Item {i}: SELECTED (Normal)")
                elif not is_control and not is_shift:
                    # Deseleccionar items fuera del rubber band en modo normal
                    if item.isSelected():
                        item.setSelected(False)
                        items_deselected += 1
                        print(f"  ✗ Item {i}: DESELECTED (Normal mode)")
            
            # Resumen de operación
            selection_time = (datetime.now() - selection_start).total_seconds()
            print(f"\n=== RUBBER BAND SELECTION SUMMARY ===")
            print(f"Total items processed: {total_items}")
            print(f"Items in rubber band: {items_in_band}")
            print(f"Items selected: {items_selected}")
            print(f"Items deselected: {items_deselected}")
            print(f"Selection time: {selection_time:.3f}s")
            print("=== RUBBER BAND SELECTION END ===")
            
        except Exception as e:
            print(f"✗ ERROR in rubber band selection: {e}")
            import traceback
            print(f"Traceback: {traceback.format_exc()}")
    
    # Todos los métodos DND ahora están heredados de DragDropMixin
# Solo mantenemos métodos específicos para thumbnails
    
    # dragEnterEvent eliminado - ahora usa la implementación mejorada de abajo
    
    def dragMoveEvent(self, event):
        """Handle drag move events with visual feedback"""
        mime_data = event.mimeData()
        if self._is_valid_mime_data(mime_data):
            # Get item under cursor
            pos = event.position().toPoint()
            item = self.itemAt(pos)
            
            # Check if we're over empty space or outside widget bounds
            widget_rect = self.rect()
            if not widget_rect.contains(pos):
                print("Thumbnail drag move - cursor outside widget, allowing propagation")
                print(f"Cursor pos: {pos}, widget rect: {widget_rect}")
                self._clear_highlight()
                
                # If outside widget bounds, let Qt handle the event propagation
                event.ignore()
                print("Thumbnail drag move - event ignored, Qt will propagate")
                return
            elif not item:
                print("Thumbnail drag move - cursor over empty space, accepting drop")
                print(f"Cursor pos: {pos}, widget rect: {widget_rect}")
                self._clear_highlight()
                
                # Accept drop in empty space (area without items)
                event.acceptProposedAction()
                return
            
            # Clear previous highlight
            if self.drag_target_item and self.drag_target_item != item:
                self._clear_highlight()
            
            # Highlight new target item (only folders)
            if item and item != self.drag_target_item:
                path = item.data(Qt.ItemDataRole.UserRole + 1)  # is_dir flag
                if path:  # Only highlight folders
                    self._highlight_item(item)
            
            event.acceptProposedAction()
        else:
            # Permitir drop en área vacía del ThumbnailView
            self._clear_highlight()
            event.acceptProposedAction()
    
    def dragEnterEvent(self, event):
        """Accept drag enter events - enhanced for external files"""
        print("=== THUMBNAIL DRAG ENTER EVENT START ===")
        mime_data = event.mimeData()
        
        # Usar handler universal para extraer archivos externos
        external_files = UniversalDragDropHandler.extract_external_files(mime_data)
        
        if external_files or mime_data.hasFormat('application/x-qabstractitemmodeldatalist'):
            print("Thumbnail drag enter - accepting")
            event.acceptProposedAction()
        else:
            print("Thumbnail drag enter - ignoring")
            event.ignore()
        print("=== THUMBNAIL DRAG ENTER EVENT END ===")

    def _highlight_item(self, item):
        """Highlight folder item during drag"""
        self.drag_target_item = item
        self.original_background = item.background()
        item.setBackground(QColor(144, 238, 144, 100))
        print(f"Highlighting drop target in Thumbnails: {item.text()}")

    def _clear_highlight(self):
        """Clear highlight from previous target"""
        if self.drag_target_item and self.original_background:
            try:
                self.drag_target_item.setBackground(self.original_background)
                print("Cleared drop target highlight in Thumbnails")
            except RuntimeError:
                print("Item was deleted, clearing references in Thumbnails")
        
        self.drag_target_item = None
        self.original_background = None
    
    def _refresh_tree(self):
        """Refresh tree after drop"""
        # Clear any remaining highlight
        self._clear_highlight()
        
        # Reload current directory
        if hasattr(self, 'current_path') and self.current_path and self.current_path != "":
            print(f"Refreshing FileTreeWidget with current_path: {self.current_path}")
            self.load_files(self.current_path)
        else:
            # Fallback: try to get path from first item
            if self.topLevelItemCount() > 0:
                first_item = self.topLevelItem(0)
                if first_item:
                    # Get parent directory of first item
                    item_path = first_item.data(0, Qt.ItemDataRole.UserRole)
                    if item_path:
                        parent_dir = os.path.dirname(item_path)
                        print(f"Refreshing FileTreeWidget with fallback path: {parent_dir}")
                        self.load_files(parent_dir)
                    else:
                        print("No item path available for refresh")
                else:
                    print("No first item available for refresh")
            else:
                print("No items available for refresh")
    
    def get_drop_target_directory(self):
        """Get target directory for drop - check item under cursor"""
        pos = self.mapFromGlobal(QCursor.pos())
        item = self.itemAt(pos)
        
        if item:
            # Get path from the thumbnail item
            full_path = item.data(Qt.ItemDataRole.UserRole)
            is_dir = item.data(Qt.ItemDataRole.UserRole + 1)
            if full_path and is_dir and os.path.isdir(full_path):
                return full_path
        
        # Fallback to current path if no folder under cursor
        return self.current_path
    
    def load_files(self, path):
        """Load files in thumbnail view"""
        self.clear()
        self.current_path = path
        
        try:
            directory = QDir(path)
            if not directory.exists():
                return
                
            # Show directories first
            directories = directory.entryList(
                QDir.Filter.Dirs | QDir.Filter.NoDotAndDotDot,
                QDir.SortFlag.Name | QDir.SortFlag.IgnoreCase
            )
            
            for dir_name in directories:
                self._add_item(dir_name, True)
                
            # Then show files (including .lnk files)
            files = directory.entryList(
                QDir.Filter.Files | QDir.Filter.System | QDir.Filter.Hidden,
                QDir.SortFlag.Name | QDir.SortFlag.IgnoreCase
            )
            
            for file_name in files:
                self._add_item(file_name, False)
                
        except Exception as e:
            print(f"Error loading files: {e}")
    
    def _add_item(self, name, is_directory):
        """Add an item to the thumbnail view"""
        full_path = os.path.join(self.current_path, name)
        file_info = QFileInfo(full_path)
        
        # Get thumbnail/icon using Windows thumbnail mode when available
        icon = self.icon_provider.get_thumbnail(full_path, 128)
        
        # Create list item
        item = QListWidgetItem()
        item.setText(name)
        item.setIcon(icon)
        item.setData(Qt.ItemDataRole.UserRole, full_path)
        item.setData(Qt.ItemDataRole.UserRole + 1, is_directory)
        
        self.addItem(item)
    
    def on_item_double_clicked(self, item):
        """Handle double click on item"""
        print("=== THUMBNAIL DOUBLE CLICK START ===")
        path = item.data(Qt.ItemDataRole.UserRole)
        is_dir = item.data(Qt.ItemDataRole.UserRole + 1)
        
        print(f"Double clicked item: {item.text() if item else 'None'}")
        print(f"Path: {path}")
        print(f"Is_dir flag: {is_dir}")
        print(f"Path exists: {os.path.exists(path) if path else 'False'}")
        print(f"Path is dir: {os.path.isdir(path) if path else 'False'}")
        
        if is_dir and path and os.path.isdir(path):
            print(f"Emitting folder_double_clicked for: {path}")
            self.folder_double_clicked.emit(path)
        elif path and os.path.isfile(path):
            print(f"Opening file: {path}")
            try:
                if IS_WINDOWS:
                    os.startfile(path)
                else:
                    import subprocess
                    subprocess.run(["xdg-open", path])
            except Exception as e:
                print(f"Error opening file: {e}")
        else:
            print(f"Cannot handle item - path: {path}, is_dir: {is_dir}")
        
        print("=== THUMBNAIL DOUBLE CLICK END ===")

    def cut_selected_items(self):
        """Cut selected items (copy + mark for deletion)"""
        self.copy_selected_items()
        # Store cut items for later paste operation
        if hasattr(self.parent(), 'cut_files'):
            self.parent().cut_files = [item.data(Qt.ItemDataRole.UserRole) 
                                     for item in self.selectedItems() 
                                     if item.data(Qt.ItemDataRole.UserRole) and 
                                        os.path.exists(item.data(Qt.ItemDataRole.UserRole))]

    def _find_drag_drop_target(self, widget):
        """Find the actual drag-drop capable widget in the widget hierarchy"""
        if not widget:
            return None
        
        # Check if this widget can accept drops
        if hasattr(widget, 'acceptDrops') and widget.acceptDrops():
            # Check for specific widget types that handle drag&drop
            if isinstance(widget, (TreeWidget, FileTreeWidget, BreadcrumbWidget)):
                return widget
            # Also check if it has drag/drop methods
            if hasattr(widget, 'dragEnterEvent') and hasattr(widget, 'dropEvent'):
                return widget
        
        # Check parent widgets
        parent = widget.parent()
        while parent:
            if hasattr(parent, 'acceptDrops') and parent.acceptDrops():
                if isinstance(parent, (TreeWidget, FileTreeWidget, BreadcrumbWidget)):
                    return parent
                if hasattr(parent, 'dragEnterEvent') and hasattr(parent, 'dropEvent'):
                    return parent
            parent = parent.parent()
        
        # Check child widgets
        def check_children_recursive(parent_widget):
            if not parent_widget:
                return None
            
            for child in parent_widget.children():
                if hasattr(child, 'acceptDrops') and child.acceptDrops():
                    if isinstance(child, (TreeWidget, FileTreeWidget, BreadcrumbWidget)):
                        return child
                    if hasattr(child, 'dragEnterEvent') and hasattr(child, 'dropEvent'):
                        return child
                
                # Recursively check children
                result = check_children_recursive(child)
                if result:
                    return result
            
            return None
        
        return check_children_recursive(widget)

    def contextMenuEvent(self, event):
        """Show the native Windows context menu on right click in thumbnail view"""
        item = self.itemAt(event.pos())
        if not item:
            # Show context menu for empty space (background)
            current_path = getattr(self, 'current_path', None)
            if current_path and os.path.exists(current_path):
                show_windows_background_context_menu(self, current_path, event.globalPos())
            return

        if not item.isSelected():
            self.clearSelection()
            item.setSelected(True)
            self.setCurrentItem(item)

        selected_paths = []
        for selected_item in self.selectedItems():
            path = selected_item.data(Qt.ItemDataRole.UserRole)
            if path:
                selected_paths.append(path)

        show_windows_shell_context_menu(self, selected_paths, event.globalPos())

    def _open_item(self, file_path, is_directory):
        """Open file or navigate to directory"""
        if is_directory:
            self.folder_double_clicked.emit(file_path)
        else:
            try:
                if IS_WINDOWS:
                    os.startfile(file_path)
                else:
                    import subprocess
                    subprocess.run(["xdg-open", file_path])
            except Exception as e:
                print(f"Error opening file: {e}")

    def _open_with(self, file_path):
        """Open Windows 'Open with' dialog for a file"""
        try:
            if IS_WINDOWS:
                import subprocess
                subprocess.Popen(["rundll32.exe", "shell32.dll,OpenAs_RunDLL", file_path])
            else:
                import subprocess
                subprocess.Popen(["xdg-open", file_path])
        except Exception as e:
            QMessageBox.warning(self, "Error", f"No se pudo abrir 'Abrir con': {e}")

    def _copy_path(self, file_path):
        """Copy file path to clipboard"""
        clipboard = QApplication.clipboard()
        clipboard.setText(file_path)
        print(f"Ruta copiada: {file_path}")

    def _copy_file(self, file_path):
        """Copy file to clipboard"""
        clipboard = QApplication.clipboard()
        mime_data = QMimeData()
        mime_data.setUrls([QUrl.fromLocalFile(file_path)])
        clipboard.setMimeData(mime_data)
        print(f"Archivo copiado: {file_path}")

    def _cut_file(self, file_path):
        """Cut file to clipboard"""
        clipboard = QApplication.clipboard()
        mime_data = QMimeData()
        mime_data.setUrls([QUrl.fromLocalFile(file_path)])
        mime_data.setText("cut")
        clipboard.setMimeData(mime_data)
        print(f"Archivo cortado: {file_path}")

    def _delete_item(self, file_path):
        """Delete file or directory"""
        reply = QMessageBox.question(
            self,
            "Confirmar eliminación",
            f"¿Deseas eliminar: {os.path.basename(file_path)}?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )

        if reply == QMessageBox.StandardButton.Yes:
            try:
                if os.path.isdir(file_path):
                    import shutil
                    shutil.rmtree(file_path)
                    print(f"Carpeta eliminada: {file_path}")
                else:
                    os.remove(file_path)
                    print(f"Archivo eliminado: {file_path}")

                if self.current_path:
                    self.load_files(self.current_path)
            except Exception as e:
                QMessageBox.warning(self, "Error", f"No se pudo eliminar: {e}")

    def _rename_item(self, file_path):
        """Rename file or directory"""
        current_name = os.path.basename(file_path)
        new_name, ok = QInputDialog.getText(
            self,
            "Renombrar",
            "Nuevo nombre:",
            text=current_name
        )

        if ok and new_name and new_name != current_name:
            try:
                new_path = os.path.join(os.path.dirname(file_path), new_name)
                os.rename(file_path, new_path)
                print(f"Archivo renombrado: {file_path} -> {new_path}")

                if self.current_path:
                    self.load_files(self.current_path)
            except Exception as e:
                QMessageBox.warning(self, "Error", f"No se pudo renombrar: {e}")

    def _is_text_file(self, file_path):
        """Check if file is a text file (not binary)"""
        text_extensions = {
            '.txt', '.py', '.js', '.ts', '.html', '.htm', '.css', '.scss', '.less',
            '.json', '.xml', '.yaml', '.yml', '.toml', '.ini', '.cfg', '.conf',
            '.md', '.markdown', '.rst', '.tex', '.java', '.cpp', '.c', '.h', '.hpp',
            '.cs', '.rb', '.php', '.go', '.rs', '.swift', '.kt', '.scala', '.r',
            '.sql', '.sh', '.bash', '.zsh', '.fish', '.ps1', '.bat', '.cmd',
            '.log', '.csv', '.tsv', '.properties', '.gradle', '.maven',
            '.dockerfile', '.gitignore', '.env', '.editorconfig', '.eslintrc',
            '.prettierrc', '.npmrc', '.yarnrc', '.nvmrc'
        }

        _, ext = os.path.splitext(file_path.lower())

        if ext in text_extensions:
            return True

        if not ext:
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    f.read(512)
                return True
            except:
                return False

        return False

    def _edit_file(self, file_path):
        """Open file in default text editor"""
        try:
            if IS_WINDOWS:
                import subprocess
                subprocess.Popen(['notepad', file_path])
            else:
                editors = ['gedit', 'pluma', 'mousepad', 'xed', 'nano', 'vim']
                import subprocess
                opened = False
                for editor in editors:
                    try:
                        subprocess.Popen([editor, file_path])
                        opened = True
                        break
                    except FileNotFoundError:
                        continue

                if not opened:
                    subprocess.Popen(['xdg-open', file_path])
        except Exception as e:
            QMessageBox.warning(self, "Error", f"No se pudo abrir el editor: {e}")


class FileTreeWidget(DragDropMixin, QTreeWidget):
    """Custom tree widget for files with sortable columns and drag and drop support"""
    
    files_dragged = pyqtSignal(list)
    folder_double_clicked = pyqtSignal(str)
    
    def __init__(self, parent=None):
        QTreeWidget.__init__(self, parent)
        # Initialize DragDropMixin
        print("About to call DragDropMixin.__init__")
        try:
            DragDropMixin.__init__(self)
            print("DragDropMixin.__init__ completed successfully")
        except Exception as e:
            print(f"Error in DragDropMixin.__init__: {e}")
            import traceback
            print(f"Traceback: {traceback.format_exc()}")
        
        # Agregar _is_valid_mime_data directamente si no existe
        if not hasattr(self, '_is_valid_mime_data'):
            print("Adding _is_valid_mime_data method directly to FileTreeWidget")
            def _is_valid_mime_data_impl(mime_data):
                if not mime_data:
                    return False
                has_urls = mime_data.hasUrls()
                has_internal = mime_data.hasFormat('application/x-qabstractitemmodeldatalist')
                return has_urls or has_internal
            self._is_valid_mime_data = _is_valid_mime_data_impl
            print(f"_is_valid_mime_data added: {hasattr(self, '_is_valid_mime_data')}")
        
        self.setSelectionMode(QTreeWidget.SelectionMode.ExtendedSelection)
        self.setRootIsDecorated(False)
        self.setAlternatingRowColors(True)
        self.setIconSize(QSize(16, 16))  # Smaller icons for compact view
        
        # Setup columns with optimized widths
        self.setHeaderLabels(["Nombre", "Tamaño", "Tipo", "Modificado"])
        self.setColumnWidth(0, 200)  # Reduced width
        self.setColumnWidth(1, 80)   # Reduced width
        self.setColumnWidth(2, 120)  # Reduced width
        self.setColumnWidth(3, 130)  # Reduced width
        
        # Compact appearance settings
        self.setIndentation(0)  # Remove indentation
        header = self.header()
        header.setStretchLastSection(False)
        header.setMinimumSectionSize(50)
        
        # Set row height for compact view
        self.setUniformRowHeights(True)
        
        # Disable automatic sorting - we'll handle it manually
        self.setSortingEnabled(False)
        header.setSortIndicatorShown(True)
        header.setSectionsClickable(True)
        header.sectionClicked.connect(self.on_header_clicked)
        
        # Connect signals
        self.itemClicked.connect(self.on_item_clicked)
        self.itemDoubleClicked.connect(self.on_item_double_clicked)
        
        self.current_path = ""
        self.icon_provider = IconProvider()
        self.sort_column = 0
        self.sort_order = Qt.SortOrder.AscendingOrder
        
        # Setup drag and drop
        self.setup_drag_drop()
        
        # Drag and drop highlighting
        self.drag_target_item = None
        self.original_background = None
    
    def dragMoveEvent(self, event):
        """Handle drag move events with visual feedback"""
        mime_data = event.mimeData()
        if mime_data.hasUrls():
            # Get item under cursor
            pos = event.position().toPoint()
            item = self.itemAt(pos)
            
            # Clear previous highlight
            if self.drag_target_item and self.drag_target_item != item:
                self._clear_highlight()
            
            # Highlight new target item (only folders)
            if item and item != self.drag_target_item:
                path = item.data(0, Qt.ItemDataRole.UserRole)  # is_dir flag
                if path:  # Only highlight folders
                    self._highlight_item(item)
            
            event.acceptProposedAction()
        else:
            self._clear_highlight()
            event.ignore()
    
    def _highlight_item(self, item):
        """Highlight item during drag"""
        # Store original background
        self.drag_target_item = item
        self.original_background = item.background(0)
        
        # Set highlight color
        item.setBackground(0, QColor(144, 238, 144, 100))  # Light green with transparency
        
        print(f"Highlighting drop target in FileTree: {item.text(0)}")
    
    def _clear_highlight(self):
        """Clear highlight from previous target"""
        if self.drag_target_item and self.original_background:
            try:
                self.drag_target_item.setBackground(0, self.original_background)
                print("Cleared drop target highlight in FileTree")
            except RuntimeError:
                # Item was deleted, just clear references
                print("Item was deleted, clearing references in FileTree")
        
        self.drag_target_item = None
        self.original_background = None

    def startDrag(self, supported_actions):
        """Override QTreeWidget's startDrag to generate both URLs and internal Qt data"""
        print("🚀 === FILETREEWIDGET START DRAG === 🚀")
        print("🚀🚀🚀 START DRAG METHOD CALLED 🚀🚀🚀")
        print(f"Supported actions: {supported_actions}")
        
        # Get selected items
        selected_items = self.selectedItems()
        print(f"Selected items count: {len(selected_items)}")
        
        if not selected_items:
            print("No selected items for drag")
            return
        
        # Debug selected items
        for i, item in enumerate(selected_items):
            print(f"  Item {i}: '{item.text(0)}'")
            file_path = item.data(0, Qt.ItemDataRole.UserRole)
            is_dir_flag = item.data(0, Qt.ItemDataRole.UserRole + 1)
            print(f"    Path: {file_path}")
            print(f"    Is dir flag: {is_dir_flag}")
            print(f"    Path exists: {os.path.exists(file_path) if file_path else 'N/A'}")
        
        # Extract file paths from selected items
        file_paths = []
        for item in selected_items:
            file_path = item.data(0, Qt.ItemDataRole.UserRole)
            if file_path and os.path.exists(file_path):
                file_paths.append(file_path)
                print(f"✓ Added to drag: {file_path}")
            else:
                print(f"✗ Skipped item: {file_path} (not found or invalid)")
        
        if not file_paths:
            print("No valid file paths for drag")
            return
        
        print(f"Final file paths for drag: {file_paths}")
        
        # Create drag object with both formats
        drag = QDrag(self)
        mime_data = QMimeData()
        
        # Set file URLs for drag and drop (for external applications)
        urls = [QUrl.fromLocalFile(path) for path in file_paths]
        mime_data.setUrls(urls)
        print(f"Generated {len(urls)} URLs for drag")
        for i, url in enumerate(urls):
            print(f"  URL {i}: {url.toString()}")
        
        # Also set internal Qt data format for internal drag & drop
        # This is needed for internal drag & drop within the application
        try:
            from PyQt6.QtCore import QDataStream, QIODevice, QByteArray
            data = QByteArray()
            stream = QDataStream(data, QIODevice.OpenModeFlag.WriteOnly)
            print("Created data stream for writing internal Qt data")
            
            # Write the item data in the format Qt expects for internal drag
            for i, item in enumerate(selected_items):
                print(f"  Writing item {i} to stream: '{item.text(0)}'")
                
                # Write row and column
                row = self.indexOfTopLevelItem(item)
                col = 0
                stream.writeInt32(row)
                stream.writeInt32(col)
                print(f"    Row: {row}, Column: {col}")
                
                # Write the item data (roles)
                roles = {
                    Qt.ItemDataRole.DisplayRole: item.text(0),
                    Qt.ItemDataRole.UserRole: item.data(0, Qt.ItemDataRole.UserRole),
                    Qt.ItemDataRole.UserRole + 1: item.data(0, Qt.ItemDataRole.UserRole + 1)
                }
                
                stream.writeInt32(len(roles))
                print(f"    Writing {len(roles)} roles:")
                
                for role, value in roles.items():
                    if value is not None:
                        stream.writeInt32(int(role))
                        if isinstance(value, str):
                            stream.writeQString(value)
                        else:
                            stream.writeQString(str(value))
                        print(f"      Role {role}: '{value}'")
                    else:
                        print(f"      Role {role}: None (skipped)")
            
            mime_data.setData('application/x-qabstractitemmodeldatalist', data)
            print(f"Generated internal Qt data: {len(data)} bytes")
            print(f"Final mime data formats: {mime_data.formats()}")
            
        except Exception as e:
            print(f"ERROR generating internal Qt data: {e}")
            import traceback
            print(f"Traceback: {traceback.format_exc()}")
        
        drag.setMimeData(mime_data)
        
        # Set drag pixmap
        if len(file_paths) == 1:
            # Use the icon from the first item
            icon = selected_items[0].icon(0)
            if not icon.isNull():
                pixmap = icon.pixmap(32, 32)
                print("Using item icon for drag pixmap")
            else:
                pixmap = QPixmap(32, 32)
                pixmap.fill(Qt.GlobalColor.blue)
                print("Using blue pixmap for drag (no icon)")
        else:
            pixmap = QPixmap(32, 32)
            pixmap.fill(Qt.GlobalColor.blue)
            print(f"Using blue pixmap for drag (multiple files: {len(file_paths)})")
            
        drag.setPixmap(pixmap)
        drag.setHotSpot(QPoint(16, 16))
        
        # Execute drag
        print("Executing drag...")
        drop_action = drag.exec(supported_actions)
        print(f"Drag completed with action: {drop_action}")
        
        # Safe conversion of drop action to int (can be None)
        try:
            if drop_action is not None:
                drop_action_value = int(drop_action.value) if hasattr(drop_action, 'value') else int(drop_action)
                print(f"Drop action value: {drop_action_value}")
            else:
                print("Drop action is None")
        except (ValueError, TypeError, AttributeError) as e:
            print(f"Error converting drop action to int: {e}")
            print(f"Drop action type: {type(drop_action)}, value: {drop_action}")
            # Fallback: just show the enum name
            print(f"Drop action name: {drop_action}")
        
        print("=== FILETREEWIDGET START DRAG END ===")

    def dragEnterEvent(self, event):
        """Accept drag enter events from external sources"""
        mime_data = event.mimeData()
        if self._is_valid_mime_data(mime_data):
            print("FileTreeWidget drag enter - accepting")
            event.acceptProposedAction()
        else:
            event.ignore()

    def dragMoveEvent(self, event):
        """Handle drag move events with visual feedback"""
        mime_data = event.mimeData()
        if self._is_valid_mime_data(mime_data):
            # Get item under cursor
            pos = event.position().toPoint()
            item = self.itemAt(pos)
            
            # Check if we're over empty space or outside widget bounds
            widget_rect = self.rect()
            if not widget_rect.contains(pos):
                print("FileTree drag move - cursor outside widget, allowing propagation")
                self._clear_highlight()
                event.ignore()
                return
            elif not item:
                print("FileTree drag move - cursor over empty space, accepting drop")
                self._clear_highlight()
                event.acceptProposedAction()
                return
            
            # Clear previous highlight
            if self.drag_target_item and self.drag_target_item != item:
                self._clear_highlight()
            
            # Highlight new target item (only folders)
            if item and item != self.drag_target_item:
                item_path = item.data(0, Qt.ItemDataRole.UserRole)
                is_dir_flag = item.data(0, Qt.ItemDataRole.UserRole + 1)
                
                # Check if it's a directory using multiple methods
                is_directory = False
                if item_path and os.path.exists(item_path) and os.path.isdir(item_path):
                    is_directory = True
                elif is_dir_flag:  # Use the directory flag as fallback
                    is_directory = True
                
                if is_directory:
                    self._highlight_item(item)
                    print(f"FileTree drag move - highlighting folder: {item.text(0)}")
                else:
                    print(f"FileTree drag move - skipping non-folder item: {item.text(0)}")
            
            event.acceptProposedAction()
        else:
            event.ignore()

    def dropEvent(self, event):
        """Handle drop events using universal handler"""
        print("=== FILE TREE DROP EVENT START ===")
        print(f"Drop position: {event.position().toPoint()}")
        
        mime_data = event.mimeData()
        print(f"Mime data formats available: {mime_data.formats()}")
        print(f"Has URLs: {mime_data.hasUrls()}")
        print(f"Has internal format: {mime_data.hasFormat('application/x-qabstractitemmodeldatalist')}")
        print(f"Proposed action: {event.proposedAction()}")
        print(f"Drop action: {event.dropAction()}")
        
        # Get item under cursor for debugging
        pos = event.position().toPoint()
        item = self.itemAt(pos)
        if item:
            item_path = item.data(0, Qt.ItemDataRole.UserRole)
            is_dir_flag = item.data(0, Qt.ItemDataRole.UserRole + 1)
            print(f"Item under cursor: '{item.text(0)}'")
            print(f"Item path: {item_path}")
            print(f"Item is dir flag: {is_dir_flag}")
            print(f"Item exists: {os.path.exists(item_path) if item_path else 'N/A'}")
            print(f"Item is directory: {os.path.isdir(item_path) if item_path and os.path.exists(item_path) else 'N/A'}")
        else:
            print("No item under cursor (empty space)")
        
        # Priorizar datos internos para drag & drop dentro de la misma aplicación
        if mime_data.hasFormat('application/x-qabstractitemmodeldatalist'):
            print("🎯 Processing internal Qt data (priority for internal DND)")
            self._handle_internal_drop(event)
            print("=== FILE TREE DROP EVENT END ===")
            return
        
        # Si no hay datos internos, intentar manejar archivos externos
        external_files = UniversalDragDropHandler.extract_external_files(mime_data)
        if external_files:
            print(f"Found {len(external_files)} external files, processing external drop")
            success = self._handle_drop_with_universal_handler(event, external_files)
            if success:
                print("External drop handled successfully")
                print("=== FILE TREE DROP EVENT END ===")
                return
            else:
                print("External drop failed")
        
        # Si no hay datos válidos, ignorar el evento
        print("No valid data in drop - ignoring event")
        print(f"Available formats: {mime_data.formats()}")
        event.ignore()
        
        print("=== FILE TREE DROP EVENT END ===")
    
    def _handle_drop_with_universal_handler(self, event, file_paths):
        """Manejar drop usando el handler universal"""
        try:
            # Obtener directorio target
            drop_pos = event.position().toPoint() if hasattr(event, 'position') else None
            target_dir = UniversalDragDropHandler.get_target_directory(self, drop_pos)
            if not target_dir:
                print("No valid target directory")
                event.ignore()
                return False
            
            # Determinar operación basada en modificadores
            modifiers = QApplication.keyboardModifiers()
            operation = 'copy' if modifiers == Qt.KeyboardModifier.ControlModifier else 'move'
            
            # Realizar operación usando handler universal
            success = UniversalDragDropHandler.handle_file_operation(file_paths, target_dir, operation)
            
            if success:
                # Refrescar widgets
                UniversalDragDropHandler.refresh_after_operation(target_dir)
                event.acceptProposedAction()
                return True
            else:
                # Verificar si fue porque los archivos ya estaban en el directorio target
                all_in_same_dir = all(
                    os.path.normpath(os.path.dirname(fp)) == os.path.normpath(target_dir) 
                    for fp in file_paths if os.path.exists(fp)
                )
                
                if all_in_same_dir:
                    print("All files are already in target directory - accepting drop but no operation needed")
                    event.acceptProposedAction()
                    return True
                else:
                    print("Drop operation failed")
                    event.ignore()
                    return False
                
        except Exception as e:
            print(f"Error handling drop with universal handler: {e}")
            event.ignore()
            return False
    
    def _handle_internal_drop(self, event):
        """Manejar drop interno de archivos dentro de la aplicación"""
        try:
            # Extraer archivos del MIME data usando el handler universal
            internal_files = UniversalDragDropHandler.extract_internal_files(event.mimeData())
            
            if internal_files:
                print(f"Processing internal files drop: {len(internal_files)} files")
                
                # Obtener posición del drop y el item bajo el cursor
                drop_pos = event.position().toPoint()
                target_item = self.itemAt(drop_pos)
                
                # Determinar el directorio target
                target_dir = None
                if target_item:
                    target_path = target_item.data(0, Qt.ItemDataRole.UserRole)
                    target_is_dir = target_item.data(0, Qt.ItemDataRole.UserRole + 1)
                    
                    # Si el target es una carpeta, usar esa carpeta como destino
                    if target_is_dir and target_path and os.path.isdir(target_path):
                        target_dir = target_path
                        print(f"Target is directory: {target_dir}")
                    else:
                        # Si no es carpeta, usar el directorio actual
                        target_dir = self.current_path
                        print(f"Target is file, using current directory: {target_dir}")
                else:
                    # Si no hay item bajo el cursor, usar el directorio actual
                    target_dir = self.current_path
                    print(f"No item under cursor, using current directory: {target_dir}")
                
                # Verificar si los archivos ya están en el directorio target
                files_to_move = []
                for file_path in internal_files:
                    if os.path.dirname(file_path) != target_dir:
                        files_to_move.append(file_path)
                    else:
                        print(f"Skipping {file_path} - already in target directory")
                
                if files_to_move:
                    print(f"Moving {len(files_to_move)} files to {target_dir}")
                    # Determinar operación basada en modificadores
                    modifiers = QApplication.keyboardModifiers()
                    operation = 'copy' if modifiers == Qt.KeyboardModifier.ControlModifier else 'move'
                    
                    # Realizar operación usando handler universal
                    success = UniversalDragDropHandler.handle_file_operation(files_to_move, target_dir, operation)
                    
                    if success:
                        print("✓ Internal DND operation completed successfully")
                        # Refrescar widgets
                        UniversalDragDropHandler.refresh_after_operation(target_dir)
                        event.acceptProposedAction()
                    else:
                        print("✗ Internal DND operation failed")
                        event.ignore()
                else:
                    # Todos los archivos ya están en el directorio target
                    print("All files already in target directory - no operation needed")
                    event.acceptProposedAction()
            else:
                print("No valid internal files")
                event.ignore()
                
        except Exception as e:
            print(f"Error handling internal drop: {e}")
            event.ignore()
    
    def _handle_internal_reorder(self, event, internal_files):
        """Manejar reorganización interna de elementos en el FileTreeWidget"""
        try:
            print("=== INTERNAL REORDER START ===")
            
            # Obtener posición del drop
            drop_pos = event.position().toPoint()
            target_item = self.itemAt(drop_pos)
            
            # Para reorganización, simplemente aceptamos el drop y refrescamos
            # La reorganización visual se manejará por el refrescado
            print(f"Reordering {len(internal_files)} items")
            
            # Refrescar la vista para mostrar los cambios
            if hasattr(self, 'current_path') and self.current_path:
                self.load_files(self.current_path)
            
            event.acceptProposedAction()
            print("=== INTERNAL REORDER END ===")
            
        except Exception as e:
            print(f"Error in internal reorder: {e}")
            event.ignore()
    
    def _move_or_copy_file(self, source_path, target_dir, modifiers):
        """Move or copy file based on modifiers"""
        print(f"=== MOVE/COPY FILE START ===")
        print(f"Source path: {source_path}")
        print(f"Target dir: {target_dir}")
        print(f"Modifiers: {modifiers}")
        print(f"Source exists: {os.path.exists(source_path)}")
        print(f"Target dir exists: {os.path.exists(target_dir)}")
        
        try:
            import shutil
            
            filename = os.path.basename(source_path)
            target_path = os.path.join(target_dir, filename)
            
            print(f"Original target path: {target_path}")
            
            # Handle filename conflicts using the new function
            target_path = self.get_next_available_filename(target_path)
            print(f"Final target path: {target_path}")
            
            # Determine action based on modifiers
            if modifiers == Qt.KeyboardModifier.ControlModifier:
                # Copy with Ctrl
                print("Performing COPY operation with Windows API...")
                if RECYCLE_BIN_METHOD == "windows_api":
                    success = copy_files_windows([source_path], os.path.dirname(target_path))
                    if success:
                        print(f"Copied via Windows API: {source_path} -> {os.path.dirname(target_path)}")
                        print(f"Copy successful - target exists: {os.path.exists(target_path)}")
                    else:
                        print("Windows API copy failed, falling back to shutil")
                        shutil.copy2(source_path, target_path)
                        print(f"Copied via fallback: {source_path} -> {target_path}")
                else:
                    shutil.copy2(source_path, target_path)
                    print(f"Copied: {source_path} -> {target_path}")
                    print(f"Copy successful - target exists: {os.path.exists(target_path)}")
            elif modifiers == Qt.KeyboardModifier.ShiftModifier:
                # Move with Shift
                print("Performing MOVE operation (Shift) with Windows API...")
                if RECYCLE_BIN_METHOD == "windows_api":
                    success = move_files_windows([source_path], os.path.dirname(target_path))
                    if success:
                        print(f"Moved via Windows API: {source_path} -> {os.path.dirname(target_path)}")
                        print(f"Move successful - source exists: {os.path.exists(source_path)}")
                        print(f"Move successful - target exists: {os.path.exists(target_path)}")
                    else:
                        print("Windows API move failed, falling back to shutil")
                        shutil.move(source_path, target_path)
                        print(f"Moved via fallback: {source_path} -> {target_path}")
                else:
                    shutil.move(source_path, target_path)
                    print(f"Moved: {source_path} -> {target_path}")
                    print(f"Move successful - source exists: {os.path.exists(source_path)}")
                    print(f"Move successful - target exists: {os.path.exists(target_path)}")
            else:
                # Move (default - no modifiers)
                print("Performing MOVE operation (default) with Windows API...")
                if RECYCLE_BIN_METHOD == "windows_api":
                    success = move_files_windows([source_path], os.path.dirname(target_path))
                    if success:
                        print(f"Moved via Windows API: {source_path} -> {os.path.dirname(target_path)}")
                        print(f"Move successful - source exists: {os.path.exists(source_path)}")
                        print(f"Move successful - target exists: {os.path.exists(target_path)}")
                    else:
                        print("Windows API move failed, falling back to shutil")
                        shutil.move(source_path, target_path)
                        print(f"Moved via fallback: {source_path} -> {target_path}")
                else:
                    shutil.move(source_path, target_path)
                    print(f"Moved: {source_path} -> {target_path}")
                    print(f"Move successful - source exists: {os.path.exists(source_path)}")
                    print(f"Move successful - target exists: {os.path.exists(target_path)}")
                
            print("=== MOVE/COPY FILE END ===")
            return True
            
        except Exception as e:
            print(f"Error moving/copying {source_path}: {e}")
            print(f"Error type: {type(e).__name__}")
            print("=== MOVE/COPY FILE END (ERROR) ===")
            return False
        print(f"=== MOVE/COPY FILE START (FILETREE WIDGET) ===")
        print(f"Called from FileTreeWidget: {type(self).__name__}")
        
        if not os.path.exists(source_path):
            print(f"Source does not exist: {source_path}")
            return False
        
        if not os.path.isdir(target_dir):
            print(f"Target is not a directory: {target_dir}")
            return False
        
        try:
            filename = os.path.basename(source_path)
            target_path = os.path.join(target_dir, filename)
            
            # Handle conflicts
            if os.path.exists(target_path):
                base, ext = os.path.splitext(target_path)
                counter = 1
                while os.path.exists(target_path):
                    target_path = f"{base} ({counter}){ext}"
                    counter += 1
                print(f"File exists, using: {target_path}")
            
            # Always use Windows API for all operations (no fallback to shutil)
            if modifiers == Qt.KeyboardModifier.ControlModifier:
                # Copy with Ctrl
                print(f"COPY: {source_path} -> {os.path.dirname(target_path)}")
                success = copy_files_windows([source_path], os.path.dirname(target_path))
                if success:
                    print(f"Copied via Windows API: {source_path}")
                    print(f"Copy successful - target exists: {os.path.exists(target_path)}")
                else:
                    print(f"Windows API copy failed: {source_path}")
                    return False
            else:
                # Move (default or Shift)
                print(f"MOVE: {source_path} -> {os.path.dirname(target_path)}")
                success = move_files_windows([source_path], os.path.dirname(target_path))
                if success:
                    print(f"Moved via Windows API: {source_path}")
                    print(f"Move successful - source exists: {os.path.exists(source_path)}")
                    print(f"Move successful - target exists: {os.path.exists(target_path)}")
                else:
                    print(f"Windows API move failed: {source_path}")
                    return False
            
            print(f"Operation successful: {target_path}")
            
            # Force refresh all views after successful operation
            print("=== FORCING REFRESH_ALL_VIEWS ===")
            main_window = self
            level = 0
            while main_window and not hasattr(main_window, 'refresh_all_views'):
                main_window = main_window.parent()
                level += 1
                if level > 10:  # Prevent infinite loop
                    break
            
            if main_window and hasattr(main_window, 'refresh_all_views'):
                print(f"Found refresh_all_views in: {type(main_window).__name__}")
                main_window.refresh_all_views(source_path, target_dir)
                print("refresh_all_views called successfully from FileTreeWidget")
            else:
                print("Could not find refresh_all_views method from FileTreeWidget")
                # Try alternative refresh methods
                if hasattr(main_window, 'refresh_current'):
                    print("Using refresh_current as fallback")
                    main_window.refresh_current()
            print("=== END FORCING REFRESH_ALL_VIEWS ===")
            
            return True
            
        except Exception as e:
            print(f"Error: {e}")
            return False

    def load_files(self, path):
        """Load files from the specified path"""
        if not path or not isinstance(path, str):
            print(f"Error: Invalid path provided: {path} (type: {type(path)})")
            return
            
        self.clear()
        self.current_path = path
        
        try:
            directory = QDir(path)
            if not directory.exists():
                print(f"Warning: Directory does not exist: {path}")
                return
                
            # Show directories first
            directories = directory.entryList(
                QDir.Filter.Dirs | QDir.Filter.NoDotAndDotDot,
                QDir.SortFlag.Name | QDir.SortFlag.IgnoreCase
            )
            
            for dir_name in directories:
                self._add_item(dir_name, True)
                
            # Then show files (including .lnk files)
            files = directory.entryList(
                QDir.Filter.Files | QDir.Filter.System | QDir.Filter.Hidden,
                QDir.SortFlag.Name | QDir.SortFlag.IgnoreCase
            )
            
            for file_name in files:
                self._add_item(file_name, False)
                
        except Exception as e:
            print(f"Error loading files: {e}")
        
        # Set initial sort to keep directories first
        self.sortItems(0, Qt.SortOrder.AscendingOrder)
    
    def _add_item(self, name, is_directory):
        """Add an item to the tree"""
        full_path = os.path.join(self.current_path, name)
        file_info = QFileInfo(full_path)
        
        # Get icon
        icon = self.icon_provider.get_icon(full_path, 32)
        
        # Create tree item
        item = QTreeWidgetItem(self)
        item.setIcon(0, icon)
        item.setText(0, name)
        
        # Store file info
        item.setData(0, Qt.ItemDataRole.UserRole, full_path)
        item.setData(0, Qt.ItemDataRole.UserRole + 1, is_directory)
        
        if is_directory:
            item.setText(1, "<Directorio>")
            item.setText(2, "Carpeta")
            item.setText(3, file_info.lastModified().toString("yyyy-MM-dd hh:mm"))
        else:
            # File size
            size = file_info.size()
            if size < 1024:
                size_str = f"{size} B"
            elif size < 1024 * 1024:
                size_str = f"{size // 1024} KB"
            else:
                size_str = f"{size // (1024 * 1024)} MB"
            item.setText(1, size_str)
            
            # File type
            suffix = file_info.suffix().upper()
            if suffix:
                item.setText(2, f"Archivo {suffix}")
            else:
                item.setText(2, "Archivo")
            
            # Modified date
            item.setText(3, file_info.lastModified().toString("yyyy-MM-dd hh:mm"))
    
    def on_item_clicked(self, item, column):
        """Handle item click - show item info in status bar"""
        file_path = item.data(0, Qt.ItemDataRole.UserRole)
        is_directory = item.data(0, Qt.ItemDataRole.UserRole + 1)
        
        if file_path:
            if is_directory:
                info = f"Carpeta: {os.path.basename(file_path)}"
            else:
                size_str = item.text(1)
                info = f"Archivo: {os.path.basename(file_path)} ({size_str})"
            
            # Update status bar with item info - safely check if parent window has status_bar
            try:
                parent = self.parent()
                while parent:
                    if hasattr(parent, 'status_bar') and parent.status_bar:
                        parent.status_bar.showMessage(info)
                        break
                    parent = parent.parent()
            except (AttributeError, RuntimeError):
                # Status bar not available, skip silently
                pass
    
    def on_item_double_clicked(self, item, column):
        """Handle item double click - open file/folder"""
        if item is None:
            return
        
        is_directory = item.data(0, Qt.ItemDataRole.UserRole + 1)
        file_path = item.data(0, Qt.ItemDataRole.UserRole)
        
        if is_directory and os.path.isdir(file_path):
            # Navigate to directory - emit signal instead of direct call
            self.folder_double_clicked.emit(file_path)
        elif os.path.isfile(file_path):
            # Open file with default application
            try:
                if IS_WINDOWS:
                    os.startfile(file_path)
                else:
                    import subprocess
                    subprocess.run(['xdg-open', file_path])
            except Exception as e:
                print(f"Error opening file: {e}")
    
    def mousePressEvent(self, event):
        """Handle mouse press for drag detection"""
        if event.button() == Qt.MouseButton.LeftButton:
            print(f" Left button pressed in {self.__class__.__name__}")
            # Store drag start position for drag detection
            self.drag_start_position = event.position().toPoint()
            print(f" Set drag_start_position to: {self.drag_start_position}")
        elif event.button() == Qt.MouseButton.RightButton:
            # Handle right click for context menu
            if hasattr(self, 'contextMenuEvent'):
                self.contextMenuEvent(event)
        
        # For left clicks on items and other buttons, use default behavior
        super().mousePressEvent(event)
    
    def mouseMoveEvent(self, event):
        """Handle mouse move for drag detection"""
        if not (event.buttons() & Qt.MouseButton.LeftButton):
            return
            
        if not hasattr(self, 'drag_start_position'):
            return
            
        if ((event.position().toPoint() - self.drag_start_position).manhattanLength() < 
            QApplication.startDragDistance()):
            return
            
        self.start_drag()
    
    def start_drag(self):
        """Start drag operation"""
        selected_items = self.selectedItems()
        if not selected_items:
            return
            
        file_paths = []
        for item in selected_items:
            file_path = item.data(0, Qt.ItemDataRole.UserRole)
            if file_path and os.path.exists(file_path):
                file_paths.append(file_path)
        
        if not file_paths:
            return
            
        # Create drag object
        drag = QDrag(self)
        mime_data = QMimeData()
        
        # Set file URLs for drag and drop
        urls = [QUrl.fromLocalFile(path) for path in file_paths]
        mime_data.setUrls(urls)
        
        drag.setMimeData(mime_data)
        
        # Set drag pixmap
        if len(file_paths) == 1:
            pixmap = self.icon_provider.get_icon(file_paths[0], 32).pixmap(32, 32)
        else:
            pixmap = QPixmap(32, 32)
            pixmap.fill(Qt.GlobalColor.blue)
            
        drag.setPixmap(pixmap)
        drag.setHotSpot(QPoint(16, 16))
        
        # Execute drag
        drop_action = drag.exec(Qt.DropAction.CopyAction | Qt.DropAction.MoveAction)
        
        if drop_action == Qt.DropAction.IgnoreAction:
            print("Arrastre cancelado")
        else:
            action_text = "movidos" if drop_action == Qt.DropAction.MoveAction else "copiados"
            print(f"Archivos {action_text}")
            
        self.files_dragged.emit(file_paths)
    
    def on_header_clicked(self, column):
        """Handle header click for custom sorting"""
        # Toggle sort order if same column
        if hasattr(self, 'sort_column') and column == self.sort_column:
            self.sort_order = (Qt.SortOrder.AscendingOrder 
                              if self.sort_order == Qt.SortOrder.DescendingOrder 
                              else Qt.SortOrder.DescendingOrder)
        else:
            self.sort_column = column
            self.sort_order = Qt.SortOrder.AscendingOrder
        
        # Apply custom sort
        self.sortItems(column, self.sort_order)
    
    def sortItems(self, column, order=Qt.SortOrder.AscendingOrder):
        """Override sortItems to keep directories first"""
        # Get all items
        items = []
        for i in range(self.topLevelItemCount()):
            items.append(self.takeTopLevelItem(0))

        # Sort all items together by the specified column
        self._sort_items_by_column(items, column, order)

        # Now separate sorted items into directories and files, maintaining their sorted order
        directories = []
        files = []

        for item in items:
            is_dir = item.data(0, Qt.ItemDataRole.UserRole + 1)
            if is_dir:
                directories.append(item)
            else:
                files.append(item)

        # Re-add items (directories first, then files) in their sorted order
        for item in directories:
            self.addTopLevelItem(item)
        for item in files:
            self.addTopLevelItem(item)

        # Update header indicator
        header = self.header()
        header.setSortIndicator(column, order)
        header.setSortIndicatorShown(True)
    
    def _sort_items_by_column(self, items, column, order):
        """Sort items by specific column"""
        def get_sort_key(item):
            if column == 0:  # Name
                return item.text(0).lower()
            elif column == 1:  # Size
                size_str = item.text(1)
                if size_str == "<Directorio>":
                    return 0
                # Parse size string to number for proper sorting
                if " B" in size_str:
                    return float(size_str.replace(" B", ""))
                elif " KB" in size_str:
                    return float(size_str.replace(" KB", "")) * 1024
                elif " MB" in size_str:
                    return float(size_str.replace(" MB", "")) * 1024 * 1024
                return 0
            elif column == 2:  # Type
                return item.text(2).lower()
            elif column == 3:  # Modified
                # Parse date string for proper sorting
                try:
                    from datetime import datetime
                    date_str = item.text(3)
                    return datetime.strptime(date_str, "%Y-%m-%d %H:%M")
                except:
                    return item.text(3)
            return ""
        
        items.sort(key=get_sort_key, reverse=(order == Qt.SortOrder.DescendingOrder))
    
    def contextMenuEvent(self, event):
        """Show the native Windows context menu on right click"""
        item = self.itemAt(event.pos())
        if not item:
            # Show context menu for empty space (background)
            current_path = getattr(self, 'path', None)
            if current_path and os.path.exists(current_path):
                show_windows_background_context_menu(self, current_path, event.globalPos())
            return

        # Get all currently selected items
        selected_items = list(self.selectedItems())
        
        # Make sure the clicked item is included in the selection for context menu
        if item not in selected_items:
            selected_items = [item] + selected_items
            # Select the clicked item visually if it wasn't already selected
            item.setSelected(True)
        
        # Set the clicked item as the current item for visual feedback
        self.setCurrentItem(item)
        
        # Collect paths from all selected items
        selected_paths = []
        for selected_item in selected_items:
            path = selected_item.data(0, Qt.ItemDataRole.UserRole)
            if path:
                selected_paths.append(path)

        show_windows_shell_context_menu(self, selected_paths, event.globalPos())
    
    def mousePressEvent(self, event):
        """Handle mouse press events including rubber band selection"""
        if event.button() == Qt.MouseButton.RightButton:
            # Don't call the parent's mousePressEvent for right clicks
            # This prevents Qt from clearing the selection
            event.accept()
            return
        
        if event.button() == Qt.MouseButton.LeftButton:
            item = self.itemAt(event.pos())
            if not item:
                # Start rubber band selection from empty space
                self.rubber_band_origin = event.position().toPoint()
                self.rubber_band_active = True
                self.clearSelection()
                event.accept()
                return
        
        # For left clicks on items and other buttons, use default behavior
        super().mousePressEvent(event)
    
    def mouseMoveEvent(self, event):
        """Handle mouse move events for rubber band selection"""
        if hasattr(self, 'rubber_band_active') and self.rubber_band_active:
            # Update rubber band rectangle
            if not hasattr(self, 'rubber_band_rect'):
                self.rubber_band_rect = QRect()
            
            self.rubber_band_rect = QRect(
                self.rubber_band_origin,
                event.position().toPoint()
            ).normalized()
            
            # Update the widget to show the rubber band
            self.viewport().update()
            
            # Select items within the rubber band
            self._select_items_in_rubber_band()
            event.accept()
            return
        
        super().mouseMoveEvent(event)
    
    def mouseReleaseEvent(self, event):
        """Handle mouse release events for rubber band selection"""
        if hasattr(self, 'rubber_band_active') and self.rubber_band_active:
            self.rubber_band_active = False
            self.rubber_band_rect = QRect()
            self.viewport().update()
            event.accept()
            return
        
        super().mouseReleaseEvent(event)
    
    def paintEvent(self, event):
        """Override paint event to draw rubber band"""
        super().paintEvent(event)
        
        if hasattr(self, 'rubber_band_active') and self.rubber_band_active and hasattr(self, 'rubber_band_rect'):
            # Draw rubber band rectangle
            painter = QPainter(self.viewport())
            painter.setPen(QPen(QColor(100, 150, 255, 150), 1, Qt.PenStyle.DashLine))
            painter.setBrush(QBrush(QColor(100, 150, 255, 50)))
            painter.drawRect(self.rubber_band_rect)
    
    def _select_items_in_rubber_band(self):
        """Select all items within the rubber band rectangle"""
        if not hasattr(self, 'rubber_band_rect') or self.rubber_band_rect.isEmpty():
            return
        
        # Get all visible items
        for i in range(self.topLevelItemCount()):
            self._select_items_recursive(self.topLevelItem(i), self.rubber_band_rect)
    
    def _select_items_recursive(self, item, rect):
        """Recursively select items within the rectangle"""
        if item.isHidden():
            return
        
        # Check if this item is within the rectangle
        item_rect = self.visualItemRect(item)
        if rect.intersects(item_rect):
            item.setSelected(True)
        
        # Check child items
        for i in range(item.childCount()):
            self._select_items_recursive(item.child(i), rect)
    
    def _open_item(self, file_path, is_directory):
        """Open file or navigate to directory"""
        if is_directory:
            self.folder_double_clicked.emit(file_path)
        else:
            try:
                if IS_WINDOWS:
                    os.startfile(file_path)
                else:
                    import subprocess
                    subprocess.run(['xdg-open', file_path])
            except Exception as e:
                print(f"Error opening file: {e}")
    
    def _open_with(self, file_path):
        """Open Windows 'Open with' dialog for a file"""
        try:
            if IS_WINDOWS:
                import subprocess
                subprocess.Popen(["rundll32.exe", "shell32.dll,OpenAs_RunDLL", file_path])
            else:
                import subprocess
                subprocess.Popen(["xdg-open", file_path])
        except Exception as e:
            QMessageBox.warning(self, "Error", f"No se pudo abrir 'Abrir con': {e}")

    def _copy_path(self, file_path):
        """Copy file path to clipboard"""
        clipboard = QApplication.clipboard()
        clipboard.setText(file_path)
        print(f"Ruta copiada: {file_path}")
    
    def _copy_file(self, file_path):
        """Copy file to clipboard"""
        clipboard = QApplication.clipboard()
        mime_data = QMimeData()
        mime_data.setUrls([QUrl.fromLocalFile(file_path)])
        clipboard.setMimeData(mime_data)
        print(f"Archivo copiado: {file_path}")
    
    def _cut_file(self, file_path):
        """Cut file to clipboard"""
        clipboard = QApplication.clipboard()
        mime_data = QMimeData()
        mime_data.setUrls([QUrl.fromLocalFile(file_path)])
        mime_data.setText("cut")  # Mark as cut operation
        clipboard.setMimeData(mime_data)
        print(f"Archivo cortado: {file_path}")
    
    def _delete_item(self, file_path):
        """Delete file or directory"""
        reply = QMessageBox.question(
            self, 
            "Confirmar eliminación",
            f"¿Deseas eliminar: {os.path.basename(file_path)}?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        
        if reply == QMessageBox.StandardButton.Yes:
            try:
                if os.path.isdir(file_path):
                    import shutil
                    shutil.rmtree(file_path)
                    print(f"Carpeta eliminada: {file_path}")
                else:
                    os.remove(file_path)
                    print(f"Archivo eliminado: {file_path}")
                
                # Reload current directory
                if self.current_path:
                    self.load_files(self.current_path)
            except Exception as e:
                QMessageBox.warning(self, "Error", f"No se pudo eliminar: {e}")
    
    def _rename_item(self, file_path, item):
        """Rename file or directory"""
        current_name = os.path.basename(file_path)
        new_name, ok = QInputDialog.getText(
            self,
            "Renombrar",
            "Nuevo nombre:",
            text=current_name
        )
        
        if ok and new_name and new_name != current_name:
            try:
                new_path = os.path.join(os.path.dirname(file_path), new_name)
                os.rename(file_path, new_path)
                print(f"Archivo renombrado: {file_path} -> {new_path}")
                
                # Reload current directory
                if self.current_path:
                    self.load_files(self.current_path)
            except Exception as e:
                QMessageBox.warning(self, "Error", f"No se pudo renombrar: {e}")
    
    def _is_text_file(self, file_path):
        """Check if file is a text file (not binary)"""
        # List of common text file extensions
        text_extensions = {
            '.txt', '.py', '.js', '.ts', '.html', '.htm', '.css', '.scss', '.less',
            '.json', '.xml', '.yaml', '.yml', '.toml', '.ini', '.cfg', '.conf',
            '.md', '.markdown', '.rst', '.tex', '.java', '.cpp', '.c', '.h', '.hpp',
            '.cs', '.rb', '.php', '.go', '.rs', '.swift', '.kt', '.scala', '.r',
            '.sql', '.sh', '.bash', '.zsh', '.fish', '.ps1', '.bat', '.cmd',
            '.log', '.csv', '.tsv', '.properties', '.gradle', '.maven',
            '.dockerfile', '.gitignore', '.env', '.editorconfig', '.eslintrc',
            '.prettierrc', '.npmrc', '.yarnrc', '.nvmrc'
        }
        
        _, ext = os.path.splitext(file_path.lower())
        
        # Check by extension first
        if ext in text_extensions:
            return True
        
        # Check for files without extension (common in Linux)
        if not ext:
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    f.read(512)  # Try to read first 512 bytes
                return True
            except:
                return False
        
        return False
    
    def _edit_file(self, file_path):
        """Open file in default text editor"""
        try:
            if IS_WINDOWS:
                # On Windows, use notepad by default
                import subprocess
                subprocess.Popen(['notepad', file_path])
            else:
                # On Unix-like systems, try to use common editors
                editors = ['gedit', 'pluma', 'mousepad', 'xed', 'nano', 'vim']
                import subprocess
                opened = False
                for editor in editors:
                    try:
                        subprocess.Popen([editor, file_path])
                        opened = True
                        break
                    except FileNotFoundError:
                        continue
                
                if not opened:
                    subprocess.Popen(['xdg-open', file_path])
        except Exception as e:
            QMessageBox.warning(self, "Error", f"No se pudo abrir el editor: {e}")


class TreeWidget(DragDropMixin, QTreeWidget):
    """Custom tree widget for folder navigation"""
    
    folder_selected = pyqtSignal(str)
    
    def __init__(self, parent=None):
        QTreeWidget.__init__(self, parent)
        # Initialize DragDropMixin
        DragDropMixin.__init__(self)
        
        # Agregar _is_valid_mime_data directamente si no existe
        if not hasattr(self, '_is_valid_mime_data'):
            print("Adding _is_valid_mime_data method directly to TreeWidget")
            def _is_valid_mime_data_impl(mime_data):
                if not mime_data:
                    return False
                has_urls = mime_data.hasUrls()
                has_internal = mime_data.hasFormat('application/x-qabstractitemmodeldatalist')
                return has_urls or has_internal
            self._is_valid_mime_data = _is_valid_mime_data_impl
        
        self.setHeaderHidden(True)
        self.setIconSize(QSize(12, 12))  # Even smaller for tree view
        self.icon_provider = IconProvider()
        
        # Set tree properties for full row selection and clicking
        self.setExpandsOnDoubleClick(False)  # Disable double click expansion
        self.setAllColumnsShowFocus(True)    # Show focus on all columns
        self.setRootIsDecorated(True)        # Show tree decoration
        self.setAlternatingRowColors(False)  # Disable alternating colors for better click area
        self.setSelectionMode(QTreeWidget.SelectionMode.SingleSelection)
        self.setSelectionBehavior(QTreeWidget.SelectionBehavior.SelectRows)
        
        # Habilitar drag y drop para recibir drag de otros widgets
        self.setDragEnabled(True)
        self.setAcceptDrops(True)
        
        # Connect signals
        self.itemClicked.connect(self.on_item_clicked)
        self.itemExpanded.connect(self.on_item_expanded)
        
        # Drag and drop highlighting
        self.drag_target_item = None
        self.original_background = None
        
        # Habilitar drag y drop con configuración completa del mixin
        self.setup_drag_drop()
    
    def dragEnterEvent(self, event):
        """Handle drag enter events"""
        print("=== TREEWIDGET DRAG ENTER EVENT START ===")
        mime_data = event.mimeData()
        print(f"TreeWidget drag enter - mime data has URLs: {mime_data.hasUrls()}")
        print(f"TreeWidget drag enter - mime data formats: {mime_data.formats()}")
        
        if self._is_valid_mime_data(mime_data):
            print("TreeWidget drag enter - accepting")
            event.acceptProposedAction()
        else:
            print("TreeWidget drag enter - ignoring (no supported formats)")
            event.ignore()
        
        print("=== TREEWIDGET DRAG ENTER EVENT END ===")
    
    def dragMoveEvent(self, event):
        """Handle drag move events with visual feedback"""
        mime_data = event.mimeData()
        if self._is_valid_mime_data(mime_data):
            # Get item under cursor
            pos = event.position().toPoint()
            item = self.itemAt(pos)
            
            # Clear previous highlight
            self._clear_highlight()
            
            if item:
                # Highlight drop target
                self._highlight_item(item)
            
            event.acceptProposedAction()
        else:
            event.ignore()
    
    def dropEvent(self, event):
        """Handle drop events - implementación similar a FileTreeWidget"""
        print("=== TREEWIDGET DROP EVENT START ===")
        
        try:
            # Determinar archivos a procesar
            external_files = UniversalDragDropHandler.extract_external_files(event.mimeData())
            internal_files = []
            
            if not external_files and event.mimeData().hasFormat('application/x-qabstractitemmodeldatalist'):
                internal_files = UniversalDragDropHandler.extract_internal_files(event.mimeData())
            
            all_files = external_files if external_files else internal_files
            
            if not all_files:
                print("No valid data in drop")
                event.ignore()
                print("=== TREEWIDGET DROP EVENT END ===")
                return
            
            print(f"Processing {len(all_files)} files in TreeWidget")
            
            # Determinar operación basada en modificadores
            modifiers = QApplication.keyboardModifiers()
            operation = 'copy' if modifiers == Qt.KeyboardModifier.ControlModifier else 'move'
            
            # Obtener directorio target
            target_dir = UniversalDragDropHandler.get_target_directory(self)
            if not target_dir:
                print("No valid target directory")
                event.ignore()
                print("=== TREEWIDGET DROP EVENT END ===")
                return
            
            # Realizar operación usando handler universal
            success = UniversalDragDropHandler.handle_file_operation(all_files, target_dir, operation)
            
            if success:
                print("✓ Drop processed successfully")
                # Refrescar widgets
                UniversalDragDropHandler.refresh_after_operation(target_dir)
                event.acceptProposedAction()
            else:
                print("✗ Drop processing failed")
                event.ignore()
            
        except Exception as e:
            print(f"Error in TreeWidget dropEvent: {e}")
            import traceback
            print(f"Traceback: {traceback.format_exc()}")
            event.ignore()
        
        finally:
            # Limpiar highlight
            self._clear_highlight()
            print("=== TREEWIDGET DROP EVENT END ===")
    
    def startDrag(self, supported_actions):
        """Override startDrag para TreeWidget - usar implementación del mixin"""
        print("🌳 === TREEWIDGET START DRAG === 🌳")
        
        # Usar la implementación base del DragDropMixin
        try:
            # Llamar al método startDrag del DragDropMixin
            DragDropMixin.startDrag(self, supported_actions)
        except Exception as e:
            print(f"Error in TreeWidget startDrag: {e}")
            import traceback
            print(f"Traceback: {traceback.format_exc()}")
    
    def _handle_drop_with_universal_handler(self, event, file_paths):
        """Manejar drop usando el handler universal"""
        try:
            # Obtener directorio target
            target_dir = UniversalDragDropHandler.get_target_directory(self)
            if not target_dir:
                print("No valid target directory")
                event.ignore()
                return False
            
            # Determinar operación basada en modificadores
            modifiers = QApplication.keyboardModifiers()
            operation = 'copy' if modifiers == Qt.KeyboardModifier.ControlModifier else 'move'
            
            # Realizar operación usando handler universal
            success = UniversalDragDropHandler.handle_file_operation(file_paths, target_dir, operation)
            
            if success:
                # Refrescar widgets
                UniversalDragDropHandler.refresh_after_operation(target_dir)
                event.acceptProposedAction()
                return True
            else:
                event.ignore()
                return False
                
        except Exception as e:
            print(f"Error handling drop with universal handler: {e}")
            event.ignore()
            return False
    
    def _handle_internal_drop(self, event):
        """Manejar drop interno de archivos dentro de la aplicación"""
        try:
            # Obtener items seleccionados del drag interno
            selected_items = self.selectedItems()
            if not selected_items:
                print("No selected items for internal drop")
                event.ignore()
                return
            
            # Extraer paths de los items seleccionados
            internal_files = []
            for item in selected_items:
                file_path = item.data(0, Qt.ItemDataRole.UserRole)
                if file_path and os.path.exists(file_path):
                    internal_files.append(file_path)
            
            if internal_files:
                success = self._handle_drop_with_universal_handler(event, internal_files)
                if not success:
                    event.ignore()
            else:
                print("No valid internal files")
                event.ignore()
                
        except Exception as e:
            print(f"Error handling internal drop: {e}")
            event.ignore()
    
    def _process_internal_data(self, mime_data):
        """Process internal Qt item model data for drag and drop"""
        dropped_files = []
        encoded_data = mime_data.data('application/x-qabstractitemmodeldatalist')
        
        if not encoded_data.isEmpty():
            stream = QDataStream(encoded_data, QIODevice.OpenMode.ReadOnly)
            
            while not stream.atEnd():
                row = stream.readInt32()
                column = stream.readInt32()
                item_values = []
                
                for _ in range(1):  # Read one role
                    role = stream.readInt32()
                    value = stream.readQVariant()
                    item_values.append(value)
                
                # Extract file path from the data
                if item_values and hasattr(item_values[0], 'toString'):
                    file_path = item_values[0].toString()
                    if os.path.exists(file_path):
                        dropped_files.append(file_path)
                        print(f"  Added from internal Qt data: {file_path}")
        
        return dropped_files
    
    def _highlight_item(self, item):
        """Highlight item during drag"""
        # Store original background
        self.drag_target_item = item
        self.original_background = item.background(0)
        
        # Set highlight color
        item.setBackground(0, QColor(144, 238, 144, 100))  # Light green with transparency
        
        print(f"Highlighting drop target in TreeWidget: {item.text(0)}")
    
    def _clear_highlight(self):
        """Clear highlight from previous target"""
        if self.drag_target_item and self.original_background:
            self.drag_target_item.setBackground(0, self.original_background)
            print("Cleared drop target highlight in TreeWidget")
        
        self.drag_target_item = None
    
    def get_drop_target_directory(self):
        """Get target directory for drop - override for TreeWidget"""
        print("Getting drop target directory...")
        
        # Get item under cursor
        pos = self.mapFromGlobal(QCursor.pos())
        item = self.itemAt(pos)
        
        print(f"Cursor pos: {QCursor.pos()}")
        print(f"Widget pos: {pos}")
        print(f"Item at pos: {item}")
        
        if item:
            # Get path from the tree item
            path = item.data(0, Qt.ItemDataRole.UserRole)
            print(f"Item path: {path}")
            
            # Primary check: use os.path.isdir which is more reliable
            path_is_dir = os.path.isdir(path) if path else False
            print(f"Path is directory: {path_is_dir}")
            
            # Secondary check: try to get the is_dir flag (may be None)
            is_dir = item.data(0, Qt.ItemDataRole.UserRole + 1)
            print(f"Is directory flag: {is_dir}")
            
            # Use os.path.isdir as the primary method
            if path and path_is_dir:
                print(f"Valid directory found: {path}")
                return path
        
        # Fallback to current path if no folder under cursor
        print("No valid folder under cursor, using fallback")
        if hasattr(self, 'current_path'):
            return self.current_path
        else:
            # For FileTreeWidget, try to get the current directory from the main window
            try:
                app = QApplication.instance()
                if app and hasattr(app, 'main_window'):
                    main_window = app.main_window
                    current_list = main_window.get_current_file_list()
                    if current_list and hasattr(current_list, 'current_path'):
                        return current_list.current_path
            except Exception as e:
                print(f"Error getting current path from main window: {e}")
            return None
    
    def dragEnterEvent(self, event):
        """Accept drag enter events using universal handler"""
        print("=== FILETREE DRAG ENTER EVENT START ===")
        mime_data = event.mimeData()
        
        # Usar handler universal para extraer archivos externos
        external_files = UniversalDragDropHandler.extract_external_files(mime_data)
        
        if external_files or mime_data.hasFormat('application/x-qabstractitemmodeldatalist'):
            print("FileTree drag enter - accepting")
            event.acceptProposedAction()
        else:
            print("FileTree drag enter - ignoring")
            event.ignore()
        print("=== FILETREE DRAG ENTER EVENT END ===")
    
    def dragMoveEvent(self, event):
        """Handle drag move events with visual feedback"""
        mime_data = event.mimeData()
        if mime_data.hasUrls() and event.buttons() & Qt.MouseButton.LeftButton:
            # Get item under cursor
            pos = event.position().toPoint()
            item = self.itemAt(pos)
            
            # Clear previous highlight
            if self.drag_target_item and self.drag_target_item != item:
                self._clear_highlight()
            
            # Highlight new target item
            if item and item != self.drag_target_item:
                self._highlight_item(item)
            
            event.acceptProposedAction()
        else:
            self._clear_highlight()
            event.ignore()
    
    def dropEvent(self, event):
        """Handle drop events using universal handler"""
        print("=== FILETREE DROP EVENT START ===")
        mime_data = event.mimeData()
        
        # Primero intentar manejar archivos externos
        external_files = UniversalDragDropHandler.extract_external_files(mime_data)
        if external_files:
            print("Processing external files drop")
            success = self._handle_drop_with_universal_handler(event, external_files)
            if success:
                print("=== FILETREE DROP EVENT END ===")
                return
        
        # Si no hay archivos externos, procesar datos internos
        if mime_data.hasFormat('application/x-qabstractitemmodeldatalist'):
            print("Processing internal Qt data")
            self._handle_internal_drop(event)
        else:
            print("No valid data in drop")
            event.ignore()
        
        print("=== FILETREE DROP EVENT END ===")
    
    def _handle_drop_with_universal_handler(self, event, file_paths):
        """Manejar drop usando el handler universal"""
        try:
            # Obtener directorio target
            target_dir = UniversalDragDropHandler.get_target_directory(self)
            if not target_dir:
                print("No valid target directory")
                event.ignore()
                return False
            
            # Determinar operación basada en modificadores
            modifiers = QApplication.keyboardModifiers()
            operation = 'copy' if modifiers == Qt.KeyboardModifier.ControlModifier else 'move'
            
            # Realizar operación usando handler universal
            success = UniversalDragDropHandler.handle_file_operation(file_paths, target_dir, operation)
            
            if success:
                # Refrescar widgets
                UniversalDragDropHandler.refresh_after_operation(target_dir)
                event.acceptProposedAction()
                return True
            else:
                event.ignore()
                return False
                
        except Exception as e:
            print(f"Error handling drop with universal handler: {e}")
            event.ignore()
            return False
    
    def _handle_internal_drop(self, event):
        """Manejar drop interno de archivos dentro de la aplicación"""
        try:
            # Obtener items seleccionados del drag interno
            selected_items = self.selectedItems()
            if not selected_items:
                print("No selected items for internal drop")
                event.ignore()
                return
            
            # Extraer paths de los items seleccionados
            internal_files = []
            for item in selected_items:
                file_path = item.data(0, Qt.ItemDataRole.UserRole)
                if file_path and os.path.exists(file_path):
                    internal_files.append(file_path)
            
            if internal_files:
                success = self._handle_drop_with_universal_handler(event, internal_files)
                if not success:
                    event.ignore()
            else:
                print("No valid internal files")
                event.ignore()
                
        except Exception as e:
            print(f"Error handling internal drop: {e}")
            event.ignore()
    
    def _highlight_item(self, item):
        """Highlight item during drag"""
        # Store original background
        self.drag_target_item = item
        self.original_background = item.background(0)
        
        # Set highlight color
        item.setBackground(0, QColor(144, 238, 144, 100))  # Light green with transparency
        
        print(f"Highlighting drop target: {item.text(0)}")
    
    def _clear_highlight(self):
        """Clear highlight from previous target"""
        if self.drag_target_item and self.original_background:
            try:
                self.drag_target_item.setBackground(0, self.original_background)
                print("Cleared drop target highlight")
            except RuntimeError as e:
                print(f"Warning: Could not clear highlight - item may have been deleted: {e}")
            except Exception as e:
                print(f"Warning: Error clearing highlight: {e}")
        
        self.drag_target_item = None
        self.original_background = None
    
    def _refresh_tree(self):
        """Refresh tree after drop"""
        # Clear any remaining highlight
        self._clear_highlight()
        
        # TreeWidget doesn't need to refresh files - it's just navigation
        # The FileTreeWidget/ThumbnailView will handle refreshing themselves
        print("TreeWidget drop completed - no refresh needed")
    
    # startDrag eliminado - usa implementación más completa de FileTreeWidget para evitar duplicación
    
    def load_tree(self, root_path=None):
        """Load folder tree from all available drives"""
        self.clear()
        
        try:
            # Get all available drives using Windows API
            drives = get_windows_drives()
            print(f"Found {len(drives)} drives:")
            
            for drive_info in drives:
                print(f"  {drive_info['name']} ({drive_info['letter']}) - Type: {drive_info['type']}")
                
                # Create tree item for each drive
                drive_item = self._create_drive_item(drive_info)
                self.addTopLevelItem(drive_item)
                
                # Add dummy child to show expandable icon
                dummy_item = QTreeWidgetItem(["Loading..."])
                drive_item.addChild(dummy_item)
            
            print(f"Successfully loaded {len(drives)} drives in tree")
            
        except Exception as e:
            print(f"Error loading tree: {e}")
            # Fallback to single drive
            try:
                root_item = self._create_tree_item("C:\\", True)
                self.addTopLevelItem(root_item)
                self._load_children(root_item, "C:\\")
                root_item.setExpanded(True)
            except Exception as fallback_error:
                print(f"Fallback also failed: {fallback_error}")
    
    def _create_drive_item(self, drive_info):
        """Create a tree item for a drive"""
        item = QTreeWidgetItem()
        
        # Set display name
        item.setText(0, drive_info['name'])
        
        # Set drive path
        item.setData(0, Qt.ItemDataRole.UserRole, drive_info['path'])
        
        # Set icon based on drive type
        icon = self._get_drive_icon(drive_info['type'])
        item.setIcon(0, icon)
        
        return item
    
    def _get_drive_icon(self, drive_type):
        """Get appropriate icon for drive type"""
        try:
            # Map drive types to appropriate folder icons
            if drive_type == DRIVE_FIXED:
                return self.icon_provider.get_icon("C:\\", 16)  # Use local disk icon
            elif drive_type == DRIVE_REMOVABLE:
                return self.icon_provider.get_icon("A:\\", 16)  # Use removable icon
            elif drive_type == DRIVE_CDROM:
                return self.icon_provider.get_icon("D:\\", 16)  # Use CD icon
            elif drive_type == DRIVE_REMOTE:
                return self.icon_provider.get_icon("\\\\server\\share", 16)  # Network icon
            else:
                return self.icon_provider.get_icon("C:\\", 16)  # Default to local disk
        except:
            # Fallback to default icon
            return self.style().standardIcon(QStyle.StandardPixmap.SP_DriveHDIcon)
    
    def _create_user_folders_item(self):
        """Create user folders section item"""
        item = QTreeWidgetItem()
        item.setText(0, "Carpetas de usuario")
        
        # Get user profile path
        import os
        user_profile = os.path.expanduser("~")
        print(f"User profile path: {user_profile}")
        
        # Set the user profile path as the item's data so it can be navigated
        item.setData(0, Qt.ItemDataRole.UserRole, user_profile)
        
        # Standard user folders
        user_folders = [
            ("Desktop", "Escritorio"),
            ("Documents", "Documentos"),
            ("Downloads", "Descargas"),
            ("Pictures", "Imágenes"),
            ("Music", "Música"),
            ("Videos", "Vídeos"),
            ("Contacts", "Contactos"),
            ("Favorites", "Favoritos"),
            ("Links", "Enlaces")
        ]
        
        # Add each user folder as a child
        for folder_eng, folder_esp in user_folders:
            folder_path = os.path.join(user_profile, folder_eng)
            if os.path.exists(folder_path):
                child_item = QTreeWidgetItem()
                child_item.setText(0, folder_esp)
                child_item.setData(0, Qt.ItemDataRole.UserRole, folder_path)
                
                # Set appropriate icon
                folder_icon = self.icon_provider.get_icon(folder_path, 16)
                child_item.setIcon(0, folder_icon)
                
                item.addChild(child_item)
                print(f"Added user folder: {folder_esp} -> {folder_path}")
        
        # Set user folders icon
        from PyQt6.QtWidgets import QStyle
        user_folders_icon = self.style().standardIcon(QStyle.StandardPixmap.SP_DirIcon)
        item.setIcon(0, user_folders_icon)
        
        return item
    
    def _load_children(self, parent_item, parent_path):
        """Load child folders"""
        print(f"=== LOAD CHILDREN START ===")
        print(f"Parent path: {parent_path}")
        
        try:
            directory = QDir(parent_path)
            print(f"QDir created for: {parent_path}")
            print(f"Directory exists: {directory.exists()}")
            
            folders = directory.entryList(
                QDir.Filter.Dirs | QDir.Filter.NoDotAndDotDot,
                QDir.SortFlag.Name | QDir.SortFlag.IgnoreCase
            )
            
            print(f"Found {len(folders)} folders:")
            for i, folder_name in enumerate(folders[:5]):  # Show first 5
                print(f"  {i+1}: {folder_name}")
            if len(folders) > 5:
                print(f"  ... and {len(folders) - 5} more")
            
            # Check for existing children and only clear if there are duplicates
            existing_children = []
            existing_folder_names = set()
            
            for i in range(parent_item.childCount()):
                child = parent_item.child(i)
                child_path = child.data(0, Qt.ItemDataRole.UserRole)
                if child_path:
                    child_name = os.path.basename(child_path)
                    existing_children.append(child)
                    existing_folder_names.add(child_name)
            
            # Only clear if we have existing children that might cause duplication
            if existing_children:
                # Check if any existing children are duplicates of folders we're about to load
                duplicate_names = set(folders) & existing_folder_names
                if duplicate_names:
                    print(f"Found duplicates: {duplicate_names}, clearing existing children")
                    for child in existing_children:
                        parent_item.removeChild(child)
                    print(f"Cleared {len(existing_children)} existing children")
                else:
                    print(f"No duplicates found, keeping existing {len(existing_children)} children")
            
            for folder_name in folders:
                folder_path = os.path.join(parent_path, folder_name)
                child_item = self._create_tree_item(folder_path)
                parent_item.addChild(child_item)
                
                # Add dummy item to show expand arrow
                dummy = QTreeWidgetItem()
                dummy.setText(0, "Loading...")
                child_item.addChild(dummy)
                
        except (OSError, WindowsError, RuntimeError) as e:
            print(f"Error loading children: {e}")
            import traceback
            traceback.print_exc()
        
        print(f"=== LOAD CHILDREN END ===")
    
    def on_item_clicked(self, item, column):
        """Handle folder selection - expand on single click"""
        path = item.data(column, Qt.ItemDataRole.UserRole)
        if path and os.path.isdir(path):
            # Toggle expansion on single click
            if item.isExpanded():
                item.setExpanded(False)
            else:
                item.setExpanded(True)
            
            # Emit signal to update file list
            self.folder_selected.emit(path)
    
    def navigate_to_path(self, target_path):
        """Navigate to and expand tree items to show the target path"""
        if not target_path or not os.path.exists(target_path):
            return
        
        # Convert to absolute path
        target_path = os.path.abspath(target_path)
        print(f"TreeWidget navigating to: {target_path}")
        
        # Debug: Print all top-level items
        print("Top-level items in tree:")
        for i in range(self.topLevelItemCount()):
            item = self.topLevelItem(i)
            item_text = item.text(0)
            item_path = item.data(0, Qt.ItemDataRole.UserRole)
            print(f"  Item {i}: '{item_text}' -> Path: '{item_path}'")
        
        # Start from root and find the path
        root_drive = os.path.splitdrive(target_path)[0] + "\\"
        print(f"Looking for root drive: '{root_drive}'")
        
        # Find root item by checking stored paths instead of text
        root_item = None
        for i in range(self.topLevelItemCount()):
            item = self.topLevelItem(i)
            item_path = item.data(0, Qt.ItemDataRole.UserRole)
            print(f"  Checking item {i}: path='{item_path}'")
            
            if item_path and item_path.lower() == root_drive.lower():
                root_item = item
                print(f"  Found matching root item!")
                break
        
        if not root_item:
            # Try without backslash
            root_drive_alt = os.path.splitdrive(target_path)[0]
            for i in range(self.topLevelItemCount()):
                item = self.topLevelItem(i)
                item_path = item.data(0, Qt.ItemDataRole.UserRole)
                
                if item_path and item_path.lower() == root_drive_alt.lower():
                    root_item = item
                    print(f"  Found matching root item (alt): {item_path}")
                    break
        
        if not root_item:
            print(f"Root drive not found in tree with any method")
            return
        
        print(f"Using root item: {root_item.text(0)} -> {root_item.data(0, Qt.ItemDataRole.UserRole)}")
        
        self.expandItem(root_item)  # Expand root
        
        # Parse the path components
        path_parts = target_path.replace(root_drive, "").split(os.sep)
        path_parts = [part for part in path_parts if part]  # Remove empty parts
        
        current_item = root_item
        current_path = root_drive
        
        # Navigate through each path component
        for part in path_parts:
            current_path = os.path.join(current_path, part)
            found_item = None
            
            # Search for the folder in current children
            for i in range(current_item.childCount()):
                child = current_item.child(i)
                child_path = child.data(0, Qt.ItemDataRole.UserRole)
                if child_path and child_path.lower() == current_path.lower():
                    found_item = child
                    break
            
            if found_item:
                current_item = found_item
                self.expandItem(current_item)  # Expand this folder
                # Select the item
                self.setCurrentItem(current_item)
                print(f"Expanded and selected: {current_path}")
            else:
                print(f"Folder not found in tree: {current_path}")
                break
    
    def on_item_expanded(self, item):
        """Handle folder expansion - load children on demand"""
        print(f"=== TREE ITEM EXPANDED ===")
        item_text = item.text(0)
        print(f"Expanded item: {item_text}")
        
        # Remove dummy item if exists
        if item.childCount() == 1 and item.child(0).text(0) == "Loading...":
            print("Removing dummy Loading... item")
            item.removeChild(item.child(0))
            
            # Load actual children
            path = item.data(0, Qt.ItemDataRole.UserRole)
            print(f"Item path: {path}")
            print(f"Path exists: {os.path.exists(path) if path else 'No path'}")
            print(f"Path is directory: {os.path.isdir(path) if path else 'No path'}")
            
            if path:
                self._load_children(item, path)
            else:
                print("No path found for expanded item")
        else:
            print(f"Item already has {item.childCount()} children, not loading")
        
        print("=== TREE ITEM EXPANDED END ===")
    
    def _create_tree_item(self, path, is_root=False):
        """Create a tree item for a folder"""
        if is_root and path == "C:\\":
            name = "Local Disk (C:)"
        else:
            name = os.path.basename(path) if not is_root else path
            
        icon = self.icon_provider.get_icon(path, 16)
        
        # Don't pass parent to QTreeWidgetItem - it will be added as child later
        item = QTreeWidgetItem()
        item.setText(0, name)
        item.setIcon(0, icon)
        item.setData(0, Qt.ItemDataRole.UserRole, path)
        
        return item

    def refresh_tree_if_needed(self, source_path=None, target_path=None):
        """Refresh tree if source or target paths are related to current tree items"""
        if not source_path and not target_path:
            return
        
        print(f"TreeWidget checking refresh: source={source_path}, target={target_path}")
        
        # Get parent directories of source and target paths
        source_parent = os.path.dirname(source_path) if source_path else None
        target_parent = os.path.dirname(target_path) if target_path else None
        
        # Check if any expanded item contains the source or target path
        def check_item_recursive(item):
            if not item:
                return False
            
            item_path = item.data(0, Qt.ItemDataRole.UserRole)
            if item_path and os.path.isdir(item_path):
                # Check if this item is the parent of source, target, or contains them
                should_refresh = False
                
                if source_path and (source_path.startswith(item_path + os.sep) or source_path == item_path):
                    should_refresh = True
                if target_path and (target_path.startswith(item_path + os.sep) or target_path == item_path):
                    should_refresh = True
                if source_parent and source_parent == item_path:
                    should_refresh = True
                if target_parent and target_parent == item_path:
                    should_refresh = True
                
                if should_refresh:
                    print(f"TreeWidget refreshing item: {item_path}")
                    # Force refresh by removing dummy and reloading children
                    self._refresh_item_children(item)
                    return True
            
            # Check children recursively
            for i in range(item.childCount()):
                if check_item_recursive(item.child(i)):
                    return True
            
            return False
        
        # Check all top-level items
        for i in range(self.topLevelItemCount()):
            check_item_recursive(self.topLevelItem(i))
    
    def _refresh_item_children(self, item):
        """Refresh children of a specific tree item"""
        item_path = item.data(0, Qt.ItemDataRole.UserRole)
        if not item_path or not os.path.isdir(item_path):
            return
        
        print(f"Refreshing children for: {item_path}")
        
        # Remove all children
        item.takeChildren()
        
        # Load children again
        self._load_children(item, item_path)

    def contextMenuEvent(self, event):
        """Show the native Windows context menu on right click"""
        item = self.itemAt(event.pos())
        if not item:
            return

        if not item.isSelected():
            self.clearSelection()
            item.setSelected(True)

        self.setCurrentItem(item)

        # Get path from the tree item
        path = item.data(0, Qt.ItemDataRole.UserRole)
        if path and os.path.exists(path):
            selected_paths = [path]
            show_windows_shell_context_menu(self, selected_paths, event.globalPos())


class BreadcrumbWidget(DragDropMixin, QWidget):
    """Breadcrumb navigation widget - shows path as clickable buttons"""
    
    path_selected = pyqtSignal(str)
    
    def __init__(self, parent=None):
        QWidget.__init__(self, parent)
        # Initialize DragDropMixin
        DragDropMixin.__init__(self)
        
        # Agregar _is_valid_mime_data directamente si no existe
        if not hasattr(self, '_is_valid_mime_data'):
            print("Adding _is_valid_mime_data method directly to BreadcrumbWidget")
            def _is_valid_mime_data_impl(mime_data):
                if not mime_data:
                    return False
                has_urls = mime_data.hasUrls()
                has_internal = mime_data.hasFormat('application/x-qabstractitemmodeldatalist')
                return has_urls or has_internal
            self._is_valid_mime_data = _is_valid_mime_data_impl
        
        self.layout = QHBoxLayout()
        self.layout.setContentsMargins(0, 0, 0, 0)
        self.layout.setSpacing(2)
        self.setLayout(self.layout)
        
        self.setMaximumHeight(32)
        self.buttons = []
        self.current_path = ""
        
        # Enable drag and drop
        self.setAcceptDrops(True)
    
    def update_path(self, path):
        """Update breadcrumb buttons based on path"""
        # Clear existing buttons
        while self.layout.count():
            item = self.layout.takeAt(0)
            if item and item.widget():
                item.widget().deleteLater()
        self.buttons = []
        self.current_path = path
        
        if not path:
            return
        
        # Normalize path
        path = os.path.normpath(path)
        
        # Split path into parts
        if IS_WINDOWS:
            # Handle Windows paths like C:\Users\...
            parts = path.split(os.sep)
            parts = [p for p in parts if p]  # Remove empty strings
        else:
            # Handle Unix paths like /home/user/...
            parts = path.split(os.sep)
            parts = [p for p in parts if p]  # Remove empty strings
            if path.startswith(os.sep):
                parts.insert(0, os.sep)
        
        # Create buttons for each part
        current = ""
        for i, part in enumerate(parts):
            if IS_WINDOWS and i == 0:
                # Windows drive letter (e.g., "C:")
                current = part + os.sep
                button_text = part + ":"
            else:
                current = os.path.join(current, part) if current else part
                button_text = part
            
            button = QPushButton(button_text)
            button.setMaximumHeight(24)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setFlat(True)
            button.setStyleSheet(
                "QPushButton { padding: 2px 8px; border-radius: 3px; }"
                "QPushButton:hover { background-color: #e0e0e0; }"
            )
            
            # Store the path this button navigates to
            button_path = current
            button.clicked.connect(lambda checked=False, p=button_path: self.path_selected.emit(p))
            
            self.layout.addWidget(button)
            self.buttons.append(button)
            
            # Add separator between buttons (except after last one)
            if i < len(parts) - 1:
                separator = QLabel("›")
                separator.setStyleSheet("color: #888; margin: 0px 2px;")
                self.layout.addWidget(separator)
        
        # Add stretch at end
        self.layout.addStretch()

    def dragEnterEvent(self, event):
        """Accept drag enter events"""
        mime_data = event.mimeData()
        if self._is_valid_mime_data(mime_data):
            print("Breadcrumb drag enter - accepting")
            event.acceptProposedAction()
        else:
            event.ignore()

    def dragMoveEvent(self, event):
        """Handle drag move events"""
        mime_data = event.mimeData()
        if self._is_valid_mime_data(mime_data):
            event.acceptProposedAction()
        else:
            event.ignore()

    def dropEvent(self, event):
        """Handle drop events - move files to current breadcrumb path"""
        print("=== BREADCRUMB DROP EVENT START ===")
        mime_data = event.mimeData()
        
        if not (self._is_valid_mime_data(mime_data)):
            print("No supported data in breadcrumb drop")
            event.ignore()
            return
        
        if not self.current_path or not os.path.exists(self.current_path):
            print("Invalid breadcrumb path for drop")
            event.ignore()
            return
        
        # Get dropped files
        dropped_files = []
        
        if mime_data.hasUrls():
            urls = mime_data.urls()
            print(f"Breadcrumb drop has {len(urls)} URLs")
            for url in urls:
                if url.isLocalFile():
                    file_path = url.toLocalFile()
                    if os.path.exists(file_path):
                        dropped_files.append(file_path)
                        print(f"  Added: {file_path}")
        
        elif mime_data.hasFormat('application/x-qabstractitemmodeldatalist'):
            print("Processing internal Qt data in breadcrumb")
            # This would require more complex handling for internal drag
            # For now, just ignore internal data drops to breadcrumb
            print("Internal drag to breadcrumb not supported")
            event.ignore()
            return
        
        if not dropped_files:
            print("No valid files to drop in breadcrumb")
            event.ignore()
            return
        
        # Move files using the main window's method
        print("=== BREADCRUMB LOOKING FOR MOVE_OR_COPY_FILE ===")
        
        # Try to find the main window through parent hierarchy (same as TreeWidget)
        main_window = self
        level = 0
        while main_window and not hasattr(main_window, '_move_or_copy_file'):
            main_window = main_window.parent()
            level += 1
            if level > 10:  # Prevent infinite loop
                break
        
        if main_window and hasattr(main_window, '_move_or_copy_file'):
            print(f"Found _move_or_copy_file in breadcrumb: {type(main_window).__name__}")
            print(f"Moving {len(dropped_files)} files to breadcrumb path: {self.current_path}")
            moved_count = 0
            try:
                for file_path in dropped_files:
                    if main_window._move_or_copy_file(file_path, self.current_path, Qt.KeyboardModifier.NoModifier):
                        moved_count += 1
                
                if moved_count > 0:
                    print(f"Successfully moved {moved_count} files to breadcrumb path")
                    # Force refresh all views
                    if hasattr(main_window, 'refresh_all_views'):
                        main_window.refresh_all_views(dropped_files[0] if dropped_files else None, self.current_path)
                    elif hasattr(main_window, 'refresh_current_view'):
                        main_window.refresh_current_view()
                else:
                    print("No files were moved to breadcrumb path")
                    
            except Exception as e:
                print(f"Error moving files to breadcrumb path: {e}")
        else:
            print("ERROR: Main window _move_or_copy_file method not found for breadcrumb!")
            print(f"Final main_window: {main_window}")
        print("=== END BREADCRUMB LOOKING FOR MOVE_OR_COPY_FILE ===")
        
        event.acceptProposedAction()
        print("=== BREADCRUMB DROP EVENT END ===")


class SearchResultsList(QTreeWidget):
    """Custom QTreeWidget with rubber band selection for search results"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setSelectionMode(QTreeWidget.SelectionMode.ExtendedSelection)
        self.setSelectionBehavior(QTreeWidget.SelectionBehavior.SelectRows)
        self.setRootIsDecorated(False)
        self.setAlternatingRowColors(True)
        self.setSortingEnabled(True)
        
        # Setup columns
        self.setHeaderLabels(["Nombre", "Directorio", "Tamaño", "Tipo"])
        self.columnCount = 4
        
        # Set column widths
        self.setColumnWidth(0, 300)  # Nombre
        self.setColumnWidth(1, 400)  # Directorio
        self.setColumnWidth(2, 100)  # Tamaño
        self.setColumnWidth(3, 80)   # Tipo
        
        # Rubber band selection
        self.rubber_band = None
        self.rubber_band_origin = None
        self.rubber_band_selection = False
        
        # Enable mouse tracking
        self.setMouseTracking(True)
    
    def mousePressEvent(self, event):
        """Handle mouse press for rubber band selection"""
        if event.button() == Qt.MouseButton.LeftButton:
            # Check if clicking on empty space
            item_at_pos = self.itemAt(event.pos())
            if not item_at_pos:
                # Start rubber band selection
                self.rubber_band_selection = True
                self.rubber_band_origin = event.pos()
                
                # Create rubber band
                if self.rubber_band:
                    self.rubber_band.deleteLater()
                self.rubber_band = QRubberBand(QRubberBand.Shape.Rectangle, self)
                self.rubber_band.setGeometry(QRect(self.rubber_band_origin, QSize()))
                self.rubber_band.show()
                
                # Clear current selection
                self.clearSelection()
                event.accept()
                return
        
        super().mousePressEvent(event)
    
    def mouseMoveEvent(self, event):
        """Handle mouse move for rubber band selection"""
        if self.rubber_band_selection and self.rubber_band:
            # Update rubber band geometry
            rect = QRect(self.rubber_band_origin, event.pos()).normalized()
            self.rubber_band.setGeometry(rect)
            
            # Select items within the rubber band
            self.select_items_in_rect(rect)
            
            event.accept()
            return
        
        super().mouseMoveEvent(event)
    
    def mouseReleaseEvent(self, event):
        """Handle mouse release for rubber band selection"""
        if event.button() == Qt.MouseButton.LeftButton and self.rubber_band_selection:
            # Hide and delete rubber band
            if self.rubber_band:
                self.rubber_band.hide()
                self.rubber_band.deleteLater()
                self.rubber_band = None
            
            self.rubber_band_selection = False
            self.rubber_band_origin = None
            event.accept()
            return
        
        super().mouseReleaseEvent(event)
    
    def contextMenuEvent(self, event):
        """Show context menu for selected items"""
        
        # Get item at position
        item = self.itemAt(event.pos())
        if not item:
            return
        
        # Select the item if not already selected
        if not item.isSelected():
            self.clearSelection()
            item.setSelected(True)
        
        # Create context menu
        menu = QMenu(self)
        
        # Add actions
        open_action = QAction("Abrir", self)
        open_action.triggered.connect(lambda: self.open_selected_items())
        menu.addAction(open_action)
        
        # Add separator
        menu.addSeparator()
        
        copy_action = QAction("Copiar", self)
        copy_action.triggered.connect(lambda: self.copy_selected_items())
        menu.addAction(copy_action)
        
        cut_action = QAction("Cortar", self)
        cut_action.triggered.connect(lambda: self.cut_selected_items())
        menu.addAction(cut_action)
        
        delete_action = QAction("Eliminar", self)
        delete_action.triggered.connect(lambda: self.delete_selected_items())
        menu.addAction(delete_action)
        
        # Add separator
        menu.addSeparator()
        
        locate_action = QAction("Abrir ubicación", self)
        locate_action.triggered.connect(lambda: self.locate_selected_items())
        menu.addAction(locate_action)
        
        properties_action = QAction("Propiedades", self)
        properties_action.triggered.connect(lambda: self.show_properties())
        menu.addAction(properties_action)
        
        # Show menu
        menu.exec(event.globalPos())
    
    def open_selected_items(self):
        """Open selected items"""
        selected_items = self.selectedItems()
        for item in selected_items:
            file_path = item.data(0, Qt.ItemDataRole.UserRole)
            if file_path and os.path.exists(file_path):
                try:
                    if os.path.isdir(file_path):
                        # Navigate to directory using parent window
                        if self.parent() and hasattr(self.parent(), 'parent_window'):
                            self.parent().parent_window.load_directory(file_path)
                    else:
                        # Open file with default application
                        if IS_WINDOWS:
                            os.startfile(file_path)
                        else:
                            import subprocess
                            subprocess.run(["xdg-open", file_path])
                except Exception as e:
                    print(f"Error opening {file_path}: {e}")
    
    def copy_selected_items(self):
        """Copy selected items to clipboard"""
        selected_items = self.selectedItems()
        if not selected_items:
            return
        
        file_paths = []
        for item in selected_items:
            file_path = item.data(0, Qt.ItemDataRole.UserRole)
            if file_path and os.path.exists(file_path):
                file_paths.append(file_path)
        
        if file_paths and IS_WINDOWS:
            try:
                # Try to use win32clipboard for Windows native file copy
                import win32clipboard
                import win32con
                
                # Use Windows clipboard format for file paths
                win32clipboard.OpenClipboard()
                win32clipboard.EmptyClipboard()
                win32clipboard.SetClipboardData(win32con.CF_HDROP, 
                    b'\0'.join(path.encode('utf-8') + b'\0' for path in file_paths) + b'\0\0')
                win32clipboard.CloseClipboard()
                print(f"Copied {len(file_paths)} files to clipboard using win32clipboard")
            except ImportError:
                # Fallback to Qt clipboard if win32clipboard is not available
                print("win32clipboard not available, using Qt clipboard fallback")
                self._copy_with_qt_clipboard(file_paths)
            except Exception as e:
                print(f"Error with win32clipboard, using Qt fallback: {e}")
                self._copy_with_qt_clipboard(file_paths)
        elif file_paths:
            # Non-Windows systems use Qt clipboard
            self._copy_with_qt_clipboard(file_paths)
    
    def _copy_with_qt_clipboard(self, file_paths):
        """Fallback method using Qt clipboard"""
        from PyQt6.QtCore import QMimeData
        
        try:
            clipboard = QApplication.clipboard()
            mime_data = QMimeData()
            
            # Set file URLs
            urls = [QUrl.fromLocalFile(path) for path in file_paths]
            mime_data.setUrls(urls)
            
            # Also set as plain text for compatibility
            text_paths = '\n'.join(file_paths)
            mime_data.setText(text_paths)
            
            clipboard.setMimeData(mime_data)
            print(f"Copied {len(file_paths)} files to clipboard using Qt fallback")
        except Exception as e:
            print(f"Error copying to clipboard: {e}")
    
    def cut_selected_items(self):
        """Cut selected items (copy + mark for deletion)"""
        self.copy_selected_items()
        # Store cut items for later paste operation
        if hasattr(self.parent(), 'cut_files'):
            self.parent().cut_files = [item.data(Qt.ItemDataRole.UserRole) 
                                     for item in self.selectedItems() 
                                     if item.data(Qt.ItemDataRole.UserRole) and 
                                        os.path.exists(item.data(Qt.ItemDataRole.UserRole))]
    
    def delete_selected_items(self):
        """Delete selected items using Windows recycle bin API"""
        from PyQt6.QtWidgets import QMessageBox
        
        selected_items = self.selectedItems()
        if not selected_items:
            return
        
        # Confirm deletion
        reply = QMessageBox.question(self, 'Mover a la papelera', 
                                   f'¿Está seguro de que desea mover {len(selected_items)} elemento(s) a la papelera?',
                                   QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        
        if reply == QMessageBox.StandardButton.Yes:
            if RECYCLE_BIN_AVAILABLE and IS_WINDOWS:
                # Use Windows API to move to recycle bin
                try:
                    # Collect file paths
                    file_paths = []
                    for item in selected_items:
                        file_path = item.data(0, Qt.ItemDataRole.UserRole)
                        if file_path and os.path.exists(file_path):
                            file_paths.append(file_path)
                    
                    if file_paths:
                        # Prepare file paths for Windows API (double-null terminated)
                        paths_with_nulls = '\0'.join(file_paths) + '\0\0'
                        
                        # Create SHFILEOPSTRUCT
                        fileop = SHFILEOPSTRUCT()
                        fileop.hwnd = 0
                        fileop.wFunc = 0x0003  # FO_DELETE
                        fileop.pFrom = paths_with_nulls
                        fileop.pTo = None
                        fileop.fFlags = 0x0040 | 0x0010  # FOF_ALLOWUNDO | FOF_SILENT
                        fileop.fAnyOperationsAborted = False
                        
                        # Call SHFileOperation
                        result = shell32.SHFileOperation(ctypes.byref(fileop))
                        
                        if result == 0:
                            QMessageBox.information(self, 'Movido a la papelera', 
                                                  f'Se movieron {len(file_paths)} elemento(s) a la papelera.')
                            # Refresh search results
                            if hasattr(self.parent(), 'perform_search'):
                                self.parent().perform_search()
                        else:
                            QMessageBox.warning(self, 'Error', 
                                             f'No se pudieron mover los elementos a la papelera. Código: {result}')
                            
                except Exception as e:
                    print(f"Error using Windows recycle bin API: {e}")
                    # Fallback to direct deletion
                    self._delete_directly(selected_items)
            else:
                # Fallback for non-Windows or if API not available
                self._delete_directly(selected_items)
    
    def _delete_directly(self, selected_items):
        """Fallback method for direct deletion"""
        from PyQt6.QtWidgets import QMessageBox
        
        deleted_count = 0
        failed_count = 0
        for item in selected_items:
            file_path = item.data(0, Qt.ItemDataRole.UserRole)
            if file_path and os.path.exists(file_path):
                try:
                    # Direct deletion
                    if os.path.isdir(file_path):
                        shutil.rmtree(file_path)
                        print(f"Deleted directory: {file_path}")
                    else:
                        os.remove(file_path)
                        print(f"Deleted file: {file_path}")
                    deleted_count += 1
                except Exception as e:
                    print(f"Error deleting {file_path}: {e}")
                    failed_count += 1
            else:
                print(f"File does not exist: {file_path}")
                failed_count += 1
        
        # Show result message
        if deleted_count > 0:
            if failed_count > 0:
                QMessageBox.information(self, 'Eliminación completada', 
                                      f'Se eliminaron {deleted_count} elemento(s) correctamente. {failed_count} elemento(s) fallaron.')
            else:
                QMessageBox.information(self, 'Eliminación completada', 
                                      f'Se eliminaron {deleted_count} elemento(s) correctamente')
            
            # Refresh search results
            if hasattr(self.parent(), 'perform_search'):
                self.parent().perform_search()
        elif failed_count > 0:
            QMessageBox.warning(self, 'Error de eliminación', 
                             f'No se pudieron eliminar {failed_count} elemento(s).')
    
    def locate_selected_items(self):
        """Locate selected items in file explorer"""
        selected_items = self.selectedItems()
        if selected_items:
            item = selected_items[0]  # Use first item
            file_path = item.data(0, Qt.ItemDataRole.UserRole)
            if file_path and os.path.exists(file_path):
                directory = os.path.dirname(file_path)
                if self.parent() and hasattr(self.parent(), 'parent_window'):
                    self.parent().parent_window.load_directory(directory)
                    # Select the file in the new directory
                    self.parent().parent_window.select_file_by_name(os.path.basename(file_path))
    
    def show_properties(self):
        """Show properties dialog for selected item"""
        selected_items = self.selectedItems()
        if selected_items:
            item = selected_items[0]  # Use first item
            file_path = item.data(0, Qt.ItemDataRole.UserRole)
            if file_path and os.path.exists(file_path):
                if IS_WINDOWS:
                    import subprocess
                    subprocess.run(["explorer", "/select,", file_path])
                else:
                    # For non-Windows, just show basic info
                    try:
                        stat = os.stat(file_path)
                        size = stat.st_size
                        modified = stat.st_mtime
                        from PyQt6.QtWidgets import QMessageBox
                        info = f"Archivo: {os.path.basename(file_path)}\n"
                        info += f"Tamaño: {size} bytes\n"
                        info += f"Modificado: {modified}"
                        QMessageBox.information(self, "Propiedades", info)
                    except Exception as e:
                        print(f"Error showing properties: {e}")
    
    def select_items_in_rect(self, rect):
        """Select all items within the given rectangle"""
        iterator = QTreeWidgetItemIterator(self)
        while iterator.value():
            item = iterator.value()
            item_rect = self.visualItemRect(item)
            
            # Check if item intersects with rubber band rect
            if rect.intersects(item_rect):
                item.setSelected(True)
            else:
                item.setSelected(False)
            iterator += 1


class SearchDialog(QDialog):
    """Search dialog with input field and results"""
    
    def __init__(self, parent):
        super().__init__(parent)
        self.parent_window = parent
        self.search_results = []
        
        self.setup_ui()
        self.load_search_text()
        
    def setup_ui(self):
        """Setup the search dialog UI"""
        self.setWindowTitle("Búsqueda de archivos")
        self.setGeometry(200, 200, 900, 700)
        self.setModal(True)
        
        layout = QVBoxLayout(self)
        
        # Search input section
        search_layout = QHBoxLayout()
        search_label = QLabel("Buscar:")
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Escriba el término de búsqueda y presione Intro...")
        self.search_input.returnPressed.connect(self.perform_search)
        
        search_btn = QPushButton("Buscar")
        search_btn.clicked.connect(self.perform_search)
        
        search_layout.addWidget(search_label)
        search_layout.addWidget(self.search_input)
        search_layout.addWidget(search_btn)
        
        layout.addLayout(search_layout)
        
        # Results section
        results_label = QLabel("Resultados:")
        layout.addWidget(results_label)
        
        self.results_list = SearchResultsList()
        self.results_list.doubleClicked.connect(self.open_selected_item)
        layout.addWidget(self.results_list)
        
        # Status label
        self.status_label = QLabel("Escriba un término de búsqueda para comenzar")
        layout.addWidget(self.status_label)
        
        # Buttons
        button_layout = QHBoxLayout()
        
        open_btn = QPushButton("Abrir")
        open_btn.clicked.connect(self.open_selected_item)
        
        open_location_btn = QPushButton("Abrir ubicación")
        open_location_btn.clicked.connect(self.open_location)
        
        close_btn = QPushButton("Cerrar")
        close_btn.clicked.connect(self.close)
        
        button_layout.addWidget(open_btn)
        button_layout.addWidget(open_location_btn)
        button_layout.addStretch()
        button_layout.addWidget(close_btn)
        
        layout.addLayout(button_layout)
        
        # Focus on search input when dialog opens
        self.search_input.setFocus()
        
    def perform_search(self):
        """Perform search and display results"""
        search_text = self.search_input.text().strip()
        if not search_text:
            self.status_label.setText("Por favor, escriba un término de búsqueda")
            return
        
        # Save search text for persistence
        self.save_search_text(search_text)
        
        current_path = self.parent_window._get_current_tab_path()
        if not current_path:
            self.status_label.setText("No hay directorio seleccionado")
            return
        
        self.search_results = []
        self.search_files_recursive(current_path, search_text.lower())
        
        # Update status
        self.status_label.setText(f"Se encontraron {len(self.search_results)} resultados para '{search_text}'")
        
        # Clear and populate results
        self.populate_results()
    
    def save_search_text(self, search_text):
        """Save search text to settings"""
        try:
            settings = QSettings("FileExplorer", "SearchSettings")
            settings.setValue("last_search_text", search_text)
            settings.sync()
        except Exception as e:
            print(f"Error saving search text: {e}")
    
    def load_search_text(self):
        """Load search text from settings"""
        try:
            settings = QSettings("FileExplorer", "SearchSettings")
            last_search = settings.value("last_search_text", "")
            if last_search:
                self.search_input.setText(last_search)
                # Select text for easy replacement
                self.search_input.selectAll()
        except Exception as e:
            print(f"Error loading search text: {e}")
        
    def search_files_recursive(self, directory, search_text):
        """Recursively search for files and folders"""
        try:
            for item in os.listdir(directory):
                item_path = os.path.join(directory, item)
                
                # Check if item name contains search text
                if search_text in item.lower():
                    self.search_results.append(item_path)
                
                # Recursively search subdirectories
                if os.path.isdir(item_path):
                    self.search_files_recursive(item_path, search_text)
        except (OSError, PermissionError):
            # Skip directories we can't access
            pass
    
    def populate_results(self):
        """Populate the results list with search results"""
        self.results_list.clear()
        
        if not self.search_results:
            return
        
        # Sort results by type (directories first, then files) and name
        sorted_results = sorted(self.search_results, key=lambda x: (not os.path.isdir(x), x.lower()))
        
        for result_path in sorted_results:
            try:
                if os.path.exists(result_path):
                    # Create tree widget item
                    item = QTreeWidgetItem(self.results_list)
                    
                    # Set file name
                    item.setText(0, os.path.basename(result_path))
                    
                    # Set directory path
                    item.setText(1, os.path.dirname(result_path))
                    
                    # Set file size and type
                    if os.path.isdir(result_path):
                        item.setText(2, "[Carpeta]")
                        item.setText(3, "Carpeta")
                        item.setIcon(0, self.style().standardIcon(QStyle.StandardPixmap.SP_DirIcon))
                    else:
                        # Get file size
                        try:
                            size = os.path.getsize(result_path)
                            if size < 1024:
                                size_str = f"{size} B"
                            elif size < 1024 * 1024:
                                size_str = f"{size // 1024} KB"
                            else:
                                size_str = f"{size // (1024 * 1024)} MB"
                            item.setText(2, size_str)
                        except:
                            item.setText(2, "N/A")
                        
                        # Get file type
                        _, ext = os.path.splitext(result_path)
                        item.setText(3, ext[1:].upper() if ext else "Archivo")
                        item.setIcon(0, self.style().standardIcon(QStyle.StandardPixmap.SP_FileIcon))
                    
                    # Store full path in user data
                    item.setData(0, Qt.ItemDataRole.UserRole, result_path)
                    
                    # Add tooltip with full path
                    item.setToolTip(0, result_path)
                    
            except Exception as e:
                print(f"Error adding search result {result_path}: {e}")
    
    def open_selected_item(self):
        """Open the selected item"""
        current_item = self.results_list.currentItem()
        if current_item:
            file_path = current_item.data(Qt.ItemDataRole.UserRole)
            if file_path and os.path.exists(file_path):
                try:
                    if os.path.isdir(file_path):
                        self.parent_window.load_directory(file_path)
                    else:
                        if IS_WINDOWS:
                            os.startfile(file_path)
                        else:
                            import subprocess
                            subprocess.run(["xdg-open", file_path])
                    print(f"Opened: {file_path}")
                except Exception as e:
                    print(f"Error opening {file_path}: {e}")
    
    def open_location(self):
        """Open the location of the selected item"""
        current_item = self.results_list.currentItem()
        if current_item:
            file_path = current_item.data(Qt.ItemDataRole.UserRole)
            if file_path and os.path.exists(file_path):
                directory = os.path.dirname(file_path)
                self.parent_window.load_directory(directory)
                # Select the file in the new directory
                self.parent_window.select_file_by_name(os.path.basename(file_path))
                print(f"Opened location: {directory}")


class SearchResultsDialog(QDialog):
    """Dialog to display search results"""
    
    def __init__(self, parent, search_text, search_results):
        super().__init__(parent)
        self.search_text = search_text
        self.search_results = search_results
        self.parent_window = parent
        
        self.setup_ui()
        self.populate_results()
        
    def setup_ui(self):
        """Setup the dialog UI"""
        self.setWindowTitle(f"Resultados de búsqueda: {self.search_text}")
        self.setGeometry(200, 200, 800, 600)
        self.setModal(True)
        
        layout = QVBoxLayout(self)
        
        # Header with search info
        header_label = QLabel(f"Se encontraron {len(self.search_results)} resultados para '{self.search_text}'")
        header_label.setStyleSheet("font-weight: bold; font-size: 12px; padding: 5px;")
        layout.addWidget(header_label)
        
        # Results list
        self.results_list = QListWidget()
        self.results_list.doubleClicked.connect(self.open_selected_item)
        layout.addWidget(self.results_list)
        
        # Buttons
        button_layout = QHBoxLayout()
        
        open_btn = QPushButton("Abrir")
        open_btn.clicked.connect(self.open_selected_item)
        
        open_location_btn = QPushButton("Abrir ubicación")
        open_location_btn.clicked.connect(self.open_location)
        
        close_btn = QPushButton("Cerrar")
        close_btn.clicked.connect(self.close)
        
        button_layout.addWidget(open_btn)
        button_layout.addWidget(open_location_btn)
        button_layout.addStretch()
        button_layout.addWidget(close_btn)
        
        layout.addLayout(button_layout)
        
    def populate_results(self):
        """Populate the results list with search results"""
        print(f"Populating results with {len(self.search_results)} items")
        
        # Sort results by type (directories first, then files) and name
        sorted_results = sorted(self.search_results, key=lambda x: (not os.path.isdir(x), x.lower()))
        
        for i, result_path in enumerate(sorted_results):
            try:
                if os.path.exists(result_path):
                    print(f"Adding result {i+1}: {result_path}")
                    
                    item = QListWidgetItem(os.path.basename(result_path))
                    item.setData(Qt.ItemDataRole.UserRole, result_path)
                    
                    # Set appropriate icon
                    if os.path.isdir(result_path):
                        item.setIcon(self.style().standardIcon(QStyle.StandardPixmap.SP_DirIcon))
                        # Add directory info
                        item.setText(f"{item.text()} [Carpeta]")
                    else:
                        item.setIcon(self.style().standardIcon(QStyle.StandardPixmap.SP_FileIcon))
                        # Add file size info
                        try:
                            size = os.path.getsize(result_path)
                            if size < 1024:
                                size_str = f"{size} B"
                            elif size < 1024 * 1024:
                                size_str = f"{size // 1024} KB"
                            else:
                                size_str = f"{size // (1024 * 1024)} MB"
                            item.setText(f"{item.text()} [{size_str}]")
                        except:
                            pass
                    
                    # Add tooltip with full path
                    item.setToolTip(result_path)
                    
                    self.results_list.addItem(item)
                    print(f"Successfully added item: {item.text()}")
                else:
                    print(f"Path does not exist: {result_path}")
            except Exception as e:
                print(f"Error adding search result {result_path}: {e}")
        
        print(f"Finished populating. List now has {self.results_list.count()} items")
    
    def open_selected_item(self):
        """Open the selected item"""
        current_item = self.results_list.currentItem()
        if current_item:
            file_path = current_item.data(Qt.ItemDataRole.UserRole)
            if file_path and os.path.exists(file_path):
                try:
                    if os.path.isdir(file_path):
                        self.parent_window.load_directory(file_path)
                    else:
                        if IS_WINDOWS:
                            os.startfile(file_path)
                        else:
                            import subprocess
                            subprocess.run(["xdg-open", file_path])
                    # Don't close the dialog automatically
                    print(f"Opened: {file_path}")
                except Exception as e:
                    print(f"Error opening {file_path}: {e}")
    
    def open_location(self):
        """Open the location of the selected item"""
        current_item = self.results_list.currentItem()
        if current_item:
            file_path = current_item.data(Qt.ItemDataRole.UserRole)
            if file_path and os.path.exists(file_path):
                directory = os.path.dirname(file_path)
                self.parent_window.load_directory(directory)
                # Select the file in the new directory
                self.parent_window.select_file_by_name(os.path.basename(file_path))
                # Don't close the dialog automatically
                print(f"Opened location: {directory}")


class FileExplorerWindow(QMainWindow):
    """Main file explorer window"""
    
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Windows Explorer Clone - PyQt6")
        self.setGeometry(100, 100, 1200, 700)
        
        # Navigation history
        self.history = []
        self.history_index = -1
        
        # Search functionality
        self.search_widget = None
        self.search_results = []
        self.current_search_index = 0
        
        # Initialize UI
        self.setup_ui()
        self.setup_menu()
        self.setup_toolbar()
        self.setup_statusbar()
        
        # Load initial directory
        root_path = self._get_default_root_path()
        self.tree_widget.load_tree(root_path)  # Load tree initially
        self.load_directory(root_path)
    
    def changeEvent(self, event):
        """Handle window state changes including activation"""
        super().changeEvent(event)
        
        if event.type() == event.Type.ActivationChange:
            if self.isActiveWindow():
                # Window has been brought to front, refresh controls
                self.refresh_on_activation()
    
    def refresh_on_activation(self):
        """Refresh all controls when window is activated"""
        try:
            print("Window activated - refreshing controls...")
            
            # Refresh current file list
            current_list = self.get_current_file_list()
            if current_list and hasattr(current_list, 'current_path') and current_list.current_path:
                if os.path.exists(current_list.current_path):
                    current_list.load_files(current_list.current_path)
                    print(f"Refreshed file list: {current_list.current_path}")
            
            # Refresh tree widget if needed
            if self.tree_widget:
                current_item = self.tree_widget.currentItem()
                if current_item:
                    item_path = current_item.data(0, Qt.ItemDataRole.UserRole)
                    if item_path and os.path.exists(item_path):
                        self.tree_widget._load_children(current_item, item_path)
                        print(f"Refreshed tree item: {item_path}")
            
            # Update status bar
            if hasattr(self, 'status_bar') and current_list:
                self.status_bar.showMessage("Actualizado")
            
        except Exception as e:
            print(f"Error refreshing controls on activation: {e}")
    
    def refresh_all_controls(self):
        """Refresh all controls after any file operation"""
        try:
            print("🔄 === REFRESHING ALL CONTROLS === 🔄")
            
            # Refresh current file list in all views
            current_path = self._get_current_tab_path()
            print(f"  Current path from _get_current_tab_path(): {current_path}")
            print(f"  Path exists: {os.path.exists(current_path) if current_path else 'N/A'}")
            
            if current_path and os.path.exists(current_path):
                print(f"Refreshing path: {current_path}")
                
                # Refresh tree widget
                if hasattr(self, 'tree_widget') and self.tree_widget:
                    print("  ✓ Tree widget found, refreshing...")
                    try:
                        # TreeWidget has refresh_tree_if_needed method
                        if hasattr(self.tree_widget, 'refresh_tree_if_needed'):
                            self.tree_widget.refresh_tree_if_needed(target_path=current_path)
                        elif hasattr(self.tree_widget, 'refresh_current'):
                            self.tree_widget.refresh_current()
                        else:
                            # Fallback: try to refresh the current item
                            current_item = self.tree_widget.currentItem()
                            if current_item and hasattr(self.tree_widget, '_refresh_item_children'):
                                self.tree_widget._refresh_item_children(current_item)
                        print("  ✓ Tree widget refreshed successfully")
                    except Exception as e:
                        print(f"  ✗ Error refreshing tree widget: {e}")
                else:
                    print("  ⚠ Tree widget not found or None")
                
                # Refresh thumbnail view
                if hasattr(self, 'thumbnail_view') and self.thumbnail_view:
                    print("  ✓ Thumbnail view found, refreshing...")
                    try:
                        self.thumbnail_view.load_files(current_path)
                        print("  ✓ Thumbnail view refreshed successfully")
                    except Exception as e:
                        print(f"  ✗ Error refreshing thumbnail view: {e}")
                else:
                    print("  ⚠ Thumbnail view not found or None")
                
                # Refresh file tree (FileTreeWidget)
                if hasattr(self, 'get_current_file_list'):
                    current_file_list = self.get_current_file_list()
                    if current_file_list and hasattr(current_file_list, 'load_files'):
                        print("  ✓ FileTreeWidget found, refreshing...")
                        try:
                            current_file_list.load_files(current_path)
                            print("  ✓ FileTreeWidget refreshed successfully")
                        except Exception as e:
                            print(f"  ✗ Error refreshing FileTreeWidget: {e}")
                    else:
                        print("  ⚠ FileTreeWidget not found or no load_files method")
                else:
                    print("  ⚠ No get_current_file_list method found")
                
                # Refresh breadcrumb
                if hasattr(self, 'breadcrumb_widget') and self.breadcrumb_widget:
                    print("  ✓ Breadcrumb widget found, refreshing...")
                    try:
                        self.breadcrumb_widget.set_path(current_path)
                        print("  ✓ Breadcrumb refreshed successfully")
                    except Exception as e:
                        print(f"  ✗ Error refreshing breadcrumb: {e}")
                else:
                    print("  ⚠ Breadcrumb widget not found or None")
                
                # Refresh tree structure if needed
                if hasattr(self, 'tree_widget') and self.tree_widget:
                    print("  ✓ Tree structure refresh, refreshing tree item...")
                    try:
                        # TreeWidget has different refresh methods
                        if hasattr(self.tree_widget, 'refresh_tree_if_needed'):
                            self.tree_widget.refresh_tree_if_needed(target_path=current_path)
                        elif hasattr(self.tree_widget, '_refresh_item_children'):
                            # Find the item corresponding to current_path and refresh its children
                            current_item = self.tree_widget.currentItem()
                            if current_item:
                                self.tree_widget._refresh_item_children(current_item)
                        print("  ✓ Tree item refreshed successfully")
                    except Exception as e:
                        print(f"  ✗ Error refreshing tree item: {e}")
                
                # Update status bar
                if hasattr(self, 'status_bar') and self.status_bar:
                    try:
                        file_count = len(os.listdir(current_path)) if os.path.exists(current_path) else 0
                        self.status_bar.showMessage(f"Actualizado: {file_count} elementos")
                        print(f"  ✓ Status bar updated: {file_count} elementos")
                    except Exception as e:
                        self.status_bar.showMessage("Actualizado")
                        print(f"  ✓ Status bar updated (basic): {e}")
                else:
                    print("  ⚠ Status bar not found")
                
                print("✓ All controls refreshed successfully")
                
            else:
                print(f"  ✗ Invalid path for refresh: {current_path}")
                print(f"    Path is None: {current_path is None}")
                print(f"    Path exists: {os.path.exists(current_path) if current_path else 'N/A'}")
                
        except Exception as e:
            print(f"✗ Critical error refreshing all controls: {e}")
            import traceback
            print(f"Traceback: {traceback.format_exc()}")
    
    def keyPressEvent(self, event):
        """Handle keyboard shortcuts"""
        try:
            key = event.key()
            modifiers = event.modifiers()
            
            # Ctrl+T: New tab
            if key == Qt.Key.Key_T and modifiers == Qt.KeyboardModifier.ControlModifier:
                self.create_new_tab()
                event.accept()
                return
            
            # Ctrl+X: Cut
            elif key == Qt.Key.Key_X and modifiers == Qt.KeyboardModifier.ControlModifier:
                self.cut_selected()
                event.accept()
                return
            
            # Ctrl+C: Copy
            elif key == Qt.Key.Key_C and modifiers == Qt.KeyboardModifier.ControlModifier:
                self.copy_selected()
                event.accept()
                return
            
            # Ctrl+V: Paste
            elif key == Qt.Key.Key_V and modifiers == Qt.KeyboardModifier.ControlModifier:
                self.paste_files()
                event.accept()
                return
            
            # F3: Search
            elif key == Qt.Key.Key_F3:
                self.toggle_search()
                event.accept()
                return
            
            # Ctrl+A: Select all
            elif key == Qt.Key.Key_A and modifiers == Qt.KeyboardModifier.ControlModifier:
                self.select_all()
                event.accept()
                return
            
            # F2: Rename
            elif key == Qt.Key.Key_F2:
                self.rename_selected()
                event.accept()
                return
            
            # Delete: Delete selected
            elif key == Qt.Key.Key_Delete:
                self.delete_selected()
                event.accept()
                return
            
            # F5: Refresh all views
            elif key == Qt.Key.Key_F5:
                self.refresh_all_views()
                event.accept()
                return
            
            # Backspace: Go to parent directory
            elif key == Qt.Key.Key_Backspace:
                self.go_up()
                event.accept()
                return
            
            # Alt+Left: Back
            elif key == Qt.Key.Key_Left and modifiers == Qt.KeyboardModifier.AltModifier:
                self.go_back()
                event.accept()
                return
            
            # Alt+Right: Forward
            elif key == Qt.Key.Key_Right and modifiers == Qt.KeyboardModifier.AltModifier:
                self.go_forward()
                event.accept()
                return
            
            # Pass to parent for unhandled keys
            super().keyPressEvent(event)
            
        except Exception as e:
            print(f"Error in keyPressEvent: {e}")
            super().keyPressEvent(event)
    
    def _create_user_folders_frame(self):
        """Create a frame with user folder buttons"""
        # Create frame
        frame = QFrame()
        frame.setFrameStyle(QFrame.Shape.StyledPanel)
        frame.setMaximumHeight(120)  # Limit height
        frame.setMinimumHeight(80)
        
        layout = QVBoxLayout(frame)
        layout.setContentsMargins(5, 5, 5, 5)
        layout.setSpacing(2)
        
        # Title
        title = QLabel("Carpetas de usuario")
        title.setStyleSheet("font-weight: bold; font-size: 9px; color: #666;")
        layout.addWidget(title)
        
        # Scroll area for buttons
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        scroll.setMaximumHeight(80)
        
        # Button container
        button_widget = QWidget()
        button_layout = QGridLayout(button_widget)
        button_layout.setContentsMargins(0, 0, 0, 0)
        button_layout.setSpacing(2)
        
        # Get user profile path
        user_profile = os.path.expanduser("~")
        
        # User folders with icons
        user_folders = [
            ("Desktop", "Escritorio", ""),
            ("Documents", "Documentos", ""),
            ("Downloads", "Descargas", ""),
            ("Pictures", "Imágenes", ""),
            ("Music", "Música", ""),
            ("Videos", "Vídeos", ""),
        ]
        
        row, col = 0, 0
        for folder_eng, folder_esp, icon in user_folders:
            folder_path = os.path.join(user_profile, folder_eng)
            if os.path.exists(folder_path):
                button = QPushButton(f"{icon} {folder_esp}")
                button.setStyleSheet("""
                    QPushButton {
                        text-align: left;
                        padding: 2px 4px;
                        font-size: 10px;
                        color: #000000;
                        border: 1px solid #ccc;
                        border-radius: 3px;
                        background-color: #f9f9f9;
                        min-height: 18px;
                        max-height: 22px;
                    }
                    QPushButton:hover {
                        background-color: #e0e0e0;
                        border-color: #999;
                        color: #000000;
                    }
                    QPushButton:pressed {
                        background-color: #d0d0d0;
                        color: #000000;
                    }
                """)
                button.clicked.connect(lambda checked, path=folder_path: self.load_directory(path))
                button_layout.addWidget(button, row, col)
                
                col += 1
                if col >= 2:  # 2 columns
                    col = 0
                    row += 1
        
        scroll.setWidget(button_widget)
        layout.addWidget(scroll)
        
        return frame
    
    def _get_default_root_path(self):
        """Get default root path based on platform"""
        if IS_WINDOWS:
            return "C:\\"
        else:
            # For Linux/Mac, use home directory
            from pathlib import Path
            return str(Path.home())
        
    def setup_ui(self):
        """Setup the main UI layout"""
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        
        # Main layout with reduced margins
        main_layout = QHBoxLayout(central_widget)
        main_layout.setContentsMargins(2, 2, 2, 2)  # Reduced margins
        main_layout.setSpacing(2)  # Reduced spacing
        
        # Create splitter
        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setChildrenCollapsible(False)
        main_layout.addWidget(splitter)
        
        # Left panel - Folder tree (more compact)
        left_panel = QWidget()
        left_layout = QVBoxLayout(left_panel)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.setSpacing(0)
        
        # Tree widget
        self.tree_widget = TreeWidget()
        self.tree_widget.setMaximumWidth(200)  # Reduced width
        self.tree_widget.setMinimumWidth(150)
        self.tree_widget.folder_selected.connect(self.on_folder_selected)
        left_layout.addWidget(self.tree_widget)
        
        # User folders frame
        self.user_folders_frame = self._create_user_folders_frame()
        left_layout.addWidget(self.user_folders_frame)
        
        splitter.addWidget(left_panel)
        
        # Right panel - File list with tabs
        self.tab_widget = QTabWidget()
        self.tab_widget.setTabsClosable(True)
        self.tab_widget.tabCloseRequested.connect(self.close_tab)
        # Compact tabs
        self.tab_widget.setTabsClosable(True)
        self.tab_widget.setMovable(True)
        self.tab_widget.setUsesScrollButtons(True)
        
        # Enable drag and drop on tabs using custom widget
        self.tab_widget = self._create_drag_drop_tab_widget()
        
        splitter.addWidget(self.tab_widget)
        
        # Set splitter proportions (more compact)
        splitter.setSizes([180, 800])  # Reduced proportions
        
        # Create initial tab
        self.create_new_tab()
    
    def setup_menu(self):
        """Setup menu bar"""
        menubar = self.menuBar()
        
        # File menu
        file_menu = menubar.addMenu("Archivo")
        
        new_tab_action = QAction("Nueva pestaña", self)
        new_tab_action.setShortcut("Ctrl+T")
        new_tab_action.triggered.connect(lambda: self.create_new_tab())
        file_menu.addAction(new_tab_action)
        
        file_menu.addSeparator()
        
        exit_action = QAction("Salir", self)
        exit_action.setShortcut("Ctrl+Q")
        exit_action.triggered.connect(self.close)
        file_menu.addAction(exit_action)
        
        # Edit menu
        edit_menu = menubar.addMenu("Editar")
        
        cut_action = QAction("Cortar", self)
        cut_action.setShortcut("Ctrl+X")
        cut_action.triggered.connect(self.cut_selected)
        edit_menu.addAction(cut_action)
        
        copy_action = QAction("Copiar", self)
        copy_action.setShortcut("Ctrl+C")
        copy_action.triggered.connect(self.copy_selected)
        edit_menu.addAction(copy_action)
        
        paste_action = QAction("Pegar", self)
        paste_action.setShortcut("Ctrl+V")
        paste_action.triggered.connect(self.paste_files)
        edit_menu.addAction(paste_action)
        
        edit_menu.addSeparator()
        
        select_all_action = QAction("Seleccionar todo", self)
        select_all_action.setShortcut("Ctrl+A")
        select_all_action.triggered.connect(self.select_all)
        edit_menu.addAction(select_all_action)
        
        deselect_all_action = QAction("Deseleccionar todo", self)
        deselect_all_action.triggered.connect(self.deselect_all)
        edit_menu.addAction(deselect_all_action)
        
        edit_menu.addSeparator()
        
        delete_action = QAction("Eliminar", self)
        delete_action.setShortcut("Supr")
        delete_action.triggered.connect(self.delete_selected)
        edit_menu.addAction(delete_action)
        
        # View menu
        view_menu = menubar.addMenu("Ver")
        
        refresh_action = QAction("Actualizar", self)
        refresh_action.setShortcut("F5")
        refresh_action.triggered.connect(self.refresh_current)
        view_menu.addAction(refresh_action)
    
    def setup_toolbar(self):
        """Setup toolbar"""
        toolbar = QToolBar()
        toolbar.setIconSize(QSize(16, 16))  # Smaller icons
        toolbar.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly)  # Icon only
        self.addToolBar(toolbar)
        
        # Back button (icon only)
        back_action = QAction("←", self)
        back_action.setToolTip("Atrás")
        back_action.triggered.connect(self.go_back)
        toolbar.addAction(back_action)
        
        # Forward button (icon only)
        forward_action = QAction("→", self)
        forward_action.setToolTip("Adelante")
        forward_action.triggered.connect(self.go_forward)
        toolbar.addAction(forward_action)
        
        # Up button (icon only)
        up_action = QAction("↑", self)
        up_action.setToolTip("Arriba")
        up_action.triggered.connect(self.go_up)
        toolbar.addAction(up_action)
        
        # Home button (icon only)
        home_action = QAction("🏠", self)
        home_action.setToolTip("Inicio")
        home_action.triggered.connect(self.go_home)
        toolbar.addAction(home_action)
        
        # Breadcrumb navigation (replaces address bar)
        self.breadcrumb = BreadcrumbWidget()
        self.breadcrumb.path_selected.connect(self.load_directory)
        toolbar.addWidget(self.breadcrumb)
        
        # Refresh button (icon only)
        refresh_action = QAction("🔄", self)
        refresh_action.setToolTip("Actualizar")
        refresh_action.triggered.connect(self.refresh_current)
        toolbar.addAction(refresh_action)
        
        # View toggle button
        self.view_toggle_action = QAction("📋", self)
        self.view_toggle_action.setToolTip("Cambiar vista (Lista/Miniaturas)")
        self.view_toggle_action.triggered.connect(self.toggle_view)
        toolbar.addAction(self.view_toggle_action)
    
    def setup_statusbar(self):
        """Setup status bar"""
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        self.status_bar.showMessage("Listo")
    
    def create_new_tab(self, path=None, view_type="list"):
        """Create a new tab"""
        if path is None:
            path = self._get_default_root_path()
            
        # Create file widget based on view type
        if view_type == "thumbnail":
            file_widget = ThumbnailView()
        else:
            file_widget = FileTreeWidget()
            
        file_widget.load_files(path)
        file_widget.files_dragged.connect(self.on_files_dragged)
        file_widget.folder_double_clicked.connect(self.load_directory)
        
        # Add tab
        tab_index = self.tab_widget.addTab(file_widget, os.path.basename(path))
        self.tab_widget.setCurrentIndex(tab_index)
        
        # Store path and view type using widget property
        file_widget.path = path
        file_widget.view_type = view_type
    
    def close_tab(self, index):
        """Close a tab"""
        if self.tab_widget.count() > 1:
            self.tab_widget.removeTab(index)
        else:
            # Don't close the last tab
            pass
    
    def get_current_file_list(self):
        """Get the current file view widget for the active tab"""
        current_widget = self.tab_widget.currentWidget()
        if isinstance(current_widget, (FileTreeWidget, ThumbnailView)):
            return current_widget
        return None

    def _create_drag_drop_tab_widget(self):
        """Create a custom QTabWidget with drag and drop support"""
        class DragDropTabWidget(DragDropMixin, QTabWidget):
            def __init__(self, parent):
                QTabWidget.__init__(self)
                # Initialize DragDropMixin
                DragDropMixin.__init__(self)
                
                # Agregar _is_valid_mime_data directamente si no existe
                if not hasattr(self, '_is_valid_mime_data'):
                    print("Adding _is_valid_mime_data method directly to DragDropTabWidget")
                    def _is_valid_mime_data_impl(mime_data):
                        if not mime_data:
                            return False
                        has_urls = mime_data.hasUrls()
                        has_internal = mime_data.hasFormat('application/x-qabstractitemmodeldatalist')
                        return has_urls or has_internal
                    self._is_valid_mime_data = _is_valid_mime_data_impl
                
                self.parent_window = parent
                self.setAcceptDrops(True)
            
            def dragEnterEvent(self, event):
                """Handle drag enter events on tabs"""
                mime_data = event.mimeData()
                if self._is_valid_mime_data(mime_data):
                    event.acceptProposedAction()
                else:
                    event.ignore()
            
            def dropEvent(self, event):
                """Handle drop events on tabs with copy/move dialog"""
                mime_data = event.mimeData()
                if not (self._is_valid_mime_data(mime_data)):
                    event.ignore()
                    return
                
                # Get the tab position where files were dropped
                tab_pos = event.position().toPoint()
                tab_index = self.tabBar().tabAt(tab_pos)
                
                if tab_index == -1:
                    # Dropped on tab bar area but not on a specific tab
                    event.ignore()
                    return
                
                # Get the target widget and its path
                target_widget = self.widget(tab_index)
                if not target_widget:
                    event.ignore()
                    return
                
                target_path = getattr(target_widget, 'path', None)
                if not target_path or not os.path.exists(target_path):
                    event.ignore()
                    return
                
                # Get source files
                source_files = []
                if mime_data.hasUrls():
                    source_files = [url.toLocalFile() for url in mime_data.urls() if url.isLocalFile()]
                elif mime_data.hasFormat('application/x-qabstractitemmodeldatalist'):
                    # Handle internal drag from our widgets
                    source_files = self.parent_window._extract_dragged_files_from_mime_data(mime_data)
                
                if not source_files:
                    event.ignore()
                    return
                
                # Show copy/move dialog
                self.parent_window._show_copy_move_dialog(source_files, target_path, target_widget)
                event.acceptProposedAction()
        
        # Create and configure the custom tab widget
        tab_widget = DragDropTabWidget(self)
        tab_widget.setTabsClosable(True)
        tab_widget.tabCloseRequested.connect(self.close_tab)
        tab_widget.setMovable(True)
        tab_widget.setUsesScrollButtons(True)
        
        return tab_widget
    
    def _extract_dragged_files_from_mime_data(self, mime_data):
        """Extract file paths from internal drag mime data"""
        try:
            # This is a simplified approach - you may need to adjust based on your actual mime data format
            import json
            data = mime_data.data('application/x-qabstractitemmodeldatalist')
            if data:
                # Parse the data to extract file paths
                # This is a placeholder - implement based on your actual data format
                return []
        except:
            return []
    
    def _show_copy_move_dialog(self, source_files, target_path, target_widget):
        """Show dialog to choose between copy and move"""
        from PyQt6.QtWidgets import QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QDialogButtonBox
        
        dialog = QDialog(self)
        dialog.setWindowTitle("Copiar o Mover Archivos")
        dialog.setModal(True)
        
        layout = QVBoxLayout()
        
        # Info label
        file_count = len(source_files)
        info_text = f"Se encontraron {file_count} archivo(s) para mover a:\n{target_path}"
        info_label = QLabel(info_text)
        layout.addWidget(info_label)
        
        # Buttons
        button_layout = QHBoxLayout()
        
        copy_button = QPushButton("Copiar")
        move_button = QPushButton("Mover")
        cancel_button = QPushButton("Cancelar")
        
        button_layout.addWidget(copy_button)
        button_layout.addWidget(move_button)
        button_layout.addWidget(cancel_button)
        
        layout.addLayout(button_layout)
        
        dialog.setLayout(layout)
        
        # Connect buttons
        def copy_files():
            self._copy_files_to_tab(source_files, target_path, target_widget)
            dialog.accept()
        
        def move_files():
            self._move_files_to_tab(source_files, target_path, target_widget)
            dialog.accept()
        
        copy_button.clicked.connect(copy_files)
        move_button.clicked.connect(move_files)
        cancel_button.clicked.connect(dialog.reject)
        
        dialog.exec()
    
    def _copy_files_to_tab(self, source_files, target_path, target_widget):
        """Copy files to target tab directory"""
        import shutil
        copied_count = 0
        
        for source_file in source_files:
            if os.path.exists(source_file):
                try:
                    if os.path.isdir(source_file):
                        target_dir = os.path.join(target_path, os.path.basename(source_file))
                        if not os.path.exists(target_dir):
                            shutil.copytree(source_file, target_dir)
                        else:
                            # Handle conflict
                            target_dir = self._get_next_available_name(target_path, os.path.basename(source_file))
                            shutil.copytree(source_file, target_dir)
                    else:
                        target_file = os.path.join(target_path, os.path.basename(source_file))
                        if not os.path.exists(target_file):
                            shutil.copy2(source_file, target_file)
                        else:
                            # Handle conflict
                            target_file = self._get_next_available_name(target_path, os.path.basename(source_file), is_file=True)
                            shutil.copy2(source_file, target_file)
                    copied_count += 1
                except Exception as e:
                    print(f"Error copying {source_file}: {e}")
        
        if copied_count > 0:
            # Refresh all views using the centralized refresh method
            self.refresh_all_views(None, target_path)
            
            print(f"Copied {copied_count} files to {target_path}")
    
    def _move_files_to_tab(self, source_files, target_path, target_widget):
        """Move files to target tab directory"""
        import shutil
        moved_count = 0
        
        for source_file in source_files:
            if os.path.exists(source_file):
                try:
                    if os.path.isdir(source_file):
                        target_dir = os.path.join(target_path, os.path.basename(source_file))
                        if not os.path.exists(target_dir):
                            shutil.move(source_file, target_dir)
                        else:
                            # Handle conflict
                            target_dir = self._get_next_available_name(target_path, os.path.basename(source_file))
                            shutil.move(source_file, target_dir)
                    else:
                        target_file = os.path.join(target_path, os.path.basename(source_file))
                        if not os.path.exists(target_file):
                            shutil.move(source_file, target_file)
                        else:
                            # Handle conflict
                            target_file = self._get_next_available_name(target_path, os.path.basename(source_file), is_file=True)
                            shutil.move(source_file, target_file)
                    moved_count += 1
                except Exception as e:
                    print(f"Error moving {source_file}: {e}")
        
        if moved_count > 0:
            # Refresh all views using the centralized refresh method
            self.refresh_all_views(None, target_path)
            
            print(f"Moved {moved_count} files to {target_path}")
    
    def _get_next_available_name(self, directory, base_name, is_file=False):
        """Get next available name for file/folder to avoid conflicts"""
        counter = 1
        while True:
            if is_file:
                name, ext = os.path.splitext(base_name)
                new_name = f"{name} ({counter}){ext}"
            else:
                new_name = f"{base_name} ({counter})"
            
            new_path = os.path.join(directory, new_name)
            if not os.path.exists(new_path):
                return new_path
            counter += 1
    
    def _get_current_tab_path(self):
        """Get the current path from the active tab in a robust way."""
        current_widget = self.get_current_file_list()
        if not current_widget:
            return ""

        current_path = getattr(current_widget, "current_path", None)
        if current_path:
            return current_path

        widget_path = getattr(current_widget, "path", None)
        if widget_path:
            return widget_path

        return self.breadcrumb.current_path.strip()
    
    def load_directory(self, path):
        """Load a directory in all views"""
        # Update tree widget to navigate to the selected folder
        if hasattr(self, 'tree_widget') and self.tree_widget:
            self.tree_widget.navigate_to_path(path)
        
        # Update current tab
        current_list = self.get_current_file_list()
        if current_list:
            current_list.load_files(path)
            current_list.current_path = path
            
        # Update breadcrumb
        self.breadcrumb.update_path(path)
        
        # Update tab title
        current_index = self.tab_widget.currentIndex()
        if current_index >= 0:
            self.tab_widget.setTabText(current_index, os.path.basename(path))
            current_widget = self.tab_widget.currentWidget()
            if current_widget:
                current_widget.path = path
                current_widget.current_path = path
        
        # Add to navigation history
        self._add_to_history(path)
        
        self.status_bar.showMessage(f"Cargado: {path}")
    
    def _add_to_history(self, path):
        """Add path to navigation history"""
        # Remove any forward history if we're not at the end
        if self.history_index < len(self.history) - 1:
            self.history = self.history[:self.history_index + 1]
        
        # Add new path if it's different from current
        if not self.history or self.history[self.history_index] != path:
            self.history.append(path)
            self.history_index = len(self.history) - 1
    
    def on_folder_selected(self, path):
        """Handle folder selection from tree"""
        self.load_directory(path)
    
    def on_files_dragged(self, file_paths):
        """Handle files being dragged"""
        self.status_bar.showMessage(f"Arrastrando {len(file_paths)} archivo(s)")
    
    def navigate_to_address(self):
        """Navigate to address - no longer needed with breadcrumb"""
        # This method is deprecated - breadcrumb now handles navigation directly
        pass
    
    def refresh_current(self):
        """Refresh current view"""
        current_list = self.get_current_file_list()
        current_path = self._get_current_tab_path()
        if current_list and current_path:
            current_list.load_files(current_path)
            current_list.current_path = current_path
            self.status_bar.showMessage("Actualizado")

    def refresh_all_views(self, source_path=None, target_path=None):
        """Refresh all relevant views after file operations"""
        print("=== REFRESH ALL VIEWS START ===")
        
        try:
            # Get current path
            current_path = self._get_current_tab_path()
            print(f"Current path: {current_path}")
            
            # Refresh current view
            if current_path:
                try:
                    current_list = self.get_current_file_list()
                    if current_list:
                        print(f"Refreshing current view: {current_path}")
                        current_list.load_files(current_path)
                except Exception as view_error:
                    print(f"Error refreshing current view: {view_error}")
                    print("Continuing without current view refresh")
            
            # Refresh TreeWidget if paths are related
            if self.tree_widget:
                try:
                    # If source or target path is in the current tree view, refresh it
                    if source_path or target_path:
                        self.tree_widget.refresh_tree_if_needed(source_path, target_path)
                except Exception as tree_error:
                    print(f"Error refreshing TreeWidget: {tree_error}")
                    print("Continuing without TreeWidget refresh")
            
            # Update breadcrumb
            if current_path and self.breadcrumb:
                try:
                    self.breadcrumb.update_path(current_path)
                except Exception as breadcrumb_error:
                    print(f"Error updating breadcrumb: {breadcrumb_error}")
                    print("Continuing without breadcrumb update")
            
            # Update status
            try:
                self.status_bar.showMessage("Vistas actualizadas")
            except Exception as status_error:
                print(f"Error updating status bar: {status_error}")
            
        except Exception as critical_error:
            print(f"Critical error in refresh_all_views: {critical_error}")
            print("Preventing application crash")
        
        print("=== REFRESH ALL VIEWS END ===")

    def toggle_view(self):
        """Toggle between list and thumbnail views for current tab"""
        current_index = self.tab_widget.currentIndex()
        if current_index < 0:
            return

        current_widget = self.tab_widget.currentWidget()
        # Determine current path
        path = getattr(current_widget, 'current_path', None) or getattr(current_widget, 'path', None)
        if not path:
            path = self.breadcrumb.current_path

        # Determine current view type
        current_view = getattr(current_widget, 'view_type', None)
        if not current_view:
            # Fallback by widget type
            if isinstance(current_widget, ThumbnailView):
                current_view = 'thumbnail'
            else:
                current_view = 'list'

        new_view = 'thumbnail' if current_view == 'list' else 'list'

        # Create new widget of the opposite type
        if new_view == 'thumbnail':
            new_widget = ThumbnailView()
        else:
            new_widget = FileTreeWidget()

        new_widget.load_files(path)
        new_widget.files_dragged.connect(self.on_files_dragged)
        new_widget.folder_double_clicked.connect(self.load_directory)
        new_widget.path = path
        new_widget.view_type = new_view

        # Replace tab widget while keeping the same tab index and title
        tab_text = os.path.basename(path)
        self.tab_widget.removeTab(current_index)
        self.tab_widget.insertTab(current_index, new_widget, tab_text)
        self.tab_widget.setCurrentIndex(current_index)
    
    def go_back(self):
        """Go back in history"""
        if self.history_index > 0:
            self.history_index -= 1
            path = self.history[self.history_index]
            self._load_directory_without_history(path)
    
    def go_forward(self):
        """Go forward in history"""
        if self.history_index < len(self.history) - 1:
            self.history_index += 1
            path = self.history[self.history_index]
            self._load_directory_without_history(path)
    
    def _load_directory_without_history(self, path):
        """Load directory without adding to history (for back/forward navigation)"""
        # Update current tab
        current_list = self.get_current_file_list()
        if current_list:
            current_list.load_files(path)
            current_list.current_path = path
            
        # Update breadcrumb
        self.breadcrumb.update_path(path)
        
        # Update tab title
        current_index = self.tab_widget.currentIndex()
        if current_index >= 0:
            self.tab_widget.setTabText(current_index, os.path.basename(path))
            current_widget = self.tab_widget.currentWidget()
            if current_widget:
                current_widget.path = path
                current_widget.current_path = path
        
        self.status_bar.showMessage(f"Cargado: {path}")
    
    def go_up(self):
        """Go up to parent directory"""
        current_path = self._get_current_tab_path()
        if not current_path:
            return

        normalized_path = os.path.normpath(current_path)
        parent_path = os.path.dirname(normalized_path)

        if parent_path and os.path.normpath(parent_path) != normalized_path:
            self.load_directory(parent_path)
    
    def go_home(self):
        """Go to home directory"""
        self.load_directory(QDir.homePath())
    
    def copy_selected(self):
        """Copy selected files"""
        current_list = self.get_current_file_list()
        if not current_list:
            return
            
        selected_items = current_list.selectedItems()
        if not selected_items:
            return
            
        file_paths = []
        for item in selected_items:
            file_path = item.data(0, Qt.ItemDataRole.UserRole)
            if file_path:
                file_paths.append(file_path)
        
        if file_paths:
            # Copy to system clipboard
            mime_data = QMimeData()
            urls = [QUrl.fromLocalFile(path) for path in file_paths]
            mime_data.setUrls(urls)
            
            QApplication.clipboard().setMimeData(mime_data)
            self.status_bar.showMessage(f"Copiados {len(file_paths)} archivo(s)")
    
    def paste_files(self):
        """Paste files from clipboard"""
        mime_data = QApplication.clipboard().mimeData()
        if not mime_data.hasUrls():
            self.status_bar.showMessage("No hay archivos para pegar")
            return
            
        current_list = self.get_current_file_list()
        if not current_list:
            return
            
        # Implement actual file copying
        urls = mime_data.urls()
        if not urls:
            return
        
        # Get current directory path
        current_path = self.get_current_path()
        if not current_path or not os.path.exists(current_path):
            self.status_bar.showMessage("No se puede pegar: directorio no válido")
            return
        
        copied_count = 0
        error_count = 0
        
        for url in urls:
            if url.isLocalFile():
                source_path = url.toLocalFile()
                try:
                    if os.path.exists(source_path):
                        # Get unique filename to avoid conflicts
                        target_path = os.path.join(current_path, self.get_next_available_filename(os.path.join(current_path, os.path.basename(source_path))))
                        
                        # Copy the file or directory
                        if os.path.isdir(source_path):
                            shutil.copytree(source_path, target_path, dirs_exist_ok=True)
                        else:
                            shutil.copy2(source_path, target_path)
                        
                        copied_count += 1
                        print(f"Copied: {source_path} -> {target_path}")
                    else:
                        print(f"Source does not exist: {source_path}")
                        error_count += 1
                except (OSError, IOError, shutil.Error) as e:
                    print(f"Error copying {source_path}: {e}")
                    error_count += 1
            else:
                print(f"Skipping non-local URL: {url}")
        
        if copied_count > 0:
            self.status_bar.showMessage(f"Se copiaron {copied_count} archivo(s) correctamente")
            # Refresh the current view
            self.refresh_current()
        else:
            self.status_bar.showMessage("No se pudo copiar ningún archivo")
        
        if error_count > 0:
            print(f"Se produjeron {error_count} errores durante la copia")
    
    def cut_selected(self):
        """Cut selected files"""
        current_list = self.get_current_file_list()
        if not current_list:
            return
            
        selected_items = current_list.selectedItems()
        if not selected_items:
            return
            
        file_paths = []
        for item in selected_items:
            file_path = item.data(0, Qt.ItemDataRole.UserRole)
            if file_path:
                file_paths.append(file_path)
        
        if file_paths:
            # Copy to system clipboard with cut marker
            mime_data = QMimeData()
            urls = [QUrl.fromLocalFile(path) for path in file_paths]
            mime_data.setUrls(urls)
            mime_data.setText("cut")  # Mark as cut operation
            
            QApplication.clipboard().setMimeData(mime_data)
            self.status_bar.showMessage(f"Cortados {len(file_paths)} archivo(s)")
    
    def select_all(self):
        """Select all items in current file list"""
        current_list = self.get_current_file_list()
        if not current_list:
            return
        
        current_list.selectAll()
        count = len(current_list.selectedItems())
        self.status_bar.showMessage(f"Seleccionados {count} elemento(s)")
    
    def deselect_all(self):
        """Deselect all items in current file list"""
        current_list = self.get_current_file_list()
        if not current_list:
            return
        
        current_list.clearSelection()
        self.status_bar.showMessage("Selección eliminada")
    
    def rename_selected(self):
        """Rename selected file or folder"""
        current_list = self.get_current_file_list()
        if not current_list:
            return
            
        selected_items = current_list.selectedItems()
        if not selected_items:
            return
        
        # Only rename one item at a time
        if len(selected_items) > 1:
            QMessageBox.information(self, "Renombrar", "Por favor, selecciona solo un elemento para renombrar.")
            return
        
        item = selected_items[0]
        
        # Get file path based on widget type
        if hasattr(item, 'text'):  # QTreeWidgetItem (TreeWidget)
            file_path = item.data(0, Qt.ItemDataRole.UserRole)
        else:  # QListWidgetItem (ThumbnailView)
            file_path = item.data(0, Qt.ItemDataRole.UserRole)
        
        if file_path and os.path.exists(file_path):
            # Call the _rename_item method of the current widget
            if hasattr(current_list, '_rename_item'):
                if hasattr(item, 'text'):  # TreeWidget version
                    current_list._rename_item(file_path, item)
                else:  # ThumbnailView version
                    current_list._rename_item(file_path)
            else:
                # Fallback: implement basic rename functionality
                current_name = os.path.basename(file_path)
                new_name, ok = QInputDialog.getText(
                    self,
                    "Renombrar",
                    "Nuevo nombre:",
                    text=current_name
                )
                
                if ok and new_name and new_name != current_name:
                    try:
                        new_path = os.path.join(os.path.dirname(file_path), new_name)
                        os.rename(file_path, new_path)
                        print(f"Archivo renombrado: {file_path} -> {new_path}")
                        
                        # Refresh current view
                        self.refresh_current()
                    except Exception as e:
                        QMessageBox.warning(self, "Error", f"No se pudo renombrar: {e}")
    
    def delete_selected(self):
        """Delete selected files and folders"""
        print("=== DELETE SELECTED START ===")
        current_list = self.get_current_file_list()
        if not current_list:
            print("No current file list")
            return
            
        selected_items = current_list.selectedItems()
        if not selected_items:
            print("No selected items")
            return
        
        print(f"Found {len(selected_items)} selected items")
        
        # Ask for confirmation
        reply = QMessageBox.question(
            self,
            "Confirmar eliminación",
            f"¿Deseas eliminar {len(selected_items)} elemento(s)?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        
        if reply != QMessageBox.StandardButton.Yes:
            return
        
        deleted_count = 0
        for item in selected_items:
            print(f"Processing item: {item}")
            try:
                # QTreeWidgetItem needs (column, role), QListWidgetItem needs (role)
                if hasattr(item, 'text'):  # QTreeWidgetItem
                    file_path = item.data(0, Qt.ItemDataRole.UserRole)
                else:  # QListWidgetItem
                    file_path = item.data(0, Qt.ItemDataRole.UserRole)
                print(f"Got file path: {file_path}")
            except Exception as e:
                print(f"Error getting file path from item: {e}")
                print(f"Error type: {type(e).__name__}")
                continue
                
            if file_path and os.path.exists(file_path):
                try:
                    if RECYCLE_BIN_AVAILABLE:
                        # Send to recycle bin
                        if RECYCLE_BIN_METHOD == "send2trash":
                            send2trash(file_path)
                            print(f"Moved to recycle bin (send2trash): {file_path}")
                        elif RECYCLE_BIN_METHOD == "windows_api":
                            success = send_file_to_recycle_bin(file_path)
                            if success:
                                print(f"Moved to recycle bin (Windows API): {file_path}")
                            else:
                                print(f"Failed to move to recycle bin: {file_path}")
                                continue
                        deleted_count += 1
                    else:
                        # Permanent deletion fallback
                        if os.path.isdir(file_path):
                            import shutil
                            shutil.rmtree(file_path)
                        else:
                            os.remove(file_path)
                        print(f"Permanently deleted: {file_path}")
                        deleted_count += 1
                except Exception as e:
                    print(f"Error deleting {file_path}: {e}")
        
        # Refresh current directory
        if deleted_count > 0:
            self.refresh_current()
            self.status_bar.showMessage(f"Eliminados {deleted_count} elemento(s)")

    def toggle_search(self):
        """Open search dialog"""
        dialog = SearchDialog(self)
        dialog.exec()
    
    def create_search_widget(self):
        """Create search widget"""
        from PyQt6.QtWidgets import QWidget, QHBoxLayout, QLineEdit, QPushButton, QLabel
        
        self.search_widget = QWidget()
        self.search_widget.setFixedHeight(40)
        self.search_widget.hide()  # Initially hidden
        
        layout = QHBoxLayout(self.search_widget)
        layout.setContentsMargins(5, 5, 5, 5)
        
        # Search input
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Buscar archivos y carpetas...")
        self.search_input.returnPressed.connect(self.perform_search)
        
        # Navigation buttons
        self.prev_btn = QPushButton("◀")
        self.prev_btn.clicked.connect(self.prev_search_result)
        self.prev_btn.setEnabled(False)
        
        self.next_btn = QPushButton("▶")
        self.next_btn.clicked.connect(self.next_search_result)
        self.next_btn.setEnabled(False)
        
        # Result label
        self.result_label = QLabel("0 resultados")
        
        # Close button
        close_btn = QPushButton("✕")
        close_btn.clicked.connect(self.hide_search)
        
        layout.addWidget(QLabel("Buscar:"))
        layout.addWidget(self.search_input)
        layout.addWidget(self.prev_btn)
        layout.addWidget(self.next_btn)
        layout.addWidget(self.result_label)
        layout.addStretch()
        layout.addWidget(close_btn)
        
        # Add to main layout
        main_layout = self.centralWidget().layout()
        if main_layout:
            main_layout.insertWidget(0, self.search_widget)
    
    def hide_search(self):
        """Hide search widget and clear search"""
        if self.search_widget:
            self.search_widget.hide()
        self.clear_search()
    
    def perform_search(self):
        """Perform search in current directory"""
        search_text = self.search_input.text().strip().lower()
        if not search_text:
            self.clear_search()
            return
        
        current_path = self._get_current_tab_path()
        if not current_path:
            return
        
        self.search_results = []
        self.search_files_recursive(current_path, search_text)
        self.current_search_index = 0
        
        # Update UI
        self.result_label.setText(f"{len(self.search_results)} resultados")
        self.prev_btn.setEnabled(len(self.search_results) > 0)
        self.next_btn.setEnabled(len(self.search_results) > 0)
        
        # Show search results in modal dialog
        if self.search_results:
            self.show_search_results_dialog()
    
    def show_search_results_dialog(self):
        """Show search results in a modal dialog"""
        if not self.search_results:
            print("No search results to show")
            return
        
        search_text = self.search_input.text().strip()
        print(f"Creating dialog with {len(self.search_results)} results for '{search_text}'")
        
        dialog = SearchResultsDialog(self, search_text, self.search_results)
        
        # Update status bar
        self.status_bar.showMessage(f"Se encontraron {len(self.search_results)} resultados para '{search_text}'")
        
        # Ensure dialog is properly sized and positioned
        dialog.adjustSize()
        dialog.resize(800, 600)
        dialog.move(self.x() + 100, self.y() + 100)
        
        # Show dialog
        print("Showing dialog...")
        result = dialog.exec()
        print(f"Dialog closed with result: {result}")
    
    def search_files_recursive(self, directory, search_text):
        """Recursively search for files and folders"""
        try:
            for item in os.listdir(directory):
                item_path = os.path.join(directory, item)
                
                # Check if item name contains search text
                if search_text in item.lower():
                    self.search_results.append(item_path)
                
                # Recursively search subdirectories
                if os.path.isdir(item_path):
                    self.search_files_recursive(item_path, search_text)
        except (OSError, PermissionError):
            # Skip directories we can't access
            pass
    
    def clear_search(self):
        """Clear search results"""
        self.search_results = []
        self.current_search_index = 0
        self.result_label.setText("0 resultados")
        self.prev_btn.setEnabled(False)
        self.next_btn.setEnabled(False)
    
    def next_search_result(self):
        """Navigate to next search result"""
        if not self.search_results:
            return
        
        self.current_search_index = (self.current_search_index + 1) % len(self.search_results)
        self.navigate_to_search_result(self.current_search_index)
    
    def prev_search_result(self):
        """Navigate to previous search result"""
        if not self.search_results:
            return
        
        self.current_search_index = (self.current_search_index - 1) % len(self.search_results)
        self.navigate_to_search_result(self.current_search_index)
    
    def navigate_to_search_result(self, index):
        """Navigate to and highlight search result"""
        if index < 0 or index >= len(self.search_results):
            return
        
        result_path = self.search_results[index]
        
        # Update result label
        self.result_label.setText(f"{index + 1}/{len(self.search_results)}: {os.path.basename(result_path)}")
        
        # Navigate to the file's directory
        directory = os.path.dirname(result_path)
        filename = os.path.basename(result_path)
        
        if directory != self._get_current_tab_path():
            self.load_directory(directory)
        
        # Find and select the item
        self.select_file_by_name(filename)
    
    def select_file_by_name(self, filename):
        """Select a file by its name in the current view"""
        current_widget = self.get_current_file_list()
        if not current_widget:
            return
        
        # Clear current selection
        current_widget.clearSelection()
        
        # Handle both QListWidget and QTreeWidget
        if hasattr(current_widget, 'count'):  # QListWidget
            for i in range(current_widget.count()):
                item = current_widget.item(i)
                item_filename = item.text()
                if item_filename.lower() == filename.lower():
                    item.setSelected(True)
                    current_widget.setCurrentItem(item)
                    current_widget.scrollToItem(item)
                    break
        else:  # QTreeWidget
            iterator = current_widget.findItems(filename, Qt.MatchFlag.MatchExactly, 0)
            if iterator:
                item = iterator[0]
                item.setSelected(True)
                current_widget.setCurrentItem(item)
                current_widget.scrollToItem(item)


def main():
    """Main entry point"""
    logging.info("Explorador iniciado")
    try:
        app = QApplication(sys.argv)
        app.setApplicationName("File Explorer")

        # Set application style
        app.setStyle("Fusion")

        # Create and show main window
        window = FileExplorerWindow()
        app.main_window = window  # Set main window reference for global access
        window.show()

        sys.exit(app.exec())
    except Exception as e:
        logging.error("Error fatal en el explorador: %s", e, exc_info=True)
        raise


if __name__ == "__main__":
    main()
