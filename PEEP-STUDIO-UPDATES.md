# Peep Studio browser deployment

Live URL: https://roscosmo.com/peep-studio/

The editor is a **generated export**. Develop it in the Peep Studio repository,
not by editing its compiled JavaScript here. The supplied UI is kept unchanged;
site navigation links live in `tools.html` and `peepshow/index.html`.

## Updating from the GitHub workflow ZIP

1. Export the browser build with base `/peep-studio/` and keep the packaged
   `peep-studio/` directory, `deployment.json`, and all bundled runtime files.
2. Replace `to_integrate/peep-studio.zip` with the new archive.
3. From this repository root, run:

   ```sh
   python scripts/integrate-peep-studio.py
   ```

   The script verifies every file against the deployment manifest, rejects unsafe
   paths, symlinks, unexpected files and incompatible base paths, then installs
   the export outside `to_integrate`. It does not execute anything inside the ZIP.
4. Test locally using `python -m http.server 8000`, then open
   `http://localhost:8000/peep-studio/`. Check New project, Save to browser,
   reload, archive export/reopen and Run/Stop. Export important projects first.
5. Commit the changed `peep-studio/` files and root `.nojekyll`, then push to
   `main`. Wait for the existing GitHub Pages deployment and check the live URL.

Alternatively, commit/push the ZIP and ask the site assistant to integrate it.
**Uploading the ZIP alone does not update the live editor.** No new workflow or
Pages setting is required. This is intentionally independent of whatever builds
and exports Studio upstream; a fully automatic importer can be added separately.

The ZIP is only an input. The live app has no links to `to_integrate`, so the
folder can be cleared or reused after integration. Keep release ZIPs elsewhere
if needed; the committed deployment can also be recovered from Git history.

## Browser data and caching

Keep the canonical origin `https://roscosmo.com` and the `/peep-studio/` URL.
The current app stores browser projects in IndexedDB (`peep-studio-browser`),
not in this repository. Publishing files does not clear those projects, but
clearing site data, changing browser/profile/origin, or a future incompatible
upstream storage migration can make them unavailable. Download project backups.

The installer retains older hashed bundles and backend revisions so open tabs
are not broken by missing files during updates. Unversioned icon files are
replaced. Prune historical bundles only as a separate reviewed cleanup. No
service worker is added and no browser data is reset by this integration.

`peep-studio/deployment.json` identifies the active Studio/backend versions and
checksums. Its embedded acceptance result is supplied by the export, not a
substitute for checking the deployment. The initial export notes that it was
built from a working tree, so its Studio commit alone may not reproduce it.

## Rollback

Restore `peep-studio/` from a known-good website commit and republish using the
normal Git workflow. Do not clear browser storage. A rollback cannot undo an
upstream app's data migration, so always retain exported project backups.
