# The drive's helper (A11-799): what Node cannot do on Windows. It listens on 127.0.0.1 only, one JSON object per line each way,
# and runs as the drive does, at limited level, in the interactive session.
#   sendKey    {key}   press and release a key with SendInput (the route guidepup's keys take into NVDA's keyboard hook)
#   nvdaPid            the process id of nvda.exe
#   suspendMain        suspend NVDA's main thread (its first thread) and say what Windows reports for it
#   resumeMain         resume it
#   killNvda           stop nvda.exe
#   restartNvda        start nvda.exe again with the command line it was running with, which replaces the running one
# A thread it suspended is resumed by itself after 20 s, whatever happens to the drive. It is also resumed when the helper ends.
param([int]$Port = 6860, [int]$AutoResumeSeconds = 20)
$ErrorActionPreference = 'Stop'

Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
public static class Native {
  [StructLayout(LayoutKind.Sequential)] public struct KEYBDINPUT { public ushort wVk; public ushort wScan; public uint dwFlags; public uint time; public IntPtr dwExtraInfo; }
  [StructLayout(LayoutKind.Explicit, Size = 40)] public struct INPUT { [FieldOffset(0)] public uint type; [FieldOffset(8)] public KEYBDINPUT ki; }
  [DllImport("user32.dll", SetLastError = true)] public static extern uint SendInput(uint n, INPUT[] inputs, int size);
  [DllImport("kernel32.dll", SetLastError = true)] public static extern IntPtr OpenThread(uint access, bool inherit, uint id);
  [DllImport("kernel32.dll", SetLastError = true)] public static extern uint SuspendThread(IntPtr thread);
  [DllImport("kernel32.dll", SetLastError = true)] public static extern uint ResumeThread(IntPtr thread);
  [DllImport("kernel32.dll")] public static extern bool CloseHandle(IntPtr handle);
}
'@

$vk = @{ tab = 0x09; enter = 0x0D; escape = 0x1B; space = 0x20; pageup = 0x21; pagedown = 0x22; end = 0x23; home = 0x24
         leftarrow = 0x25; uparrow = 0x26; rightarrow = 0x27; downarrow = 0x28; shift = 0x10; control = 0x11; alt = 0x12 }
foreach ($n in 1..12) { $vk["f$n"] = 0x6F + $n }
foreach ($c in [char[]]'abcdefghijklmnopqrstuvwxyz') { $vk["$c"] = [int][char]::ToUpper($c) }
foreach ($c in [char[]]'0123456789') { $vk["$c"] = [int]$c }
$extended = @(0x21, 0x22, 0x23, 0x24, 0x25, 0x26, 0x27, 0x28)

function Send-Vk([int]$code, [bool]$up) {
  $flags = 0
  if ($extended -contains $code) { $flags = $flags -bor 0x1 }
  if ($up) { $flags = $flags -bor 0x2 }
  $input = New-Object 'Native+INPUT'
  $input.type = 1
  $input.ki.wVk = $code
  $input.ki.dwFlags = $flags
  $sent = [Native]::SendInput(1, @($input), [Runtime.InteropServices.Marshal]::SizeOf([type]'Native+INPUT'))
  if ($sent -ne 1) { throw "SendInput sent $sent of 1 (error $([Runtime.InteropServices.Marshal]::GetLastWin32Error()))" }
}

function Send-Key([string]$name) {
  $parts = $name.ToLowerInvariant().Split('+')
  $codes = foreach ($p in $parts) { if (-not $vk.ContainsKey($p)) { throw "unknown key name '$p'" }; $vk[$p] }
  foreach ($c in $codes) { Send-Vk $c $false }
  [array]::Reverse($codes)
  foreach ($c in $codes) { Send-Vk $c $true }
}

function Get-Nvda { $p = Get-Process -Name nvda -ErrorAction SilentlyContinue | Sort-Object StartTime | Select-Object -First 1; if (-not $p) { throw 'nvda.exe is not running' }; $p }

