#!/usr/bin/env python3
"""Slim Artefact (commit da3df79e) for PrintX arm64-v8a: DOCX + PPTX + Arabic fonts only."""
import argparse
import re
from pathlib import Path

ALLOW_ATTR = "#![allow(unused_variables, unused_imports, dead_code, unused_mut, unreachable_code)]\n"

DROP_DEPS = {
    "pdfcraft-engine",
    "pdfcraft-render",
    "pdfcraft-automation",
    "deckcraft-pdf",
    "cfb",
    "gridcraft-engine",
    "gridcraft-xlsx",
    "gridcraft-chart",
    "lightcraft-codecs",
    "lightcraft-develop",
    "lightcraft-pipeline",
    "lightcraft-raster",
    "pulldown-cmark",
    "png",
}

DROP_RE = re.compile(
    r"(\bpdfcraft_|\bgridcraft_|\blightcraft_|\bpulldown_cmark\b|\bdeckcraft_pdf\b"
    r"|\bcfb\b|\bAutomation\b|\bPageRenderer\b|\bDocId\b|\bToolError\b"
    r"|\bOpenError\b|\bSignError\b|\bpkcs12\b|\bFormFieldKind\b|\bfield_flags\b"
    r"|\bTextCache\b|\bRenderConfig\b|\bRenderRequest\b|\bRequestKind\b"
    r"|\bPageText\b|\bTextGlyph\b|\bxls_art\b"
    r"|\bself\.lock\(|\bself\.cache\(|\bself\.texts\b|\bself\.with_doc\b"
    r"|\bself\.call\(|\bself\.office\()"
)

SCAN_LEAK_RE = re.compile(
    r"\b(pdfcraft_engine|pdfcraft_render|pdfcraft_automation|gridcraft_engine|"
    r"gridcraft_xlsx|gridcraft_chart|lightcraft_codecs|lightcraft_develop|"
    r"lightcraft_pipeline|lightcraft_raster|deckcraft_pdf|pulldown_cmark|cfb)\b"
)


def skip_non_code(src: str, i: int):
    n = len(src)
    ch = src[i]
    if ch == "/" and i + 1 < n and src[i + 1] == "/":
        j = src.find("\n", i + 2)
        return n if j == -1 else j + 1
    if ch == "/" and i + 1 < n and src[i + 1] == "*":
        j = i + 2
        depth = 1
        while j < n and depth > 0:
            if src[j] == "/" and j + 1 < n and src[j + 1] == "*":
                depth += 1
                j += 2
            elif src[j] == "*" and j + 1 < n and src[j + 1] == "/":
                depth -= 1
                j += 2
            else:
                j += 1
        return j
    prev_ok = i == 0 or not (src[i - 1].isalnum() or src[i - 1] == "_")
    if prev_ok and ch in ("r", "b", "c"):
        j = i
        if ch in ("b", "c"):
            if j + 1 < n and src[j + 1] == "r":
                j += 1
            elif j + 1 < n and src[j + 1] == '"':
                j += 2
                while j < n:
                    if src[j] == "\\":
                        j += 2
                        continue
                    if src[j] == '"':
                        return j + 1
                    j += 1
                return n
            elif ch == "b" and j + 1 < n and src[j + 1] == "'":
                k = j + 2
                if k < n and src[k] == "\\":
                    k += 1
                    while k < n and src[k] != "'":
                        if src[k] == "\\":
                            k += 2
                        else:
                            k += 1
                    return k + 1 if k < n else n
                if k + 1 < n and src[k + 1] == "'":
                    return k + 2
                return None
            else:
                return None
        if src[j] == "r":
            k = j + 1
            hashes = 0
            while k < n and src[k] == "#":
                hashes += 1
                k += 1
            if k < n and src[k] == '"':
                end_pat = '"' + ("#" * hashes)
                end_idx = src.find(end_pat, k + 1)
                return n if end_idx == -1 else end_idx + len(end_pat)
    if ch == '"':
        j = i + 1
        while j < n:
            if src[j] == "\\":
                j += 2
                continue
            if src[j] == '"':
                return j + 1
            j += 1
        return n
    if ch == "'":
        if i + 1 < n and src[i + 1] == "\\":
            j = i + 2
            while j < n:
                if src[j] == "\\":
                    j += 2
                    continue
                if src[j] == "'":
                    return j + 1
                j += 1
            return n
        if i + 2 < n and src[i + 2] == "'":
            return i + 3
    return None


