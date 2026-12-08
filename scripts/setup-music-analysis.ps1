param(
    [Parameter(Mandatory=$true)][string]$BeatModelDirectory,
    [string]$Python = 'python'
)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$venv = Join-Path $root 'runtime/music-gpu'
$models = Join-Path $root 'runtime/music-models'
$py = Join-Path $venv 'Scripts/python.exe'
[void](New-Item -ItemType Directory -Path $models -Force)
$files = @{
    'logmel.onnx' = 'F5AFA499F5A42B05EA89A214561170CD4B76F92D67D3227F7C9833E8D79BBB43'
    'beat_this_final0.onnx' = 'A7E2C68B27F9DB6A73416017F784EA8551A01373F4955A98DB018827760C4A14'
}
foreach ($name in $files.Keys) {
    $source = Join-Path $BeatModelDirectory $name
    if ((Get-FileHash -LiteralPath $source).Hash -ne $files[$name]) { throw "Invalid Beat This model: $name" }
    if ([IO.Path]::GetFullPath($source) -ne [IO.Path]::GetFullPath((Join-Path $models $name))) {
        Copy-Item -LiteralPath $source -Destination $models
    }
}
if (-not (Test-Path $py)) {
    & $Python -m venv $venv
    if ($LASTEXITCODE) { throw 'Unable to create music analysis environment.' }
}
& $py -m pip install torch==2.7.1 torchaudio==2.7.1 --index-url https://download.pytorch.org/whl/cu126
if ($LASTEXITCODE) { throw 'CUDA PyTorch installation failed.' }
& $py -m pip install demucs==4.0.1 numpy scipy onnxruntime httpx av
if ($LASTEXITCODE) { throw 'Audio analysis dependencies failed.' }
$filename = '955717e8-8726e21a.th'
$target = Join-Path $models $filename
$hash = '8726E21A993978C7BA086D3872E7608D7D5BFCA646CA4ACA459FFDA844FAA8B4'
if (-not (Test-Path $target) -or (Get-FileHash -LiteralPath $target).Hash -ne $hash) {
    Invoke-WebRequest -UseBasicParsing -Uri "https://dl.fbaipublicfiles.com/demucs/hybrid_transformer/$filename" -OutFile "$target.part"
    if ((Get-FileHash -LiteralPath "$target.part").Hash -ne $hash) { throw 'Invalid Demucs weights.' }
    Move-Item -Force -LiteralPath "$target.part" -Destination $target
}
& $py -c "import torch; from demucs.apply import apply_model; assert torch.cuda.is_available(); print(torch.cuda.get_device_name())"
if ($LASTEXITCODE) { throw 'CUDA or Demucs is unavailable.' }
