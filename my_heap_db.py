import os
import struct

DB_FILE = "my_table.db"
PAGE_SIZE = 32
TOMBSTONE = 255

# ==========================================
# PART 1: DISK HELPERS
# ==========================================
def read_page(page_id):
    with open(DB_FILE, "rb") as f:
        f.seek(page_id * PAGE_SIZE)
        return bytearray(f.read(PAGE_SIZE))


def write_page(page_id, page_bytes):
    with open(DB_FILE, "r+b") as f:
        f.seek(page_id * PAGE_SIZE)
        f.write(page_bytes)

# ==========================================
# PART 2: PAGE 0 DIRECTORY FUNCTIONS
# ==========================================
def find_page_with_space(dir_page, needed_bytes):
    (num_pages,) = struct.unpack_from("<B", dir_page, 0)

    for i in range(num_pages):
        pos = 1 + (i * 2)
        page_id, free_bytes = struct.unpack_from("<BB", dir_page, pos)
        if free_bytes >= needed_bytes:
            return page_id
    return None

def update_directory(dir_page, target_page_id, free_bytes):
    (num_pages,) = struct.unpack_from("<B", dir_page, 0)

    for i in range(num_pages):
        pos = 1 + (i * 2)
        page_id, _ = struct.unpack_from("<BB", dir_page, pos)
        if page_id == target_page_id:
            struct.pack_into("<BB", dir_page, pos, target_page_id, free_bytes)
            return

    new_pos = 1 + (num_pages * 2)
    struct.pack_into("<BB", dir_page, new_pos, target_page_id, free_bytes)
    struct.pack_into("<B", dir_page, 0, num_pages + 1)

# ==========================================
# PART 3: SLOTTED PAGE (INSERT, DELETE, COMPACT)
# ==========================================

def create_empty_data_page():
    page = bytearray(PAGE_SIZE)
    struct.pack_into("<BBB", page, 0, 0, 3, PAGE_SIZE)
    return page

def get_total_free_space(page):
    num_slots, lower, _ = struct.unpack_from("<BBB", page, 0)
    live_slot_space = 0
    for i in range(num_slots):
        slot_pos = 3 + (i * 2)
        offset, length = struct.unpack_from("<BB", page, slot_pos)
        if offset != TOMBSTONE:
            live_slot_space += length

    return PAGE_SIZE - lower - live_slot_space

def compact_page(page):
    num_slots, lower, _ = struct.unpack_from("<BBB", page, 0)

    surviving_slots = []
    # 1. Collect all surviving records alongside their original slot_id
    for s_id in range(num_slots):
        slot_pos = 3 + (s_id * 2)
        offset, length = struct.unpack_from("<BB", page, slot_pos)
        if offset != TOMBSTONE:
            record_bytes = bytes(page[offset : offset + length])
            surviving_slots.append((s_id, record_bytes))

    new_upper = PAGE_SIZE

    # 2. Move surviving records to the end of the page
    for s_id, record_bytes in surviving_slots:
        new_upper -= len(record_bytes)
        page[new_upper:new_upper + len(record_bytes)] = record_bytes
        struct.pack_into("<BB", page, 3 + (s_id * 2), new_upper, len(record_bytes))

    struct.pack_into("<BBB", page, 0, num_slots, lower, new_upper)


def add_record_to_page(page, text):
    slot_count, lower, upper = struct.unpack_from("<BBB", page, 0)
    raw_text = text.encode("utf-8")

    # Check if there is a deleted (TOMBSTONE) slot we can reuse
    reusable_slot = None
    for s_id in range(slot_count):
        slot_pos = 3 + (s_id * 2)
        offset, length = struct.unpack_from("<BB", page, slot_pos)
        if offset == TOMBSTONE:
            reusable_slot = s_id
            break

    slot_bytes_needed = 0 if   reusable_slot is not None else 2 # Each slot entry takes 2 bytes
    needed_space = len(raw_text) + slot_bytes_needed

    contiguos_free_space = upper - lower
    if(contiguos_free_space < needed_space):
        compact_page(page)
        slot_count, lower, upper = struct.unpack_from("<BBB", page, 0)

    new_upper = upper - len(raw_text)
    page[new_upper:upper] = raw_text

    if reusable_slot is not None:
        # Overwrite the TOMBSTONE slot with the new record's offset & length
        struct.pack_into("<BB", page, 3 + (reusable_slot * 2), new_upper, len(raw_text))
        struct.pack_into("<BBB", page, 0, slot_count, lower, new_upper)
        return reusable_slot
    else:
        # Append a brand-new slot at `lower`
        struct.pack_into("<BB", page, lower, new_upper, len(raw_text))
        struct.pack_into("<BBB", page, 0, slot_count + 1, lower + 2, new_upper)
        return slot_count

def delete_record_from_page(page, slot_id):
    slot_count, _, _ = struct.unpack_from("<BBB", page, 0)
    if slot_id < 0 or slot_id >= slot_count:
        return False

    slot_pos = 3 + (slot_id * 2)
    offset, _ = struct.unpack_from("<BB", page, slot_pos)
    if offset == TOMBSTONE:
        return False  # Already deleted

    # Mark slot as TOMBSTONE (leaves a hole until compaction)
    struct.pack_into("<BB", page, slot_pos, TOMBSTONE, 0)
    return True


