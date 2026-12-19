param([string]$Python = 'py', [switch]$TestBuild, [string]$OutputDirectory)
$ErrorActionPreference = 'Stop'
$env:PYTHONDONTWRITEBYTECODE = '1'
Set-Location -LiteralPath $PSScriptRoot
$version = & $Python -B tools/release_version.py version
if ($LASTEXITCODE -ne 0) { throw 'Invalid release version' }
if ($TestBuild -and $OutputDirectory) { throw 'Choose TestBuild or OutputDirectory' }
$out = if ($OutputDirectory) {
    [IO.Path]::GetFullPath($OutputDirectory)
} elseif ($TestBuild) {
    Join-Path $PSScriptRoot ('.local-tests/build-' + [guid]::NewGuid().ToString('N'))
} else {
    Join-Path $PSScriptRoot ('releases/v' + $version)
}
$exe = Join-Path $out 'DesktopPet.exe'
if ((Test-Path -LiteralPath $exe) -or (Test-Path -LiteralPath (Join-Path $out "DesktopPet-v$version-Windows-x64.zip"))) { throw 'Archive existing candidate first' }
$work = Join-Path ([IO.Path]::GetTempPath()) ('DesktopPet-build-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $work | Out-Null
Write-Output $work
$files = & $Python -B tools/windows_candidate.py --list-assets
if ($LASTEXITCODE -ne 0) { throw 'Invalid Windows asset manifest' }
$resource = Join-Path $work 'windows-version.txt'
& $Python -B tools/release_version.py windows-resource $resource
if ($LASTEXITCODE -ne 0) { throw 'Failed to generate Windows metadata' }
& $Python -B tools/windows_candidate.py --preflight @files
if ($LASTEXITCODE -ne 0) { throw 'Candidate manifest mismatch' }
$options = @('--noconfirm','--onefile','--noconsole','--name','DesktopPet',
    '--version-file',$resource,
    '--icon',(Join-Path $PSScriptRoot 'assets/hatsune/tray_icon.png'),
    '--workpath', (Join-Path $work 'work'), '--specpath', $work,
    '--distpath', (Join-Path $work 'release'))
foreach ($file in $files) {
    $source = (Resolve-Path -LiteralPath $file).Path
    $options += @('--add-data', ($source + ':' + $file.Substring(0,$file.LastIndexOf('/'))))
}
foreach ($suite in 'tests/test_render.py','tests/test_locales.py','tests/test_providers.py','tests/test_quick_launch.py') {
    & $Python -B $suite
    if ($LASTEXITCODE -ne 0) { throw "Preflight failed: $suite" }
}
& $Python -B -m PyInstaller @options main.py
if ($LASTEXITCODE -ne 0) { throw 'PyInstaller failed' }
New-Item -ItemType Directory -Force -Path $out | Out-Null
[IO.File]::Copy((Join-Path $work 'release\DesktopPet.exe'),$exe)
& $Python -B tools/windows_candidate.py $exe
if ($LASTEXITCODE -ne 0) { throw 'Candidate verification failed' }
