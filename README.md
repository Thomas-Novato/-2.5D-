# 🎬 2.5D 视差幻灯片

> 将静态照片变成电影级 2.5D 景深视频 — 多种动画风格 · 画面增强 · 自定义 BGM · 100% 本地运行

---

## ✨ 功能特性

| 功能 | 说明 |
|------|------|
| 🖼️ 多图上传 | 支持上传多张 JPG / PNG 照片，批量生成视频 |
| 🎯 8 种动画风格 | 轻柔浮动、动感缩放、推拉变焦、Zoom In/Out、平移、Ken Burns 等 |
| 🎨 画面增强 | 亮度、对比度、饱和度实时调节 |
| 🎶 自定义 BGM | 上传 MP3/WAV 作为背景音乐（自动裁剪或循环） |
| 📦 一键导出 | 生成 MP4 视频，浏览器内预览 + 一键下载 |
| 🔒 隐私安全 | 所有处理均在本地完成，无需联网，无需 API |

---

## 🛠️ 技术栈

```
Streamlit     — 浏览器交互界面
rembg (u2net) — AI 前景分割（低资源占用）
OpenCV        — 图像处理、背景修复
MoviePy       — 视频合成、音频叠加
```

---

## 🚀 快速开始

### 1. 克隆项目

```bash
git clone https://github.com/<你的用户名>/2.5D-Parallax-Slideshow.git
cd 2.5D-Parallax-Slideshow
```

### 2. 创建虚拟环境 & 安装依赖

```bash
python -m venv venv
# Windows:
.\venv\Scripts\activate
# macOS / Linux:
# source venv/bin/activate

pip install -r requirements.txt
```

### 3. 启动应用

```bash
streamlit run app.py
```

浏览器会自动打开 `http://localhost:8501`，即可开始使用。

> 💡 **首次运行** 会自动下载 AI 模型文件 `u2net.onnx`（约 170MB），请确保网络畅通并耐心等待。

---

## 📖 使用方法

### 第 1 步：上传照片

在主界面点击 **「📸 上传照片」**，选择一张或多张 JPG / PNG 图片。
上传后会显示缩略图预览。

### 第 2 步：调整参数（侧边栏）

| 参数 | 说明 |
|------|------|
| 🎯 **动画风格** | 选择运动效果（见下方「风格说明」） |
| ⏱️ **每张时长** | 每张照片的动画持续时间（2~8 秒） |
| 🎞️ **帧率** | FPS，越高越流畅，文件也越大 |
| ☀️ **亮度** | -50 ~ +50 |
| 🎛️ **对比度** | 0.5 ~ 2.0 |
| 🌈 **饱和度** | 0.0 ~ 2.0 |
| 🎶 **BGM** | 上传 MP3/WAV 音频文件（可选） |

### 第 3 步：生成视频

点击 **「🚀 生成 2.5D 视频」** 按钮，等待处理完成。
处理完成后可以在页面上直接预览，并点击 **「⬇️ 下载视频」** 保存到本地。

---

## 🎭 动画风格说明

| 风格 | 效果 | 适用场景 |
|------|------|----------|
| 轻柔浮动 | 前景微放大 + 背景微缩小 | 人像、静物 |
| 动感缩放 | 明显的景深弹出 | 风景、人像通用 |
| 推拉变焦 | 希区柯克式推拉效果 | 戏剧性场景 |
| 缓慢推近 | 整张图片缓慢放大到中心 | 聚焦主体 |
| 缓慢拉远 | 从特写拉远到全景 | 展现全貌 |
| 向左平移 | 画面从右向左水平平移 | 宽幅场景 |
| 向右平移 | 画面从左向右水平平移 | 宽幅场景 |
| Ken Burns | 缩放 + 平移组合 | 纪录片经典风格 |

---

## 🔧 工作原理

```
原始照片
   │
   ├── rembg 分割 ──► 前景 (RGBA) + 二值掩码
   │
   ├── cv2.inpaint ──► 修复后的背景 (无空洞)
   │
   ├── 画面增强 ──► 亮度/对比度/饱和度调节
   │
   ├── 视差动画引擎
   │     ├── 前景: 缓慢 Zoom In
   │     └── 背景: 缓慢 Zoom Out
   │           └── Alpha 合成 ──► 逐帧渲染
   │
   └── MoviePy ──► 拼接为 MP4 (+ 可选 BGM)
```

---

## 📦 打包为 EXE（可选）

如果你想将应用打包为独立 EXE 分发给他人（无需安装 Python）：

### 前置条件

```bash
pip install pyinstaller
# 并确保已运行过一次 app.py（下载 u2net 模型）
```

### 打包

```bash
# Windows 双击脚本:
scripts\build_exe.bat

# 或手动执行:
pyinstaller scripts/parallax_app.spec --noconfirm
```

打包后的文件位于 `dist/2.5D视差幻灯片/`，将整个文件夹压缩发送即可。

> ⚠️ 打包后体积约 800MB（含 AI 模型、ffmpeg 等），使用 7-Zip LZMA2 压缩可降至 ~400MB。

---

## 📁 项目结构

```
2.5D-Parallax-Slideshow/
├── app.py                 # 主应用（Streamlit）
├── requirements.txt       # Python 依赖
├── .gitignore
├── README.md
└── scripts/
    ├── launcher.py        # PyInstaller 入口脚本
    ├── parallax_app.spec  # PyInstaller 打包规范
    └── build_exe.bat      # 一键打包脚本
```

---

## ⚙️ 系统要求

| 项目 | 要求 |
|------|------|
| Python | 3.9+ |
| 操作系统 | Windows / macOS / Linux |
| 内存 | 建议 4GB+ |
| GPU | **不需要**（rembg 使用 CPU 推理） |
| 磁盘 | 首次运行需 ~200MB（下载模型） |

---

## 📋 依赖列表

```
streamlit >= 1.30.0
rembg[cpu] >= 2.0.50
moviepy >= 1.0.3
opencv-python-headless >= 4.8.0
numpy >= 1.24.0
Pillow >= 10.0.0
```

---

## ❓ 常见问题

<details>
<summary><strong>Q: 首次运行很慢？</strong></summary>

首次运行时 rembg 会自动下载 u2net.onnx 模型（约 170MB），下载完成后后续运行将直接使用缓存。
</details>

<details>
<summary><strong>Q: 出现 "missing ScriptRunContext" 警告？</strong></summary>

这是 Streamlit 的正常提示信息，不影响功能，可以忽略。
</details>

<details>
<summary><strong>Q: 前景分割效果不好？</strong></summary>

rembg 在以下场景效果最佳：
- 前景主体与背景对比明显
- 人物/物体轮廓清晰
- 照片分辨率较高

建议避免使用前景背景颜色接近的照片。
</details>

<details>
<summary><strong>Q: 视频没有声音？</strong></summary>

如果没有上传 BGM 音频文件，生成的视频将是无声的。在侧边栏上传 MP3/WAV 文件即可添加背景音乐。
</details>

---

## 📄 许可证

MIT License — 自由使用、修改和分发。

---

<p align="center">
  <strong>⭐ 如果觉得有用，请给个 Star！</strong>
</p>
