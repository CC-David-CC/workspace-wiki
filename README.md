# Workspace Wiki for WebOS

Create a page tree, link notes, organize information in tables, add images, and import Markdown. Open **Office → Workspace Wiki**.

Save an editable `.workspacewiki` project in **My files** and reopen it from Files. The editable JSON contains the page tree, current blocks, checkpoints, tables, comments, favorites and image bytes. Anon projects are temporary within the guest session.

With Node 24.22.3, run `npm ci`, `npm test -- --maxWorkers=2`, and `npm run build`. The JavaScript editor and Yjs document model are packaged for the WebOS Desktop document host. [Integration and review notes](WEBOS.md)

[Original HeyPuter source revision](https://github.com/HeyPuter/everything/tree/4942b165249ac1bec4109063cee242824877309e/src/wiki) · [MIT license](LICENSE) · [Third-party notices](public/legal)


In a WebOS deployment with procedure support enabled, a signed-in team manager can use **Team projects** to share an entire saved handbook and **Procedures** to publish a particular page revision. A worker takes the assigned working copy, opens the page, and explicitly acknowledges that revision. The manager can see who acknowledged it. Personal edits stay in the worker’s file until a granted submission is accepted. These controls require the authenticated PostgreSQL gateway and the Wiki team migrations.
