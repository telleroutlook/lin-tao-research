from pathlib import Path
import hashlib,json,html,unicodedata,re,os,shutil
from media import mirror
from markdown_pages import render_home, render_paper
from html.parser import HTMLParser
from urllib.parse import urlparse
os.chdir(Path(__file__).resolve().parent)
workers_branch = os.getenv('WORKERS_CI_BRANCH')
build_branch = workers_branch or os.getenv('CF_PAGES_BRANCH')
origin = (os.getenv('SITE_URL') or '').strip().rstrip('/')
if not origin and os.getenv('WORKERS_CI') == '1' and workers_branch == 'main':
 origin = 'https://research.byteslim.com'
if origin:
 u = urlparse(origin)
 if u.scheme != 'https' or not u.netloc or u.path or u.params or u.query or u.fragment or u.username or u.password:
  raise SystemExit('SITE_URL must be a bare HTTPS origin, with no path, query or fragment')
preview = not origin or bool(build_branch and build_branch != 'main')
# Local builds and branch previews render completely but are not indexed.
records=json.loads(Path('data/public-records.json').read_text(encoding='utf-8'))
dist=Path('dist')
if dist.exists(): shutil.rmtree(dist)
dist.mkdir()
shutil.copytree('assets', dist/'assets')
def clean(s):
 class P(HTMLParser):
  def __init__(self):super().__init__();self.data=[]
  def handle_data(self,d):self.data.append(d)
  def handle_starttag(self,tag,attr):
   if tag in {'p','br','div','h1','h2','h3','li','jats:p','jats:title'}:self.data.append('\n')
  def handle_endtag(self,tag):
   if tag in {'p','div','li','jats:p'}:self.data.append('\n')
 p=P();p.feed(html.unescape(s or ''))
 return '\n'.join(' '.join(l.split()) for l in ''.join(p.data).splitlines() if l.strip()).strip()
def esc(s):return html.escape(str(s),quote=True)
def norm(s):return ''.join(x for x in unicodedata.normalize('NFKC',clean(s)).casefold() if x.isalnum())
def category(t):
 t=t.lower()
 if re.search(r'gsp|galois|kummer|minkowski|riemann|zeta|weil|modular|bockstein|quiver|satake|abelian sixfold|symplectic torsion|spectral germ|hecke|cyclotomic|koszul|laguerre|arithmetic|congruence|kloosterman|fre[yj]|lattice|frobenius|entire function|root packet',t):return 'number'
 if re.search(r'quantum|wigner|qudit|ising|operator-gram|thermo|schwarzian',t):return 'quantum'
 if re.search(r'gravit|spacetime|black.hole|lorentz|yang-mills|positivity|dirac|curvature|causal emergence|spectral action',t):return 'physics'
 return 'other'
names={'number':'Number theory & algebra','quantum':'Quantum theory','physics':'Mathematical physics','other':'Analysis & computation'}
source_page=lambda r: r.get('recordUrl') or ('https://zenodo.org/records/'+r['key'] if r['source']=='Zenodo' else 'https://doi.org/'+r['doi'])
g=[]; bytitle={}; bydoi={}; byconcept={}; bylineage={}
for r in records:
 r['title']=clean(r['title'])
 # version_lineage is a local, explicitly verified same-record relationship, not a publisher concept ID.
 dupe=(bydoi.get(r['doi']) if r.get('doi') else None) or (bylineage.get(r['version_lineage']) if r.get('version_lineage') else None) or bytitle.get(norm(r['title'])) or (byconcept.get(r.get('concept')) if r.get('concept') else None)
 if dupe is None:
  dupe=[];g.append(dupe)
 dupe.append(r);bytitle[norm(r['title'])]=dupe
 if r.get('doi'):bydoi[r['doi']]=dupe
 if r.get('concept'):byconcept[r['concept']]=dupe
 if r.get('version_lineage'):bylineage[r['version_lineage']]=dupe
def line_date(v):
 if not v:return ''
 from datetime import date
 try:return date.fromisoformat(v).strftime('%d %b %Y').lstrip('0')
 except:return v
