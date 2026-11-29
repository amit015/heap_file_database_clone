import struct

# Create Page 0 (32 bytes) and set num_pages = 0 at byte 0
dir_page = bytearray(32)
struct.pack_into("<B", dir_page, 0, 0)

def update_directory(dir_page, target_page_id, free_bytes):
    (num_pages,) = struct.unpack_from("<B", dir_page, 0)

    for i in range(num_pages):
        pos = 1 + (i * 2)
        page_id, _ = struct.unpack_from("<BB", dir_page, pos)
        if page_id == target_page_id:
            struct.pack_into("<BB", dir_page, pos, page_id, free_bytes)
            return

    new_pos = 1 + (num_pages * 2)
    struct.pack_into("<BB", dir_page, new_pos, target_page_id, free_bytes)
    struct.pack_into("<B", dir_page, 0, num_pages + 1)

def find_page_with_space(dir_page, required_space):
    (num_pages,) = struct.unpack_from("<B", dir_page, 0)

    for i in range(num_pages):
        pos = 1 + (i * 2)
        page_id, free_bytes = struct.unpack_from("<BB", dir_page, pos)
        if free_bytes >= required_space:
            return page_id

    return None

# --- TEST PAGE 0 DIRECTORY ---
update_directory(dir_page, target_page_id=1, free_bytes=20)
update_directory(dir_page, target_page_id=2, free_bytes=24)

print("Which page can fit a 24-byte record? -> Page", find_page_with_space(dir_page, 24))

print("Raw Page 0 bytes:", list(dir_page[0:32]))