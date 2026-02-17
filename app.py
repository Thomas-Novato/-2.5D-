"""
2.5D 视差视频幻灯片生成器
=========================
将静态照片转换为动态 2.5D 视差视频，
支持多种动画风格、画面增强、自定义 BGM。

技术栈: Streamlit + rembg + OpenCV + MoviePy
"""

import os
import tempfile
import traceback
from io import BytesIO

import cv2
import numpy as np
import streamlit as st
from PIL import Image

# ── 兼容 MoviePy v1.x / v2.x ──
try:
    from moviepy.editor import (
        ImageSequenceClip,
        concatenate_videoclips,
        AudioFileClip,
        afx,
    )
except ImportError:
    from moviepy import (
        ImageSequenceClip,
        concatenate_videoclips,
        AudioFileClip,
    )

# ──────────────────────────────────────────────
# 动画风格预设
# ──────────────────────────────────────────────

MOTION_PRESETS = {
    "轻柔浮动": {
        "type": "parallax", "fg_zoom": 0.03, "bg_zoom": 0.03,
        "desc": "前景微微放大、背景微微缩小，轻柔梦幻。",
    },
    "动感缩放": {
        "type": "parallax", "fg_zoom": 0.06, "bg_zoom": 0.06,
        "desc": "明显的景深弹出效果，风景人像通用。",
    },
    "推拉变焦": {
        "type": "parallax", "fg_zoom": 0.12, "bg_zoom": 0.08,
        "desc": "希区柯克式推拉，前景冲向镜头、背景后退。",
    },
    "缓慢推近 (Zoom In)": {
        "type": "simple_zoom", "start": 1.0, "end": 1.15,
        "desc": "整张图片缓慢放大，聚焦中心主体。",
    },
    "缓慢拉远 (Zoom Out)": {
        "type": "simple_zoom", "start": 1.15, "end": 1.0,
        "desc": "从特写缓慢拉远，展现全景。",
    },
    "向左平移 (Pan Left)": {
        "type": "pan", "direction": "left",
        "desc": "画面从右向左缓慢平移，适合宽幅场景。",
    },
    "向右平移 (Pan Right)": {
        "type": "pan", "direction": "right",
        "desc": "画面从左向右缓慢平移，适合宽幅场景。",
    },
    "Ken Burns 经典": {
        "type": "parallax", "fg_zoom": 0.08, "bg_zoom": 0.04,
        "desc": "纪录片经典风格，前景快速推近、背景缓慢缩小。",
    },
}

MAX_DIM = 1280


# ──────────────────────────────────────────────
# 工具函数
# ──────────────────────────────────────────────

def make_even(img):
    h, w = img.shape[:2]
    return img[: h - h % 2, : w - w % 2]


def resize_cap(img, max_dim=MAX_DIM):
    h, w = img.shape[:2]
    if max(h, w) <= max_dim:
        return img
    s = max_dim / max(h, w)
    return cv2.resize(img, (int(w * s), int(h * s)), interpolation=cv2.INTER_AREA)


def ease_in_out(t):
    """三次缓动 0→1"""
    return t * t * (3.0 - 2.0 * t)


# ──────────────────────────────────────────────
# 画面增强 (全局，不依赖人脸检测)
# ──────────────────────────────────────────────

def enhance_image(img_bgr, brightness=0, contrast=1.0, saturation=1.0):
    """
    brightness : -50 ~ +50
    contrast   : 0.5 ~ 2.0
    saturation : 0.0 ~ 2.0
    """
    out = img_bgr
    # 亮度 & 对比度
    if brightness != 0 or contrast != 1.0:
        out = cv2.convertScaleAbs(out, alpha=contrast, beta=brightness)
    # 饱和度
    if saturation != 1.0:
        hsv = cv2.cvtColor(out, cv2.COLOR_BGR2HSV).astype(np.float32)
        hsv[:, :, 1] = np.clip(hsv[:, :, 1] * saturation, 0, 255)
        out = cv2.cvtColor(hsv.astype(np.uint8), cv2.COLOR_HSV2BGR)
    return out


# ──────────────────────────────────────────────
# 前景分割 (rembg)
# ──────────────────────────────────────────────