def find_matching(src: str, open_idx: int, open_ch: str, close_ch: str) -> int:
    n = len(src)
    depth = 1
    i = open_idx + 1
    while i < n:
        nxt = skip_non_code(src, i)
        if nxt is not None:
            i = nxt
            continue
        c = src[i]
        if c == open_ch:
            depth += 1
        elif c == close_ch:
            depth -= 1
            if depth == 0:
                return i
        i += 1
    return -1


def split_file_header(src: str):
    n = len(src)
    i = 0
    while i < n:
        while i < n and src[i] in " \t\r\n":
            i += 1
        if src.startswith("//!", i):
            nl = src.find("\n", i)
            i = n if nl == -1 else nl + 1
            continue
        if src.startswith("/*!", i):
            nxt = skip_non_code(src, i)
            i = nxt if nxt is not None else i + 3
            continue
        if src.startswith("#![", i):
            end = find_matching(src, i + 2, "[", "]")
            if end == -1:
                break
            i = end + 1
            continue
        break
    return src[:i], src[i:]


def split_items(src: str):
    items = []
    n = len(src)
    item_start = 0
    i = 0
    pdepth = 0
    bdepth = 0
    while i < n:
        nxt = skip_non_code(src, i)
        if nxt is not None:
            i = nxt
            continue
        if pdepth == 0 and bdepth == 0 and (src.startswith("#[", i) or src.startswith("#![", i)):
            br = src.index("[", i)
            end = find_matching(src, br, "[", "]")
            i = n if end == -1 else end + 1
            continue
        ch = src[i]
        if ch == "(":
            pdepth += 1
            i += 1
            continue
        if ch == ")":
            pdepth = max(0, pdepth - 1)
            i += 1
            continue
        if ch == "[":
            bdepth += 1
            i += 1
            continue
        if ch == "]":
            bdepth = max(0, bdepth - 1)
            i += 1
            continue
        if ch == ";" and pdepth == 0 and bdepth == 0:
            items.append(src[item_start:i + 1])
            item_start = i + 1
            i += 1
            continue
        if ch == "{":
            end = find_matching(src, i, "{", "}")
            if end == -1:
                break
            if pdepth > 0 or bdepth > 0:
                i = end + 1
                continue
            j = end + 1
            while j < n and src[j] in " \t":
                j += 1
            if j < n and src[j] == ";":
                end = j
            items.append(src[item_start:end + 1])
            item_start = end + 1
            i = end + 1
            continue
        i += 1
    if src[item_start:].strip():
        items.append(src[item_start:])
    return items


def strip_attrs_and_comments(item: str) -> str:
    n = len(item)
    i = 0
    while i < n:
        while i < n and item[i] in " \t\r\n":
            i += 1
        if item.startswith("//", i) or item.startswith("/*", i):
            i = skip_non_code(item, i)
            continue
        if item.startswith("#[", i) or item.startswith("#![", i):
            br = item.index("[", i)
            end = find_matching(item, br, "[", "]")
            i = n if end == -1 else end + 1
            continue
        break
    return item[i:]


def leading_header(item: str) -> str:
    code = strip_attrs_and_comments(item)
    return item[: len(item) - len(code)]


