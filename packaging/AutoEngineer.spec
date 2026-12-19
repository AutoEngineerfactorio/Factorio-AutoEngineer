from pathlib import Path

root = Path(SPECPATH).parent
agent = root / 'agent'
item_sets = [(str(agent / 'data' / 'blueprint_item_sets.json'), 'data')]
shared_hidden = ['dashboard_observer', 'supervised_agent',
                 'mcp.client.stdio', 'psutil']

# The visible application is Qt only. Keep a separate console-capable
# legacy worker while its backend command dispatch is being migrated.
gui = Analysis([str(agent / 'qt_desktop_entry.py')],
    pathex=[str(agent)], hiddenimports=shared_hidden,
    binaries=[], datas=item_sets, hookspath=[], hooksconfig={},
    runtime_hooks=[], excludes=['tkinter'])
gui_pyz = PYZ(gui.pure)
launcher = EXE(gui_pyz, gui.scripts, [], exclude_binaries=True,
    name='AutoEngineer', debug=False, bootloader_ignore_signals=False,
    strip=False, upx=False, console=False)

worker_analysis = Analysis([str(agent / 'qt_worker_entry.py')],
    pathex=[str(agent)], hiddenimports=shared_hidden,
    binaries=[], datas=[], hookspath=[], hooksconfig={},
    runtime_hooks=[], excludes=['tkinter'])
worker_pyz = PYZ(worker_analysis.pure)
worker = EXE(worker_pyz, worker_analysis.scripts, [],
    exclude_binaries=True, name='AutoEngineerWorker', debug=False,
    bootloader_ignore_signals=False, strip=False, upx=False, console=True)
coll = COLLECT(launcher, worker, gui.binaries, gui.datas,
    worker_analysis.binaries, worker_analysis.datas,
    strip=False, upx=False, name='AutoEngineer')
