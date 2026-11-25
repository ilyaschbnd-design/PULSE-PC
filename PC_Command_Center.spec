# -*- mode: python ; coding: utf-8 -*-
from PyInstaller.utils.hooks import collect_all

datas = [('C:/Users/Mockingjay/Documents/PC_Command_Center_4_0/templates', 'templates'), ('C:/Users/Mockingjay/Documents/PC_Command_Center_4_0/static', 'static'), ('C:/Users/Mockingjay/Documents/PC_Command_Center_4_0/apps.json', '.'), ('C:/Users/Mockingjay/Documents/PC_Command_Center_4_0/manifest.json', '.'), ('C:/Users/Mockingjay/Documents/PC_Command_Center_4_0/service-worker.js', '.'), ('C:/Users/Mockingjay/Documents/PC_Command_Center_4_0/VERSION.txt', '.'), ('C:/Users/Mockingjay/Documents/PC_Command_Center_4_0/control_token.txt', '.'), ('C:/Users/Mockingjay/Documents/PC_Command_Center_4_0/control_settings.json', '.')]
datas += [('C:/Users/Mockingjay/Documents/PC_Command_Center_4_0/assets', 'assets')]
binaries = []
hiddenimports = []
tmp_ret = collect_all('webview')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]
tmp_ret = collect_all('clr_loader')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]
tmp_ret = collect_all('pythonnet')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]
tmp_ret = collect_all('bottle')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]
tmp_ret = collect_all('proxy_tools')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]
tmp_ret = collect_all('pystray')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]
tmp_ret = collect_all('PIL')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]


a = Analysis(
    ['desktop.py'],
    pathex=[],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='PulseCDC',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    icon='assets/PulseCDC.ico',
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='PulseCDC',
)
