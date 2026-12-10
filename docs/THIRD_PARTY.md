# Third-party components

The desktop application uses Python, NumPy, Plotly/Plotly.js, wsproto and h11, PyInstaller, and Windows .NET Framework/WinForms. Exact Python package versions are pinned in `requirements-graph.txt`. The build environment is documented in DEVELOPMENT.

These dependencies retain their own licenses and notices. The bundled runtime includes the license files collected by the packaging tools. Maintainers should preserve those files when repackaging and review the dependencies' distributions before broader redistribution. The system .NET Framework and browser are prerequisites rather than installers supplied by this project.

The collected `THIRD_PARTY_NOTICES` folder keeps the distribution notices and their relative paths. Python modules and bytecode from packages called `licenses` are excluded from that folder in the Windows ZIP.

The Dauch name and visual theme identify the requested internal workflow. This repository does not grant rights to that branding or claim vendor certification of its presets. The owner has authorized MIT licensing for the project's own code; see [LICENSE](../LICENSE) and [redistribution scope](../LICENSING.md). Third-party and branding rights remain separate.
