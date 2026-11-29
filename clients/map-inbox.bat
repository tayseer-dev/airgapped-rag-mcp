@echo off
REM Maps the server drop folder as drive R:. Asks for the Samba user and password one time.
net use R: \\192.168.50.1\inbox /persistent:yes
if %errorlevel%==0 (echo Drive R: is ready. Drop PDFs into it.) else (echo Failed. Check the cable and run: ping 192.168.50.1)
pause