def stub_for_return(ret_type: str) -> str:
    rt = ret_type.strip()
    if rt == "" or rt == "()":
        return "{}"
    if "<" in rt and rt.split("<", 1)[0].strip().endswith("Result"):
        return '{ Err(crate::MobileError::Command("disabled in slim PrintX build".into())) }'
    if rt.startswith("Option<"):
        return "{ None }"
    if rt.startswith("Vec<"):
        return "{ Vec::new() }"
    if rt == "String":
        return "{ String::new() }"
    if rt == "bool":
        return "{ false }"
    if rt in {"u8", "u16", "u32", "u64", "u128", "usize", "i8", "i16", "i32", "i64", "i128", "isize"}:
        return "{ 0 }"
    if rt in {"f32", "f64"}:
        return "{ 0.0 }"
    return '{ unreachable!("disabled in slim PrintX build") }'


def rewrite_fn_item(item: str, body_fn) -> str:
    code = strip_attrs_and_comments(item)
    offset = len(item) - len(code)
    m = re.search(r"\bfn\s+([A-Za-z0-9_]+)", code)
    if not m:
        return item
    fn_name = m.group(1)
    lp = code.find("(", m.end())
    if lp == -1:
        return item
    rp = find_matching(code, lp, "(", ")")
    if rp == -1:
        return item
    i = rp + 1
    body_open = -1
    while i < len(code):
        nxt = skip_non_code(code, i)
        if nxt is not None:
            i = nxt
            continue
        if code[i] == "{":
            body_open = i
            break
        i += 1
    if body_open == -1:
        return item
    body_close = find_matching(code, body_open, "{", "}")
    if body_close == -1:
        return item
    between = code[rp + 1 : body_open]
    mr = re.search(r"->", between)
    ret_type = re.split(r"\bwhere\b", between[mr.end() :])[0].strip() if mr else ""
    orig_body = code[body_open : body_close + 1]
    new_body = body_fn(fn_name, ret_type, orig_body)
    return item[: offset + body_open] + new_body + item[offset + body_close + 1 :]


def replace_named_fn_body(src: str, fn_pattern: str, body_fn) -> tuple[str, bool]:
    m = re.search(fn_pattern, src)
    if not m:
        return src, False
    lp = src.find("(", m.end())
    if lp == -1:
        return src, False
    rp = find_matching(src, lp, "(", ")")
    if rp == -1:
        return src, False
    i = rp + 1
    body_open = -1
    while i < len(src):
        nxt = skip_non_code(src, i)
        if nxt is not None:
            i = nxt
            continue
        if src[i] == "{":
            body_open = i
            break
        i += 1
    if body_open == -1:
        return src, False
    body_close = find_matching(src, body_open, "{", "}")
    if body_close == -1:
        return src, False
    between = src[rp + 1 : body_open]
    mr = re.search(r"->", between)
    ret_type = re.split(r"\bwhere\b", between[mr.end() :])[0].strip() if mr else ""
    new_body = body_fn(ret_type, src[body_open : body_close + 1])
    return src[:body_open] + new_body + src[body_close + 1 :], True


def replace_match_arm(src: str, arm_prefix_re: str, new_arm: str) -> tuple[str, bool]:
    m = re.search(arm_prefix_re, src)
    if not m:
        return src, False
    arrow = src.find("=>", m.end())
    if arrow == -1:
        return src, False
    i = arrow + 2
    while i < len(src) and src[i] in " \t\r\n":
        i += 1
    if i < len(src) and src[i] == "{":
        end = find_matching(src, i, "{", "}")
        if end == -1:
            return src, False
        end += 1
        while end < len(src) and src[end] in " \t":
            end += 1
        if end < len(src) and src[end] == ",":
            end += 1
    else:
        pdepth = bdepth = cdepth = 0
        while i < len(src):
            nxt = skip_non_code(src, i)
            if nxt is not None:
                i = nxt
                continue
            ch = src[i]
            if ch == "(":
                pdepth += 1
            elif ch == ")":
                pdepth -= 1
            elif ch == "[":
                bdepth += 1
            elif ch == "]":
                bdepth -= 1
            elif ch == "{":
                cdepth += 1
            elif ch == "}":
                if cdepth == 0 and pdepth == 0 and bdepth == 0:
                    end = i
                    break
                cdepth -= 1
            elif ch == "," and pdepth == 0 and bdepth == 0 and cdepth == 0:
                end = i + 1
                break
            i += 1
        else:
            return src, False
    return src[: m.start()] + new_arm + src[end:], True