def segment_foreground(image_bytes):
    from rembg import remove

    pil_in = Image.open(BytesIO(image_bytes)).convert("RGBA")
    pil_out = remove(pil_in)
    fg_rgba = make_even(resize_cap(np.array(pil_out)))

    mask = fg_rgba[:, :, 3]
    _, mask = cv2.threshold(mask, 128, 255, cv2.THRESH_BINARY)

    orig = cv2.cvtColor(
        np.array(Image.open(BytesIO(image_bytes)).convert("RGB")),
        cv2.COLOR_RGB2BGR,
    )
    orig = resize_cap(orig)
    th, tw = fg_rgba.shape[:2]
    if orig.shape[:2] != (th, tw):
        orig = cv2.resize(orig, (tw, th), interpolation=cv2.INTER_AREA)

    return fg_rgba, mask, orig


# ──────────────────────────────────────────────
# 背景修复
# ──────────────────────────────────────────────

def fix_background(orig_bgr, mask):
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (15, 15))
    big_mask = cv2.dilate(mask, kernel, iterations=2)
    bg = cv2.inpaint(orig_bgr, big_mask, inpaintRadius=7, flags=cv2.INPAINT_TELEA)
    return cv2.GaussianBlur(bg, (5, 5), 0)


# ──────────────────────────────────────────────
# 缩放裁切
# ──────────────────────────────────────────────

