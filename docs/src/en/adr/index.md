# Summary of Design Choices

Building a reliable public traffic-engineering tool involves practical trade-offs. These five short notes explain **why** we built the assistant the way we did — what problem we faced, what we chose, the pros and cons, and which alternatives we skipped.

| # | Decision | What It Solves |
| :---: | --- | --- |
| 1 | [Why Local Manual Search](001-sqlite-fts5-rag.md) | Searching all 764 pages of *TPDM Volume 3* accurately from a single `3.8 MB` local file — without running a heavy cloud AI search server. |
| 2 | [Why Step-by-Step Verification](002-langgraph-opaque-handles.md) | Stopping the AI from making up coordinates, sign counts, or PDF page numbers by using reference codes and automatic fact-checking. |
| 3 | [Why Public Site + Local App](003-dual-edition-storage.md) | Offering a free, zero-install public website while keeping AI keys and saved chat history completely private on your own computer. |
| 4 | [Why Fixed Data Cards & Inline Maps](004-data-only-ui-cards.md) | Preventing mangled tables or broken download links, and letting you inspect maps right inside a chat reply. |
| 5 | [Why Four-Step Accuracy Testing](005-four-layer-benchmark.md) | Pinpointing whether an error came from PDF reading, search, AI planning, or answer wording instead of relying on one vague score. |