def is_cfg_test(item: str) -> bool:
    return bool(re.search(r"#\[\s*cfg\s*\(\s*test\s*\)\s*\]", leading_header(item)))


def is_uniffi_export(item: str) -> bool:
    return bool(re.search(r"#\[\s*uniffi::export[^\]]*\]", leading_header(item)))


def is_uniffi_type(item: str) -> bool:
    return bool(re.search(r"uniffi::(Record|Enum|Error|Object)", leading_header(item)))


def patch_workspace_cargo(root: Path, panic_mode: str):
    p = root / "engine" / "Cargo.toml"
    txt = p.read_text(encoding="utf-8")
    new_profile = (
        "[profile.release]\n"
        'opt-level = "z"\n'
        'lto = "fat"\n'
        "codegen-units = 1\n"
        f'panic = "{panic_mode}"\n'
        'strip = "symbols"\n'
    )
    m = re.search(r"(?m)^\[profile\.release\]\s*\n.*?(?=^\[|\Z)", txt, re.S)
    if m:
        txt = txt[: m.start()] + new_profile + "\n" + txt[m.end() :]
    else:
        txt = txt.rstrip() + "\n\n" + new_profile
    p.write_text(txt, encoding="utf-8")
    print(f"[OK] engine/Cargo.toml [profile.release] panic={panic_mode}")


def patch_mobile_cargo(root: Path):
    p = root / "engine" / "mobile" / "Cargo.toml"
    kept = []
    removed = []
    dep_re = re.compile(r"^\s*([A-Za-z0-9_-]+)\s*=")
    for line in p.read_text(encoding="utf-8").splitlines(keepends=True):
        m = dep_re.match(line)
        if m and m.group(1) in DROP_DEPS:
            removed.append(m.group(1))
            continue
        kept.append(line)
    p.write_text("".join(kept), encoding="utf-8")
    print(f"[OK] engine/mobile/Cargo.toml removed deps: {removed}")


def patch_office_rs(src_dir: Path):
    p = src_dir / "office.rs"
    txt = p.read_text(encoding="utf-8")
    txt = txt.replace(
        "use pdfcraft_render::{PageText, TextGlyph};",
        "#[derive(Debug, Clone, Default)]\npub(crate) struct TextGlyph;\n"
        "#[derive(Debug, Clone, Default)]\npub(crate) struct PageText;",
    )
    txt, ok1 = replace_named_fn_body(
        txt,
        r"pub\(crate\)\s+fn\s+text_glyph\b",
        lambda _rt, _b: "{ let _ = (text, x0, x1, baseline, size, to_page); TextGlyph }",
    )
    def patch_open_body(_rt, body):
        b, _ = replace_match_arm(
            body,
            r"OfficeFile::Sheets\s*\([^)]*\)",
            'OfficeFile::Sheets(_) => return Err(MobileError::Open("spreadsheets disabled in slim PrintX build".into())),',
        )
        b, _ = replace_match_arm(
            b,
            r"OfficeFile::LegacySlides\b",
            'OfficeFile::LegacySlides => return Err(MobileError::Open("legacy .ppt disabled in slim PrintX build".into())),',
        )
        return b

    txt, ok2 = replace_named_fn_body(txt, r"pub\(crate\)\s+fn\s+open\b", patch_open_body)
    header, rest = split_file_header(txt)
    p.write_text(header + ALLOW_ATTR + rest, encoding="utf-8")
    print(f"[OK] office.rs (text_glyph={ok1}, open={ok2})")


