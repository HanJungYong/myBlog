"""
Static Blog Generator — GitHub Pages
Usage:
  python main.py build   → generates docs/
  python main.py serve   → local dev server on http://localhost:8000
"""

import sys
import shutil
import re
from pathlib import Path
from datetime import date as Date
from http.server import HTTPServer, SimpleHTTPRequestHandler
import os

import yaml
import markdown as md_module
from jinja2 import Environment, FileSystemLoader
from pygments.formatters import HtmlFormatter


# ── Paths ─────────────────────────────────────────────────────────────────────
ROOT = Path(__file__).parent
CONTENT_DIR = ROOT / "content"
TEMPLATES_DIR = ROOT / "templates"
STATIC_DIR = ROOT / "static"
OUTPUT_DIR = ROOT / "docs"

# ── Site config ───────────────────────────────────────────────────────────────
# Set to "" for root domain (e.g. username.github.io)
# Set to "/reponame" for project pages (e.g. username.github.io/reponame)
BASE_URL = "/myBlog"

# ── Markdown engine ────────────────────────────────────────────────────────────
MD_EXTENSIONS = [
    "meta",
    "tables",
    "fenced_code",
    "codehilite",
    "toc",
    "footnotes",
    "attr_list",
    "pymdownx.superfences",
    "pymdownx.highlight",
    "pymdownx.inlinehilite",
    "pymdownx.tasklist",
    "pymdownx.emoji",
]

MD_EXTENSION_CONFIGS = {
    "pymdownx.highlight": {"anchor_linenums": True, "use_pygments": True},
    "codehilite": {"guess_lang": False},
}


def make_md():
    return md_module.Markdown(
        extensions=MD_EXTENSIONS,
        extension_configs=MD_EXTENSION_CONFIGS,
    )


# ── Front-matter parser ────────────────────────────────────────────────────────

def parse_post(path: Path) -> dict | None:
    """Parse a markdown file; returns None if draft:true."""
    raw = path.read_text(encoding="utf-8")

    front_matter = {}
    content_raw = raw

    if raw.startswith("---"):
        parts = raw.split("---", 2)
        if len(parts) >= 3:
            front_matter = yaml.safe_load(parts[1]) or {}
            content_raw = parts[2]

    if front_matter.get("draft", False):
        return None

    mde = make_md()
    html = mde.convert(content_raw)

    # Derive month and slug from path: content/posts/YYYY-MM/slug.md
    rel = path.relative_to(CONTENT_DIR / "posts")
    month = rel.parts[0]          # e.g. "2026-04"
    slug = path.stem               # filename without extension

    post_date = front_matter.get("date", Date.today())
    if isinstance(post_date, str):
        post_date = Date.fromisoformat(post_date)

    tags = front_matter.get("tags", [])
    if isinstance(tags, str):
        tags = [t.strip() for t in tags.split(",")]

    category = front_matter.get("category", "Uncategorized")

    return {
        "title": front_matter.get("title", slug.replace("-", " ").title()),
        "date": post_date,
        "month": month,
        "slug": slug,
        "category": category,
        "tags": tags,
        "description": front_matter.get("description", ""),
        "content": html,
        "url": f"/blog/{month}/{slug}/",  # path only; prepend base_url in templates
    }


def parse_page(path: Path) -> dict:
    raw = path.read_text(encoding="utf-8")
    front_matter = {}
    content_raw = raw
    if raw.startswith("---"):
        parts = raw.split("---", 2)
        if len(parts) >= 3:
            front_matter = yaml.safe_load(parts[1]) or {}
            content_raw = parts[2]
    mde = make_md()
    html = mde.convert(content_raw)
    return {"title": front_matter.get("title", "Page"), "content": html}


# ── Build ──────────────────────────────────────────────────────────────────────

