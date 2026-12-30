# Folds app/ into one self-contained HTML file: python3 build.py OUT.html
# PDFs and photos need app/reader/ next to it as "reader" (made by reader_src/pack.py)
import re,sys,pathlib
a=pathlib.Path(__file__).parent/'app'
h=(a/'index.html').read_text()
h=re.sub(r'<script src="([^"]+)"></script>',lambda m:'<script>'+re.sub(r'<(?=/?script|!--)',r'\\x3C',(a/m[1]).read_bytes().decode(),flags=re.I)+'</script>',h)
pathlib.Path(sys.argv[1]).write_bytes(h.encode())
