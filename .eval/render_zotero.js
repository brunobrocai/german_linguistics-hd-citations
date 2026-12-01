// Renders citations and a bibliography with citeproc-js, the citation processor Zotero uses.
// Called by run_eval.py.
//   Input (stdin):  {"style": "<path to .csl>", "items": [CSL-JSON items],
//                    "citations": [{"id": "...", "key": "...", "locator": "...", "prefix": "..."}]}
//   Output (stdout): {"cites": {"<citation id>": "<html>"}, "bibliography": ["<html>", ...]}
const fs = require("fs");
const path = require("path");
const CSL = require("citeproc");

const input = JSON.parse(fs.readFileSync(0, "utf-8"));
const items = Object.fromEntries(input.items.map((item) => [item.id, item]));
const locale = fs.readFileSync(path.join(__dirname, "locales-de-DE.xml"), "utf-8");

const engine = new CSL.Engine(
  {
    retrieveLocale: () => locale,
    retrieveItem: (id) => items[id],
  },
  fs.readFileSync(input.style, "utf-8"),
  "de-DE",
  true // always use de-DE, like a German Zotero setup
);
engine.setOutputFormat("html");

// Register all items first, so that "2010a"/"2010b" are known before citing
engine.updateItems(Object.keys(items));

const cites = {};
for (const c of input.citations) {
  const item = { id: c.key };
  if (c.locator) {
    item.locator = c.locator;
    item.label = "page";
  }
  if (c.prefix) {
    item.prefix = c.prefix + " ";
  }
  cites[c.id] = engine.makeCitationCluster([item]);
}

const [, bibliography] = engine.makeBibliography();
process.stdout.write(JSON.stringify({ cites, bibliography }));
