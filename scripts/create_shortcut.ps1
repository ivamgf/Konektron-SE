# Konektron SE — cria o atalho na Área de Trabalho (com o ícone do app, sem janela de console).
# Uso:  .\scripts\create_shortcut.ps1
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$pythonw = Join-Path $root ".venv\Scripts\pythonw.exe"

if (-not (Test-Path $pythonw)) {
    Write-Host "Ambiente ainda não instalado. Instalando (só na primeira vez)..." -ForegroundColor Cyan
    Push-Location $root
    python -m venv .venv
    $ErrorActionPreference = "Continue"
    & (Join-Path $root ".venv\Scripts\python.exe") -m pip install --upgrade pip 2>&1 | ForEach-Object { "$_" }
    & (Join-Path $root ".venv\Scripts\python.exe") -m pip install -e ".[dev]" 2>&1 | ForEach-Object { "$_" }
    $ErrorActionPreference = "Stop"
    Pop-Location
}
if (-not (Test-Path (Join-Path $root ".env"))) {
    Copy-Item (Join-Path $root ".env.example") (Join-Path $root ".env")
}

# Funciona também quando a Área de Trabalho está no OneDrive.
$desktop = [Environment]::GetFolderPath("Desktop")
$link = Join-Path $desktop "Konektron SE.lnk"

$shell = New-Object -ComObject WScript.Shell
$shortcut = $shell.CreateShortcut($link)
$shortcut.TargetPath = $pythonw
$shortcut.Arguments = "-m konektron"
$shortcut.WorkingDirectory = $root
$shortcut.IconLocation = (Join-Path $root "src\konektron\assets\konektron.ico") + ",0"
$shortcut.Description = "Konektron SE - software engineering"
$shortcut.WindowStyle = 1
$shortcut.Save()

# Mesmo AppUserModelID que o app usa: ao fixar na barra de tarefas, o atalho e a janela
# aberta ficam no mesmo botão, com o ícone do Konektron SE (e não o do Python).
$appId = "Konektron.KonektronSE.Desktop.1"
try {
    if (-not ("KonektronLink" -as [type])) {
    Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
[ComImport, Guid("886D8EEB-8CF2-4446-8D02-CDBA1DBDCF99"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IPropertyStore {
    void GetCount(out uint count);
    void GetAt(uint index, out PropertyKey key);
    void GetValue(ref PropertyKey key, out PropVariant value);
    void SetValue(ref PropertyKey key, ref PropVariant value);
    void Commit();
}
[StructLayout(LayoutKind.Sequential, Pack = 4)]
public struct PropertyKey { public Guid fmtid; public uint pid; }
[StructLayout(LayoutKind.Explicit)]
public struct PropVariant { [FieldOffset(0)] public ushort vt; [FieldOffset(8)] public IntPtr pointer; }
[ComImport, Guid("0000010b-0000-0000-C000-000000000046"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IPersistFile {
    void GetClassID(out Guid classId);
    [PreserveSig] int IsDirty();
    void Load([MarshalAs(UnmanagedType.LPWStr)] string fileName, uint mode);
    void Save([MarshalAs(UnmanagedType.LPWStr)] string fileName, bool remember);
    void SaveCompleted([MarshalAs(UnmanagedType.LPWStr)] string fileName);
    void GetCurFile([MarshalAs(UnmanagedType.LPWStr)] out string fileName);
}
[ComImport, Guid("00021401-0000-0000-C000-000000000046")]
class CShellLink { }
public static class KonektronLink {
    public static void SetAppId(string path, string appId) {
        object link = new CShellLink();
        IPersistFile file = (IPersistFile)link;
        file.Load(path, 2);
        IPropertyStore store = (IPropertyStore)link;
        PropertyKey key = new PropertyKey();
        key.fmtid = new Guid("9F4C2855-9F79-4B39-A8D0-E1D42DE1D5F3");
        key.pid = 5;
        PropVariant value = new PropVariant();
        value.vt = 31;
        value.pointer = Marshal.StringToCoTaskMemUni(appId);
        try {
            store.SetValue(ref key, ref value);
            store.Commit();
            file.Save(path, true);
        } finally {
            Marshal.FreeCoTaskMem(value.pointer);
        }
    }
}
"@ -ErrorAction Stop
    }
    [KonektronLink]::SetAppId($link, $appId)
} catch {
    Write-Host "Aviso: não foi possível gravar o AppUserModelID no atalho ($($_.Exception.Message))." -ForegroundColor Yellow
}

Write-Host "Atalho criado: $link" -ForegroundColor Green
