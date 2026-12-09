#!/usr/bin/env python3
"""
csdnlink.py — tell what kind of CSDN link you have, and clean it up.

CSDN (csdn.net) is several sites behind one name. A link copied from a search result,
a forum post or a README usually carries tracking parameters, is sometimes wrapped in
a redirect (link.csdn.net/?target=...), and says nothing about whether it is an article
you can simply read or a file that needs an account and points.

This script reads any pasted text, finds the CSDN links in it and prints, for each one:
the clean address, what kind of page it is, and what CSDN asks for before you can use it.
It works on the address alone. It never contacts CSDN and it does not download anything.

Usage:
    python csdnlink.py "https://download.csdn.net/download/someone/12345678?spm=1001.2014"
    echo "<pasted text>" | python csdnlink.py
    python csdnlink.py --json < links.txt
"""
import json
import re
import sys
from urllib.parse import parse_qs, unquote, urlsplit

URL_RE = re.compile(r"https?://[^\s\"'<>）】」，。]+", re.I)

NEED_FILE = "a logged-in CSDN account, then points (积分), a paid price (付费) or VIP, depending on the file"
NEED_READ = "nothing for most articles; a paid column (付费专栏) or VIP article (VIP免费) shows only a teaser"
NEED_NONE = "nothing, the page is public"


def unwrap(url: str) -> str:
    """link.csdn.net/?target=<address> is CSDN's "you are leaving" page. Return the real address."""
    parts = urlsplit(url)
    if parts.netloc.lower() == "link.csdn.net":
        target = parse_qs(parts.query).get("target", [""])[0]
        if target:
            return unquote(target)
    return url


def classify(raw: str) -> dict:
    url = unwrap(raw.rstrip(".,;)"))
    parts = urlsplit(url)
    host = parts.netloc.lower()
    path = parts.path.rstrip("/")
    out = {"input": raw, "url": url, "kind": "other", "what": "not a CSDN page", "needs": ""}
    if url != raw.rstrip(".,;)"):
        out["unwrapped"] = True

    if not (host == "csdn.net" or host.endswith(".csdn.net") or host in ("gitcode.com", "gitcode.net")):
        if out.get("unwrapped"):
            out["what"] = "an outside page that CSDN linked to"
            out["needs"] = NEED_NONE
        return out

    def done(kind, what, needs, clean=None):
        out.update(kind=kind, what=what, needs=needs, url=clean or f"https://{host}{path}")
        return out

    m = re.fullmatch(r"/(?:download|detail)/([^/]+)/(\d+)", path)
    if host == "download.csdn.net" and m:
        user, num = m.groups()
        out.update(uploader=user, id=num)
        return done("file", f"file in the download library (resource {num}, uploaded by {user})", NEED_FILE,
                    f"https://download.csdn.net/download/{user}/{num}")

    if host == "wenku.csdn.net":
        m = re.fullmatch(r"/doc/([0-9a-z]+)", path)
        if m:
            out.update(id=m.group(1))
            return done("file", "document in the library (文库), a file like the ones on download.csdn.net", NEED_FILE)
        return done("text", "library page with generated or collected text (answer / column)",
                    "nothing for the visible part; the rest may sit behind login or VIP")

    m = re.fullmatch(r"/([^/]+)/article/details/(\d+)", path)
    if host in ("blog.csdn.net", "m.blog.csdn.net") and m:
        user, num = m.groups()
        out.update(author=user, id=num)
        return done("article", f"blog article {num} by {user}", NEED_READ,
                    f"https://blog.csdn.net/{user}/article/details/{num}")

    m = re.fullmatch(r"/article/details/(\d+)", path)
    if host.endswith(".blog.csdn.net") and m:
        out.update(id=m.group(1))
        return done("article", f"blog article {m.group(1)} on a personal blog address", NEED_READ)

    if host in ("blog.csdn.net", "m.blog.csdn.net") or host.endswith(".blog.csdn.net"):
        return done("blog", "a blog home page or article list", NEED_NONE)

    if host in ("gitcode.com", "gitcode.net", "gitcode.csdn.net"):
        return done("git", "GitCode, CSDN's code hosting (often a mirror of a GitHub project)",
                    "nothing to browse or clone a public repository")

    if host == "ask.csdn.net":
        return done("question", "a question in the Q&A section (问答)", NEED_NONE)
    if host == "bbs.csdn.net":
        return done("forum", "a forum thread", NEED_NONE)
    if host == "edu.csdn.net":
        return done("course", "a course in CSDN Academy (学院)", "an account, and usually a purchase or VIP")
    if host == "download.csdn.net":
        return done("library", "a page of the download library, not a single file", NEED_NONE)

    return done("csdn", "another CSDN page", "")


def find_links(text: str) -> list:
    seen, out = set(), []
    for m in URL_RE.finditer(text):
        info = classify(m.group(0))
        if info["url"] not in seen:
            seen.add(info["url"])
            out.append(info)
    return out


def main() -> int:
    args = [a for a in sys.argv[1:] if a != "--json"]
    text = " ".join(args) if args else sys.stdin.read()
    links = find_links(text)
    if "--json" in sys.argv[1:]:
        print(json.dumps(links, ensure_ascii=False, indent=2))
        return 0 if links else 1
    if not links:
        print("No link found.", file=sys.stderr)
        return 1
    for info in links:
        print(info["url"])
        print(f"  type : {info['what']}")
        if info["needs"]:
            print(f"  needs: {info['needs']}")
        if info.get("unwrapped"):
            print("  note : unwrapped from a link.csdn.net redirect")
    return 0


if __name__ == "__main__":
    sys.exit(main())