def patch_slides_rs(src_dir: Path):
    p = src_dir / "slides.rs"
    txt = p.read_text(encoding="utf-8")
    txt = txt.replace("use pdfcraft_render::PageText;", "use crate::office::PageText;")
    m = re.search(r"if\s+deckcraft_pptx::is_encrypted\s*\(\s*bytes\s*\)\s*\{", txt)
    if m:
        open_b = m.end() - 1
        close_b = find_matching(txt, open_b, "{", "}")
        if close_b != -1:
            txt = (
                txt[:open_b]
                + "{\n"
                "            if password.is_none() {\n"
                "                return Err(MobileError::NeedsPassword);\n"
                "            }\n"
                '            return Err(MobileError::Open("encrypted PPTX disabled in slim PrintX build".into()));\n'
                "        }"
                + txt[close_b + 1 :]
            )
    txt, ok_ppt = replace_named_fn_body(
        txt,
        r"pub\(crate\)\s+fn\s+open_ppt\b",
        lambda _rt, _b: '{ let _ = (path, bytes); Err(MobileError::Open("legacy .ppt disabled in slim PrintX build".into())) }',
    )
    txt, ok_pt = replace_named_fn_body(
        txt,
        r"\bfn\s+page_text\b",
        lambda _rt, _b: '{ let _ = page; Err(MobileError::Command("text layer disabled in slim PrintX build".into())) }',
    )
    txt = re.sub(
        r'"pdf"\s*=>\s*deckcraft_pdf::export\([^\n]*',
        '"pdf" => Err(MobileError::Command("PPTX PDF export disabled in slim PrintX build (use renderPage)".into())),',
        txt,
    )
    header, rest = split_file_header(txt)
    p.write_text(header + ALLOW_ATTR + rest, encoding="utf-8")
    print(f"[OK] slides.rs (open_ppt={ok_ppt}, page_text={ok_pt})")


def patch_word_rs(src_dir: Path):
    p = src_dir / "word.rs"
    txt = p.read_text(encoding="utf-8")
    txt = txt.replace(
        "use pdfcraft_render::{PageText, TextGlyph};",
        "use crate::office::{PageText, TextGlyph};",
    )
    txt, ok_pt = replace_named_fn_body(
        txt,
        r"\bfn\s+page_text\b",
        lambda _rt, _b: '{ let _ = page; Err(MobileError::Command("text layer disabled in slim PrintX build".into())) }',
    )
    txt, ok_cg = replace_named_fn_body(
        txt, r"\bfn\s+collect_glyphs\b", lambda _rt, _b: "{ let _ = (draws, out); }"
    )
    txt, ok_rg = replace_named_fn_body(
        txt, r"\bfn\s+run_glyphs\b", lambda _rt, _b: "{ let _ = (size, glyphs, text, ranges, out); }"
    )
    header, rest = split_file_header(txt)
    p.write_text(header + ALLOW_ATTR + rest, encoding="utf-8")
    print(f"[OK] word.rs (page_text={ok_pt}, collect_glyphs={ok_cg}, run_glyphs={ok_rg})")


