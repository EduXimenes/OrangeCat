' Launches the desktop cat with no console window / no taskbar flash.
' Double-click this file to start the cat. Double-click again (it will
' just start a second one) -- use the tray icon's "Quit" to stop it.

Set fso = CreateObject("Scripting.FileSystemObject")
scriptDir = fso.GetParentFolderName(WScript.ScriptFullName)

Set shell = CreateObject("WScript.Shell")
cmd = "pythonw.exe """ & scriptDir & "\main.py"""
shell.Run cmd, 0, False
