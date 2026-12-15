@echo off
rem UQ Parkour Annotator, for the study's admin: double-click this file.
rem
rem It marks this computer as the admin's (one line in local.toml) and then
rem starts the app exactly as run.bat does. The admin reads the videos, checks
rem the data, and makes and shares the clips. Annotators use run.bat only.
rem
rem To make this computer an annotator's again, delete the line
rem     role = "admin"
rem from local.toml.

cd /d "%~dp0"
findstr /b /c:"role = " local.toml >nul 2>&1
if errorlevel 1 (echo role = "admin")>>local.toml
call "%~dp0run.bat"
