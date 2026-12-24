param([string]$Python = "python")
$ErrorActionPreference='Stop'
Push-Location (Join-Path $PSScriptRoot '..')
try {
    & $Python packaging/icon.py
    if($LASTEXITCODE){ throw 'Icon creation failed' }
    & $Python -m PyInstaller --noconfirm --windowed --onedir --noupx --log-level WARN --name AnimeCutVN --icon packaging/studio.ico --add-data 'src/editor.html;.' --collect-data faster_whisper --collect-binaries ctranslate2 --collect-binaries onnxruntime --copy-metadata faster-whisper --copy-metadata huggingface_hub --hidden-import rapidfuzz.fuzz_cpp --hidden-import tkinter.filedialog --hidden-import tkinter.messagebox --collect-submodules rapidfuzz --exclude-module matplotlib --exclude-module IPython src/studio.py
    if($LASTEXITCODE){throw 'PyInstaller failed'}
} finally { Pop-Location }
