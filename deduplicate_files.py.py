#!/usr/bin/env python3
"""
File Deduplication Script

Finds and removes duplicate files that have the same name but different extensions.
Prioritizes certain file formats over others when deciding which to keep.
"""

import os
import sys
import argparse
from pathlib import Path
from collections import defaultdict
import hashlib

# Priority order for file extensions (lower index = higher priority to keep)
# You can modify this list based on your preferences
EXTENSION_PRIORITY = [
    '.zip',     # Keep zip files over 7z
    '.7z',      # Keep 7z over other compressed formats
    '.tar.gz',  # Keep tar.gz over other archives
    '.tar.bz2', # Keep tar.bz2 over other archives
    '.rar',     # Keep rar over other formats
    '.gz',      # Keep gz over other formats
    '.bz2',     # Keep bz2 over other formats
    '.xz',      # Keep xz over other formats
    # Add more extensions as needed
]

def load_ignore_list(ignore_file):
    """Load list of files/paths to ignore from ignore file."""
    ignore_set = set()
    if ignore_file and os.path.exists(ignore_file):
        try:
            with open(ignore_file, 'r') as f:
                for line in f:
                    line = line.strip()
                    if line and not line.startswith('#'):
                        # Convert to absolute path for consistent comparison
                        ignore_set.add(os.path.abspath(line))
        except Exception as e:
            print(f"Warning: Could not read ignore file {ignore_file}: {e}")
    return ignore_set

def get_file_hash(filepath, chunk_size=8192):
    """Calculate MD5 hash of file content to verify they're truly identical."""
    hash_md5 = hashlib.md5()
    try:
        with open(filepath, "rb") as f:
            for chunk in iter(lambda: f.read(chunk_size), b""):
                hash_md5.update(chunk)
        return hash_md5.hexdigest()
    except Exception as e:
        print(f"Warning: Could not hash file {filepath}: {e}")
        return None

def get_extension_priority(extension):
    """Get priority for an extension (lower number = higher priority)."""
    try:
        return EXTENSION_PRIORITY.index(extension.lower())
    except ValueError:
        # Unknown extensions get lowest priority
        return len(EXTENSION_PRIORITY)

def find_duplicate_groups(root_path, ignore_set):
    """Find groups of files with same name but different extensions."""
    # Dictionary to group files by their base name (without extension)
    file_groups = defaultdict(list)
    
    print(f"Scanning directory: {root_path}")
    
    for root, dirs, files in os.walk(root_path):
        for filename in files:
            filepath = os.path.join(root, filename)
            abs_filepath = os.path.abspath(filepath)
            
            # Skip if file is in ignore list
            if abs_filepath in ignore_set:
                continue
                
            # Get base name without extension
            base_name = os.path.splitext(filename)[0]
            extension = os.path.splitext(filename)[1]
            
            # Only consider files with extensions
            if extension:
                # Group by directory + base name to avoid cross-directory matches
                group_key = (root, base_name)
                file_groups[group_key].append({
                    'path': abs_filepath,
                    'filename': filename,
                    'extension': extension,
                    'size': os.path.getsize(abs_filepath)
                })
    
    # Filter to only groups with multiple files (potential duplicates)
    duplicate_groups = {k: v for k, v in file_groups.items() if len(v) > 1}
    
    return duplicate_groups

def choose_file_to_keep(file_group):
    """Choose which file to keep based on extension priority and file size."""
    # Sort by extension priority first, then by file size (larger files first)
    sorted_files = sorted(file_group, key=lambda x: (
        get_extension_priority(x['extension']),
        -x['size']  # Negative for descending order
    ))
    
    return sorted_files[0]  # Return the highest priority file

def verify_files_identical(files):
    """Verify that files with same name actually have identical content."""
    if len(files) < 2:
        return True
    
    # Get hash of first file
    first_hash = get_file_hash(files[0]['path'])
    if first_hash is None:
        return False
    
    # Compare with all other files
    for file_info in files[1:]:
        file_hash = get_file_hash(file_info['path'])
        if file_hash != first_hash:
            return False
    
    return True

def process_duplicates(duplicate_groups, dry_run=True, verify_content=False):
    """Process duplicate groups and remove unwanted files."""
    total_groups = len(duplicate_groups)
    files_to_remove = []
    space_saved = 0
    
    print(f"\nFound {total_groups} groups with potential duplicates")
    
    for i, ((directory, base_name), file_group) in enumerate(duplicate_groups.items(), 1):
        print(f"\n[{i}/{total_groups}] Processing group: {base_name} in {directory}")
        
        # Show all files in group
        for file_info in file_group:
            size_mb = file_info['size'] / (1024 * 1024)
            print(f"  - {file_info['filename']} ({size_mb:.2f} MB)")
        
        # Verify files are actually identical if requested
        if verify_content:
            print("  Verifying file contents...")
            if not verify_files_identical(file_group):
                print("  ⚠️  Files have different content - skipping this group")
                continue
        
        # Choose file to keep
        file_to_keep = choose_file_to_keep(file_group)
        files_to_delete = [f for f in file_group if f['path'] != file_to_keep['path']]
        
        print(f"  ✅ Keeping: {file_to_keep['filename']}")
        
        for file_info in files_to_delete:
            print(f"  🗑️  {'Would remove' if dry_run else 'Removing'}: {file_info['filename']}")
            files_to_remove.append(file_info)
            space_saved += file_info['size']
            
            if not dry_run:
                try:
                    os.remove(file_info['path'])
                    print(f"     ✅ Deleted: {file_info['path']}")
                except Exception as e:
                    print(f"     ❌ Error deleting {file_info['path']}: {e}")
    
    # Summary
    space_saved_mb = space_saved / (1024 * 1024)
    print(f"\n{'=== DRY RUN SUMMARY ===' if dry_run else '=== SUMMARY ==='}")
    print(f"Files {'that would be' if dry_run else ''} removed: {len(files_to_remove)}")
    print(f"Space {'that would be' if dry_run else ''} saved: {space_saved_mb:.2f} MB")
    
    if dry_run and files_to_remove:
        print(f"\nTo actually perform the deletion, run without --dry-run")

def main():
    parser = argparse.ArgumentParser(
        description="Find and remove duplicate files with same name but different extensions",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s /path/to/directory --dry-run
  %(prog)s /path/to/directory --ignore-file ignore.txt
  %(prog)s /path/to/directory --verify-content
  
The ignore file should contain one file path per line (absolute or relative).
Lines starting with # are treated as comments.
        """
    )
    
    parser.add_argument('directory', help='Root directory to scan for duplicates')
    parser.add_argument('--dry-run', action='store_true', 
                       help='Show what would be done without actually deleting files')
    parser.add_argument('--ignore-file', help='File containing paths to ignore')
    parser.add_argument('--verify-content', action='store_true',
                       help='Verify files have identical content before considering them duplicates')
    
    args = parser.parse_args()
    
    # Validate directory
    if not os.path.isdir(args.directory):
        print(f"Error: {args.directory} is not a valid directory")
        sys.exit(1)
    
    # Load ignore list
    ignore_set = load_ignore_list(args.ignore_file)
    if ignore_set:
        print(f"Loaded {len(ignore_set)} paths from ignore file")
    
    # Find duplicates
    duplicate_groups = find_duplicate_groups(args.directory, ignore_set)
    
    if not duplicate_groups:
        print("No duplicate files found!")
        return
    
    # Process duplicates
    process_duplicates(duplicate_groups, args.dry_run, args.verify_content)

if __name__ == "__main__":
    main()