def build():
    # 1. Load Jinja2 environment
    env = Environment(
        loader=FileSystemLoader(str(TEMPLATES_DIR)),
        autoescape=False,
    )

    # 2. Collect all posts
    posts_dir = CONTENT_DIR / "posts"
    all_posts = []
    if posts_dir.exists():
        for md_path in sorted(posts_dir.rglob("*.md"), reverse=True):
            post = parse_post(md_path)
            if post:
                all_posts.append(post)

    all_posts.sort(key=lambda p: p["date"], reverse=True)

    # 3. Build indexes
    tags_index: dict[str, list] = {}
    cats_index: dict[str, list] = {}
    months_index: dict[str, list] = {}

    for post in all_posts:
        for tag in post["tags"]:
            tags_index.setdefault(tag, []).append(post)
        cats_index.setdefault(post["category"], []).append(post)
        months_index.setdefault(post["month"], []).append(post)

    # 4. Prepare output directory
    if OUTPUT_DIR.exists():
        shutil.rmtree(OUTPUT_DIR)
    OUTPUT_DIR.mkdir(parents=True)
    (OUTPUT_DIR / ".nojekyll").touch()

    # 5. Copy static files
    if STATIC_DIR.exists():
        shutil.copytree(STATIC_DIR, OUTPUT_DIR / "static")
    else:
        (OUTPUT_DIR / "static").mkdir()

    # 6. Generate Pygments CSS
    formatter = HtmlFormatter(style="github-dark")
    pygments_css = formatter.get_style_defs(".codehilite, .highlight")
    (OUTPUT_DIR / "static" / "pygments.css").write_text(pygments_css, encoding="utf-8")

    # ── Shared context ──
    ctx_base = {
        "site_name": "My Blog",
        "base_url": BASE_URL,
        "all_tags": sorted(tags_index.keys()),
        "all_categories": sorted(cats_index.keys()),
        "all_months": sorted(months_index.keys(), reverse=True),
    }

    def render(template_name: str, out_path: Path, **ctx):
        tmpl = env.get_template(template_name)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(tmpl.render(**ctx_base, **ctx), encoding="utf-8")

    # ── Home ──
    render("index.html", OUTPUT_DIR / "index.html", posts=all_posts[:5])

    # ── About ──
    about_path = CONTENT_DIR / "pages" / "about.md"
    if about_path.exists():
        page = parse_page(about_path)
        render("about.html", OUTPUT_DIR / "about" / "index.html", page=page)

    # ── Blog list ──
    render("blog.html", OUTPUT_DIR / "blog" / "index.html",
           posts=all_posts, months_index=months_index)

    # ── Individual posts ──
    post_tmpl = "post.html"
    for i, post in enumerate(all_posts):
        prev_post = all_posts[i + 1] if i + 1 < len(all_posts) else None
        next_post = all_posts[i - 1] if i > 0 else None
        out = OUTPUT_DIR / "blog" / post["month"] / post["slug"] / "index.html"
        render(post_tmpl, out, post=post, prev_post=prev_post, next_post=next_post)

    # ── Monthly archives ──
    for month, mposts in months_index.items():
        render("archive.html", OUTPUT_DIR / "blog" / month / "index.html",
               month=month, posts=mposts)

    # ── Tag pages ──
    for tag, tposts in tags_index.items():
        slug_tag = re.sub(r"[^\w-]", "-", tag.lower())
        render("tag.html", OUTPUT_DIR / "tags" / slug_tag / "index.html",
               tag=tag, posts=tposts)

    # ── Category pages ──
    for cat, cposts in cats_index.items():
        slug_cat = re.sub(r"[^\w-]", "-", cat.lower())
        render("category.html", OUTPUT_DIR / "categories" / slug_cat / "index.html",
               category=cat, posts=cposts)

    total = len(all_posts)
    print(f"✓ Build complete → {OUTPUT_DIR}")
    print(f"  {total} posts · {len(tags_index)} tags · {len(cats_index)} categories")


# ── Dev server ────────────────────────────────────────────────────────────────

def serve(port: int = 8000):
    os.chdir(OUTPUT_DIR)
    server = HTTPServer(("", port), SimpleHTTPRequestHandler)
    print(f"Serving http://localhost:{port}  (Ctrl+C to stop)")
    server.serve_forever()


# ── CLI ───────────────────────────────────────────────────────────────────────

def cli():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "build"
    if cmd == "build":
        build()
    elif cmd == "serve":
        build()
        serve()
    else:
        print(f"Unknown command: {cmd}. Use 'build' or 'serve'.")
        sys.exit(1)


if __name__ == "__main__":
    cli()
