@echo off
echo ========================================
echo Medicine Recognition System - Setup
echo ========================================
echo.

REM ----------------------------------------------------------------
REM Check the Python version FIRST. Several dependencies (torch,
REM opencv-python, scikit-image) ship no wheels for 3.13+, so installing
REM on a newer Python fails halfway through with a confusing pip error.
REM ----------------------------------------------------------------
echo Checking Python version...

set PYCMD=python
py -3.12 --version >nul 2>&1
if %errorlevel% equ 0 set PYCMD=py -3.12

set PYVER=not found
for /f "tokens=2" %%v in ('%PYCMD% --version 2^>^&1') do set PYVER=%%v

%PYCMD% -c "import sys; sys.exit(0 if sys.version_info[:2]==(3,12) else 1)" >nul 2>&1
if %errorlevel% neq 0 goto wrongpython
echo    Python %PYVER% - OK
echo.
goto pythonok

:wrongpython
echo.
echo ERROR: This project requires Python 3.12 exactly.
echo.
echo    You are running: Python %PYVER%
echo.
echo    torch, opencv-python and scikit-image publish no wheels for
echo    Python 3.13 or newer, so the install would fail partway through
echo    with a "No matching distribution found" error.
echo.
echo    Install Python 3.12 from https://www.python.org/downloads/
echo    then run this script again. If 3.12 is already installed
echo    alongside another version, the py -3.12 launcher will find it.
echo.
pause
exit /b 1

:pythonok

REM Create runtime directories (the tracked ones already exist)
echo Creating runtime directories...
mkdir MRS\media 2>nul
mkdir MRS\cache 2>nul
mkdir MRS\database 2>nul
mkdir MRS\model 2>nul
mkdir logs 2>nul
echo Done!
echo.

REM Create virtual environment
echo Creating virtual environment...
%PYCMD% -m venv .venv
if %errorlevel% neq 0 (
    echo ERROR: Failed to create virtual environment!
    echo Please make sure Python 3.12 is installed and added to PATH.
    pause
    exit /b 1
)
echo Done!
echo.

REM Activate virtual environment
echo Activating virtual environment...
call .venv\Scripts\activate.bat
echo Done!
echo.

REM Upgrade pip
echo Upgrading pip...
python -m pip install --upgrade pip
echo Done!
echo.

REM Install requirements
echo Installing required packages...
echo This may take a few minutes (torch is a large download).
pip install -r requirements.txt
if %errorlevel% neq 0 (
    echo ERROR: Failed to install requirements!
    pause
    exit /b 1
)
echo Done!
echo.

REM Apply database migrations
echo Applying database migrations...
python manage.py migrate
if %errorlevel% neq 0 (
    echo ERROR: Migrations failed!
    pause
    exit /b 1
)
echo Done!
echo.

REM Load the seed medicines
echo Loading seed data...
python manage.py loaddata initial_medicines
echo Done!
echo.

REM Warn if the OCR weights are missing
if not exist MRS\model\craft_mlt_25k.pth (
    echo WARNING: MRS\model\craft_mlt_25k.pth is missing.
    echo The .pth weights are tracked with Git LFS - run "git lfs pull" to fetch them.
    echo.
)

echo ========================================
echo Setup completed successfully!
echo ========================================
echo.
echo Next steps:
echo.
echo 1. Activate the virtual environment:
echo    .venv\Scripts\activate
echo.
echo 2. Run the development server:
echo    set DJANGO_DEBUG=1 ^&^& python manage.py runserver
echo.
echo    DJANGO_DEBUG=1 is required locally. DEBUG defaults to off so that a
echo    deployment setting nothing is not the insecure one; with it off,
echo    Django redirects to https:// and wants collectstatic to have run.
echo.
echo 3. Open your browser at: http://localhost:8000
echo.
echo Optional:
echo    python manage.py createsuperuser   (to use /admin/)
echo    python manage.py test              (to run the test suite)
echo.
pause
