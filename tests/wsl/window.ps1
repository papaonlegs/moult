# The question for the code, in a console window of Windows: a wrong code changes
# nothing, the right one makes the rule the user's own. The keys go to the window as
# a keyboard's do. Made-up notes only, on a machine that is thrown away.
#
#   powershell -File tests/wsl/window.ps1 -Distro Ubuntu-24.04 -User tester -Moult /home/tester/bin/moult
#
# This is the classic console window (conhost), not the app Windows Terminal.
param([string]$Distro, [string]$User, [string]$Moult)
$ErrorActionPreference = 'Stop'
$env:WSL_UTF8 = '1'
$store = "/home/$User/window"

Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
using System.Text;
public static class Window {
    [StructLayout(LayoutKind.Sequential)] public struct Coord { public short X, Y; }
    [StructLayout(LayoutKind.Sequential)] struct Info { public Coord Size, Cursor; public ushort Attributes; public short Left, Top, Right, Bottom; public Coord Most; }
    [StructLayout(LayoutKind.Explicit, Size = 20)] struct Key {
        [FieldOffset(0)] public ushort Type; [FieldOffset(4)] public int Down; [FieldOffset(8)] public ushort Repeat;
        [FieldOffset(10)] public ushort Code; [FieldOffset(12)] public ushort Scan; [FieldOffset(14)] public ushort Letter; [FieldOffset(16)] public uint Held; }
    [DllImport("kernel32", SetLastError = true)] static extern bool FreeConsole();
    [DllImport("kernel32", SetLastError = true)] static extern bool AttachConsole(uint pid);
    [DllImport("kernel32", SetLastError = true)] static extern bool CloseHandle(IntPtr h);
    [DllImport("kernel32", SetLastError = true, CharSet = CharSet.Unicode)] static extern IntPtr CreateFileW(string name, uint access, uint share, IntPtr sec, uint how, uint flags, IntPtr t);
    [DllImport("kernel32", SetLastError = true)] static extern bool GetConsoleScreenBufferInfo(IntPtr h, out Info info);
    [DllImport("kernel32", SetLastError = true, CharSet = CharSet.Unicode)] static extern bool ReadConsoleOutputCharacterW(IntPtr h, StringBuilder text, uint length, Coord from, out uint read);
    [DllImport("kernel32", SetLastError = true)] static extern bool WriteConsoleInputW(IntPtr h, Key[] keys, uint length, out uint written);
    static IntPtr Open(string name) {
        IntPtr h = CreateFileW(name, 0xC0000000, 3, IntPtr.Zero, 3, 0, IntPtr.Zero);
        if (h == new IntPtr(-1)) throw new Exception(name + ": error " + Marshal.GetLastWin32Error());
        return h;
    }
    public static bool Attach(int pid) { FreeConsole(); return AttachConsole((uint)pid); }
    public static void Leave() { FreeConsole(); }
    public static string Screen() {
        IntPtr h = Open("CONOUT$");
        try {
            Info info; if (!GetConsoleScreenBufferInfo(h, out info)) throw new Exception("no screen: error " + Marshal.GetLastWin32Error());
            var all = new StringBuilder();
            for (short y = 0; y <= info.Cursor.Y; y++) {
                var line = new StringBuilder(info.Size.X + 1); uint read; Coord from; from.X = 0; from.Y = y;
                ReadConsoleOutputCharacterW(h, line, (uint)info.Size.X, from, out read);
                all.AppendLine(line.ToString(0, Math.Min(line.Length, (int)read)).TrimEnd());
            }
            return all.ToString();
        } finally { CloseHandle(h); }
    }
    public static void Type(string text) {
        IntPtr h = Open("CONIN$");
        try {
            foreach (char c in text) {
                var keys = new Key[2];
                for (int i = 0; i < 2; i++) { keys[i].Type = 1; keys[i].Down = 1 - i; keys[i].Repeat = 1; keys[i].Letter = c; keys[i].Code = c == '\r' ? (ushort)13 : (ushort)c; }
                uint written; if (!WriteConsoleInputW(h, keys, 2, out written) || written != 2) throw new Exception("keys: error " + Marshal.GetLastWin32Error());
            }
        } finally { CloseHandle(h); }
    }
}
'@

function In-Linux([string[]]$Command) {
    # What a program there writes to its error output is no error of this script.
    $ErrorActionPreference = 'Continue'
    $said = $null | & wsl.exe -d $Distro -u $User -- env "MOULT_DIR=$store" $Moult @Command 2>&1 | Out-String
    return $said
}
$script:failed = 0
function Check([string]$Label, [bool]$Fits, [string]$Said) {
    if ($Fits) { Write-Host "ok   $Label" } else { Write-Host "FAIL $Label"; Write-Host $Said; $script:failed++ }
}
# Opens a window with the question and types an answer; gives back what the window showed.
function Answer([string]$How) {
    $window = Start-Process wsl.exe -PassThru -ArgumentList "-d $Distro -u $User -- env MOULT_DIR=$store $Moult confirm 1"
    $shown = ''
    try {
        for ($n = 0; $n -lt 100 -and -not $window.HasExited; $n++) {
            Start-Sleep -Milliseconds 200
            if (-not [Window]::Attach($window.Id)) { continue }
            $shown = [Window]::Screen()
            if ($shown -match 'Type (\d+) to agree:') {
                $code = $Matches[1]
                if ($How -eq 'right') { [Window]::Type("$code`r") } else {
                    # The code itself with another last digit: never right by chance.
                    $last = ([int]::Parse($code.Substring($code.Length - 1)) + 1) % 10
                    [Window]::Type($code.Substring(0, $code.Length - 1) + "$last`r")
                }
                break
            }
            [Window]::Leave()
        }
        if (-not $window.WaitForExit(20000)) { $shown += "`n(the window didn't close)" }
    } finally {
        [Window]::Leave()
        if (-not $window.HasExited) { $window.Kill() }
    }
    return $shown
}

$null = In-Linux @('init')
$null = In-Linux @('rule', 'Never-move-the-kettle')
$said = In-Linux @('get', '1')
Check 'without a window the rule is only reported' ($said -match '#1 rule reported ') $said
$shown = Answer 'wrong'
Check 'the window shows the text and asks for the code' ($shown -match 'Never-move-the-kettle' -and $shown -match 'Type \d+ to agree:') $shown
$said = In-Linux @('get', '1')
Check 'a wrong code changes nothing' ($said -match '#1 rule reported ' -and $said -notmatch 'replaced by') $said
$shown = Answer 'right'
$said = In-Linux @('get', '2')
Check "the right code makes the rule the user's own" ($said -match '#2 rule user ' -and $said -match 'Never-move-the-kettle') "$shown`n$said"
if ($script:failed) { Write-Host "$($script:failed) failed"; exit 1 } else { Write-Host 'PASS' }
