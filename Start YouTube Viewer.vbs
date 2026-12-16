' Double-click to launch the viewer as a standalone app window.
' pythonw resolves from PATH, so no console window appears.
Option Explicit
Dim shell, here
Set shell = CreateObject("WScript.Shell")
here = CreateObject("Scripting.FileSystemObject").GetParentFolderName(WScript.ScriptFullName)
shell.CurrentDirectory = here
shell.Run "pythonw.exe """ & here & "\app-launcher.pyw""", 0, False
