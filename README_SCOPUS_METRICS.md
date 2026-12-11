# Academic website with automated Scopus metrics

## What this adds
- Scopus cited-by counts for each DOI in `assets/publications.json`.
- Journal CiteScore, SJR and SNIP when returned by your Serial Title API entitlement.
- Scopus record, cited-by and journal-source links, plus retrieval dates.
- A GitHub Actions workflow scheduled every Monday.

**Important:** CiteScore, SJR and SNIP are Scopus metrics, not Clarivate Journal Impact Factors (JIF). This package does not invent or estimate JIF values. Add a JIF only after independent verification against the relevant Journal Citation Reports edition.

## 1. Add your API key safely
1. Push this package to your GitHub Pages repository.
2. In the repository, open **Settings → Secrets and variables → Actions → New repository secret**.
3. Set the name to `SCOPUS_API_KEY` and paste your regenerated Elsevier key as the value.
4. Never put the key in HTML, JavaScript, JSON, this repository, or a public issue. If a key was exposed in a chat or repository, revoke/regenerate it first.

## 2. Run the first update
1. Open the repository's **Actions** tab.
2. Select **Update Scopus publication metrics**.
3. Choose **Run workflow**.
4. Inspect the log. The script writes `assets/publication_metrics.json`; successful runs commit the file automatically.

The workflow also runs every Monday. GitHub Actions scheduled workflows can be delayed during high load; use the manual workflow dispatch if an update is needed sooner.

## 3. Local test (optional)
```bash
python -m pip install -r requirements.txt
export SCOPUS_API_KEY='YOUR_KEY'
python scripts/update_scopus_metrics.py
```

## 4. Publication list maintenance
`assets/publications.json` is the source list. Each item requires `doi`, `title`, `year`, and `journal`. Keep DOIs normalized (without `https://doi.org/`). The script retrieves citation counts by DOI and journal metrics by journal title. Review journal-title matches and metric years in the generated JSON before relying on them.

## 5. Metric labels and attribution
The page labels article counts as **Scopus citations**, links to the Scopus record and cited-by list, and labels journal metrics as CiteScore/SJR/SNIP with a link to the Scopus source page and “Powered by Scopus”. Do not aggregate the article citation counts into a total on the website.

Elsevier's public display and attribution requirements can change. Before deploying, confirm that your API use and public display continue to comply with the current Scopus API terms and attribution guide:
- https://dev.elsevier.com/cited_by_scopus.html
- https://dev.elsevier.com/journal_metrics.html
- https://dev.elsevier.com/tecdoc_attribution_scopus.html

## 6. What this cannot provide
- Official Clarivate JIF: not available through Scopus.
- SciVal-only metrics such as FWCI unless your account separately has the relevant entitlement.
- Year-wise citation history: not requested by this workflow; Citation Overview access and use terms should be checked separately before adding it.

If a journal title lookup fails or a metric is absent, the script leaves that metric unavailable rather than substituting an estimate.
