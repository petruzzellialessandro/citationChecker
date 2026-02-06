#!/bin/bash

# Usage: ./process_folder.sh <directory_path>

if [ -z "$1" ]; then
    echo "Usage: $0 <directory_path>"
    exit 1
fi

TARGET_DIR="$1"

if [ ! -d "$TARGET_DIR" ]; then
    echo "Error: Directory $TARGET_DIR does not exist."
    exit 1
fi

# Find all PDFs in the directory (non-recursive for safety, or use find for recursive)
PDFS=$(ls "$TARGET_DIR"/*.pdf 2>/dev/null)

if [ -z "$PDFS" ]; then
    echo "No PDF files found in $TARGET_DIR."
    exit 0
fi

echo "[*] Processing all PDFs in $TARGET_DIR..."

for pdf in $PDFS; do
    echo "--------------------------------------------------"
    ./.env/bin/python citation_checker.py "$pdf"
done

echo "--------------------------------------------------"
echo "[*] Done. Check each PDF directory for _verified_citations.json files."
