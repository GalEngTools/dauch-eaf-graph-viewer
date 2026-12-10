"""Package only the application, then extract a fresh copy for release tests."""
import os
from pathlib import Path
import shutil
import zipfile
from collect_license_notices import PYTHON_MODULE_SUFFIXES, collect

root = Path(__file__).resolve().parent
# Distribution notices can exceed MAX_PATH in a nested worktree. Keep the
# extended path on disk only, since ZIP member names are relative to this root.
if os.name == 'nt' and not root.drive.startswith('\\\\?\\'):
    if root.drive.startswith('\\\\'):
        root = Path('\\\\?\\UNC\\' + str(root)[2:])
    else:
        root = Path('\\\\?\\' + str(root))
app = root / 'release' / 'graph-final' / 'Dauch EAF Graph Viewer'
bundle = root / 'Dauch_EAF_Graph_Viewer_Windows.zip'
if not (app / 'Dauch EAF Graph Viewer.exe').is_file() or not (app / 'engine' / 'EAFGraphEngine.exe').is_file():
    raise SystemExit('Build the Windows application before packaging: run build_graph_viewer.ps1.')
collect(app)
# Ship an offline program manual, not the repository/developer README.
shutil.copyfile(root / 'GRAPH VIEWER - START HERE.txt', app / 'START HERE.txt')
shutil.copyfile(root / 'docs' / 'PROGRAM-README.md', app / 'README.md')
shutil.copyfile(root / 'CHANGELOG.md', app / 'CHANGELOG.md')
shutil.copyfile(root / 'Open Guides in VS Code.cmd', app / 'Open Guides in VS Code.cmd')
guide = (root / 'docs' / 'USER_GUIDE.md').read_text(encoding='utf-8')
guide = guide.replace('# Operator guide', '# Dauch EAF Graph Viewer — program walkthrough', 1)
guide = guide.replace('\n\n', '\n\n[Back to the local README](README.md) · In VS Code, press **Ctrl+Shift+V** for formatted preview.\n\n', 1)
operations = (root / 'docs' / 'OPERATIONS.md').read_text(encoding='utf-8')
# Include operator recovery instructions locally without maintainer-only links.
operations = operations.split('## Diagnose a report')[0]
operations = operations.replace('Then either repair the JSON using the [saved-view reference](SAVED-VIEWS.md), restore a known-good backup, or rename the damaged file and reopen the app for a fresh list.', 'Then restore a known-good backup, or rename the damaged file and reopen the app for a fresh list. Ask a maintainer for help before manually editing the JSON.')
operations = operations.replace('# Troubleshooting and recovery', '## Troubleshooting and recovery', 1)
for heading in ('Startup and loading', 'Back up and recover saved views', 'Roll back the application'):
    operations = operations.replace('## ' + heading, '### ' + heading)
(app / 'PROGRAM-GUIDE.md').write_text(guide + '\n\n' + operations, encoding='utf-8')
with zipfile.ZipFile(bundle, 'w', zipfile.ZIP_DEFLATED) as z:
    for path in app.rglob('*'):
        if not path.is_file() or path.name == 'DropCheck.exe':
            continue
        # Repackaging may encounter module files copied by an older notice collector.
        relative = path.relative_to(app)
        if relative.parts[0] == 'THIRD_PARTY_NOTICES' and path.suffix.lower() in PYTHON_MODULE_SUFFIXES:
            continue
        z.write(path, path.relative_to(app.parent))
with zipfile.ZipFile(bundle) as z:
    assert z.testzip() is None
    extraction = root / 'outputs' / 'graph-extracted-release'
    if extraction.resolve() != root.resolve() / 'outputs' / extraction.name:
        raise SystemExit('The manual test extraction must resolve inside the checkout.')
    if extraction.is_dir():
        shutil.rmtree(extraction)
    z.extractall(extraction)
sources = ['rph_reader.py', 'graph_viewer.py', 'calculated_signals.py', 'standard_views.py', 'viewer.html', 'cursor_tools.js', 'test_cursor_tools.cjs',
           'EAFGraphViewer.cs', 'Update-GraphViewer.ps1', 'test_viewer.py', 'test_graph_drop.cs',
           'verify_graph_package.py', 'build_graph_viewer.ps1', 'build_windows_release.ps1', 'verify_windows_release.py',
           'package_graph_viewer.py', 'GRAPH VIEWER - START HERE.txt', 'requirements-graph.txt',
           'LICENSE', 'LICENSING.md', 'collect_license_notices.py', 'README.md', 'CHANGELOG.md', 'AGENTS.md', 'Open Guides in VS Code.cmd', '.gitignore',
           'verify_graph_recovery.py', '.github/workflows/build-windows-release.yml',
           '.github/workflows/test-iis-prototype.yml', 'iis/package_release.py', 'iis/requirements.txt',
           'iis/server.py', 'iis/test_server.py', 'iis/web.config']
with zipfile.ZipFile(root / 'Dauch_EAF_Graph_Viewer_Source.zip', 'w', zipfile.ZIP_DEFLATED) as z:
    for name in sources:
        z.write(root / name, name)
    for path in sorted((root / 'docs').glob('*.md')):
        z.write(path, path.relative_to(root))
print(f'Created {bundle.name} ({bundle.stat().st_size / 1024**2:.1f} MB) and source ZIP; fresh extraction ready.')
