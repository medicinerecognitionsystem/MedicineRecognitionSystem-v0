#!/usr/bin/env bash
# Medicine Recognition System - setup for Linux and macOS
set -euo pipefail

echo "========================================"
echo "Medicine Recognition System - Setup"
echo "========================================"
echo

# Several dependencies (torch, opencv-python, scikit-image) ship no wheels for
# Python 3.13+, so check the interpreter before doing any work.
echo "Checking Python version..."

PYCMD=""
for candidate in python3.12 python3 python; do
    if command -v "$candidate" >/dev/null 2>&1 &&
       "$candidate" -c 'import sys; sys.exit(0 if sys.version_info[:2]==(3,12) else 1)' 2>/dev/null; then
        PYCMD="$candidate"
        break
    fi
done

if [ -z "$PYCMD" ]; then
    echo
    echo "ERROR: This project requires Python 3.12 exactly."
    echo
    if command -v python3 >/dev/null 2>&1; then
        echo "   Default python3 is: $(python3 --version 2>&1)"
    fi
    echo
    echo "   torch, opencv-python and scikit-image publish no wheels for"
    echo "   Python 3.13 or newer, so the install would fail partway through."
    echo
    echo "   Install Python 3.12 and make sure 'python3.12' is on your PATH."
    echo
    exit 1
fi
echo "   $("$PYCMD" --version) - OK"
echo

echo "Creating runtime directories..."
mkdir -p MRS/media MRS/cache MRS/database MRS/model logs
echo "Done!"
echo

echo "Creating virtual environment..."
"$PYCMD" -m venv .venv
# shellcheck disable=SC1091
source .venv/bin/activate
echo "Done!"
echo

echo "Upgrading pip..."
python -m pip install --upgrade pip --quiet
echo "Done!"
echo

echo "Installing required packages..."
echo "This may take a few minutes (torch is a large download)."
pip install -r requirements.txt
echo "Done!"
echo

echo "Applying database migrations..."
python manage.py migrate
echo "Done!"
echo

echo "Loading seed data..."
python manage.py loaddata initial_medicines
echo "Done!"
echo

if [ ! -f MRS/model/craft_mlt_25k.pth ]; then
    echo "WARNING: MRS/model/craft_mlt_25k.pth is missing."
    echo "The .pth weights are tracked with Git LFS - run 'git lfs pull' to fetch them."
    echo
fi

echo "========================================"
echo "Setup completed successfully!"
echo "========================================"
echo
echo "Next steps:"
echo
echo "  1. Activate the virtual environment:"
echo "       source .venv/bin/activate"
echo
echo "  2. Run the development server:"
echo "       DJANGO_DEBUG=1 python manage.py runserver"
echo
echo "     DJANGO_DEBUG=1 is required locally. DEBUG defaults to off so that"
echo "     a deployment setting nothing is not the insecure one; with it off,"
echo "     Django redirects to https:// and wants collectstatic to have run."
echo
echo "  3. Open your browser at: http://localhost:8000"
echo
echo "Optional:"
echo "  python manage.py createsuperuser   (to use /admin/)"
echo "  python manage.py test              (to run the test suite)"
echo
