#!/bin/bash

# process_folder.sh: Runs citation_checker.py on all PDFs in a directory.

if [ "$#" -ne 1 ]; then
    echo "Usage: $0 <directory_path>"
    exit 1
fi

DIR_PATH=$1

if [ ! -d "$DIR_PATH" ]; then
    echo "Error: $DIR_PATH is not a directory."
    exit 1
fi

# Find the python executable in the .env virtual environment
PYTHON_BIN="./.env/bin/python"

if [ ! -f "$PYTHON_BIN" ]; then
    echo "Warning: .env virtual environment not found. Using system python."
    PYTHON_BIN="python3"
fi

echo "[*] Processing all PDFs in $DIR_PATH..."

# Loop through all .pdf files in the directory
# Using a glob to avoid issues with spaces in filenames
shopt -s nullglob
for pdf in "$DIR_PATH"/*.pdf; do
    echo "--------------------------------------------------"
    echo "[*] Found: $pdf"
    $PYTHON_BIN citation_checker.py "$pdf"
done

echo "--------------------------------------------------"
echo "[*] All files processed."
