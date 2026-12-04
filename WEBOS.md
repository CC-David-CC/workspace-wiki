# Workspace Wiki

The import commit preserves src/wiki and the root MIT license from HeyPuter/everything at 4942b165249ac1bec4109063cee242824877309e. Run npm ci, npm test -- --maxWorkers=2 --testTimeout=30000, and npm run build. public/legal carries the locked browser dependency notices. The independent manifest and supported mount entry live in webos. Desktop supplies the existing binary-studio document host, workspace stylesheet and scoped preferences script.

Each .workspacewiki project embeds the personal page tree, page documents, comments, page history, favorites and images. Schema 2 exposes the editable facts as JSON. The editor can also read schema 1 Yjs backups. Open checks member shapes, tree ancestry, allowed paths and asset hashes before replacing the workspace. The upstream editor works on in-memory documents until a WebOS Save writes them through Files. Only the personal space is initialized. Shared invitations, worker deployment, live cursors and synchronization are service candidates.

On the phone tester's review origin, open Management → Records & Reporting → Workspace Wiki. Choose Empty page, enter a title, expand the sidebar and use the plus on the page to add a child. Type into the child and use @ to add a link back to the parent. Save a handbook. Close it and reopen from Workspace Wiki under a fresh sign-in. Navigate to the child and follow its link. Use **Save as** to keep a separate edition. Download the editable backup, then open it through My files. Repeat the temporary Files cycle as a guest and check that a fresh guest session starts empty.

In **Page options**, use **Save page version** to keep a checkpoint immediately. **Page history → Restore this version** first checkpoints the currently edited content. It then restores the selected blocks, keeping the page’s current title and location. Comments tied to restored block IDs and project image bytes remain available. **Linked pages** lists incoming and outgoing page references in the local workspace, with current tree paths for active pages and an indication for targets in Trash or missing.

**Page options → Export → Web page (HTML)** embeds project raster images in the downloaded page for offline reading. Markdown exports text and structure. Internal page links are navigable in the editable project. Open validates image references in the current pages, page history, and cover metadata before replacing the workspace. Body text already saved in the project is searchable immediately after reopen.

## Storage and procedure receipts

The signed-in server keeps the page tree, blocks, tables, comments, checkpoints and attachment references in PostgreSQL. The app catalog and named Files use the same revision and access rules. The server generates the editable `.workspacewiki` project when you open or download a revision. Earlier saved file bytes and uploaded attachments keep their original checksums. [Relation keys and authorization](server/DEPENDENCIES.md#generated-editions-and-exact-procedure-receipts)

An assigned copy of an earlier published handbook retains its exact checksum. The worker can acknowledge that published revision. Saving an edit creates a new generated revision. When a manager publishes it, earlier receipts still point to the previous wording. If another editor advances the accepted revision, use **Save as** to preserve your draft in a separate file before reopening the newer edition.

Wiki migration 010 follows Storage migration 045. Account retirement removes private notes, unreferenced handbook editions and unused attachment bytes. An edition held by a publication remains at its accepted revision even if the original Files entry or team project was removed. The current team grant still controls access to an archived handbook. A worker's existing personal copy is independent of the retired owner's account.

The independent build writes its source and asset receipt in the output folder.
