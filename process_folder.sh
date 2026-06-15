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

if ! find "$TARGET_DIR" -maxdepth 1 -type f -name "*.pdf" -print -quit | grep -q .; then
    echo "No PDF files found in $TARGET_DIR."
    exit 0
fi

echo "[*] Processing all PDFs in $TARGET_DIR..."

while IFS= read -r -d '' pdf; do
    echo "--------------------------------------------------"
    ./.env/bin/python citation_checker.py "$pdf"
done < <(find "$TARGET_DIR" -maxdepth 1 -type f -name "*.pdf" -print0)

echo "--------------------------------------------------"
echo "[*] Done. Check each PDF directory for _verified_citations.json files."
