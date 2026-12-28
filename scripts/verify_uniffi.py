#!/usr/bin/env python3
"""Verify UniFFI contract version (0x1e) and all 59 checksum symbols in libartefact.so."""
import re
import subprocess
import sys

CONTRACT_VERSION_SYMBOL = "ffi_artefact_uniffi_contract_version"
EXPECTED_CONTRACT_VERSION = 0x1E

EXPECTED_CHECKSUMS = {
    "uniffi_artefact_checksum_constructor_mobilesession_new": 0xBE7C,
    "uniffi_artefact_checksum_constructor_photoeditor_new": 0x10DA,
    "uniffi_artefact_checksum_func_digital_id_info": 0xFFFF,
    "uniffi_artefact_checksum_func_engine_version": 0xEDD0,
    "uniffi_artefact_checksum_func_file_thumbnail": 0x14F1,
    "uniffi_artefact_checksum_func_init_logging": 0xC294,
    "uniffi_artefact_checksum_func_markdown_add_item": 0x6F16,
    "uniffi_artefact_checksum_func_markdown_insert_paragraph": 0x3FCC,
    "uniffi_artefact_checksum_func_markdown_open": 0x4BE8,
    "uniffi_artefact_checksum_func_markdown_remove": 0xFCE4,
    "uniffi_artefact_checksum_func_markdown_set_text": 0xEB0F,
    "uniffi_artefact_checksum_func_markdown_toggle_task": 0xB398,
    "uniffi_artefact_checksum_method_mobilesession_attachments": 0x538C,
    "uniffi_artefact_checksum_method_mobilesession_close": 0x6078,
    "uniffi_artefact_checksum_method_mobilesession_comments": 0x3824,
    "uniffi_artefact_checksum_method_mobilesession_document": 0x400B,
    "uniffi_artefact_checksum_method_mobilesession_documents": 0xE76E,
    "uniffi_artefact_checksum_method_mobilesession_execute": 0x1D6E,
    "uniffi_artefact_checksum_method_mobilesession_export_formats": 0x3403,
    "uniffi_artefact_checksum_method_mobilesession_export_office": 0x6CFA,
    "uniffi_artefact_checksum_method_mobilesession_find_in_page": 0xBD81,
    "uniffi_artefact_checksum_method_mobilesession_glyph_count": 0x4262,
    "uniffi_artefact_checksum_method_mobilesession_glyph_rect": 0xE128,
    "uniffi_artefact_checksum_method_mobilesession_links": 0x618A,
    "uniffi_artefact_checksum_method_mobilesession_nearest_glyph": 0x06F5,
    "uniffi_artefact_checksum_method_mobilesession_open": 0x1778,
    "uniffi_artefact_checksum_method_mobilesession_outline": 0x8D57,
    "uniffi_artefact_checksum_method_mobilesession_page_plain_text": 0xC13E,
    "uniffi_artefact_checksum_method_mobilesession_reading_blocks": 0xE7A2,
    "uniffi_artefact_checksum_method_mobilesession_release_memory": 0x4D1C,
    "uniffi_artefact_checksum_method_mobilesession_render_page": 0x8E0B,
    "uniffi_artefact_checksum_method_mobilesession_save_attachment": 0x30FB,
    "uniffi_artefact_checksum_method_mobilesession_save_office": 0xB65E,
    "uniffi_artefact_checksum_method_mobilesession_save_sound": 0x590D,
    "uniffi_artefact_checksum_method_mobilesession_set_locale": 0xE803,
    "uniffi_artefact_checksum_method_mobilesession_sheet_axes": 0x08E2,
    "uniffi_artefact_checksum_method_mobilesession_sheet_cells": 0x619D,
    "uniffi_artefact_checksum_method_mobilesession_sheet_charts": 0x566A,
    "uniffi_artefact_checksum_method_mobilesession_sheet_command": 0x7546,
    "uniffi_artefact_checksum_method_mobilesession_sheet_find": 0x7586,
    "uniffi_artefact_checksum_method_mobilesession_sheet_input": 0xBD46,
    "uniffi_artefact_checksum_method_mobilesession_sheet_merges": 0xEB0A,
    "uniffi_artefact_checksum_method_mobilesession_sheet_pictures": 0xD4DD,
    "uniffi_artefact_checksum_method_mobilesession_sheet_set_cell": 0xC0C1,
    "uniffi_artefact_checksum_method_mobilesession_sheet_stats": 0x2343,
    "uniffi_artefact_checksum_method_mobilesession_sheets": 0x9887,
    "uniffi_artefact_checksum_method_mobilesession_signer_certificate": 0xC355,
    "uniffi_artefact_checksum_method_mobilesession_slide_notes": 0xC14C,
    "uniffi_artefact_checksum_method_mobilesession_text_of": 0x5E30,
    "uniffi_artefact_checksum_method_mobilesession_tools": 0x3655,
    "uniffi_artefact_checksum_method_mobilesession_widgets": 0x451F,
    "uniffi_artefact_checksum_method_mobilesession_word_at": 0xB38C,
    "uniffi_artefact_checksum_method_mobilesession_word_caret": 0x5776,
    "uniffi_artefact_checksum_method_mobilesession_word_command": 0x20EF,
    "uniffi_artefact_checksum_method_mobilesession_word_paragraph_at": 0xF3A4,
    "uniffi_artefact_checksum_method_photoeditor_export_jpeg": 0xD2A6,
    "uniffi_artefact_checksum_method_photoeditor_release": 0x47EA,
    "uniffi_artefact_checksum_method_photoeditor_render": 0x9674,
}

