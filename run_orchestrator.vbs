Set objShell = CreateObject("WScript.Shell")
objShell.Run """" & WScript.Arguments(0) & """" & " " & """" & WScript.Arguments(1) & """", 0, False
