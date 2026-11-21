from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
import re

stage=Path(__file__).parent
study=Path('review/reasoning-study-2026-11-19')
current=study/'bin-reasoning-demo.html'
new=(stage/'bin-reasoning-demo.html').read_bytes()
assert current.read_bytes() in ((stage/'base.html').read_bytes(),new)
assert not re.search(rb'(?i)(?:src|href)\s*=\s*["\'](?:https?://|//)',new)
name='Gemini and Carbon reasoning samples.html'
bundle=study/'gemini-carbon-sample.zip'
zip_tmp=bundle.with_suffix('.new.zip')
with ZipFile(zip_tmp,'w',compression=ZIP_DEFLATED,compresslevel=9) as writer:
    writer.writestr(name,new)
with ZipFile(zip_tmp) as archive:
    assert archive.namelist()==[name] and archive.testzip() is None and archive.read(name)==new
tmp=current.with_suffix('.new.html');tmp.write_bytes(new);tmp.replace(current)
zip_tmp.replace(bundle)
print('Verified shareable HTML and ZIP',current.stat().st_size,bundle.stat().st_size)
