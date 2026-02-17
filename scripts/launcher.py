"""
启动器 — 用于 PyInstaller 打包 Streamlit 应用
================================================
PyInstaller 需要一个普通 Python 入口，
这个脚本模拟 `streamlit run app.py` 的行为。
"""

import os
import sys
import webbrowser
import threading
import time


def open_browser(port=8501, delay=3.0):
    """延迟后自动打开浏览器。"""
    time.sleep(delay)
    webbrowser.open(f"http://localhost:{port}")


def main():
    # 确定 app.py 的路径
    if getattr(sys, "frozen", False):
        # PyInstaller 打包后运行
        base_dir = sys._MEIPASS
    else:
        base_dir = os.path.dirname(os.path.abspath(__file__))

    app_path = os.path.join(base_dir, "app.py")

    # 设置环境变量，避免 Streamlit 首次运行弹出邮件提示
    os.environ["STREAMLIT_BROWSER_GATHER_USAGE_STATS"] = "false"
    os.environ["STREAMLIT_SERVER_HEADLESS"] = "true"

    # 自动打开浏览器
    threading.Thread(target=open_browser, daemon=True).start()

    # 用 streamlit CLI 启动
    sys.argv = [
        "streamlit",
        "run",
        app_path,
        "--server.port=8501",
        "--server.headless=true",
        "--global.developmentMode=false",
        "--browser.gatherUsageStats=false",
    ]

    from streamlit.web.cli import main as st_main
    st_main()


if __name__ == "__main__":
    main()