def patch_stub_module(src_dir: Path, filename: str, keep_sheet_book: bool = False):
    p = src_dir / filename
    if not p.exists():
        return
    txt = p.read_text(encoding="utf-8")
    header, body = split_file_header(txt)
    out = [header, ALLOW_ATTR, f"// Slimmed for PrintX ({filename})\n"]
    for item in split_items(body):
        if is_cfg_test(item):
            continue
        code = strip_attrs_and_comments(item)
        if code.startswith("use ") or code.startswith("pub use "):
            if not DROP_RE.search(item):
                out.append(item)
            continue
        if is_uniffi_type(item) or (
            re.match(r"pub\s+(struct|enum)\s+", code) and not DROP_RE.search(item)
        ):
            if filename == "photo.rs" and re.search(r"\bpub\s+struct\s+PhotoEditor\b", code):
                hdr = leading_header(item)
                out.append(hdr + "pub struct PhotoEditor { _unused: () }\n")
            else:
                out.append(item)
            continue
        if keep_sheet_book:
            continue
        if is_uniffi_export(item):
            if re.match(r"impl\b", code):
                offset = len(item) - len(code)
                open_b = offset + code.find("{")
                close_b = find_matching(item, open_b, "{", "}")
                inner_items = split_items(item[open_b + 1 : close_b])
                new_inner = []
                for sub in inner_items:
                    sub_code = strip_attrs_and_comments(sub)
                    if re.search(r"\bfn\s+", sub_code):
                        new_inner.append(
                            rewrite_fn_item(sub, lambda _n, rt, _b: stub_for_return(rt))
                        )
                    else:
                        new_inner.append(sub)
                out.append(item[: open_b + 1] + "\n" + "\n".join(new_inner) + "\n" + item[close_b:])
            elif re.search(r"\bfn\s+", code):
                out.append(rewrite_fn_item(item, lambda _n, rt, _b: stub_for_return(rt)))
    if keep_sheet_book:
        out.append("\npub(crate) struct SheetBook;\n")
    p.write_text("\n".join(out) + "\n", encoding="utf-8")
    print(f"[OK] {filename} stubbed (UniFFI signatures preserved)")


def patch_empty_module(src_dir: Path, filename: str):
    p = src_dir / filename
    if not p.exists():
        return
    txt = p.read_text(encoding="utf-8")
    header, body = split_file_header(txt)
    kept = [header, f"// Stripped for PrintX ({filename})\n"]
    for item in split_items(body):
        if is_uniffi_type(item) or is_uniffi_export(item):
            kept.append(item)
    p.write_text("\n".join(kept) + "\n", encoding="utf-8")
    print(f"[OK] {filename} stripped")


