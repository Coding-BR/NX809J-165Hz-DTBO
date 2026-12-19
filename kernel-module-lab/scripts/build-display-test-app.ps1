param(
    [Parameter(Mandatory = $true)]
    [string]$BuildDirectory,
    [string]$SdkRoot = $(if ($env:ANDROID_HOME) { $env:ANDROID_HOME } else { Join-Path $env:LOCALAPPDATA 'Android\Sdk' }),
    [string]$BuildToolsVersion = '36.0.0',
    [string]$Platform = 'android-35'
)

$ErrorActionPreference = 'Stop'
if (Test-Path -LiteralPath $BuildDirectory) {
    throw 'Escolha um diretório de compilação novo.'
}
$source = Join-Path (Split-Path -Parent $PSScriptRoot) 'display-test-app'
$tools = Join-Path $SdkRoot "build-tools\$BuildToolsVersion"
$androidJar = Join-Path $SdkRoot "platforms\$Platform\android.jar"
foreach ($file in @($androidJar, (Join-Path $tools 'aapt2.exe'), (Join-Path $tools 'd8.bat'),
                     (Join-Path $tools 'zipalign.exe'), (Join-Path $tools 'apksigner.bat'))) {
    if (-not (Test-Path -LiteralPath $file)) { throw "Ferramenta ausente: $file" }
}
New-Item -ItemType Directory -Path $BuildDirectory | Out-Null
$build = (Resolve-Path -LiteralPath $BuildDirectory).Path
$classes = Join-Path $build 'classes'
$dex = Join-Path $build 'dex'
New-Item -ItemType Directory -Path $classes, $dex | Out-Null
function Assert-DisplayBuildStep {
    if ($LASTEXITCODE -ne 0) { throw "Etapa de compilação falhou: $LASTEXITCODE" }
}
& javac -source 8 -target 8 -classpath $androidJar -d $classes (Join-Path $source 'ModeActivity.java')
Assert-DisplayBuildStep
$classFiles = @(Get-ChildItem -LiteralPath $classes -Recurse -Filter '*.class' | ForEach-Object FullName)
if ($classFiles.Count -eq 0) { throw 'Nenhuma classe compilada.' }
& (Join-Path $tools 'd8.bat') --lib $androidJar --min-api 30 --output $dex @classFiles
Assert-DisplayBuildStep
$unsigned = Join-Path $build 'unsigned.apk'
$aligned = Join-Path $build 'aligned.apk'
$signed = Join-Path $build 'nx809j-display-test.apk'
$keystore = Join-Path $build 'debug.keystore'
& (Join-Path $tools 'aapt2.exe') link -I $androidJar --manifest (Join-Path $source 'AndroidManifest.xml') -o $unsigned
Assert-DisplayBuildStep
& jar uf $unsigned -C $dex classes.dex
Assert-DisplayBuildStep
& (Join-Path $tools 'zipalign.exe') -f 4 $unsigned $aligned
Assert-DisplayBuildStep
& keytool -genkeypair -keystore $keystore -storepass android -keypass android -alias nx809j-display-test -dname 'CN=NX809J Display Test' -keyalg RSA -keysize 2048 -validity 30
Assert-DisplayBuildStep
& (Join-Path $tools 'apksigner.bat') sign --ks $keystore --ks-key-alias nx809j-display-test --ks-pass pass:android --key-pass pass:android --out $signed $aligned
Assert-DisplayBuildStep
& (Join-Path $tools 'apksigner.bat') verify $signed
Assert-DisplayBuildStep
Write-Output $signed
