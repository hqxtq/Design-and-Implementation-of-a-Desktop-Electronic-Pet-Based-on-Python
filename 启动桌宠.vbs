' DeskPet 一键启动：pythonw 后台运行，不出现命令窗口
Option Explicit
Dim fso, sh, base, py, q, cmd
Set fso = CreateObject("Scripting.FileSystemObject")
Set sh = CreateObject("WScript.Shell")
base = fso.GetParentFolderName(WScript.ScriptFullName)
py = base & "\.venv\Scripts\pythonw.exe"
q = Chr(34)
sh.CurrentDirectory = base
If fso.FileExists(py) Then
    cmd = q & py & q & " " & q & base & "\main.py" & q
Else
    cmd = q & base & "\run.bat" & q
End If
sh.Run cmd, 0, False
