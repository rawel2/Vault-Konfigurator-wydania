@echo off
rem VAULT configurator – English name for napraw_stl.bat (repairs the STL meshes of the library, Windows only).
rem All the logic is in napraw_stl.bat; arguments (folders, --workers, --skip XL …) are passed on.
call "%~dp0napraw_stl.bat" %*