EXTRA_EXPECTED_SYMBOLS = {
    "uniffi_artefact_checksum_method_mobilesession_text_rects",
}


def load_dynsyms(so_path: str) -> dict[str, tuple[int, int]]:
    out = subprocess.check_output(["readelf", "-sW", "--dyn-syms", so_path], text=True)
    syms = {}
    for line in out.splitlines():
        parts = line.split()
        if len(parts) >= 8 and parts[6] != "UND" and parts[3] == "FUNC":
            addr = int(parts[1], 16)
            size = int(parts[2], 0)
            name = parts[7].split("@")[0]
            syms[name] = (addr, size)
    return syms


def read_u16_return(so_path: str, objdump: str, addr: int, size: int) -> int | None:
    stop = addr + max(size, 16)
    out = subprocess.check_output(
        [objdump, "--print-imm-hex", "-d", f"--start-address={hex(addr)}", f"--stop-address={hex(stop)}", so_path],
        text=True,
    )
    for line in out.splitlines():
        if re.search(r"\bmov\s+w0,\s*wzr\b", line):
            return 0
        m = re.search(r"\bmovz?\s+w0,\s*#(-?(?:0x[0-9a-fA-F]+|\d+))", line)
        if m:
            return int(m.group(1), 0) & 0xFFFF
        m = re.search(r"\bmovn\s+w0,\s*#(-?(?:0x[0-9a-fA-F]+|\d+))", line)
        if m:
            return (~int(m.group(1), 0)) & 0xFFFF
        m = re.search(r"\borr\s+w0,\s*wzr,\s*#(-?(?:0x[0-9a-fA-F]+|\d+))", line)
        if m:
            return int(m.group(1), 0) & 0xFFFF
        if re.search(r"\bret\b", line):
            break
    return None


def main():
    if len(sys.argv) != 3:
        sys.exit(f"Usage: {sys.argv[0]} <libartefact.so> <llvm-objdump>")
    so_path, objdump = sys.argv[1], sys.argv[2]
    syms = load_dynsyms(so_path)
    failed = False

    if CONTRACT_VERSION_SYMBOL not in syms:
        print(f"[FAIL] Missing {CONTRACT_VERSION_SYMBOL}")
        failed = True
    else:
        cv = read_u16_return(so_path, objdump, *syms[CONTRACT_VERSION_SYMBOL])
        if cv == EXPECTED_CONTRACT_VERSION:
            print(f"[OK] contract_version = 0x{cv:02x} ({cv})")
        else:
            print(f"[FAIL] contract_version = {cv} (expected 0x{EXPECTED_CONTRACT_VERSION:02x})")
            failed = True

    actual_cs = {s for s in syms if s.startswith("uniffi_artefact_checksum_")}
    expected_cs = set(EXPECTED_CHECKSUMS.keys()) | EXTRA_EXPECTED_SYMBOLS
    missing = sorted(expected_cs - actual_cs)
    extra = sorted(actual_cs - expected_cs)
    print(f"Checksum symbols found: {len(actual_cs)} (expected {len(expected_cs)})")
    if missing:
        print("[FAIL] Missing checksum symbols:", missing)
        failed = True
    if extra:
        print("[FAIL] Unexpected extra checksum symbols:", extra)
        failed = True

    mismatches = []
    for name, want in sorted(EXPECTED_CHECKSUMS.items()):
        if name not in syms:
            continue
        got = read_u16_return(so_path, objdump, *syms[name])
        if got != want:
            mismatches.append((name, want, got))

    if mismatches:
        print(f"[FAIL] {len(mismatches)} checksum value mismatch(es):")
        for name, want, got in mismatches:
            got_s = f"0x{got:04x}" if got is not None else "UNKNOWN"
            print(f"  {name}: got {got_s}, expected 0x{want:04x}")
        failed = True
    else:
        print(f"[OK] All {len(EXPECTED_CHECKSUMS)} known checksum values MATCH PrintX_V8.8!")

    for name in sorted(EXTRA_EXPECTED_SYMBOLS):
        if name in syms:
            got = read_u16_return(so_path, objdump, *syms[name])
            print(f"[INFO] {name} = {f'0x{got:04x}' if got is not None else 'UNKNOWN'} (verify locally)")

    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
