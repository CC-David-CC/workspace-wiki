# Workspace Wiki for WebOS

Create a page tree, link notes, organize information in tables, add images, and import Markdown. Open **Management → Records & Reporting → Workspace Wiki**.

Sign in to save a handbook in Workspace Wiki and reopen it from **Open**. PostgreSQL keeps the pages, checkpoints, comments and attachment references. **Download** generates an editable `.workspacewiki` backup. Restore a backup with **Import**, or open a named `.workspacewiki` project in **My files**. Anon projects are temporary within the guest session. [Storage and procedure receipts](WEBOS.md#storage-and-procedure-receipts)

With Node 24.22.3, run `npm ci`, `npm test -- --maxWorkers=2`, and `npm run build`. The JavaScript editor and Yjs document model are packaged for the WebOS Desktop document host. [Integration and review notes](WEBOS.md)

[Original HeyPuter source revision](https://github.com/HeyPuter/everything/tree/4942b165249ac1bec4109063cee242824877309e/src/wiki) · [MIT license](LICENSE) · [Third-party notices](public/legal)


In the designated preview, a signed-in team manager can use **Team projects** to share a saved handbook and **Procedures** to publish a particular page revision. A worker takes the assigned copy, opens the page and explicitly acknowledges that revision. The manager can see who acknowledged it. Personal edits stay in the worker’s copy until a granted submission is accepted.
