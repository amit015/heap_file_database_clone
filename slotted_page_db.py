import struct

page = bytearray(40)

struct.pack_into("<BBB", page, 0, 0, 3, len(page))

def add_record(page, text):
    slot_count, lower, upper = struct.unpack_from("<BBB", page, 0)
    raw_text = text.encode("utf-8")

    if lower + 2 + len(raw_text) > upper:
        raise ValueError("Not enough space on page for record and slot entry")

    new_upper = upper - len(raw_text)
    page[new_upper:upper] = raw_text

    # Adding the new slot entry for the record
    struct.pack_into("<BB", page, lower, new_upper, len(raw_text))

    # Update the header with the new slot count, lower, and upper values
    struct.pack_into("<BBB", page, 0, slot_count + 1, lower + 2, new_upper)
    return slot_count

def read_record(page, slot_id):
  # Calculate the position of the slot entry in the page
  slot_pos = 3 + (slot_id * 2)
  offset, length = struct.unpack_from("<BB", page, slot_pos)
  return page[offset:offset + length].decode("utf-8")

s0 = add_record(page, "Hello")
s1 = add_record(page, "World")
s2 = add_record(page, "MySQL")
s3 = add_record(page, "PostgreSQL")


print(read_record(page, s0))  # Output: Hello
print(read_record(page, s1))  # Output: World
print(read_record(page, s2))  # Output: MySQL
print(read_record(page, s3))  # Output: PostgreSQL
print(list(page))