# Eval: do the styles match the Vademecum?

This checks both citation styles against the examples in the Vademecum Germanistische Linguistik.

```bash
uv run .eval/run_eval.py                 # everything
uv run .eval/run_eval.py --style latex   # only biblatex.cfg (also: zotero, odt)
uv run .eval/run_eval.py --show-passed   # also list the cases that pass
```

You need `pdflatex`, `biber` and `pdftotext` for the LaTeX part, and Node.js for the Zotero part.
Before the first run, install the Zotero part once:

```bash
npm install --prefix .eval
```

## How it works

`cases.yaml` holds the examples from the Vademecum (sections 2.2.3 and 2.2.4): the entry data, plus the line the Vademecum prints. Italics are written as `*...*`.

The script renders every case with:
+ the LaTeX style (`biblatex.cfg`), through pdflatex and biber,
+ the Zotero style (the `.csl` file), through citeproc-js (`render_zotero.js`). This is the same program Zotero uses to format citations. The German word list it needs (`locales-de-DE.xml`) is a copy from the official [CSL locales](https://github.com/citation-style-language/locales) repository, which Zotero also uses.
+ Zotero itself, in a word processor (`man_eval.odt`, see below).

It then compares each result with the Vademecum's line. Differences in spacing are ignored, and so is the difference between straight and curly single quotes (`'` and `’`). For each failing case, the output shows "want" and "got" next to each other.

The build files land in `.eval/build/`, which git ignores.

## The Zotero collection

The same cases live in the Zotero collection "Citation-Eval". After adding cases to `cases.yaml`, add them to Zotero with:

```bash
uv run .eval/push_to_zotero.py --dry-run   # list what is missing
uv run .eval/push_to_zotero.py             # add it
```

`man_eval.odt` is the word processor check. It is made by hand: the "Citation-Eval" collection inserted as a bibliography with the Zotero plugin in LibreOffice. The eval reads its text and italics. After a change to the `.csl` file, install the new style in Zotero, open the document, click Zotero → Refresh, and save. The document holds no citations, only the bibliography.

`push_to_zotero.py` needs Zotero running, the setting "Allow other applications on this computer to communicate with Zotero" (Settings → Advanced), and "Citation-Eval" selected in Zotero. The script only adds items. It never changes or deletes items that are already there.

## Expected failures

Two cases fail on purpose, both for Zotero and for the word processor: `deppermann2010a` and `stukenbrock2014`. Their titles contain words in straight quotes, for example "Pointing to an 'empty' space". Zotero turns straight quotes (`'…'` and `"…"`) into German quotes, so the result is „empty“, while the Vademecum keeps 'empty'. This is a built-in feature of the program Zotero uses, and the style file cannot switch it off. Quotes typed as curly quotes in Zotero (`‘…’` or `‚…‘`) are left as they are.

The two cases stay failing as a reminder. Any other failure is a real problem.

## Known gaps

+ The Zotero part uses data written by hand. The word processor check covers the real Zotero data, but only as often as `man_eval.odt` is refreshed.
+ Layout in the word processor (font, indentation) is not checked, only the text and italics.
+ The Zotero style has no citation like "Auer (2013: 24)" with the name outside the brackets. Zotero builds that itself. So this case is tested for LaTeX only.
+ Not covered yet: reviews ("Rezension über …", from the checklist in section 7) and citations of a secondary source ("zit. nach").
