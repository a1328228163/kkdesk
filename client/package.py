import hashlib
import os
import shutil
import sys
from pathlib import Path


source = Path(os.environ['SIGNED_PACKAGE'] or os.environ['BUILD_PACKAGE'])
destination = Path('kk-artifact') / sys.argv[1]
destination.parent.mkdir(exist_ok=True)
shutil.copyfile(source, destination)
shutil.copyfile('LICENCE', destination.parent / 'LICENCE')
with destination.open('rb') as package:
    digest = hashlib.file_digest(package, 'sha256').hexdigest()
destination.with_name(destination.name + '.sha256').write_text(
    f'{digest}  {destination.name}\n', encoding='ascii', newline='\n'
)
