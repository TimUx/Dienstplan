#!/bin/bash
# Build script for creating standalone executable
# This script uses PyInstaller to bundle the application
#
# Usage:
#   ./build_executable.sh              - Build with empty database (default)
#   ./build_executable.sh --sample-data - Build with sample data included

echo "============================================================"
echo "Dienstplan - Standalone Executable Builder"
echo "============================================================"
echo ""

# Parse command line arguments
INCLUDE_SAMPLE_DATA=0
if [ "$1" = "--sample-data" ] || [ "$1" = "--with-sample-data" ]; then
    INCLUDE_SAMPLE_DATA=1
fi

# Check if Python is installed
if ! command -v python3 &> /dev/null; then
    echo "ERROR: Python 3 is not installed"
    echo "Please install Python 3.11 or higher"
    exit 1
fi

# Check Python version is 3.11 or higher (required by requirements.txt)
if ! python3 -c "import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)"; then
    echo "ERROR: Python 3.11 or higher is required (found: $(python3 --version 2>&1))"
    exit 1
fi

echo "[1/5] Installing dependencies..."
python3 -m pip install --upgrade pip
python3 -m pip install -r requirements.txt
if [ $? -ne 0 ]; then
    echo "ERROR: Failed to install dependencies"
    exit 1
fi

echo ""
echo "[1b/5] Minifying CSS assets..."
python3 minify_css.py
if [ $? -ne 0 ]; then
    echo "WARNING: CSS minification failed, continuing with unminified CSS"
fi

# Determine executable name based on OS
case "$OSTYPE" in
    msys*|win32*|cygwin*|mingw*)
        EXECUTABLE="Dienstplan.exe"
        ;;
    *)
        EXECUTABLE="Dienstplan"
        ;;
esac

echo ""
echo "[2/4] Cleaning previous build..."
rm -rf build dist
rm -rf "$EXECUTABLE" "$EXECUTABLE.exe"

echo ""
echo "[3/4] Building executable with PyInstaller..."
echo "Note: Database will be created dynamically at runtime (no bundled data)"
python3 -m PyInstaller Dienstplan.spec
if [ $? -ne 0 ]; then
    echo "ERROR: PyInstaller build failed"
    exit 1
fi

echo ""
echo "[4/4] Finalizing..."

DIST_FOLDER="dist/$EXECUTABLE"
if [ ! -d "$DIST_FOLDER" ] && [ -d "dist/${EXECUTABLE}_bundle" ]; then
    DIST_FOLDER="dist/${EXECUTABLE}_bundle"
fi

if [ -d "$DIST_FOLDER" ] && [ -f "$DIST_FOLDER/$EXECUTABLE" ]; then
    rm -rf "$EXECUTABLE"
    mv "$DIST_FOLDER" "$EXECUTABLE"
    chmod +x "$EXECUTABLE/$EXECUTABLE"
    echo ""
    echo "============================================================"
    echo "BUILD SUCCESSFUL!"
    echo "============================================================"
    echo ""
    echo "Application folder created: ./$EXECUTABLE/"
    ls -lh "$EXECUTABLE/$EXECUTABLE"
    echo ""
    echo "Database will be created automatically on first run."
    echo "Location: data/dienstplan.db (next to the $EXECUTABLE/ folder)"
    echo ""
    echo "Distribute the entire $EXECUTABLE/ folder."
    echo "No Python installation or dependencies required."
    echo ""
    echo "To test: ./$EXECUTABLE/$EXECUTABLE"
    echo "============================================================"
else
    echo "ERROR: Executable not found in $DIST_FOLDER/"
    exit 1
fi
