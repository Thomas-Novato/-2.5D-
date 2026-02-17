@echo off
chcp 65001 >nul
echo ====================================
echo   2.5D 视差幻灯片 - 打包脚本
echo ====================================
echo.
echo 前置条件:
echo   1. 已安装虚拟环境依赖 (pip install -r requirements.txt)
echo   2. 已安装 pyinstaller (pip install pyinstaller)
echo   3. 已运行过一次 app.py (下载 u2net.onnx 模型)
echo.
echo 开始打包...
echo.
cd /d "%~dp0\.."
pyinstaller scripts\parallax_app.spec --distpath dist --workpath build --noconfirm
echo.
echo 完成！输出目录: dist\2.5D视差幻灯片\
pause
