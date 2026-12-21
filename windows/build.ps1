$ErrorActionPreference = 'Stop'
Set-Location "$PSScriptRoot/.."
$version = (Select-String '^__version__ = "(\d+\.\d+\.\d+)"$' htb_tray/__init__.py).Matches[0].Groups[1].Value
New-Item -ItemType Directory -Force build, dist | Out-Null
Set-Content build\Version.cs "[assembly: System.Reflection.AssemblyVersion(`"$version`")]" -Encoding ascii
& "$env:WINDIR\Microsoft.NET\Framework64\v4.0.30319\csc.exe" /nologo /target:winexe /platform:x64 /out:build\htb-tray.exe /reference:System.Net.Http.dll,System.Runtime.Serialization.dll,System.Windows.Forms.dll,System.Drawing.dll build\Version.cs windows\Tray.cs
if ($LASTEXITCODE) { throw 'C# compilation failed' }
$test = Start-Process build\htb-tray.exe -ArgumentList "--selftest" -Wait -PassThru
if ($test.ExitCode) { throw 'Self-test failed' }
& "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe" "/DAppVersion=$version" windows\setup.iss
if ($LASTEXITCODE) { throw 'Installer build failed' }

# Exercise the installer only on a disposable hosted runner.
if ($env:GITHUB_ACTIONS -eq 'true' -and $env:RUNNER_ENVIRONMENT -eq 'github-hosted') {
    $package = "dist\htb-tray_${version}_windows_x64.exe"
    $install = Start-Process $package -ArgumentList '/VERYSILENT /SUPPRESSMSGBOXES /NORESTART' -PassThru -Wait
    $app = "$env:LOCALAPPDATA\Programs\htb-tray"
    if ($install.ExitCode -or !(Test-Path "$app\htb-tray.exe")) { throw 'Installation failed' }
    $test = Start-Process "$app\htb-tray.exe" -ArgumentList '--selftest' -PassThru -Wait
    if ($test.ExitCode) { throw 'Installed self-test failed' }
    $remove = Start-Process "$app\unins000.exe" -ArgumentList '/VERYSILENT /NORESTART' -PassThru -Wait
    if ($remove.ExitCode -or (Test-Path "$app\htb-tray.exe")) { throw 'Uninstall failed' }
}
