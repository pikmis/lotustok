@echo off
setlocal EnableExtensions DisableDelayedExpansion

if /i "%~1"=="--help" goto :usage
set "CHECK_ONLY="
if /i "%~1"=="--check" (
    set "CHECK_ONLY=1"
    shift
)
if not "%~2"=="" goto :bad_usage

pushd "%~dp0" || exit /b 1
set "INPUT_APK=apk\tiktok-47-2-41.apk"
set "OUTPUT_APK=build\lotustok-phone.apk"
set "WORK_DIR=build\phone-work"
if not defined MARGYT_CACHE if exist "%SystemDrive%\c\pieces\" set "MARGYT_CACHE=%SystemDrive%\c"
if /i "%MARGYT_CACHE%"=="%SystemDrive%\c" set "WORK_DIR=%SystemDrive%\c\phone-work"

if not exist "%INPUT_APK%" (
    echo Base APK not found: "%INPUT_APK%" >&2
    goto :fail
)
python --version >nul 2>&1 || (
    echo Python 3 is required on PATH. >&2
    goto :fail
)
if not exist "%JAVA_HOME%\bin\javac.exe" (
    where javac.exe >nul 2>&1 || (
        echo A JDK is required. Set JAVA_HOME or add the JDK to PATH. >&2
        goto :fail
    )
)
where adb.exe >nul 2>&1 || (
    echo ADB is required on PATH. >&2
    goto :fail
)
set "PHONE=%~1"
if not defined PHONE (
    for /f "delims=" %%S in ('adb get-serialno 2^>nul') do set "PHONE=%%S"
)
if not defined PHONE goto :no_device
adb -s "%PHONE%" get-state >nul 2>&1 || goto :no_device
echo Phone: %PHONE%
if defined CHECK_ONLY goto :done

echo Building "%OUTPUT_APK%"...
python -m margyt "%INPUT_APK%" --work "%WORK_DIR%" -o "%OUTPUT_APK%"
if errorlevel 1 goto :fail

echo Installing on %PHONE%...
adb -s "%PHONE%" install -r "%OUTPUT_APK%"
if errorlevel 1 goto :fail
echo LotusTok installed.

:done
popd
exit /b 0

:no_device
echo Connect and authorize your phone for USB debugging. If several devices are connected, pass its serial. >&2
adb devices -l

:fail
popd
exit /b 1

:bad_usage
echo Too many arguments. >&2
exit /b 1

:usage
echo Usage: build-and-install.bat [--check] [phone-serial]
echo Builds LotusTok and updates the connected phone, keeping app data.
echo --check verifies the local prerequisites and phone connection only.
exit /b 0
