@echo off
rem Builds StashOfExile2.exe from stashofexile2.py + the soe2 folder (keep them together). Double-click this file (needs Python installed from python.org, "py" launcher ticked).
rem 2.0 beta 7: one exe. The Delirium alert is built in (it runs as StashOfExile2.exe --delirium, started by the app).
cd /d "%~dp0"
echo Installing the build tools (first time only - OpenCV is big, this can take a few minutes)...
py -m pip install -r requirements-build.txt
if errorlevel 1 goto fail
echo Building StashOfExile2.exe - this takes a few minutes...
py -m PyInstaller --noconfirm --clean --onefile --windowed --name StashOfExile2 --icon stashofexile2.ico --collect-submodules soe2 ^
  --add-data "data\modlists.json;data" --add-data "data\gamedata.json;data" --add-data "data\uniquedata.json;data" --add-data "snapshots;snapshots" --add-data "data\regexdata.json;data" --add-data "data\default_rules.json;data" --add-data "data\searchdata.json;data" --add-data "data\anointdata.json;data" --add-data "data\cxnames.json;data" --add-data "data\gamedb.json;data" --add-data "data\gamedb_hide.json;data" --add-data "data\atlasmasters.json;data" --add-data "data\moneymakers.json;data" --add-data "data\mapdata.json;data" --add-data "data\bossdata.json;data" --add-data "data\weightdata.json;data" --add-data "data\campaign.json;data" --add-data "data\crafthelper.json;data" --add-data "data\tierdata.json;data" --add-data "themes;themes" --add-data "data\atlas_trees;data\atlas_trees" --add-data "data\unique_map_tips.json;data" --add-data "stashofexile2.ico;." ^
  --add-data "soe2\sekhemas.json;soe2" --add-data "soe2\cleanwords.json;soe2" --add-data "soe2\fonts;soe2\fonts" --add-data "soe2\sounds;soe2\sounds" --hidden-import pystray._win32 --hidden-import PIL._tkinter_finder ^
  --hidden-import cv2 --hidden-import mss --hidden-import numpy --hidden-import nacl.signing --hidden-import _cffi_backend --collect-submodules winrt stashofexile2.py
if errorlevel 1 goto fail

echo.
echo DONE. Your program is in:  %~dp0dist\StashOfExile2.exe
echo Give people that one file. The app makes its own data folder in %%APPDATA%%\StashOfExile2 on first start.
pause
exit /b 0
:fail
echo.
echo Something went wrong - scroll up for the red/error lines to see what failed.
pause
exit /b 1
