"""Build a local preview of the Workshop description and upload metadata."""
import html
import re
from pathlib import Path

page = Path(__file__).resolve().parent
text = html.escape((page / 'description.bbcode.txt').read_text(encoding='utf-8'))
text = re.sub(r'\[url=(.*?)\](.*?)\[/url\]', r'<a href="\1">\2</a>', text)
text = re.sub(r'\[h1\](.*?)\[/h1\]', r'<h2>\1</h2>', text)
text = re.sub(r'\[b\](.*?)\[/b\]', r'<strong>\1</strong>', text)
text = text.replace('[list]', '<ul>').replace('[/list]', '</ul>')
text = re.sub(r'\[\*\](.*)', r'<li>\1</li>', text)
document = '''<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Bandits Stealth AI — Workshop preview</title><style>
body{background:#1b2838;color:#d6d7d8;font:16px/1.6 Arial,sans-serif;margin:0}
main{max-width:900px;margin:auto;padding:30px}h1,h2{color:#fff}h1{margin-bottom:18px}
.cover{width:240px;max-width:100%;float:right;margin:0 0 20px 30px}
article{white-space:pre-line}h2{margin:1.3em 0 .2em;border-bottom:1px solid #52606c}
ul{padding-left:23px}li{padding:2px 0}a{color:#74c9ec}@media(max-width:600px){.cover{float:none;margin:0}}
</style><main><h1>Bandits Stealth AI [B42]</h1><img class="cover" src="preview.png" alt="Bandits Stealth AI Workshop cover"><article>'''+text+'''</article></main></html>'''
(page / 'index.html').write_text(document, encoding='utf-8')
