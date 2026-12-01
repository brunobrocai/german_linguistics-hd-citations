# /// script
# requires-python = ">=3.10"
# dependencies = ["pyyaml", "typer"]
# ///
"""Add the cases from cases.yaml to the Zotero collection "Citation-Eval".

Only adds cases that are not in the collection yet (same first author, year and title).
Never changes or deletes items that are already there.

Needs Zotero running, with "Allow other applications on this computer to communicate
with Zotero" switched on (Settings -> Advanced), and the collection selected in Zotero:
new items always land in the collection that is selected.

    uv run .eval/push_to_zotero.py --dry-run   # only list what would be added
    uv run .eval/push_to_zotero.py
"""
import json
import urllib.request
import uuid

import typer

from run_eval import load_cases

ZOTERO = "http://127.0.0.1:23119"
COLLECTION = "Citation-Eval"


def call(path, payload=None):
    """GET (no payload) or POST (payload) to Zotero's local interface."""
    data = None if payload is None else json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(ZOTERO + path, data=data,
                                     headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=10) as response:
        body = response.read().decode("utf-8")
    return json.loads(body) if body.strip().startswith(("{", "[")) else body


def collection_key():
    for c in call("/api/users/0/collections?limit=200"):
        if c["data"]["name"] == COLLECTION:
            return c["key"]
    raise RuntimeError(f'No collection named "{COLLECTION}" in Zotero')


def signature(last_name, year, title):
    """What counts as the same item. Punctuation is ignored, so that
    «wobei» and »wobei« count as the same title."""
    letters = lambda text: "".join(ch for ch in text.lower() if ch.isalnum())
    return (letters(last_name), str(year)[:4], letters(title))


def existing_items(key):
    items = call(f"/api/users/0/collections/{key}/items/top?limit=100")
    return {signature(i["data"]["creators"][0]["lastName"], i["data"].get("date", ""),
                      i["data"]["title"]) for i in items if i["data"].get("creators")}


def to_zotero(entry):
    """A case from cases.yaml as a Zotero item."""
    creators = [{"lastName": f, "firstName": g, "creatorType": "author"}
                for f, g in entry.names(entry.author)]
    creators += [{"lastName": f, "firstName": g, "creatorType": "editor"}
                 for f, g in entry.names(entry.editor)]
    item = {"title": entry.title, "creators": creators, "date": str(entry.year),
            "place": entry.place, "publisher": entry.publisher, "edition": entry.edition,
            "volume": entry.volume, "pages": entry.pages}
    if entry.type == "book":
        item["itemType"] = "book"
    elif entry.type == "chapter":
        item.update(itemType="bookSection", bookTitle=entry.container)
    elif entry.type == "entry-encyclopedia":
        item.update(itemType="encyclopediaArticle", encyclopediaTitle=entry.container)
    elif entry.type == "article-journal":
        item.update(itemType="journalArticle", publicationTitle=entry.container,
                    issue=entry.issue)
    elif entry.type == "thesis":
        item.update(itemType="thesis", thesisType=entry.genre,
                    university=item.pop("publisher"))
    elif entry.type == "webpage":
        item.update(itemType="webpage", url=entry.url, accessDate=entry.accessed)
    else:
        raise ValueError(f"No Zotero type for {entry.type}")
    # Fields that do not exist for a type make Zotero reject the item
    allowed = {"book": {"place", "publisher", "edition", "volume"},
               "bookSection": {"place", "publisher", "edition", "volume", "pages"},
               "encyclopediaArticle": {"place", "publisher", "edition", "volume", "pages"},
               "journalArticle": {"volume", "pages"},
               "thesis": {"place"},
               "webpage": set()}[item["itemType"]]
    for name in ("place", "publisher", "edition", "volume", "pages"):
        if name not in allowed or not item.get(name):
            item.pop(name, None)
    return {k: v for k, v in item.items() if v}


def main(dry_run: bool = typer.Option(False, help="Only list what would be added")):
    selected = call("/connector/getSelectedCollection", {})
    if selected.get("name") != COLLECTION:
        raise RuntimeError(f'Select "{COLLECTION}" in Zotero first '
                           f'(selected now: "{selected.get("name")}")')

    present = existing_items(collection_key())
    entries, _ = load_cases()
    first_name = lambda e: (e.author or e.editor)[0]
    missing = [e for e in entries
               if signature(first_name(e), e.year, e.title) not in present]

    for e in missing:
        print(f"{'would add' if dry_run else 'add'}: {e.id}")
    print(f"{len(missing)} missing, {len(entries) - len(missing)} already there")
    if dry_run or not missing:
        return

    call("/connector/saveItems", {"sessionID": uuid.uuid4().hex, "uri": "about:blank",
                                  "items": [to_zotero(e) for e in missing]})
    print("done")


if __name__ == "__main__":
    typer.run(main)
