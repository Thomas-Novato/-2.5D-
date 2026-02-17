# -*- mode: python ; coding: utf-8 -*-
"""
PyInstaller 打包规范文件
========================
将 2.5D 视差幻灯片应用打包为独立 EXE。

使用前请确保：
  1. 已在项目根目录创建虚拟环境并安装依赖
  2. 已运行过一次 app.py（让 rembg 下载 u2net.onnx 模型）

运行方式:
  cd <项目根目录>
  pyinstaller scripts/parallax_app.spec
"""

import os
import sys
from pathlib import Path
from PyInstaller.utils.hooks import collect_all, collect_data_files, collect_submodules

# ── 路径 ──
PROJECT_ROOT = os.path.abspath(os.path.join(SPECPATH, ".."))
HOME = str(Path.home())

# ── 收集依赖 ──
streamlit_datas, streamlit_binaries, streamlit_hiddenimports = collect_all("streamlit")
onnxruntime_datas, onnxruntime_binaries, onnxruntime_hiddenimports = collect_all("onnxruntime")

# ── 数据文件 ──
datas = [
    (os.path.join(PROJECT_ROOT, "app.py"), "."),
    *streamlit_datas,
    *onnxruntime_datas,
    *collect_data_files("imageio_ffmpeg", include_py_files=False),
    *collect_data_files("rembg"),
    (os.path.join(HOME, ".u2net", "u2net.onnx"), ".u2net"),
]

# ── 二进制 ──
binaries = [*streamlit_binaries, *onnxruntime_binaries]

# ── 隐藏导入 ──
hiddenimports = [
    *streamlit_hiddenimports,
    *onnxruntime_hiddenimports,
    *collect_submodules("streamlit"),
    *collect_submodules("rembg"),
    *collect_submodules("moviepy"),
    *collect_submodules("cv2"),
    *collect_submodules("PIL"),
    *collect_submodules("numpy"),
    *collect_submodules("scipy"),
    *collect_submodules("skimage"),
    "streamlit.web.cli", "streamlit.runtime.scriptrunner",
    "streamlit.web.bootstrap", "moviepy.editor",
    "moviepy.video.io.ffmpeg_writer", "moviepy.audio.io.readers",
    "imageio_ffmpeg", "imageio_ffmpeg._utils",
    "rembg.sessions.u2net", "onnxruntime",
    "pyarrow", "pandas", "altair", "pydeck",
    "toml", "click", "watchdog", "numba", "llvmlite",
]

a = Analysis(
    [os.path.join(PROJECT_ROOT, "scripts", "launcher.py")],
    pathex=[PROJECT_ROOT],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["tkinter", "matplotlib", "IPython", "jupyter",
              "notebook", "pytest", "sphinx"],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz, a.scripts, [],
    exclude_binaries=True,
    name="2.5D视差幻灯片",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False, upx=False,
    console=True,
    icon=None,
)

coll = COLLECT(
    exe, a.binaries, a.datas,
    strip=False, upx=False,
    name="2.5D视差幻灯片",
)