# The command line NVDA was started with, kept for restartNvda. If the helper starts when NVDA is not running there is none.
$nvdaCommand = $null
$running = Get-CimInstance Win32_Process -Filter "Name = 'nvda.exe'" -ErrorAction SilentlyContinue | Select-Object -First 1
if ($running) { $nvdaCommand = $running.CommandLine; $nvdaPath = $running.ExecutablePath }

$suspended = $null  # @{ thread = id; handle = ptr; at = DateTime }

function Resume-Main {
  if ($null -eq $suspended) { return }
  $count = 0
  do { $count = [Native]::ResumeThread($suspended.handle) } while ($count -gt 1 -and $count -ne [uint32]::MaxValue)
  [void][Native]::CloseHandle($suspended.handle)
  $script:suspended = $null
}

function Invoke-Command($message) {
  switch ($message.cmd) {
    'sendKey' { Send-Key $message.key; return @{} }
    'nvdaPid' { return @{ pid = (Get-Nvda).Id } }
    'suspendMain' {
      if ($null -ne $suspended) { throw 'a thread is already suspended' }
      $process = Get-Nvda
      $thread = $process.Threads | Sort-Object StartTime | Select-Object -First 1
      $handle = [Native]::OpenThread(0x2, $false, [uint32]$thread.Id)
      if ($handle -eq [IntPtr]::Zero) { throw "OpenThread failed (error $([Runtime.InteropServices.Marshal]::GetLastWin32Error()))" }
      [void][Native]::SuspendThread($handle)
      $script:suspended = @{ thread = $thread.Id; handle = $handle; at = Get-Date }
      Start-Sleep -Milliseconds 300
      $now = (Get-Process -Id $process.Id).Threads | Where-Object { $_.Id -eq $thread.Id }
      return @{ threadId = $thread.Id; waitReason = "$($now.WaitReason)"; confirmed = ("$($now.WaitReason)" -eq 'Suspended') }
    }
    'resumeMain' { Resume-Main; return @{} }
    'killNvda' { Get-Process -Name nvda -ErrorAction SilentlyContinue | Stop-Process -Force; return @{} }
    'restartNvda' {
      if (-not $nvdaCommand) { throw 'the helper never saw NVDA running: it has no command line to start' }
      Start-Process -FilePath $nvdaPath -ArgumentList ($nvdaCommand.Substring($nvdaCommand.IndexOf('nvda.exe') + 8).Trim('"').Trim()) | Out-Null
      $deadline = (Get-Date).AddSeconds(45)
      while ((Get-Date) -lt $deadline -and -not (Get-Process -Name nvda -ErrorAction SilentlyContinue)) { Start-Sleep -Milliseconds 250 }
      return @{}
    }
    default { throw "unknown command '$($message.cmd)'" }
  }
}

$listener = New-Object System.Net.Sockets.TcpListener([System.Net.IPAddress]::Loopback, $Port)
$listener.Start()
Write-Output "helper listening on 127.0.0.1:$Port"
try {
  while ($true) {
    if ($null -ne $suspended -and ((Get-Date) - $suspended.at).TotalSeconds -ge $AutoResumeSeconds) { Resume-Main }
    if (-not $listener.Pending()) { Start-Sleep -Milliseconds 100; continue }
    $client = $listener.AcceptTcpClient()
    $stream = $client.GetStream()
    $reader = New-Object System.IO.StreamReader($stream)
    $writer = New-Object System.IO.StreamWriter($stream); $writer.AutoFlush = $true
    $stream.ReadTimeout = 100
    while ($client.Connected) {
      if ($null -ne $suspended -and ((Get-Date) - $suspended.at).TotalSeconds -ge $AutoResumeSeconds) { Resume-Main }
      try { $text = $reader.ReadLine() } catch [System.IO.IOException] { continue }
      if ($null -eq $text) { break }
      $message = $text | ConvertFrom-Json
      try { $reply = Invoke-Command $message; $reply.id = $message.id; $reply.ok = $true }
      catch { $reply = @{ id = $message.id; ok = $false; error = "$($_.Exception.Message)" } }
      $writer.WriteLine(($reply | ConvertTo-Json -Compress))
    }
    $client.Close()
  }
} finally {
  Resume-Main
  $listener.Stop()
}
