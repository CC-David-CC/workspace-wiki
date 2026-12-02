# Workspace Wiki project facts

A snapshot identifies one accepted WebOS Files revision. Its candidate keys are the snapshot ID and the combination of immutable owner subject, Files item and revision ordinal. The project ID belongs to the portable file and survives Save As across homes. All content facts below include the snapshot in their key.

| Relation | Key and dependence |
| --- | --- |
| Member and asset | The member path determines its position in the project. A member position identifies one path. The SHA-256 of an asset identifies exact bytes in the existing Files content store. Membership in the particular project authorizes reconstruction. |
| Page and favorite | A page ID determines its parent, fractional sort key, title, kind and single-valued presentation settings. Tree roots reach every page. Favorite membership and favorite order are separate from ancestry. A page can have children, a body, several saved versions, comments and no favorite entry. |
| Page body and checkpoint | A member path selects the current page body or a particular page and checkpoint instant. Within a member, block ID and position are alternative keys. A reused block ID in two versions can have different wording and links. |
| Text and links | A block and run position determine the inserted text. A particular run and attribute name determine one style or link value. A link can point to a removed page whose original ID is still needed to display a missing target. Authors in imported content are historical display labels. |
| Inline table | A block has one header setting, independently ordered rows and columns, and text at specific row–column pairs. Empty cells are reconstructed from the two dimensions. A stored nonempty cell requires both row and column. |
| Comment | The comment member owns threads. Each thread has its own anchor and ordered messages addressed by stable ID. A block may have disappeared from the current page, or reappear through page history. Editing or resolving a thread preserves its message identities. |
| Database page | A database body or checkpoint owns properties, options, views and rows. A view owns sort rules, filters, column visibility and widths independently. A row and property determine one scalar or an ordered set of selected option IDs. Changing a property or deleting an option may leave older view settings or historical choices in the file. |
| Authorization | Native reads validate the authenticated subject, current app enrollment, current Files item and accepted ordinal. Each write uses the existing Files role and transaction. RLS is enabled on every Wiki relation. The runtime role only receives schema usage and execute on the scoped native reader. Team commands recheck existing membership, assignment and app enrollment on each use. |

The browser presents current pages, checksums, stable IDs, text runs, links, tables, comments, versions and favorites as schema 2 JSON. It uses its bundled Yjs model for editing and can open schema 1 backups. The PostgreSQL reader rebuilds schema 2 from relations. Historical opaque editions retain the originally submitted byte sequence.


## Published procedures

A business and a saved handbook page at a specific Files revision identify a publication. Its page belongs to that snapshot through a composite foreign key. The snapshot identifies its owner, Files item and ordinal. The item revision identifies the digest. The worker acknowledgements form a separate relation keyed by publication and immutable account subject. Publishing a later revision leaves existing receipts attached to their original words. A receipt is the worker’s explicit account action with a server timestamp.

The team manager shares a saved handbook, including its comments, attachments and page history. Existing WebOS read and edit grants govern working copies and contributions. A worker can acknowledge a published page after taking the assigned copy and confirming the exact current bytes. A separately imported duplicate, a stale or edited copy, a withdrawn grant and a removed member cannot produce a receipt. A manager can review all receipts for that team’s handbook. Workers see their own receipts in their assigned copy.

## Generated editions and exact procedure receipts

Migration 008 registers `.workspacewiki` with the shared Files codec. The owner or authorized contributor writes the same normalized page tree, block order, history, comments, catalog values and attachment references through the existing Files revision and team grants. The reader regenerates the complete editable project and validates its accepted digest. Attachments keep their own verified bytes. Earlier saved editions and procedure receipts keep their original references.

Storage migrations 030 and 036 preserve the archived wire form when a worker takes an assigned copy of a byte-backed handbook. The worker's new item points to the existing content row. This preserves the exact checksum the manager published and the worker acknowledges. The worker's later save and any accepted team contribution generate a new edition. Publication, acknowledgement, membership and grant relations retain their existing keys and validation.

The app catalog introduced in migration 009 associates a title with the existing owner and item key. Publication and acknowledgement still bind the precise saved snapshot and authenticated worker. The catalog item and named path are alternative ways to resolve that same authorized subject, item and ordinal. Working copies share the existing membership, grant and contribution relations.