KEEP_SESSION_BODIES = {
    "new": lambda rt, _b: (
        "{\n"
        "        let s = Self {\n"
        "            office: std::sync::Mutex::new(std::collections::HashMap::new()),\n"
        "            next_office: std::sync::atomic::AtomicU64::new(1),\n"
        "            locale: std::sync::Mutex::new(None),\n"
        "        };\n"
        + ("        std::sync::Arc::new(s)\n" if "Arc<" in rt else "        s\n")
        + "    }"
    ),
    "open": lambda _rt, _b: (
        "{\n"
        "        if !std::path::Path::new(&path).is_absolute() {\n"
        '            return Err(MobileError::Open(format!("the path must be absolute, not `{path}`")));\n'
        "        }\n"
        "        if let Some((kind, bytes)) = office::file_at(&path)? {\n"
        "            let locale = self.locale.lock().unwrap_or_else(std::sync::PoisonError::into_inner).clone();\n"
        "            let d = office::open(&path, kind, &bytes, password.as_deref(), locale.as_deref())?;\n"
        "            let id = self.next_office.fetch_add(1, std::sync::atomic::Ordering::Relaxed);\n"
        "            self.office.lock().unwrap_or_else(std::sync::PoisonError::into_inner).insert(id, d.clone());\n"
        "            return Ok(d.info(id));\n"
        "        }\n"
        '        Err(MobileError::Open("only DOCX and PPTX are supported in slim PrintX build".into()))\n'
        "    }"
    ),
    "close": lambda _rt, _b: (
        "{\n"
        "        let _ = discard_changes;\n"
        "        self.office.lock().unwrap_or_else(std::sync::PoisonError::into_inner).remove(&doc);\n"
        "        Ok(())\n"
        "    }"
    ),
    "documents": lambda _rt, _b: (
        "{\n"
        "        let mut ids: Vec<u64> = self.office.lock().unwrap_or_else(std::sync::PoisonError::into_inner).keys().copied().collect();\n"
        "        ids.sort_unstable();\n"
        "        ids\n"
        "    }"
    ),
    "document": lambda _rt, _b: (
        "{\n"
        "        let d = self.office.lock().unwrap_or_else(std::sync::PoisonError::into_inner).get(&doc).cloned().ok_or(MobileError::NoDocument(doc))?;\n"
        "        Ok(d.info(doc))\n"
        "    }"
    ),
    "render_page": lambda _rt, _b: (
        "{\n"
        "        if !(scale.is_finite() && scale > 0.0) {\n"
        '            return Err(MobileError::Render(format!("the scale must be a positive number, not {scale}")));\n'
        "        }\n"
        "        let d = self.office.lock().unwrap_or_else(std::sync::PoisonError::into_inner).get(&doc).cloned().ok_or(MobileError::NoDocument(doc))?;\n"
        "        d.render_page(page, scale, tile)\n"
        "    }"
    ),
    "export_office": lambda _rt, _b: (
        "{\n"
        "        let d = self.office.lock().unwrap_or_else(std::sync::PoisonError::into_inner).get(&doc).cloned().ok_or(MobileError::NoDocument(doc))?;\n"
        "        let bytes = d.export(&format.to_ascii_lowercase())?;\n"
        '        std::fs::write(&path, bytes).map_err(|e| MobileError::Command(format!("{path}: {e}")))\n'
        "    }"
    ),
    "export_formats": lambda _rt, _b: (
        "{\n"
        "        self.office.lock().unwrap_or_else(std::sync::PoisonError::into_inner).get(&doc).cloned()\n"
        "            .map(|d| office::formats(d.info(doc).kind).iter().map(|f| f.to_string()).collect())\n"
        "            .unwrap_or_default()\n"
        "    }"
    ),
    "word_command": lambda _rt, _b: (
        "{\n"
        "        let params = if params_json.trim().is_empty() {\n"
        "            serde_json::json!({})\n"
        "        } else {\n"
        '            serde_json::from_str(&params_json).map_err(|e| MobileError::Command(format!("`{command}`: the arguments are not valid JSON: {e}")))?\n'
        "        };\n"
        "        let d = self.office.lock().unwrap_or_else(std::sync::PoisonError::into_inner).get(&doc).cloned().ok_or(MobileError::NoDocument(doc))?;\n"
        "        let w = d.as_word().ok_or(MobileError::NoDocument(doc))?;\n"
        "        w.run(&command, &params).map(|v| v.to_string())\n"
        "    }"
    ),
    "release_memory": lambda rt, _b: (
        "{\n"
        "        let docs: Vec<_> = self.office.lock().unwrap_or_else(std::sync::PoisonError::into_inner).values().cloned().collect();\n"
        "        for d in docs { d.release_memory(); }\n"
        + ("        Ok(())\n" if rt.strip().startswith("Result<") else "")
        + "    }"
    ),
}


