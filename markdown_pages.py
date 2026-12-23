"""Render machine-readable siblings from the same data as the paper HTML."""
import re
from urllib.parse import quote


def md_inline(s):
    # Treat externally supplied titles as literal visible text.
    return re.sub(r"([\\`*_{}\[\]<>])", r"\\\1", s)


def md_url(path, origin):
    if not path:
        return ""
    if not path.startswith(("https://", "/")) or path.startswith("//"):
        raise ValueError(f"Unexpected paper asset path: {path!r}")
    if path.startswith("/"):
        path = origin + path
    return quote(path, safe=":/%?&=#@+,-._~!")


def link(label, target, origin):
    return "[" + md_inline(label) + "](<" + md_url(target, origin) + ">)"


def render_paper(work, origin, record_url):
    paper = work["official"]
    title = md_inline(work["title"])
    notice = work.get("correctionNotice")
    out = [
        f"# {title}", "",
        "Lin Tao · Independent Researcher · Shanghai, China",
        "", f"- Published: {work['displaydate']}",
        f"- Canonical page: {link('research page', work['url'], origin)}",
        f"- {'Historical record' if notice else 'Official record'}: {link(paper['source'], record_url, origin)}",
    ]
    if notice:
        out.extend(["", "## Correction pending", "", notice])
        return "\n".join(out) + "\n"
    if paper.get("doi"):
        doi = paper["doi"]
        out.append(f"- DOI: {link(doi, 'https://doi.org/'+doi, origin)}")
    elif paper.get("identifier") or paper.get("key"):
        out.append(f"- Platform ID: {md_inline(paper.get('identifier') or paper['key'])}")
    if paper.get("version"):
        out.append(f"- Version: {md_inline(paper['version'])}")
    if work["pdf"] or work.get("outerPdf"):
        label = "Author manuscript PDF" if work["pdf"] and work["pdfSource"].get("pdf_kind") == "author_manuscript" else "PDF"
        out.append(f"- {link(label, work['pdf'] or work['outerPdf'], origin)}")
    if work.get("tex"):
        out.append(f"- {link('TeX source', work['tex'], origin)}")
    if paper.get("supplement_url"):
        out.append(f"- {link('Official source and supporting files', paper['supplement_url'], origin)}")
    body = work.get("abstract") or "See the official record for the abstract."
    # Existing clean catalogue abstracts are prose; keep their full paragraphs,
    # without imposing prose-wide escapes that would corrupt mathematical notation.
    out += ["", "## " + work["abstractLabel"], "", body]
    return "\n".join(out) + "\n"


def render_home(works, origin, orcid, scholar, featured=()):
    out = ["# Lin Tao", "", "Independent Researcher · Shanghai, China", "",
           "Mathematical physics and number theory.", "",
           link("Research homepage", "/", origin), "",
           link("ORCID", orcid, origin) + " · " + link("Google Scholar", scholar, origin),
           ""]
    if featured:
        out += ["## Selected works", ""]
        for spec, work in featured:
            out.append(f"- {md_inline(spec['area'])}: {link(work['title'], work['url'], origin)}. {md_inline(spec['summary'])}")
        out.append("")
    out += ["## Papers", ""]
    for w in works:
        out.append(f"- {link(w['title'], w['url'], origin)} · {w['displaydate']}")
    return "\n".join(out) + "\n"
