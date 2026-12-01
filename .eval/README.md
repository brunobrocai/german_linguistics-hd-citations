# Eval: do the styles match the Vademecum?

This checks both citation styles against the examples in the Vademecum Germanistische Linguistik.

```bash
uv run .eval/run_eval.py                 # both styles
uv run .eval/run_eval.py --style latex   # only biblatex.cfg
uv run .eval/run_eval.py --show-passed   # also list the cases that pass
```

You need `pdflatex`, `biber` and `pdftotext` for the LaTeX part.

## How it works

`cases.yaml` holds the examples from the Vademecum (sections 2.2.3 and 2.2.4): the entry data, plus the line the Vademecum prints. Italics are written as `*...*`.

The script renders every case with:
+ the LaTeX style (`biblatex.cfg`), through pdflatex and biber, and
+ the Zotero style (the `.csl` file), through the Python package citeproc-py.

It then compares each result with the Vademecum's line. Differences in spacing and in the shape of quotation marks are ignored. For each failing case, the output shows "want" and "got" next to each other.

The build files land in `.eval/build/`, which git ignores.

## Known gaps

+ citeproc-py cannot add the letters a/b to the year ("2010a"), but Zotero itself can. So the Deppermann 2010a/b cases are skipped for Zotero.
+ The Zotero style has no citation like "Auer (2013: 24)" with the name outside the brackets. Zotero builds that itself. So this case is tested for LaTeX only.
+ Not covered yet: reviews ("Rezension über …", from the checklist in section 7) and citations of a secondary source ("zit. nach").
