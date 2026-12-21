# Offline Windows PowerShell 5.1. Input: an operator-reviewed, cropped menu PNG.
[CmdletBinding()]
param([Parameter(Mandatory = $true)][string] $MenuPng)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

function Await-Result($Operation, [type] $ResultType) {
    $task = $asTask.MakeGenericMethod($ResultType).Invoke($null, @($Operation))
    if (-not $task.Wait(10000)) { throw 'timeout' }
    return $task.GetAwaiter().GetResult()
}

$file = $stream = $bitmap = $null
$code = 'INVALID_MENU_STRIP'
try {
    if ($MenuPng -notmatch '^[A-Za-z]:\\.+\.png$' -or $MenuPng.Substring(2).Contains(':')) { throw 'path' }
    $file = [IO.File]::OpenRead($MenuPng)
    if ($file.Length -gt 524288) { throw 'size' }
    $header = New-Object byte[] 24
    if ($file.Read($header, 0, 24) -ne 24 -or
        [BitConverter]::ToString($header, 0, 16) -ne '89-50-4E-47-0D-0A-1A-0A-00-00-00-0D-49-48-44-52') { throw 'png' }
    $w = [Net.IPAddress]::NetworkToHostOrder([BitConverter]::ToInt32($header, 16))
    $h = [Net.IPAddress]::NetworkToHostOrder([BitConverter]::ToInt32($header, 20))
    if ($h -lt 12 -or $h -gt 128 -or $w -lt 6 * $h -or $w -gt 4096) { throw 'crop' }
    $file.Position = 0
    $code = 'OCR_UNAVAILABLE'
    Add-Type -AssemblyName System.Runtime.WindowsRuntime
    $null = [Windows.Graphics.Imaging.BitmapDecoder,Windows.Graphics.Imaging,ContentType=WindowsRuntime]
    $null = [Windows.Graphics.Imaging.SoftwareBitmap,Windows.Graphics.Imaging,ContentType=WindowsRuntime]
    $null = [Windows.Media.Ocr.OcrEngine,Windows.Foundation,ContentType=WindowsRuntime]
    $null = [Windows.Media.Ocr.OcrResult,Windows.Foundation,ContentType=WindowsRuntime]
    $language = [Windows.Media.Ocr.OcrEngine]::AvailableRecognizerLanguages |
        Where-Object { $_.LanguageTag -like 'en-*' } | Select-Object -First 1
    if ($null -eq $language) { throw 'language' }
    $engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromLanguage($language)
    if ($null -eq $engine -or $w -gt [Windows.Media.Ocr.OcrEngine]::MaxImageDimension) { throw 'engine' }
    $asTask = [System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
        $_.Name -eq 'AsTask' -and $_.IsGenericMethod -and $_.GetParameters().Count -eq 1 -and
        $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1'
    } | Select-Object -First 1
    $stream = [IO.WindowsRuntimeStreamExtensions]::AsRandomAccessStream($file)
    $code = 'INVALID_MENU_STRIP'
    $decoder = Await-Result ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream)) ([Windows.Graphics.Imaging.BitmapDecoder])
    $bitmap = Await-Result ($decoder.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
    $code = 'OCR_FAILED'
    $result = Await-Result ($engine.RecognizeAsync($bitmap)) ([Windows.Media.Ocr.OcrResult])
    $menus = @(foreach ($name in 'Project','Edit','View','Debug','Tool','General','Help') {
        if ($result.Text -match "\b$name\b") { $name }
    })
    [pscustomobject]@{ ocr = $menus } | ConvertTo-Json -Compress
    if ($menus.Count -eq 0) { exit 5 }
    exit 0
} catch {
    [pscustomobject]@{ status = 'blocked'; code = $code } | ConvertTo-Json -Compress
    exit 6
} finally {
    if ($null -ne $bitmap) { $bitmap.Dispose() }
    if ($null -ne $stream) { $stream.Dispose() }
    if ($null -ne $file) { $file.Dispose() }
}
