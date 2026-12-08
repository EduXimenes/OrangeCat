' Launches only the orange cat, no console window / no taskbar flash.

Set fso = CreateObject("Scripting.FileSystemObject")
scriptDir = fso.GetParentFolderName(WScript.ScriptFullName)

Set shell = CreateObject("WScript.Shell")
cmd = "pythonw.exe """ & scriptDir & "\main.py"" orange"
shell.Run cmd, 0, False
