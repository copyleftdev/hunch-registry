# Hunch registry

[Browse playbooks](https://copyleftdev.github.io/hunch-registry/) · [Active release metadata](https://copyleftdev.github.io/hunch-registry/catalog.json) · [Refresh history](https://github.com/copyleftdev/hunch-registry/actions/workflows/pages.yml)

GitHub Actions requests a refresh hourly at minute 23 UTC, on main pushes and by manual dispatch. Runs can be delayed. Failed or incomplete scans leave the last deployment in place. Check the timestamp before relying on a listing. Search runs in your browser. Commands pin a commit and SHA-256; listing is not an endorsement.

The site shows active release metadata only. Reviewers can add policy previews to `reviewed.json` after checking licensing, privacy and the exact tagged release. The build matches the repository, owner, tag target, commit and hashes, then checks policy bytes before display. The reviewed policies here come from [Support Route](https://github.com/copyleftdev/hunch-support-route) under Apache-2.0. The eye and flower marks come from [Hunch](https://github.com/copyleftdev/hunch) under the same license. Changes are compared by rule position, not by running inference.

Only active release pins enter the GitHub Actions cache. Cache eviction or removal can reset continuity for unreviewed packages. Keep your own receipts. The build never uploads the local index, evidence or records. Run `python catalog.py` in a fresh checkout with dependencies below and serve `_site` over HTTP to preview.

## Run your own index

Find tagged playbooks on GitHub. The index stores release metadata and hashes, not author sources or private records. Authors keep their repositories. The CLI installs directly without this index.

Use Python 3.11+, `uv` and an authenticated GitHub CLI (`gh auth login`). Install the [Hunch CLI](https://github.com/copyleftdev/hunch-cli) into the same environment as the indexer. On macOS or Linux:

```sh
git clone https://github.com/copyleftdev/hunch-registry.git
cd hunch-registry
uv venv --python 3.12
uv pip install https://github.com/copyleftdev/hunch-cli/releases/download/v0.1.0-alpha.2/hunch_playbooks-0.1.0a2-py3-none-any.whl
.venv/bin/python -m unittest
.venv/bin/python index.py refresh
.venv/bin/python index.py search support-route
```

`refresh` searches for public `hunch-playbook` repositories, rechecks known IDs and validates exact `vX.Y.Z` tags. It rejects changed pins, filters archived repositories and forks, and suspends listings on owner changes. A failed or partial scan leaves the previous file intact. Only one writer should use a state file. The prototype defers scans at 100 tags per repository and caps search at ten pages. It does not run continuously.

If GitHub returns HTTP 404 when looking up a repository by ID, `refresh` hides its listings, retains its owner and pins, and continues checking other repositories. The next refresh checks that ID again. Throttling, transient failures and 404s on other endpoints leave the previous index intact.

`search` works offline against the last successful local `index.json`. To use another file, put `--state PATH` before the command. This is a discovery index, not a `hunch --registry` recipe catalog. Do not publish the internal state file: it retains historical pins after opt-out. Review licensing and authorship before sharing any listing. Checksums identify bytes, not trustworthy publishers.

Use `.venv/bin/hunch install ADDRESS output.json --commit COMMIT --sha256 ARTIFACT` with trusted values from a reviewed listing. For example:

```sh
.venv/bin/hunch install copyleftdev/hunch-support-route@v1.1.0 route.json --commit ba7364416058f31bd97c977640af9bc61a761451 --sha256 52c722bbb1570f1cc159824494fc6c81905c9f36516ef7fe139060b024564243
.venv/bin/hunch inspect route.json
```

The author repository must still be accessible for a new install. Existing compiled recipes can replay offline. To publish your own, [start from the template](https://github.com/copyleftdev/hunch-template/generate).