selected_keys={x['key'] for group in g for x in group if not x.get('correction_notice')}
files=mirror(selected_keys)
for group in g:
 first=group[0];first['group']=group.copy();first['topic']=category(first['title'])
 first['slug']=first.get('stable_slug') or (({'Zenodo':'zenodo-','Hexagon':'hexagon-'}.get(first['source'],'preprints-'))+first['key'])
 if not re.fullmatch(r'[a-z0-9][a-z0-9.-]*', first['slug']) or '..' in first['slug']:
  raise ValueError('Invalid paper slug')
 # Keep one canonical page per work and honor the designated record order.
 official=next((x for x in group if x.get('corrected')),None) or next((x for x in group if x['source']=='Preprints.org'),None) or first
 first['official']=official
 first['displaydate']=official['date']
 first['abstract']=clean(official.get('description',''))
 first['correctionNotice']=clean(official.get('correction_notice',''))
 first['abstractLabel']='Abstract' if official.get('description_kind')=='author_abstract' else 'Research summary'
 first['pdfSource']=official
 workslink='/papers/'+first['slug']+'/'
 first['url']=workslink
 root=dist/workslink.strip('/')
 root.mkdir(parents=True,exist_ok=True)
 media=files.get(official['key'])
 if not media and official.get('same_release_mirror'):
  alt=next((x for x in group if x['key']==official['same_release_mirror']),None)
  if not alt or not official.get('doi') or alt.get('doi')!=official['doi']:
   raise ValueError('Mirror does not match published DOI: '+official['key'])
  media=files.get(alt['key'])
  if media: first['pdfSource']=alt
 first['pdf']=''
 first['outerPdf']='' if first['correctionNotice'] else official.get('externalPdf','')
 if media and not first['correctionNotice']:
  name='manuscript.pdf'
  shutil.copyfile(media, root/name)
  first['pdf']=workslink+name
  first['pdfBytes']=media.stat().st_size
 first['tex']=''
 tex=official.get('public_tex','')
 if tex and not first['correctionNotice']:
  if not re.fullmatch(r'[A-Za-z0-9_.-]+\.tex',tex) or '..' in tex:
   raise ValueError('Invalid public TeX filename')
  raw=(Path('paper-tex')/tex).read_bytes()
  if hashlib.sha256(raw).hexdigest()!=official['public_tex_sha256']:
   raise ValueError('Public TeX hash mismatch: '+tex)
  (root/tex).write_bytes(raw)
  first['tex']=workslink+tex
 first['searchids']=' '.join((x['doi'] or x.get('identifier',''))+' '+('zenodo.'+x['key'] if x['source']=='Zenodo' else '') for x in group)
works=sorted((s[0] for s in g),key=lambda w:w['displaydate'],reverse=True)
P=esc
ORCID='https://orcid.org/0009-0004-1291-515X'
SCHOLAR='https://scholar.google.com/citations?user=rNy0OFUAAAAJ'
def name_header():
 return f'<a class="skip" href="#content">Skip to content</a><header class="top"><div class="wrap"><a class="brand" href="/">Lin Tao</a><nav class="nav" aria-label="Main navigation"><a href="/#papers">Papers</a><a href="{ORCID}">ORCID</a><a href="{SCHOLAR}">Google Scholar</a></nav></div></header>'
def foot():
 return '<footer class="foot"><div class="wrap"><span>Lin Tao · Independent Researcher</span><span>Manuscript versions and original DOIs are listed on each paper page.</span></div></footer>'