def read_record_from_page(page, slot_id):
    slot_count, _, _ = struct.unpack_from("<BBB", page, 0)
    if slot_id < 0 or slot_id >= slot_count:
        return None
    offset, length = struct.unpack_from("<BB", page, 3 + slot_id * 2)
    if offset == TOMBSTONE:
        return None
    return page[offset : offset + length].decode("utf-8")

# ==================================================
# PART 4: DATABASE OPERATIONS (INSERT, DELETE, SCAN)
# ==================================================

def init_db():
    if not os.path.exists(DB_FILE):
        with open(DB_FILE, "wb") as f:
            dir_page = bytearray(PAGE_SIZE)
            struct.pack_into("<B", dir_page, 0, 0)
            f.write(dir_page)

def insert_row(text):
    needed = len(text.encode("utf-8")) + 2  # 2 bytes for the slot entry
    if needed > PAGE_SIZE - 3:
        raise ValueError("Row is larger than a single 32-byte page!")

    dir_page = read_page(0)
    page_id = find_page_with_space(dir_page, needed)

    if page_id is not None:
        data_page = read_page(page_id)
        slot_id = add_record_to_page(data_page, text)
        write_page(page_id, data_page)
    else:
        page_id = os.path.getsize(DB_FILE) // PAGE_SIZE
        data_page = create_empty_data_page()
        slot_id = add_record_to_page(data_page, text)
        with open(DB_FILE, "ab") as f:
            f.write(data_page)

    update_directory(dir_page, page_id, get_total_free_space(data_page))
    write_page(0, dir_page)
    return (page_id, slot_id)


def delete_row(ctid):
    page_id, slot_id = ctid
    data_page = read_page(page_id)
    if delete_record_from_page(data_page, slot_id):
        write_page(page_id, data_page)
        dir_page = read_page(0)
        update_directory(dir_page, page_id, get_total_free_space(data_page))
        write_page(0, dir_page)
        return True
    return False


def get_row(ctid):
    page_id, slot_id = ctid
    return read_record_from_page(read_page(page_id), slot_id)

def view_all_pages(step_title):
    """Prints Page 0 Directory and the exact contents of every Data Page on disk."""
    print(f"\n==================== {step_title} ====================")
    dir_page = read_page(0)
    (num_pages,) = struct.unpack_from("<B", dir_page, 0)

    dir_entries = []
    for i in range(num_pages):
        pid, free_b = struct.unpack_from("<BB", dir_page, 1 + i * 2)
        dir_entries.append(f"Page {pid}: {free_b}B free")
    print(f"[Page 0 Directory] -> Tracks {num_pages} page(s): {dir_entries}")

    for i in range(num_pages):
        pid, _ = struct.unpack_from("<BB", dir_page, 1 + i * 2)
        page = read_page(pid)
        slot_count, lower, upper = struct.unpack_from("<BBB", page, 0)
        print(f"  [Page {pid} (32B)] Header(slots={slot_count}, lower={lower}, upper={upper}, total_free={get_total_free_space(page)}B)")
        for s_id in range(slot_count):
            off, length = struct.unpack_from("<BB", page, 3 + s_id * 2)
            if off == TOMBSTONE:
                print(f"     Slot {s_id}: <TOMBSTONE / DELETED>")
            else:
                text = page[off : off + length].decode("utf-8")
                print(f"     Slot {s_id} -> bytes[{off}:{off+length}] = '{text}'")
    print("=" * 60)

# ==========================================
# DEMO: 32-BYTE PAGES + STEP-BY-STEP VIEWER
# ==========================================
if __name__ == "__main__":
    if os.path.exists(DB_FILE):
        os.remove(DB_FILE)

    init_db()
    view_all_pages("INITIAL EMPTY DB (Only Page 0 exists)")

    # 1. Insert "Alice" (5B record + 2B slot) -> Creates Page 1 (22B free)
    c0 = insert_row("Alice")
    view_all_pages("AFTER INSERT 1: 'Alice'")

    # 2. Insert "Bob_1234" (8B record + 2B slot) -> Fits in Page 1 (12B free)
    c1 = insert_row("Bob_1234")
    view_all_pages("AFTER INSERT 2: 'Bob_1234'")

    # 3. This 11-byte record needs 13B including its slot, more than Page 1's 12B free.
    c2 = insert_row("Charlie_123")
    view_all_pages("AFTER INSERT 3: 'Charlie_123' (Formed Page 2!)")


    # 4. Delete "Bob_1234" at (1, 1) -> Its record bytes become reusable space.
    delete_row(c1)
    view_all_pages("AFTER DELETE: 'Bob_1234' at (1, 1)")

    # 5. Insert "Diana_OK" (8B) -> Reuses the deleted slot on Page 1.
    c3 = insert_row("Diana_OK")
    view_all_pages("AFTER INSERT 4: 'Diana_OK' (Reused Page 1, Slot 1!)")
