#!/usr/bin/env python3
"""Verify file integrity, not publisher identity. Never reads wallet directories."""
import hashlib
from pathlib import Path
import sys
root=Path(__file__).resolve().parent.parent
manifest=root/'SHA256SUMS'
errors=[]; count=0
for line in manifest.read_text().splitlines():
    expected, relative=line.split('  ',1)
    path=root/relative
    if Path(relative).is_absolute() or '..' in Path(relative).parts or path.is_symlink() or not path.is_file():
        errors.append(relative); continue
    if hashlib.sha256(path.read_bytes()).hexdigest()!=expected:errors.append(relative)
    count+=1
if errors:
    print('FAILED:',*errors,sep='\n');sys.exit(1)
print(f'Integrity OK: {count} files. This is not a security audit or a publisher signature.')
