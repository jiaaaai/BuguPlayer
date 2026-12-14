"""Package the standalone player with the project's editable TXT library."""
from pathlib import Path
import hashlib
import zipfile
import shutil
import sys
import pefile
from xml.etree import ElementTree

root=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'app'))
from library import METADATA_FILE, read_song_details

library=root/'app'/'source'
scores={p.name:p for p in library.glob('*.txt') if p.is_file() and not p.is_symlink()}
if not scores:
    raise ValueError("No scores in app/source")
metadata=library/METADATA_FILE
if metadata.is_symlink():
    raise ValueError("Unexpected metadata link")
if metadata.is_file():
    if read_song_details(library).keys() - scores.keys():
        raise ValueError("Song details refer to files outside the packaged TXT library")
    scores[METADATA_FILE]=metadata
folder=root/'dist'/'BuguPlayer'
archive=root/'BuguPlayer-1.1.1-Windows-x64.zip'
with pefile.PE(str(folder/'BuguPlayer.exe')) as exe:
    resources=[r for r in exe.DIRECTORY_ENTRY_RESOURCE.entries if r.id==pefile.RESOURCE_TYPE['RT_MANIFEST']]
    manifest=resources[0].directory.entries[0].directory.entries[0].data.struct
    xml=ElementTree.fromstring(exe.get_data(manifest.OffsetToData,manifest.Size))
    level=xml.find('.//{*}requestedExecutionLevel')
    assert level is not None and level.get('level')=='requireAdministrator' and level.get('uiAccess')=='false'
    print('Windows manifest verified',level.attrib)
shutil.copy2(root/'docs'/'使用说明.txt',folder/'README.txt')
shutil.copy2(root/'NOTICE.txt',folder/'NOTICE.txt')
assert {p.name for p in folder.iterdir()}=={'BuguPlayer.exe','_internal','README.txt','NOTICE.txt'},'Build output must be clean'
(folder/'source').mkdir()
for name,path in scores.items():
    shutil.copy2(path,folder/'source'/name)
with zipfile.ZipFile(archive,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=7) as z:
    for p in sorted(folder.rglob('*')):
        if p.is_file():
            z.write(p,p.relative_to(folder.parent).as_posix())
with zipfile.ZipFile(archive) as z:
    assert not z.testzip()
    expected={'BuguPlayer/source/'+name:path for name,path in scores.items()}
    assert {f for f in z.namelist() if '/source/' in f}==set(expected)
    assert all(z.read(f)==path.read_bytes() for f,path in expected.items())
    private = {'preferences.json', 'overlay-layout.json',
               'personal', '.trash', 'startup-error.log', '.playback-modes.json'}
    assert not any(private.intersection(f.lower().split('/')) for f in z.namelist())
    for p in (root/'app'/'ui').glob('*'):
        assert p.read_bytes()==z.read('BuguPlayer/_internal/ui/'+p.name)
    print(len(z.namelist()),archive.stat().st_size)
digest=hashlib.sha256(archive.read_bytes()).hexdigest()
archive.with_suffix('.zip.sha256').write_text(digest+'  '+archive.name+'\n',encoding='ascii')
print(digest)

