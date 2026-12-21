"""Create a portable, offline example from the homepage markup."""

from pathlib import Path

root = Path(__file__).resolve().parents[1]
web = root / "shortener"
page = (web / "templates/index.html").read_text().split('<div id="auth-overlay"')[0]
page = page.replace(
    '<link rel="stylesheet" href="/static/home.css">',
    "<style>" + (web / "static/home.css").read_text() + "</style>",
)
page = page.replace('href="/"', 'href="#"').replace(
    '<nav id="auth-actions"></nav>',
    '<strong style="background:#cefa81;padding:7px 16px;border-radius:22px">Offline demo</strong>',
)
page = page.replace(
    "Turn a long URL into a shareable link and QR code.",
    "Try a custom alias and see how your link will look.",
)
page = page.replace(
    "Guest (5 links/hour)",
    "Sample links work only on this page. No data leaves your browser.",
)
page = page.replace(
    'id="url"', 'id="url" value="https://example.org/events/annual-design-conference"'
)
page += "<script>" + (root / "scripts/demo.js").read_text() + "</script></body></html>"
(root / "docs/demo/index.html").write_text(page)
