# Eval: do the styles match the Vademecum?

This checks both citation styles against the examples in the Vademecum Germanistische Linguistik.

```bash
uv run .eval/run_eval.py                 # both styles
uv run .eval/run_eval.py --style latex   # only biblatex.cfg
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
+ the LaTeX style (`biblatex.cfg`), through pdflatex and biber, and
+ the Zotero style (the `.csl` file), through citeproc-js (`render_zotero.js`). This is the same program Zotero uses to format citations. The German word list it needs (`locales-de-DE.xml`) is a copy from the official [CSL locales](https://github.com/citation-style-language/locales) repository, which Zotero also uses.

It then compares each result with the Vademecum's line. Differences in spacing are ignored, and so is the difference between straight and curly single quotes (`'` and `’`). For each failing case, the output shows "want" and "got" next to each other.

The build files land in `.eval/build/`, which git ignores.

## Expected failures

Two Zotero cases fail on purpose: `deppermann2010a` and `stukenbrock2014`. Their titles contain words in straight quotes, for example "Pointing to an 'empty' space". Zotero turns straight quotes (`'…'` and `"…"`) into German quotes, so the result is „empty“, while the Vademecum keeps 'empty'. This is a built-in feature of the program Zotero uses, and the style file cannot switch it off. Quotes typed as curly quotes in Zotero (`‘…’` or `‚…‘`) are left as they are.

The two cases stay failing as a reminder. Any other failure is a real problem.

## Known gaps

+ The test data is written by hand in the format Zotero hands to the style. If Zotero translates one of its fields differently (for example "University" for a thesis), the eval would not notice. Exporting the examples from Zotero as "CSL JSON" would close this gap.
+ Layout in the word processor (font, indentation) is not checked, only the text and italics.
+ The Zotero style has no citation like "Auer (2013: 24)" with the name outside the brackets. Zotero builds that itself. So this case is tested for LaTeX only.
+ Not covered yet: reviews ("Rezension über …", from the checklist in section 7) and citations of a secondary source ("zit. nach").
