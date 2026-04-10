param(
    [string]$ExePath = "$PSScriptRoot\dist\BioKiry.exe"
)

if (-not (Test-Path -LiteralPath $ExePath)) {
    Write-Error "EXE not found: $ExePath"
    exit 1
}

$resolvedExe = (Resolve-Path -LiteralPath $ExePath).Path
$base = "HKCU:\Software\Classes\biokiry"

New-Item -Path $base -Force | Out-Null
Set-Item -Path $base -Value "URL:BioKiry Protocol"
New-ItemProperty -Path $base -Name "URL Protocol" -PropertyType String -Value "" -Force | Out-Null

New-Item -Path "$base\DefaultIcon" -Force | Out-Null
Set-Item -Path "$base\DefaultIcon" -Value "`"$resolvedExe`",0"

New-Item -Path "$base\shell\open\command" -Force | Out-Null
Set-Item -Path "$base\shell\open\command" -Value "`"$resolvedExe`" `"%1`""

Write-Host "Protocol registered: biokiry://"
Write-Host "Executable: $resolvedExe"
