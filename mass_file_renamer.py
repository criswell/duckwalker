#!/usr/bin/env python3

import os
import sys
import re
import argparse
from pathlib import Path


def clean_filename(filename):
    """
    Remove leading numbers and punctuation from filename.

    Examples:
    - "0027 Jing Yu Xin Chuan (Chinese version).nes" -> "Jing Yu Xin Chuan (Chinese version).nes"
    - "05. Turtles (Europe).bin" -> "Turtles (Europe).bin"
    - "03. Borderline (Japan, Europe).sg" -> "Borderline (Japan, Europe).sg"
    - "12. Innsmouth no Yakata (Japan).zip" -> "Innsmouth no Yakata (Japan).zip"
    - "13. Juggler (1992)(Bon Treasure).7z" -> "Juggler (1992)(Bon Treasure).7z"
    """
    # Pattern explanation:
    # ^          - Start of string
    # \d+        - One or more digits
    # [.\s]*     - Zero or more dots or whitespace characters
    # (.*)       - Capture the rest of the filename
    pattern = r'^\d+[.\s]*(.*)'

    match = re.match(pattern, filename)
    if match:
        cleaned = match.group(1).strip()
        # If the cleaned name is empty or just whitespace, keep original
        if cleaned:
            return cleaned

    return filename


def rename_files(directory, dry_run=True, ignore_file=None):
    """
    Rename files in the given directory by removing leading numbers and punctuation.

    Args:
        directory (str): Path to directory containing files to rename
        dry_run (bool): If True, only show what would be renamed without actually doing it
    """
    directory_path = Path(directory)

    # Load ignore list from file if provided
    ignore_files = set()
    if ignore_file:
        ignore_file_path = Path(ignore_file)
        if not ignore_file_path.exists():
            print(f"Error: Ignore file '{ignore_file}' does not exist.")
            return False
        try:
            with ignore_file_path.open('r', encoding='utf-8') as f:
                ignore_files = {line.strip() for line in f if line.strip()}
        except Exception as e:
            print(f"Error reading ignore file: {e}")
            return False

    if not directory_path.exists():
        print(f"Error: Directory '{directory}' does not exist.")
        return False

    if not directory_path.is_dir():
        print(f"Error: '{directory}' is not a directory.")
        return False

    files_to_rename = []

    # Find all files that need renaming
    for file_path in directory_path.iterdir():
        if file_path.is_file() and file_path.name not in ignore_files:
            original_name = file_path.name
            new_name = clean_filename(original_name)

            if new_name != original_name:
                new_path = file_path.parent / new_name
                files_to_rename.append(
                    (file_path, new_path, original_name, new_name)
                )

    if not files_to_rename:
        print("No files found that need renaming.")
        return True

    print(f"Found {len(files_to_rename)} files to rename:")
    print("-" * 80)

    # Check for potential conflicts
    conflicts = []
    for i, (old_path, new_path, old_name, new_name) in enumerate(
        files_to_rename
    ):
        if new_path.exists() and new_path != old_path:
            conflicts.append((old_name, new_name))

        # Also check if multiple files would rename to the same name
        for j, (_, other_new_path, _, other_new_name) in enumerate(
            files_to_rename[i + 1 :], i + 1
        ):
            if new_path == other_new_path:
                conflicts.append((old_name, new_name))

    # Display what will be renamed
    for old_path, new_path, old_name, new_name in files_to_rename:
        status = ""
        if new_path.exists() and new_path != old_path:
            status = " [CONFLICT: Target exists]"
        elif any(new_name == conflict[1] for conflict in conflicts):
            status = " [CONFLICT: Duplicate target]"

        print(f"'{old_name}' -> '{new_name}'{status}")

    if conflicts:
        print(f"\nWarning: {len(conflicts)} potential conflicts detected!")
        print("Please resolve conflicts before proceeding.")
        for i in conflicts:
            print(f"Conflict: '{i[0]}' -> '{i[1]}'")
        return False

    if dry_run:
        print(
            f"\nDry run complete. Use --execute to actually rename the files."
        )
        return True

    # Actually rename the files
    print(f"\nRenaming {len(files_to_rename)} files...")
    success_count = 0

    for old_path, new_path, old_name, new_name in files_to_rename:
        try:
            old_path.rename(new_path)
            print(f"✓ Renamed: '{old_name}' -> '{new_name}'")
            success_count += 1
        except Exception as e:
            print(f"✗ Failed to rename '{old_name}': {e}")

    print(
        f"\nCompleted: {success_count}/{len(files_to_rename)} files renamed successfully."
    )
    return success_count == len(files_to_rename)


def main():
    parser = argparse.ArgumentParser(
        description="Remove leading numbers and punctuation from filenames",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s /path/to/files                    # Dry run (preview only)
  %(prog)s /path/to/files --execute          # Actually rename files
  %(prog)s .                                 # Process current directory (dry run)
  %(prog)s . --execute                       # Process current directory (execute)
  %(prog)s /path/to/files --ignore=file.txt  # Optional file containing files to ignore
        """,
    )

    parser.add_argument(
        'directory', help='Directory containing files to rename'
    )
    parser.add_argument(
        '--execute',
        '-e',
        action='store_true',
        help='Actually rename files (default is dry run)',
    )
    parser.add_argument(
        '--ignore',
        '-i',
        type=str,
        help='Optional file containing files to ignore (one per line)',
    )

    args = parser.parse_args()

    success = rename_files(
        args.directory,
        dry_run=not args.execute,
        ignore_file=args.ignore if args.ignore else None,
    )
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
