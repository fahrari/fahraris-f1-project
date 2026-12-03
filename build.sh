#!/bin/bash
# Build F1 Analytics into a macOS .app bundle
set -e

source venv/bin/activate

echo "Building F1 Analytics.app..."

pyinstaller \
  --name "F1 Analytics" \
  --windowed \
  --onedir \
  --clean \
  --add-data "data:data" \
  --hidden-import "PyQt6.QtCore" \
  --hidden-import "PyQt6.QtWidgets" \
  --hidden-import "PyQt6.QtGui" \
  --hidden-import "matplotlib.backends.backend_qtagg" \
  --hidden-import "fastf1" \
  --hidden-import "prefect" \
  --hidden-import "pandera" \
  --hidden-import "duckdb" \
  main.py

echo ""
echo "✅ Done! App is at: dist/F1 Analytics.app"
echo "   Double-click it to launch, or:"
echo "   open 'dist/F1 Analytics.app'"
