# Miniature Heap-File Database

An educational Python project that demonstrates how a heap-file database can
organize records using fixed-size pages, slotted pages, and a page directory.

## Concepts

- **Slotted pages:** Each data page stores a compact header, a slot directory,
  and variable-length UTF-8 records. Slot entries point to record offsets and
  store record lengths. Deleted slots can be reused, and pages can be compacted.
- **Page directory:** Page 0 tracks data-page IDs and their available space so
  inserts can find a page that can hold a record.
- **Heap file:** Records are inserted, read, and deleted through page/slot
  addresses, with page data persisted in a local file.

This is a small learning implementation, not a production database. The
heap-file demo uses 32-byte pages; the standalone slotted-page example uses a
40-byte page so all of its sample records fit. Both examples use one-byte page
metadata, offsets, and lengths.

## Examples

Run these commands from the repository directory:

```powershell
python slotted_page_db.py
python page_directory_db.py
python my_heap_db.py
```

`slotted_page_db.py` demonstrates adding and reading records in a page.
`page_directory_db.py` demonstrates tracking free space across pages.
`my_heap_db.py` combines these ideas into a small persistent heap-file demo.

> **Warning:** Running `my_heap_db.py` as a script deletes and recreates
> `my_table.db` in the current directory so the demo starts from a clean state.
> Do not place data you need to keep in that file.
