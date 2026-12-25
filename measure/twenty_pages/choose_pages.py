"""The twenty pages of A11-966, by the rule of docs/twenty-pages.md.

    python3 -I measure/twenty_pages/choose_pages.py --pool frozen-pages.json --scan scan.json --serve serve.json --out FILE

--pool is the frozen pages of the primary round (port and `category`), --scan what scan_pages.mjs read of them, --serve the
shared page server's own file, for each page's `served` hash. --out holds no address and no page text.
"""

import argparse
import hashlib
import json
from urllib.parse import urlsplit

LEFT_OUT = (18117, 18135, 18174, 18182)
KINDS = ("gov", "education", "commerce", "news", "app-like")
PAGES, BROKEN, MOVING, RESERVES = 20, 5, 5, 3
BOXES_FIRST = ("a11y-worker-10", "a11y-worker-11", "a11y-worker-12", "a11y-worker-13")
BOXES_LATER = ("a11y-worker-6", "a11y-worker-7", "a11y-worker-8", "a11y-worker-9")


def order_key(port):
    return hashlib.sha256(("A11-966 %d" % port).encode()).hexdigest()


def broken_frame(page):
    return any(frame["visible"] and (frame["empty"] or frame["onlyError"]) for frame in page.get("frameFailures", []))


def moving(page):
    return bool(page.get("changedAfterTheFirstSecond"))


def choose(pages):
    """(broken, moving, reserves, further moving candidates, rest): each a list of scan rows, in the design's order."""
    ordered = sorted(pages, key=lambda page: order_key(page["port"]))
    qualify_broken = [page for page in ordered if broken_frame(page)]
    broken = qualify_broken[:BROKEN]
    candidates = [page for page in ordered if moving(page) and page not in broken]
    movers, reserves, further = candidates[:MOVING], candidates[MOVING:MOVING + RESERVES], candidates[MOVING + RESERVES:]
    taken = qualify_broken + movers + reserves
    rest = []
    while len(broken) + len(movers) + len(rest) < PAGES:
        chosen = broken + movers + rest
        left = [page for page in ordered if page not in taken and page not in rest]
        kinds = [kind for kind in KINDS if any(page["category"] == kind for page in left)]
        fewest = min(kinds, key=lambda kind: sum(page["category"] == kind for page in chosen))
        rest.append(next(page for page in left if page["category"] == fewest))
    return broken, movers, reserves, further, rest


def boxes_of(broken, movers, rest):
    """{port: (box, backend that goes first)}. The moving pages go to the boxes that start late, after their recordings."""
    still = broken + rest
    first_wave = still[:3 * len(BOXES_FIRST)]
    late = movers + still[3 * len(BOXES_FIRST):]
    placed = {}
    for boxes, pages in ((BOXES_FIRST, first_wave), (BOXES_LATER, late)):
        for number, page in enumerate(pages):
            placed[page["port"]] = boxes[number % len(boxes)]
    return {page["port"]: (placed[page["port"]], ("guidepup", "own")[number % 2])
            for number, page in enumerate(broken + movers + rest)}


def design(pool, scan, serve):
    served = {page["port"]: page["served"] for page in serve["pages"]}
    in_pool = {urlsplit(page["url"]).port for page in pool["sample"]} - set(LEFT_OUT)
    pages = [page for page in scan["pages"] if page["port"] in in_pool]
    unread = sorted(in_pool - {page["port"] for page in pages if page.get("loaded")})
    broken, movers, reserves, further, rest = choose(pages)
    placed = boxes_of(broken, movers, rest)

    def row(page, group):
        box, first = placed.get(page["port"], (None, None))
        return {"port": page["port"], "kind": page["category"], "group": group, "served": served[page["port"]],
                "changedAtSeconds": page.get("changedAfterTheFirstSecond", []), "brokenVisibleFrame": broken_frame(page),
                "box": box, "firstBackend": first}

    return {
        "scanRead": scan["read"], "pool": len(in_pool), "notLoadedByTheScan": unread,
        "pages": [row(page, group) for group, chosen in (("broken frame", broken), ("moving", movers), ("rest", rest))
                  for page in chosen],
        "reserves": [row(page, "reserve") for page in reserves],
        "furtherMovingCandidates": [row(page, "further") for page in further if page not in rest],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ("pool", "scan", "serve", "out"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    read = {}
    for name in ("pool", "scan", "serve"):
        with open(getattr(args, name), encoding="utf-8") as handle:
            read[name] = json.load(handle)
    with open(args.out, "w", encoding="utf-8") as handle:
        json.dump(design(read["pool"], read["scan"], read["serve"]), handle, indent=1)
        handle.write("\n")


if __name__ == "__main__":
    main()
