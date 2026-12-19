<p align="center"><img src="assets/research-art.svg" alt="" width="195"></p>

# Lin Tao · Research catalogue

**Independent Researcher · Shanghai, China**

Mathematical physics and number theory. My work asks what the mathematics of spectra, correlations and measurements lets us infer, and where those inferences stop.

[Research homepage](https://research.byteslim.com/) · [ORCID](https://orcid.org/0009-0004-1291-515X) · [Google Scholar](https://scholar.google.com/citations?user=rNy0OFUAAAAJ)

## Selected papers

| Area | Paper | Read |
| --- | --- | --- |
| Quantum measurement | Identical Meter-Position Statistics, Different Rare-Event Energetics | [Published preprint](https://www.preprints.org/manuscript/202612.1275/v1) |
| Field theory | Hadamard Extendibility Under Compact Causal Preparation | [Published preprint](https://doi.org/10.20944/preprints202612.1644.v1) |
| Mathematical physics | A mean-energy crossover for double-null stress averages | [Paper](https://hexagonmath.org/2612.04118v1) · [PDF](https://hexagonmath.org/pdf/2612.04118v1) |
| Inverse problems | Recovery and single-pulse ambiguity in time-dependent radial Maxwell scattering | [Paper](https://hexagonmath.org/2612.04167v1) · [PDF](https://hexagonmath.org/pdf/2612.04167v1) · [TeX](paper-tex/P-184.tex) |
| Analysis | Contact order and finite-catalyst return error at trumping boundaries | [Paper](https://hexagonmath.org/2612.04164v1) · [PDF](https://hexagonmath.org/pdf/2612.04164v1) · [TeX](paper-tex/P-160.tex) |
| Algebra and number theory | Shear Representations, Socle Recovery, and a Local Symplectic Torsion Module | [Published preprint](https://www.preprints.org/manuscript/202610.3130/v1) |

The [machine-readable catalogue](data/public-records.json) links the current public paper records. The README is a human-readable portal, not a substitute for a dedicated landing page per paper or a guarantee of Scholar indexing.

## Local preview

This site is static HTML and CSS with an optional search enhancement. Python 3.11+ builds it without installing packages.

```sh
python3 build.py
python3 -m http.server 8000 --directory dist
```

Visit <http://localhost:8000>. To skip remote PDF downloads, set `PAPER_MEDIA_OFFLINE=1` before building. A preview remains navigable even when an upstream PDF is temporarily unavailable.

## Cloudflare deployment

The production site is **[research.byteslim.com](https://research.byteslim.com/)**.

### Workers Builds (current production)

- Production branch: **main**. Build: `python3 build.py`. Deploy: `npx wrangler deploy` (or keep `npx wrangler deploy --assets ./dist`).
- `wrangler.jsonc` names the Worker and points to the static build output. No Worker script is required.
- The production build defaults to `https://research.byteslim.com` on Workers CI's `main` branch only. Set the build variable `SITE_URL` to override it if the production domain changes. Branch previews remain non-indexable.

### Cloudflare Pages (alternative)

1. In Cloudflare, create a Pages project and connect this repository. Pick **main** as the production branch and **None** for the framework preset.
2. Set the build command to `python3 build.py` and the output directory to `dist`.
3. Set **SITE_URL** to your permanent HTTPS origin (for example, your production `pages.dev` hostname or your custom domain, not a deployment-specific preview hostname). Redeploy after adding or changing it. Leave development and preview builds non-indexable.
4. Open the live homepage, one paper page and its PDF. Check the production `/robots.txt` and `/sitemap.xml`. Once the permanent domain is chosen, link to it from the README and ORCID and keep URLs stable.

HTML contains paper links, citation metadata, and author abstracts where available; it does not need JavaScript to be crawlable. Verified same-directory PDFs receive a `citation_pdf_url` when within the size used for the Scholar pilot. An external PDF can still be linked for readers. Scholar independently decides what it will index. See the [official inclusion guidelines](https://scholar.google.com/intl/en/scholar/inclusion.html).

## Maintain the collection

- **Catalogue:** edit one item in `data/public-records.json`. Keep a paper's existing key and path stable, link the exact public version and DOI (if issued), and mark shorter summaries as summaries.
- **Public PDFs:** `data/pdf-manifest.json` pins the size and SHA-256 of mirrored downloads. At build time they are fetched from public URLs and mirrored beside their paper page only if they match the pinned bytes. If a mirror cannot be verified, the page keeps its official record link. Select verified PDFs are bundled in `paper-pdf/` when remote downloads are unreliable. Build output, PDF caches, and release ZIP archives are not tracked. Author copies are identified as such and do not replace the official record link.
- **Public TeX:** `paper-tex/` contains only verified, already-public TeX. Some originals require companion files to reproduce the publication; use the publisher's source or supplement link for those. Code, data and complete submission packages need not be copied here.
- **Checks:** run `python3 -m unittest discover -s tests`. The tests deliberately use offline builds and a fixture PDF to exercise co-location, pinning, crawlability and preview behavior.

The underlying manuscripts and TeX retain the licenses stated on their original public records; making the website source visible does not change those licenses.
