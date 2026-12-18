param([string]$Python = 'py', [switch]$TestBuild)
$ErrorActionPreference = 'Stop'
$env:PYTHONDONTWRITEBYTECODE = '1'
$out = if ($TestBuild) {
    Join-Path $PSScriptRoot ('.local-tests/build-' + [guid]::NewGuid().ToString('N'))
} else {
    Join-Path $PSScriptRoot 'releases\v1.1.1'
}
$exe = Join-Path $out 'DesktopPet.exe'
if (Test-Path -LiteralPath $exe) { throw 'Archive existing candidate first' }
Set-Location -LiteralPath $PSScriptRoot
$work = Join-Path ([IO.Path]::GetTempPath()) ('DesktopPet-build-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $work | Out-Null
Write-Output $work
$files = foreach ($role in 'hatsune','hutao') {
    foreach ($name in 'meta.json','dialogues.json','dialogues.en_US.json','tray_icon.png','sounds/drop.wav') {
        "assets/$role/$name"
    }
    $skins = @('default')
    if ($role -eq 'hatsune') {
        $skins += 'pajamas'
        'assets/hatsune/idle.gif'
        'assets/hatsune/click.gif'
        'assets/hatsune/sounds/click.wav'
    } else {
        'assets/hutao/sounds/click_1.wav'
        'assets/hutao/sounds/click_2.wav'
    }
    foreach ($skin in $skins) {
        $base = "assets/$role/skins/$skin"
        "$base/meta.json"
        "$base/character.png"
        foreach ($pose in 'hover','drag','sleep','sweat','walk','walk_2') {
            "$base/actions/$pose.png"
        }
    }
}
$files += 'assets/locales/zh_CN.json','assets/locales/en_US.json'
& $Python -B tools/windows_candidate.py --preflight @files
if ($LASTEXITCODE -ne 0) { throw 'Candidate manifest mismatch' }
$options = @('--noconfirm','--onefile','--noconsole','--name','DesktopPet',
    '--version-file',(Join-Path $PSScriptRoot 'tools/windows-version.txt'),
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