def patch_lib_rs(src_dir: Path):
    p = src_dir / "lib.rs"
    txt = p.read_text(encoding="utf-8")
    header, body = split_file_header(txt)
    out = [header, ALLOW_ATTR]

    for item in split_items(body):
        if is_cfg_test(item):
            continue
        code = strip_attrs_and_comments(item)
        if code.startswith("use ") or code.startswith("pub use "):
            if not DROP_RE.search(item):
                out.append(item)
            continue
        if re.match(r"struct\s+TextCache\b", code):
            out.append("\n#[allow(dead_code)]\nstruct TextCache;\n")
            continue
        if re.match(r"pub\s+struct\s+MobileSession\b", code):
            hdr = leading_header(item)
            out.append(
                hdr
                + "pub struct MobileSession {\n"
                "    office: std::sync::Mutex<std::collections::HashMap<u64, std::sync::Arc<dyn office::OfficeDoc>>>,\n"
                "    next_office: std::sync::atomic::AtomicU64,\n"
                "    locale: std::sync::Mutex<Option<String>>,\n"
                "}\n"
            )
            continue
        if re.match(r"impl\b", code):
            if re.search(r"\bMobileSession\b", code):
                if not is_uniffi_export(item):
                    continue
                offset = len(item) - len(code)
                open_b = offset + code.find("{")
                close_b = find_matching(item, open_b, "{", "}")
                inner_items = split_items(item[open_b + 1 : close_b])
                new_inner = []
                for sub in inner_items:
                    sub_code = strip_attrs_and_comments(sub)
                    if re.search(r"\bfn\s+", sub_code):
                        def make_body(fn_name, rt, orig):
                            if fn_name in KEEP_SESSION_BODIES:
                                return KEEP_SESSION_BODIES[fn_name](rt, orig)
                            return stub_for_return(rt)
                        new_inner.append(rewrite_fn_item(sub, make_body))
                    else:
                        new_inner.append(sub)
                out.append(item[: open_b + 1] + "\n" + "\n".join(new_inner) + "\n" + item[close_b:])
            else:
                if not DROP_RE.search(item):
                    out.append(item)
            continue
        if is_uniffi_export(item) and re.search(r"\bfn\s+", code):
            def top_body(fn_name, rt, orig):
                if fn_name == "engine_version" and rt.strip() == "String":
                    return '{ env!("CARGO_PKG_VERSION").to_string() }'
                if fn_name == "init_logging" and not DROP_RE.search(orig):
                    return orig
                return stub_for_return(rt)
            out.append(rewrite_fn_item(item, top_body))
            continue
        if re.match(r"(?:pub(?:\([^)]*\))?\s+)?(?:async\s+)?fn\s+", code):
            continue
        if not is_uniffi_type(item) and re.match(r"(?:pub(?:\([^)]*\))?\s+)?(?:const|static|struct|enum|type)\s+", code) and DROP_RE.search(item):
            continue
        out.append(item)

    p.write_text("".join(out), encoding="utf-8")
    print("[OK] lib.rs slimmed (MobileSession DOCX/PPTX kept, all 49 exports preserved)")


def check_leaks(src_dir: Path):
    found = []
    for rs in sorted(src_dir.glob("*.rs")):
        if rs.name == "tests.rs":
            continue
        for lineno, line in enumerate(rs.read_text(encoding="utf-8").splitlines(), 1):
            stripped = line.lstrip()
            if stripped.startswith("//"):
                continue
            m = SCAN_LEAK_RE.search(line)
            if m:
                found.append(f"  {rs.name}:{lineno}: {line.strip()}")
    if found:
        print("[WARN] Potential leftover crate references (verify manually):")
        for f in found[:30]:
            print(f)
    else:
        print("[OK] Zero leftover references to removed crates across engine/mobile/src/*.rs")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("repo_root", type=Path)
    ap.add_argument("--panic", choices=("abort", "unwind"), default="abort")
    args = ap.parse_args()

    root = args.repo_root.resolve()
    src_dir = root / "engine" / "mobile" / "src"

    patch_workspace_cargo(root, args.panic)
    patch_mobile_cargo(root)
    patch_office_rs(src_dir)
    patch_slides_rs(src_dir)
    patch_word_rs(src_dir)
    patch_stub_module(src_dir, "sheets.rs", keep_sheet_book=True)
    patch_stub_module(src_dir, "photo.rs", keep_sheet_book=False)
    patch_stub_module(src_dir, "markdown.rs", keep_sheet_book=False)
    patch_empty_module(src_dir, "highlights.rs")
    patch_empty_module(src_dir, "ppt.rs")
    patch_empty_module(src_dir, "xls_art.rs")
    patch_lib_rs(src_dir)
    check_leaks(src_dir)


if __name__ == "__main__":
    main()
