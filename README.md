# Hunch registry

[Browse playbooks](https://copyleftdev.github.io/hunch-registry/) · [Active release metadata](https://copyleftdev.github.io/hunch-registry/catalog.json) · [Refresh history](https://github.com/copyleftdev/hunch-registry/actions/workflows/pages.yml)

The browser shows elapsed time since the catalog was built. If a known package looks stale, use `hunch search --refresh owner/repo --status` (CLI alpha 7 or later) to check GitHub directly. This does not refresh Pages or consult historical pins. Search lists the highest matching version first within each repository, without upgrading projects.

GitHub Actions requests a refresh hourly at minute 23 UTC, on main pushes and by manual dispatch. Runs can be delayed. Failed or incomplete scans leave the last deployment in place. Check the timestamp before relying on a listing. Search runs in your browser. Commands pin a commit and SHA-256; listing is not an endorsement.

The site shows active release metadata only. Reviewers can add policy previews to `reviewed.json` after checking licensing, privacy and the exact tagged release. The build matches the repository, owner, tag target, commit and hashes, then checks policy bytes before display. The reviewed policies here come from [Support Route](https://github.com/copyleftdev/hunch-support-route) under Apache-2.0. The eye and flower marks come from [Hunch](https://github.com/copyleftdev/hunch) under the same license. Changes are compared by rule position, not by running inference.

Search for `v1.0.0`, `1.0.0` or `copyleftdev/hunch-support-route@v1.0.0` to select that exact release. Other versions remain available for comparison.

Despite its legacy filename, `active-pins.json` retains accepted pins even after a tag moves, disappears or the author opts out. The cache contains repository and owner IDs, versions, recipe references and hashes, not listings or source contents. Treat Actions caches as readable, never as secret storage. Only active releases appear on Pages. Restore the original tag target to regain eligibility, or publish a new version.

New pins can also cache discovery metadata and a demo digest. The public catalog includes only the description, category, keywords and integer example count from discovery, never the demo digest or example data. Refresh reuses legacy pins without backfilling metadata. Don’t delete history to force an update.

The hosted build uses the latest successful `github-pages` deployment on main, not the workflow run’s current conclusion. It follows the deployment status’s job link to verify the exact run and attempt, then requires that exact pin cache. Both build and deploy skip reruns, including deploy-only retries. **Start a fresh workflow dispatch on main** to retry.

Missing, malformed or ambiguous history stops publication rather than resetting trust or falling back to older pins. This includes a successful deployment from a rerun, an unresolved deployment, or no success among the latest 100 deployments. Keep independent receipts and backups: GitHub may evict caches. If that happens, recover and verify the pin history before restarting publication. This cannot recover entries forgotten before the upgrade. Run `python catalog.py` in a fresh checkout with dependencies below and serve `_site` over HTTP to preview. Keep the pin file across builds and use a fresh output directory.

## Run your own index

Find tagged playbooks on GitHub. The index stores release metadata and hashes, not author sources or private records. Authors keep their repositories. The CLI installs directly without this index.

Use Python 3.11+ and `uv`. Refresh also requires an authenticated GitHub CLI (`gh auth login`). From the registry checkout, install the [Hunch CLI](https://github.com/copyleftdev/hunch-cli) alpha 4 wheel:

```sh
uv venv --python 3.12
uv pip install https://github.com/copyleftdev/hunch-cli/releases/download/v0.1.0-alpha.4/hunch_playbooks-0.1.0a4-py3-none-any.whl
.venv/bin/python -m unittest
.venv/bin/python index.py refresh
.venv/bin/python index.py search support-route
```

`refresh` searches for public `hunch-playbook` repositories, rechecks known IDs and validates exact `vX.Y.Z` tags. It rejects changed pins, filters archived repositories and forks, and suspends listings on owner changes. A failed or partial scan leaves the previous file intact. Only one writer should use a state file. Search is capped at ten pages. A full page of 100 tags suspends only that repository, retaining its pins and retrying next time. No subset of that page is listed.

If GitHub returns HTTP 404 when looking up a repository by ID, `refresh` hides its listings, retains its owner and pins, and continues checking other repositories. The next refresh checks that ID again. Throttling, transient failures and 404s on other endpoints leave the previous index intact.

`search` works offline against the last successful local `index.json`. To use another file, put `--state PATH` before the command. This is a discovery index, not a `hunch --registry` recipe catalog. Do not publish the internal state file: it retains historical pins after opt-out. Review licensing and authorship before sharing any listing. Checksums identify bytes, not trustworthy publishers.

Choose **Project dependency** on the site to copy a pinned `hunch add` command. Run `hunch init --project` once in a new directory, then commit `hunch.project.json` and `hunch.lock` together. Restore them with `hunch install`.

Choose **Standalone JSON** for a single file named `owner+repository+version.json`. Use `.venv/bin/hunch install ADDRESS output.json --commit COMMIT --sha256 ARTIFACT` with trusted values from a reviewed listing. For example:

```sh
.venv/bin/hunch install copyleftdev/hunch-support-route@v1.1.0 route.json --commit ba7364416058f31bd97c977640af9bc61a761451 --sha256 52c722bbb1570f1cc159824494fc6c81905c9f36516ef7fe139060b024564243
.venv/bin/hunch inspect route.json
```

The author repository must still be accessible for a new install. Existing compiled recipes can replay offline. To publish your own, [start from the template](https://github.com/copyleftdev/hunch-template/generate).
