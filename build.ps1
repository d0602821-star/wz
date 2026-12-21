$ErrorActionPreference = 'Stop'
$env:VGAMEPAD_SKIP_VIGEMBUS_INSTALL = 'true'
$vg = & python -c "import importlib.util; print(next(iter(importlib.util.find_spec('vgamepad').submodule_search_locations)))"
$driver = "$vg\win\vigem\install\x64\ViGEmBusSetup_x64.msi"
if ((Get-AuthenticodeSignature $driver).Status -ne 'Valid') {throw 'Invalid driver signature'}
& python -m PyInstaller --clean -y --log-level WARN --distpath ../dist --workpath ../build --specpath .. --name WZPanel --windowed --add-binary "$vg\win\vigem\client\x64\ViGEmClient.dll;vgamepad/win/vigem/client/x64" panel.py
if ($LASTEXITCODE) {throw 'Build failed'}
& makensis.exe /V2 "/DDRIVER=$driver" setup.nsi
if ($LASTEXITCODE) {throw 'Setup failed'}
