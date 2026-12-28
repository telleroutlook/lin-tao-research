import os
from pathlib import Path
import re
import subprocess
import tempfile
import unittest
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]

class ResearchSite(unittest.TestCase):
    def build(self, extra):
        env = os.environ.copy()
        for key in ("CF_PAGES_BRANCH", "SITE_URL", "WORKERS_CI", "WORKERS_CI_BRANCH"):
            env.pop(key, None)
        env.update(PAPER_MEDIA_OFFLINE="1", **extra)
        return subprocess.run(["python3", "build.py"], check=True, cwd=ROOT,
                              env=env, text=True, capture_output=True)

    def test_preview_and_public(self):
        self.build({"SITE_URL":"https://example.org","CF_PAGES_BRANCH":"draft"})
        dist=ROOT/"dist"
        self.assertIn("Disallow: /", (dist/"robots.txt").read_text())
        self.assertFalse((dist/"sitemap.xml").exists())
        self.assertIn("noindex", (dist/"index.html").read_text())
        self.assertIn("X-Robots-Tag: noindex", (dist/"_headers").read_text())
        self.assertTrue((dist/"index.md").is_file())
        self.build({"SITE_URL":"https://example.org"})
        index=(dist/"index.html").read_text()
        self.assertNotIn("noindex", index)
        import json
        featured=json.loads((ROOT/"data/featured-works.json").read_text())
        cards=re.findall(r'<article class="feature">(.*?)</article>',index)
        self.assertEqual(len(cards),3)
        selected=(dist/"index.md").read_text().split("## Selected works\n",1)[1].split("## Papers\n",1)[0]
        for card, spec in zip(cards,featured):
            path=f"/papers/{spec['slug']}/"
            self.assertIn(f'href="{path}"',card)
            self.assertIn("https://example.org"+path,selected)
        self.assertIn("10.5281/zenodo.25286750",
                      (dist/"papers/zenodo-22763635/index.md").read_text())
        paths=set(re.findall(r'href="(/papers/[0-9a-z.-]+/)"',index))
        self.assertGreater(len(paths),100)
        sitemap=ElementTree.parse(dist/"sitemap.xml")
        loc={x.text for x in sitemap.iter("{http://www.sitemaps.org/schemas/sitemap/0.9}loc")}
        self.assertNotIn("index.md", "\n".join(loc))
        self.assertIn("# Lin Tao", (dist/"index.md").read_text())
        for path in paths:
            url="https://example.org"+path
            self.assertIn(url,loc)
            content=(dist/path.strip("/")/"index.html").read_text()
            self.assertIn(f'rel="canonical" href="{url}"',content)
            self.assertIn(f'rel="alternate" type="text/markdown" href="{path}index.md"',content)
            md=(dist/path.strip("/")/"index.md").read_text()
            self.assertTrue(md.startswith("# "))
            self.assertIn(f"[research page](<{url}>)",md)
            self.assertIn("Lin Tao",md)
            if path == "/papers/hexagon-2612.02295v1/":
                self.assertIn('href="https://hexagonmath.org/2612.02295v2"', content)
                self.assertIn("https://hexagonmath.org/2612.02295v2", md)
                self.assertNotIn("Correction pending", content)
            self.assertIn("Official record",md)
            self.assertIn("## Abstract",md)
            self.assertIn('name="citation_author" content="Lin Tao"',content)
            self.assertRegex(content, r'name="citation_publication_date" content="\d{4}/\d{2}/\d{2}"')
            matches=re.findall(r'name="citation_pdf_url" content="([^"]+)"',content)
            for pdf in matches:
                self.assertEqual(url+"manuscript.pdf",pdf)
                self.assertTrue((dist/path.strip("/")/"manuscript.pdf").read_bytes().startswith(b"%PDF-"))
        example=(dist/"papers/hexagon-2612.04167v1/index.html").read_text()
        self.assertIn("Download TeX", example)
        self.assertIn(">Abstract</h2>", example)
        md=(dist/"papers/hexagon-2612.04167v1/index.md").read_text()
        self.assertIn("[TeX source](<https://example.org/papers/hexagon-2612.04167v1/P-184.tex>)",md)
        self.assertRegex(md, r"\[PDF\]\(<https://(?:hexagonmath\.org/pdf/2612\.04167v1|example\.org/papers/hexagon-2612\.04167v1/manuscript\.pdf)>\)")
        self.assertEqual((dist/"papers/hexagon-2612.04167v1/P-184.tex").read_bytes(),
                         (ROOT/"paper-tex/P-184.tex").read_bytes())

    def test_verified_changed_title_versions_keep_canonical_page(self):
        self.build({"SITE_URL": "https://example.org"})
        root = ROOT / "dist/papers"
        import hashlib, json
        rows = json.loads((ROOT/"data/public-records.json").read_text())
        manifest = json.loads((ROOT/"data/pdf-manifest.json").read_text())
        for latest, old in (("25660878", "25469238"), ("25662933", "25497962")):
            current = next(r for r in rows if r["key"] == latest)
            prior = next(r for r in rows if r["key"] == old)
            self.assertEqual(current["version_lineage"], prior["version_lineage"])
            page = root / ("zenodo-" + old)
            self.assertFalse((root / ("zenodo-" + latest)).exists())
            for filename in ("index.html", "index.md"):
                body = (page / filename).read_text()
                self.assertIn(current["title"], body)
                self.assertIn(latest, body)
                self.assertIn(old, body)
            self.assertEqual(hashlib.sha256((page/"manuscript.pdf").read_bytes()).hexdigest(),
                             manifest[latest]["sha256"])
        # The related but independent circuit-depth result must remain a separate work.
        self.assertTrue((root/"zenodo-25703407/index.html").is_file())

    def test_bundled_manuscript_and_archive_attribution(self):
        self.build({"SITE_URL": "https://example.org"})
        root=ROOT/"dist/papers"
        pre=root/"preprints-202612.1644.v1"
        prov=(pre/"index.html").read_text()
        self.assertIn("Author-supplied manuscript PDF", prov)
        self.assertIn('name="citation_pdf_url"', prov)
        self.assertEqual((pre/"manuscript.pdf").read_bytes(),
                         (ROOT/"paper-pdf/preprints-202612.1644.v1.pdf").read_bytes())
        arc=root/"zenodo-23882305"
        self.assertIn('https://zenodo.org/records/23882305', (arc/"index.html").read_text())
        self.assertEqual((arc/"manuscript.pdf").read_bytes(),
                         (ROOT/"paper-pdf/zenodo-23882305.pdf").read_bytes())

    def test_workers_production_domain_and_preview(self):
        dist=ROOT/"dist"
        self.build({"WORKERS_CI":"1","WORKERS_CI_BRANCH":"main"})
        self.assertIn("https://research.byteslim.com/sitemap.xml", (dist/"robots.txt").read_text())
        self.assertIn('rel="canonical" href="https://research.byteslim.com/"', (dist/"index.html").read_text())
        self.build({"WORKERS_CI":"1","WORKERS_CI_BRANCH":"draft","SITE_URL":"https://research.byteslim.com"})
        self.assertIn("noindex", (dist/"index.html").read_text())
        self.assertIn("X-Robots-Tag: noindex", (dist/"_headers").read_text())
        self.assertTrue((dist/"index.md").is_file())
        self.assertFalse((dist/"sitemap.xml").exists())

    def test_offline_seed_accepts_only_exact_bytes(self):
        import hashlib
        import json
        from unittest.mock import patch
        from media import mirror
        raw=b"%PDF-1.4 fixture\n"
        with tempfile.TemporaryDirectory() as tmp:
            previous=Path.cwd()
            tmp=Path(tmp)
            try:
                os.chdir(tmp)
                (tmp/"data").mkdir()
                (tmp/"seed").mkdir()
                (tmp/"seed/a.pdf").write_bytes(raw)
                (tmp/"seed/b.pdf").write_bytes(raw[:-2]+b"!!")
                pin={"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),"urls":[]}
                (tmp/"data/pdf-manifest.json").write_text(json.dumps({
                    "bad":dict(pin,path="b.pdf"),"good":dict(pin,path="a.pdf")}))
                with patch.dict(os.environ, {"PAPER_MEDIA_OFFLINE":"1","PAPER_MEDIA_SEED":str(tmp/"seed")}):
                    result=mirror({"good","bad"})
                self.assertEqual(result["good"].read_bytes(),raw)
                self.assertIsNone(result["bad"])
            finally:
                os.chdir(previous)

    def test_byte_verifier(self):
        from media import verified
        import hashlib
        data=b"%PDF-fixture"
        spec={"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()}
        self.assertTrue(verified(data,spec))
        self.assertFalse(verified(b"%PDF-invalid",spec))
        self.assertFalse(verified(b"other",spec))

if __name__=="__main__":
    unittest.main()