def crop_zoom(img, scale, cx_ratio=0.5, cy_ratio=0.5):
    """从 img 中以 (cx_ratio, cy_ratio) 为中心裁出 1/scale 区域并 resize 回原尺寸。"""
    h, w = img.shape[:2]
    cw, ch = max(int(w / scale), 1), max(int(h / scale), 1)
    cx = int(w * cx_ratio)
    cy = int(h * cy_ratio)
    x1 = np.clip(cx - cw // 2, 0, w - cw)
    y1 = np.clip(cy - ch // 2, 0, h - ch)
    cropped = img[y1 : y1 + ch, x1 : x1 + cw]
    if cropped.size == 0:
        return img
    return cv2.resize(cropped, (w, h), interpolation=cv2.INTER_LINEAR)


# ──────────────────────────────────────────────
# 帧生成：视差模式
# ──────────────────────────────────────────────

def frames_parallax(fg_rgba, bg_bgr, fg_zoom, bg_zoom, n_frames):
    h, w = bg_bgr.shape[:2]
    fg_bgr = cv2.cvtColor(fg_rgba, cv2.COLOR_RGBA2BGR)
    fg_a = fg_rgba[:, :, 3].astype(np.float32) / 255.0
    if fg_bgr.shape[:2] != (h, w):
        fg_bgr = cv2.resize(fg_bgr, (w, h))
        fg_a = cv2.resize(fg_a, (w, h))

    out = []
    for i in range(n_frames):
        t = ease_in_out(i / max(n_frames - 1, 1))
        bg_s = (1.0 + bg_zoom) - bg_zoom * t
        fg_s = 1.0 + fg_zoom * t
        bg_f = crop_zoom(bg_bgr, bg_s)
        fg_f = crop_zoom(fg_bgr, fg_s)
        a_f = crop_zoom((fg_a * 255).astype(np.uint8), fg_s).astype(np.float32) / 255.0
        a3 = np.stack([a_f] * 3, axis=-1)
        comp = fg_f.astype(np.float32) * a3 + bg_f.astype(np.float32) * (1 - a3)
        out.append(cv2.cvtColor(np.clip(comp, 0, 255).astype(np.uint8), cv2.COLOR_BGR2RGB))
    return out


# ──────────────────────────────────────────────
# 帧生成：全图缩放 (Zoom In / Zoom Out)
# ──────────────────────────────────────────────

def frames_simple_zoom(img_bgr, start_scale, end_scale, n_frames):
    out = []
    for i in range(n_frames):
        t = ease_in_out(i / max(n_frames - 1, 1))
        s = start_scale + (end_scale - start_scale) * t
        frame = crop_zoom(img_bgr, s)
        out.append(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
    return out


# ──────────────────────────────────────────────
# 帧生成：全图平移 (Pan Left / Right)
# ──────────────────────────────────────────────

def frames_pan(img_bgr, direction, n_frames, strength=0.15):
    """平移：在略微放大的图上水平滑动裁切窗口。"""
    h, w = img_bgr.shape[:2]
    scale = 1.0 + strength  # 放大一点以提供平移空间
    out = []
    for i in range(n_frames):
        t = ease_in_out(i / max(n_frames - 1, 1))
        if direction == "left":
            cx = 0.5 + strength / 2 - strength * t  # 右 → 左
        else:
            cx = 0.5 - strength / 2 + strength * t  # 左 → 右
        frame = crop_zoom(img_bgr, scale, cx_ratio=cx)
        out.append(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
    return out


# ──────────────────────────────────────────────
# 视频组装 + 可选 BGM
# ──────────────────────────────────────────────

def build_video(all_frames, fps, bgm_path=None):
    clips = [ImageSequenceClip(fr, fps=fps) for fr in all_frames]
    final = clips[0] if len(clips) == 1 else concatenate_videoclips(clips, method="compose")

    has_audio = False
    if bgm_path and os.path.isfile(bgm_path):
        try:
            audio = AudioFileClip(bgm_path)
            vd = final.duration
            if audio.duration > vd:
                audio = audio.subclip(0, vd)
            elif audio.duration < vd:
                # 循环音频填满视频
                try:
                    from moviepy.editor import concatenate_audioclips
                except ImportError:
                    from moviepy import concatenate_audioclips
                loops = int(np.ceil(vd / audio.duration))
                audio = concatenate_audioclips([audio] * loops).subclip(0, vd)
            final = final.set_audio(audio)
            has_audio = True
        except Exception:
            pass

    tmp = tempfile.mkdtemp()
    out_path = os.path.join(tmp, "parallax_slideshow.mp4")
    final.write_videofile(
        out_path,
        codec="libx264",
        audio_codec="aac" if has_audio else None,
        audio=has_audio,
        logger=None,
        preset="medium",
        ffmpeg_params=["-pix_fmt", "yuv420p"],
    )
    final.close()
    for c in clips:
        c.close()
    return out_path


# ══════════════════════════════════════════════
# Streamlit 界面
# ══════════════════════════════════════════════

def setup_page():
    st.set_page_config(page_title="2.5D 视差幻灯片", page_icon="🎬", layout="wide")
    st.markdown("""
    <style>
        @import url('https://fonts.googleapis.com/css2?family=Noto+Sans+SC:wght@300;400;600;700&display=swap');
        .stApp{font-family:'Noto Sans SC',sans-serif}
        .hero{background:linear-gradient(135deg,#0f0c29,#302b63,#24243e);
              padding:2.2rem 2rem;border-radius:16px;margin-bottom:1.5rem;
              text-align:center;box-shadow:0 8px 32px rgba(0,0,0,.3)}
        .hero h1{color:#fff;font-size:2.2rem;font-weight:700;margin:0}
        .hero p{color:#a8a3c7;font-size:1rem;margin-top:.4rem;font-weight:300}
        .card{background:linear-gradient(145deg,#1a1a2e,#16213e);
              border:1px solid rgba(255,255,255,.06);border-radius:12px;
              padding:1rem 1.2rem;margin-bottom:.8rem;
              box-shadow:0 4px 20px rgba(0,0,0,.15)}
        .card h4{color:#e0e0ff;margin:0 0 .3rem 0;font-weight:600}
        .card p{color:#8888aa;margin:0;font-size:.88rem;line-height:1.5}
        section[data-testid="stSidebar"]{
            background:linear-gradient(180deg,#0f0c29,#1a1a2e)}
        section[data-testid="stSidebar"] .stMarkdown h3{color:#c7c3e8}
        .stButton>button{background:linear-gradient(135deg,#667eea,#764ba2);
            color:#fff;border:none;border-radius:10px;font-weight:600;
            padding:.65rem 1.8rem;font-size:1rem;transition:.3s;
            box-shadow:0 4px 15px rgba(102,126,234,.4)}
        .stButton>button:hover{transform:translateY(-2px);
            box-shadow:0 6px 25px rgba(102,126,234,.6)}
        .stDownloadButton>button{
            background:linear-gradient(135deg,#11998e,#38ef7d);
            color:#fff;border:none;border-radius:10px;font-weight:600;
            padding:.65rem 1.8rem;box-shadow:0 4px 15px rgba(17,153,142,.4)}
        .vid-box{background:#0a0a1a;border-radius:16px;padding:1rem;
            border:1px solid rgba(102,126,234,.2);
            box-shadow:0 8px 32px rgba(0,0,0,.4)}
        .prog{text-align:center;color:#667eea;font-size:.95rem;
              font-weight:500;margin-top:.5rem}
        .foot{text-align:center;color:#555;font-size:.8rem;
              margin-top:2rem;padding:.8rem}
    </style>""", unsafe_allow_html=True)


def main():
    setup_page()

    st.markdown("""
    <div class="hero">
        <h1>🎬 2.5D 视差幻灯片</h1>
        <p>静态照片 → 电影级景深视频 · 多风格 · 画面增强 · 自定义 BGM · 100% 本地</p>
    </div>""", unsafe_allow_html=True)

    # ═══════════ 侧边栏 ═══════════
    with st.sidebar:
        st.markdown("### 🎯 动画风格")
        style = st.selectbox("选择风格", list(MOTION_PRESETS.keys()), index=1,
                             label_visibility="collapsed")
        st.markdown(f'<div class="card"><h4>{style}</h4>'
                    f'<p>{MOTION_PRESETS[style]["desc"]}</p></div>',
                    unsafe_allow_html=True)

        st.markdown("---")
        st.markdown("### ⏱️ 时间")
        dur = st.slider("每张图片时长（秒）", 2.0, 8.0, 3.0, 0.5)
        fps = st.slider("帧率 (FPS)", 15, 30, 24, 1)

        st.markdown("---")
        st.markdown("### 🎨 画面增强")
        enh_bright = st.slider("☀️ 亮度", -50, 50, 0, 1)
        enh_contrast = st.slider("🎛️ 对比度", 0.5, 2.0, 1.0, 0.05)
        enh_sat = st.slider("� 饱和度", 0.0, 2.0, 1.0, 0.05)

        st.markdown("---")
        st.markdown("### 🎶 背景音乐")
        uploaded_bgm = st.file_uploader(
            "上传音频文件（可选）", type=["mp3", "wav", "ogg", "m4a"],
            help="上传 MP3/WAV 作为视频 BGM，不上传则生成无声视频。")

        st.markdown("---")
        st.markdown("""<div class="card"><h4>💡 使用技巧</h4><p>
        • 前景主体清晰的照片效果最佳<br>
        • 建议从「动感缩放」开始<br>
        • 首次运行会下载 AI 模型（~170MB）<br>
        • 增强参数保持默认即可获得自然效果
        </p></div>""", unsafe_allow_html=True)

    # ═══════════ 主区域 ═══════════
    c1, c2 = st.columns([3, 2])
    with c1:
        files = st.file_uploader("📸 上传照片", type=["jpg", "jpeg", "png"],
                                 accept_multiple_files=True,
                                 help="支持 JPG/PNG，可多选。")
    with c2:
        if files:
            st.markdown(f'<div class="card"><h4>📋 {len(files)} 张图片</h4>'
                        f'<p>风格: {style} · {dur}s/张 · {fps} FPS<br>'
                        f'预计: ~{len(files)*dur:.1f}s 视频</p></div>',
                        unsafe_allow_html=True)

    if files:
        st.markdown("#### 🖼️ 已上传图片")
        cols = st.columns(min(len(files), 5))
        for i, f in enumerate(files):
            with cols[i % len(cols)]:
                st.image(Image.open(f), caption=f.name, use_container_width=True)
                f.seek(0)

    # ═══════════ 生成 ═══════════
    if files and st.button("🚀 生成 2.5D 视频", use_container_width=True, type="primary"):
        preset = MOTION_PRESETS[style]
        all_clip_frames = []
        bar = st.progress(0)
        status = st.empty()
        total = len(files)
        errs = False
        n_frames = max(int(dur * fps), 2)

        for idx, uf in enumerate(files):
            name = uf.name
            raw = uf.read()
            try:
                # ── 1. 分割前景 ──
                status.markdown(f'<p class="prog">🔍 [{idx+1}/{total}] 分割前景: {name}</p>',
                                unsafe_allow_html=True)
                bar.progress(int(idx / total * 100))

                fg_rgba, mask, orig = segment_foreground(raw)

                # ── 2. 画面增强 ──
                status.markdown(f'<p class="prog">🎨 [{idx+1}/{total}] 画面增强: {name}</p>',
                                unsafe_allow_html=True)
                orig = enhance_image(orig, enh_bright, enh_contrast, enh_sat)
                # 增强前景 BGR 通道（保留 alpha）
                fg_bgr_enh = enhance_image(
                    cv2.cvtColor(fg_rgba, cv2.COLOR_RGBA2BGR),
                    enh_bright, enh_contrast, enh_sat)
                fg_rgba[:, :, :3] = cv2.cvtColor(fg_bgr_enh, cv2.COLOR_BGR2RGBA)[:, :, :3]

                # ── 3. 背景修复 ──
                status.markdown(f'<p class="prog">🖌️ [{idx+1}/{total}] 修复背景: {name}</p>',
                                unsafe_allow_html=True)
                bg = fix_background(orig, mask)

                # ── 4. 生成帧 ──
                status.markdown(f'<p class="prog">✨ [{idx+1}/{total}] 生成动画: {name}</p>',
                                unsafe_allow_html=True)
                bar.progress(int((idx + 0.7) / total * 100))

                atype = preset["type"]
                if atype == "parallax":
                    fr = frames_parallax(fg_rgba, bg, preset["fg_zoom"],
                                         preset["bg_zoom"], n_frames)
                elif atype == "simple_zoom":
                    fr = frames_simple_zoom(orig, preset["start"],
                                            preset["end"], n_frames)
                elif atype == "pan":
                    fr = frames_pan(orig, preset["direction"], n_frames)
                else:
                    fr = frames_parallax(fg_rgba, bg, 0.05, 0.05, n_frames)

                all_clip_frames.append(fr)

            except Exception:
                errs = True
                st.error(f"❌ **{name}** 处理失败:\n```\n{traceback.format_exc()}\n```")

        if not all_clip_frames:
            st.error("⚠️ 所有图片均处理失败。")
            return
        if errs:
            st.warning("⚠️ 部分图片失败，已跳过。")

        # ── BGM 路径 ──
        bgm_path = None
        if uploaded_bgm is not None:
            tmp_bgm = os.path.join(tempfile.mkdtemp(), uploaded_bgm.name)
            with open(tmp_bgm, "wb") as bf:
                bf.write(uploaded_bgm.read())
            bgm_path = tmp_bgm

        # ── 拼接视频 ──
        try:
            status.markdown('<p class="prog">🎬 拼接视频中...</p>',
                            unsafe_allow_html=True)
            bar.progress(90)
            out_path = build_video(all_clip_frames, fps, bgm_path)
            bar.progress(100)
            status.markdown('<p class="prog">✅ 完成！视频已生成。</p>',
                            unsafe_allow_html=True)

            st.markdown("---")
            st.markdown("#### 🎥 你的 2.5D 视差视频")
            st.markdown('<div class="vid-box">', unsafe_allow_html=True)
            st.video(out_path)
            st.markdown('</div>', unsafe_allow_html=True)

            with open(out_path, "rb") as vf:
                st.download_button("⬇️ 下载视频 (MP4)", vf.read(),
                                   "parallax_slideshow.mp4", "video/mp4",
                                   use_container_width=True)
            st.balloons()
        except Exception:
            st.error(f"❌ 视频拼接失败:\n```\n{traceback.format_exc()}\n```")

    st.markdown('<div class="foot">2.5D 视差幻灯片 · rembg + OpenCV + MoviePy · 100% 本地处理</div>',
                unsafe_allow_html=True)


if __name__ == "__main__":
    main()