def page(title,description,path,main,extra=''):
 meta=(prop('robots','noindex, nofollow') if preview else f'<link rel="canonical" href="{P(origin+path)}">')
 meta+=f'<link rel="alternate" type="text/markdown" href="{P(path)}index.md">'
 return f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>{P(title)}</title><meta name="description" content="{P(description)}">{meta}<link rel="stylesheet" href="/assets/site.css"><link rel="icon" href="/assets/favicon.svg" type="image/svg+xml">{extra}</head><body>{name_header()}{main}{foot()}</body></html>'''
def prop(k,v):return f'<meta name="{P(k)}" content="{P(v)}">'
def type_label(w):return 'Preprint' if w['type']=='preprint' or w['source']=='Preprints.org' or any(x['source']=='Preprints.org' for x in w['group']) else 'Research manuscript'
for w in works:
 root=dist/w['url'].strip('/')
 root.mkdir(parents=True,exist_ok=True)
 absblocks=''.join(f'<p>{P(k)}</p>' for k in w['abstract'].split('\n') if k.strip()) or '<p>See the original record for the abstract and manuscript.</p>'
 notice=w['correctionNotice']
 if notice: absblocks=f'<p class="caution">{P(notice)}</p>'
 of=w['official']; doi='https://doi.org/'+of['doi'] if of['doi'] else ''; ref=w.get('pdfSource')
 pdf=w.get('pdf') or w.get('outerPdf','')
 texlink=f'<a class="button" href="{P(w['tex'])}" download>Download TeX</a>' if w.get('tex') else ''
 supp=f'<a class="button" href="{P(of['supplement_url'])}">Publisher source &amp; supporting files</a>' if of.get('supplement_url') and not notice else ''
 dl=f'<a class="button primary" href="{P(pdf)}">Read PDF</a>' if pdf else ''
 doi_cls='button' if pdf else 'button primary'
 av=(f'<a class="{doi_cls}" href="{P(source_page(w))}">Latest published record ({P(w["version"])})</a>' if w.get('corrected') else (f'<a class="{doi_cls}" href="{P(doi)}">Original DOI</a>' if doi else f'<a class="{doi_cls}" href="{P(source_page(of))}">Published record</a>'))
 if notice: av=f'<a class="button secondary" href="{P(source_page(of))}">Historical publisher record</a>'
 source_anchors=[]; seen=set()
 for rec in w['group']:
  pair=(rec['source'],source_page(rec))
  if pair in seen:continue
  label = rec['source'] + (' latest version ' + rec['version'] if rec.get('corrected') else (' previous version' if w.get('corrected') and rec['source']=='Zenodo' else ' record'))
  seen.add(pair)
  identifier=(f'<a href="https://doi.org/{P(rec["doi"])}">{P(rec["doi"])}</a>' if rec.get('doi') else P(rec.get('identifier','')))
  source_anchors.append(f'<li><a href="{P(source_page(rec))}">{P(label)}</a>'+(f' · {identifier}' if identifier else '')+'</li>')
 license_note=('<a href="https://creativecommons.org/publicdomain/zero/1.0/">CC0 1.0</a>' if ref.get('license','').lower()=='cc0-1.0' else '<a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>')
 if w['pdf'] and ref.get('pdf_kind')=='author_manuscript':
  attr=f'<p class="caution">Author-supplied manuscript PDF. See the <a href="{P(source_page(ref))}">official record</a> for the posted version.</p>'
 else:
  attr=f'<p class="caution">Unchanged public PDF from <a href="{P(source_page(ref))}">{P(ref["source"])}</a>, {license_note}.</p>' if w['pdf'] else ''

 webmeta={'@context':'https://schema.org','@type':'ScholarlyArticle','headline':w['title'],'author':{'@type':'Person','name':'Lin Tao','sameAs':[ORCID,SCHOLAR]},'datePublished':w['displaydate'],'identifier':doi or of.get('identifier'),'url':origin+w['url']}
 if w['abstract'] and w['abstractLabel']=='Abstract':webmeta['abstract']=w['abstract']
 if w['pdf']:webmeta['encoding']={'@type':'MediaObject','contentUrl':origin+w['pdf'],'encodingFormat':'application/pdf'}
 extra=prop('citation_title',w['title'])+prop('citation_author','Lin Tao')+prop('citation_date',w['displaydate'].replace('-','/'))+prop('citation_publication_date',w['displaydate'].replace('-','/'))+(prop('citation_doi',of['doi']) if of['doi'] else '')+prop('citation_abstract_html_url',origin+w['url'])
 if not preview and w['pdf'] and w['pdfBytes']<=5_000_000:
  extra+=prop('citation_pdf_url',origin+w['pdf'])
 extra+='<script type="application/ld+json">'+json.dumps(webmeta,ensure_ascii=False).replace('<','\\u003c')+'</script>'
 if preview or notice: extra=''
 source_note=('<p class="caution">Author abstract and related files are available on the original record.</p>' if w['abstractLabel']=='Research summary' and not notice else '')
 body=f'''<main id="content" class="wrap paperpage"><a class="back" href="/#papers">Back to all papers</a><p class="kicker">{P(names[w['topic']])}</p><h1>{P(w['title'])}</h1><p class="byline">Lin Tao</p><p class="meta">Independent Researcher, Shanghai, China · {P(line_date(w['displaydate']))} · {type_label(w)}</p><div class="paper-actions">{dl}{av}{texlink}{supp}</div><section class="abstract" aria-labelledby="abstract-title"><h2 id="abstract-title">{P('Correction pending' if notice else w['abstractLabel'])}</h2>{absblocks}{source_note}</section><section class="records"><h2>Source records</h2><ul>{''.join(source_anchors)}</ul>{attr}</section></main>'''
 (root/'index.html').write_text(page(w['title']+' | Lin Tao',(notice or w['abstract'])[:170].replace('\n',' ') or w['title'],w['url'],body,extra))
 (root/'index.md').write_text(render_paper(w,origin,source_page(of)),encoding='utf-8')
feature_specs=json.loads(Path('data/featured-works.json').read_text(encoding='utf-8'))
if len(feature_specs)!=3 or len({s['slug'] for s in feature_specs})!=3 or len({s['area'] for s in feature_specs})!=3:
 raise ValueError('Select exactly three distinct works in three research areas')
by_slug={w['slug']:w for w in works}
featured=[(s,by_slug[s['slug']]) for s in feature_specs]
features=''.join(f'<article class="feature"><small>{P(s["area"])}</small><h3><a href="{P(x["url"])}">{P(x["title"])}</a></h3><p class="source">{P(s["summary"])}</p></article>' for s,x in featured)
archive=''.join(f'<li class="paper" data-topic="{P(w["topic"])}" data-doi="{P(w["searchids"])}"><span class="meta">{P(line_date(w["displaydate"]))}</span><div><h3 class="paper-title"><a href="{P(w["url"])}">{P(w["title"])}</a></h3><div class="meta"><span class="badge">{P(names[w["topic"]])}</span><span>{P(" · ".join(dict.fromkeys(x["source"] for x in w["group"])))}</span></div></div></li>' for w in works)
tabs='<button type="button" data-topic="all" aria-pressed="true">All topics</button>'+''.join(f'<button type="button" data-topic="{k}" aria-pressed="false">{P(v)}</button>' for k,v in names.items())
main=f'''<main id="content"><section class="hero"><div class="wrap"><div><p class="kicker">Research homepage</p><h1>Lin Tao</h1><p class="subtitle">Independent Researcher · Shanghai, China</p><p class="intro">Mathematical physics and number theory. I study how analytic structure limits what can be inferred from spectra, correlations, and measurements.</p><div class="hero-actions"><a class="button primary" href="#papers">Browse papers</a><a class="button secondary" href="{ORCID}">ORCID profile</a></div></div><img class="hero-art" src="/assets/research-art.svg" width="410" height="350" alt=""></div></section><section class="overview wrap" aria-labelledby="selected"><p class="kicker">Selected works</p><h2 id="selected">Research across fields</h2><p class="overview-text">From quantum measurement and field theory to arithmetic structure. Explore the public manuscript, abstract or summary, and original archive record.</p><div class="feature-grid">{features}</div></section><section class="archive wrap" id="papers" aria-labelledby="catalogue"><div class="archive-head"><div><p class="kicker">Research catalogue</p><h2 id="catalogue">Papers</h2><p>Public works from Zenodo, Preprints.org, and Hexagon. Latest public versions are shown without duplicating the same work.</p></div></div><div id="search-panel" class="search-panel" hidden><label for="paper-query">Search by title, topic, or DOI</label><input id="paper-query" type="search" placeholder="Try spectral, quantum, or a DOI" autocomplete="off"><div id="filters" class="tabs" role="group" aria-label="Filter by research area">{tabs}</div></div><p id="paper-count" class="result-count" role="status">{len(works)} works</p><ul class="paper-list">{archive}</ul><p id="no-results" class="empty" hidden>No papers match. Try a different term or select All topics.</p></section></main><script src="/assets/filter.js" defer></script>'''
(dist/'index.html').write_text(page('Lin Tao | Independent Research','Public papers by Lin Tao in mathematical physics, quantum theory, and number theory, with abstracts and links to original DOIs.','/',main))
(dist/'index.md').write_text(render_home(works,origin,ORCID,SCHOLAR,featured),encoding='utf-8')
if preview:
 (dist/'robots.txt').write_text('User-agent: *\nDisallow: /\n',encoding='utf-8')
 (dist/'_headers').write_text('/*\n  X-Robots-Tag: noindex, nofollow\n',encoding='utf-8')
else:
 (dist/'robots.txt').write_text('User-agent: *\nAllow: /\nSitemap: '+origin+'/sitemap.xml\n',encoding='utf-8')
 (dist/'sitemap.xml').write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'+''.join('<url><loc>'+P(origin+p)+'</loc></url>' for p in ['/']+[w['url'] for w in works])+'</urlset>\n',encoding='utf-8')
print('Records',len(records),'Paper pages',len(works),'Verified PDF mirrors',sum(bool(w['pdf']) for w in works),'TeX downloads',sum(bool(w['tex']) for w in works),'Preview',preview)
