#!/usr/bin/env python3
"""Keep simulation NC axes (Test Axis X/Y/Z/Q) in sync with real NC axes
(Axis X/Y/Z/Q) inside the TwinCAT .tsproj file.

What is synced (real -> sim):
  1. <AxisPara>...</AxisPara> (verbatim: Dynamic, Velo, General/UnitName,
     TargetPosControl, BacklashCompensation, OtherSettings, etc.)
  2. <Controller ...>...</Controller> (verbatim when CtrType matches, e.g. 1)
  3. Hardware-independent logical fields of <Encoder>/<EncPara>:
       - <SoftEndMinControl ... />
       - <SoftEndMaxControl ... />
       - <Modulo ... />
       - RefPosition attribute on <Inc ... /> (merged with sim attributes such
         as RefSoftSyncMask; hardware scaling/polarity/ActPosCorrection are
         never copied to Simulation EncType="1").

What is NEVER touched:
  - <Axis> attributes (Id, AxisFolder, GroupId) and <Name>
  - <Encoder EncType="1"> type and <Vars>
  - <Drive DrvType="5"> (simulation drive) and <Vars>
  - All <Vars> / <Link> mappings

Usage:
  python tools/tc_sync_sim_axes.py            # sync drifted sim axes in-place
  python tools/tc_sync_sim_axes.py --check    # exit 1 if any sim axis drifted
  python tools/tc_sync_sim_axes.py --dry-run  # print changes without writing
"""

import argparse
import os
import re
import sys
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tc_common import REPO, load_config, repo_path

AXIS_BLOCK_RE = re.compile(r'(<Axis\b[^>]*>.*?</Axis>)', re.S)
NAME_RE = re.compile(r'<Name>([^<]+)</Name>')
TAG_BLOCK_RE_CACHE = {}

LOGICAL_ENCPARA_TAGS = ("SoftEndMinControl", "SoftEndMaxControl", "Modulo")


def _tag_re(tag):
    pat = TAG_BLOCK_RE_CACHE.get(tag)
    if pat is None:
        pat = re.compile(rf'(<{tag}\b[^>]*/>|<{tag}\b[^>]*>.*?</{tag}>)', re.S)
        TAG_BLOCK_RE_CACHE[tag] = pat
    return pat


def _reindent_block(block, target_indent):
    """Re-indent a multi-line XML block so its opening/closing tag uses
    target_indent while preserving relative child indentation."""
    lines = block.splitlines()
    if len(lines) <= 1:
        return block
    # Determine existing indent from closing line (opening line may start at col 0)
    close_line = lines[-1]
    base_indent = close_line[: len(close_line) - len(close_line.lstrip("\t "))]
    if base_indent == target_indent:
        return "\n".join(lines)
    out = [lines[0].lstrip("\t ")]
    for line in lines[1:]:
        if line.startswith(base_indent):
            out.append(target_indent + line[len(base_indent):])
        else:
            out.append(line)
    return "\n".join(out)


def _line_indent(text, pos):
    line_start = text.rfind("\n", 0, pos) + 1
    prefix = text[line_start:pos]
    return prefix[: len(prefix) - len(prefix.lstrip("\t "))]


def _extract_logical_encpara(real_axis_xml):
    """Extract logical (non-hardware) settings from real axis <Encoder>/<EncPara>."""
    ax_el = ET.fromstring(real_axis_xml)
    enc_para = ax_el.find("./Encoder/EncPara")
    logical_children = {}
    ref_position = None
    if enc_para is not None:
        for tag in LOGICAL_ENCPARA_TAGS:
            child = enc_para.find(tag)
            if child is not None:
                logical_children[tag] = dict(child.attrib)
        inc = enc_para.find("Inc")
        if inc is not None and "RefPosition" in inc.attrib:
            ref_position = inc.attrib["RefPosition"]
    return logical_children, ref_position


def _format_self_closing(tag, attrib):
    if not attrib:
        return f"<{tag}/>"
    attrs = " ".join(f'{k}="{v}"' for k, v in attrib.items())
    return f"<{tag} {attrs}/>"


def _sync_encoder_block(sim_enc_block, real_axis_xml, enc_indent):
    """Update logical <EncPara> children inside sim <Encoder> block while
    preserving EncType, RefSoftSyncMask, and <Vars>."""
    logical_children, ref_position = _extract_logical_encpara(real_axis_xml)
    enc_el = ET.fromstring(sim_enc_block)
    sim_enc_para = enc_el.find("EncPara")

    # Preserve sim-only attributes on <Inc> (e.g. RefSoftSyncMask)
    sim_inc_attrib = {}
    if sim_enc_para is not None:
        sim_inc = sim_enc_para.find("Inc")
        if sim_inc is not None:
            for k, v in sim_inc.attrib.items():
                if k != "RefPosition":
                    sim_inc_attrib[k] = v

    if ref_position is not None:
        # Place RefPosition first (matching TwinCAT order), keep sim-only attrs
        merged_inc = {"RefPosition": ref_position}
        merged_inc.update(sim_inc_attrib)
        sim_inc_attrib = merged_inc

    # Build desired <EncPara> XML lines (or None if completely empty)
    para_indent = enc_indent + "\t"
    child_indent = para_indent + "\t"
    child_lines = []
    for tag in LOGICAL_ENCPARA_TAGS:
        if tag in logical_children:
            child_lines.append(child_indent + _format_self_closing(tag, logical_children[tag]))
    if sim_inc_attrib:
        child_lines.append(child_indent + _format_self_closing("Inc", sim_inc_attrib))

    desired_encpara = None
    if child_lines:
        desired_encpara = (
            "<EncPara>\n"
            + "\n".join(child_lines)
            + f"\n{para_indent}</EncPara>"
        )

    m_ep = _tag_re("EncPara").search(sim_enc_block)
    if desired_encpara is None:
        if m_ep is None:
            return sim_enc_block, False
        # Remove empty <EncPara> line(s)
        start = sim_enc_block.rfind("\n", 0, m_ep.start())
        if start == -1:
            start = m_ep.start()
        return sim_enc_block[:start] + sim_enc_block[m_ep.end():], True

    if m_ep is not None:
        cur_ep = m_ep.group(1)
        if cur_ep == desired_encpara:
            return sim_enc_block, False
        return sim_enc_block[:m_ep.start()] + desired_encpara + sim_enc_block[m_ep.end():], True

    # Insert <EncPara> right after opening <Encoder ...> tag
    open_end = sim_enc_block.find(">")
    if open_end == -1:
        return sim_enc_block, False
    inserted = (
        sim_enc_block[: open_end + 1]
        + f"\n{para_indent}"
        + desired_encpara
        + sim_enc_block[open_end + 1 :]
    )
    return inserted, True


def _sync_axis_block(real_xml, sim_xml):
    """Return (new_sim_xml, list_of_changed_sections)."""
    changes = []
    out = sim_xml

    # 1. Sync <AxisPara>
    m_real_ap = _tag_re("AxisPara").search(real_xml)
    m_sim_ap = _tag_re("AxisPara").search(out)
    if m_real_ap and m_sim_ap:
        sim_indent = _line_indent(out, m_sim_ap.start())
        desired_ap = _reindent_block(m_real_ap.group(1), sim_indent)
        if m_sim_ap.group(1) != desired_ap:
            out = out[:m_sim_ap.start()] + desired_ap + out[m_sim_ap.end():]
            changes.append("AxisPara")

    # 2. Sync <Controller> (only if CtrType matches)
    m_real_ct = _tag_re("Controller").search(real_xml)
    m_sim_ct = _tag_re("Controller").search(out)
    if m_real_ct and m_sim_ct:
        real_ct_el = ET.fromstring(m_real_ct.group(1))
        sim_ct_el = ET.fromstring(m_sim_ct.group(1))
        if real_ct_el.attrib.get("CtrType") == sim_ct_el.attrib.get("CtrType"):
            sim_indent = _line_indent(out, m_sim_ct.start())
            desired_ct = _reindent_block(m_real_ct.group(1), sim_indent)
            if m_sim_ct.group(1) != desired_ct:
                out = out[:m_sim_ct.start()] + desired_ct + out[m_sim_ct.end():]
                changes.append("Controller")

    # 3. Sync logical <Encoder>/<EncPara> fields
    m_sim_enc = _tag_re("Encoder").search(out)
    if m_sim_enc:
        enc_indent = _line_indent(out, m_sim_enc.start())
        new_enc, enc_changed = _sync_encoder_block(m_sim_enc.group(1), real_xml, enc_indent)
        if enc_changed:
            out = out[:m_sim_enc.start()] + new_enc + out[m_sim_enc.end():]
            changes.append("Encoder.EncPara(logical)")

    return out, changes


def discover_pairs(axes_by_name, cfg):
    """Return list of (real_name, sim_name) pairs.
    Uses .tcdevloop.json simAxisPairs if present, else auto-matches
    'Test Axis <suffix>' -> 'Axis <suffix>'."""
    explicit = cfg.get("simAxisPairs")
    if isinstance(explicit, dict) and explicit:
        return [(r, s) for r, s in explicit.items()
                if r in axes_by_name and s in axes_by_name]

    pairs = []
    for name in sorted(axes_by_name):
        if name.startswith("Test Axis "):
            real_name = name[len("Test "):]
            if real_name in axes_by_name:
                pairs.append((real_name, name))
    return pairs


def main():
    ap = argparse.ArgumentParser(description="Sync simulation NC axis parameters from real NC axes.")
    ap.add_argument("--check", action="store_true",
                    help="verify sync without modifying .tsproj (exit 1 on drift)")
    ap.add_argument("--dry-run", action="store_true",
                    help="show what would change without modifying .tsproj")
    ap.add_argument("--tsproj", default=None, help="override .tsproj path")
    args = ap.parse_args()

    cfg = load_config()
    tsproj_path = args.tsproj or repo_path("tsproj", cfg)
    if not tsproj_path or not os.path.isfile(tsproj_path):
        print(f"tc_sync_sim_axes: tsproj not found: {tsproj_path}", file=sys.stderr)
        return 2

    raw_bytes = open(tsproj_path, "rb").read()
    has_bom = raw_bytes[:3] == b"\xef\xbb\xbf"
    has_crlf = b"\r\n" in raw_bytes
    text = raw_bytes.decode("utf-8-sig").replace("\r\n", "\n")

    # Locate all <Axis> blocks
    axes_by_name = {}
    axis_spans = {}
    for m in AXIS_BLOCK_RE.finditer(text):
        blk = m.group(1)
        nm = NAME_RE.search(blk)
        if nm:
            name = nm.group(1)
            axes_by_name[name] = blk
            axis_spans[name] = (m.start(1), m.end(1))

    pairs = discover_pairs(axes_by_name, cfg)
    if not pairs:
        print("tc_sync_sim_axes: no real/sim axis pairs found, nothing to do")
        return 0

    replacements = []
    drifted = []
    for real_name, sim_name in pairs:
        new_sim_xml, changes = _sync_axis_block(axes_by_name[real_name], axes_by_name[sim_name])
        if changes:
            drifted.append((real_name, sim_name, changes))
            s, e = axis_spans[sim_name]
            replacements.append((s, e, new_sim_xml))

    if not drifted:
        print(f"tc_sync_sim_axes: all {len(pairs)} sim axes in sync with real axes, nothing to do")
        return 0

    for real_name, sim_name, changes in drifted:
        print(f"  {real_name} -> {sim_name}: {', '.join(changes)}")

    if args.check:
        print(f"tc_sync_sim_axes: FAIL ({len(drifted)}/{len(pairs)} sim axes out of sync; run `python tools/tc_sync_sim_axes.py`)")
        return 1

    if args.dry_run:
        print(f"tc_sync_sim_axes: DRY-RUN ({len(drifted)}/{len(pairs)} sim axes would be updated)")
        return 0

    # Apply replacements back-to-front to keep offsets valid
    new_text = text
    for s, e, rep in sorted(replacements, key=lambda x: x[0], reverse=True):
        new_text = new_text[:s] + rep + new_text[e:]

    # Validate resulting XML before writing
    ET.fromstring(new_text)

    if has_crlf:
        new_text = new_text.replace("\n", "\r\n")
    out_bytes = new_text.encode("utf-8")
    if has_bom:
        out_bytes = b"\xef\xbb\xbf" + out_bytes
    with open(tsproj_path, "wb") as f:
        f.write(out_bytes)

    print(f"tc_sync_sim_axes: synced {len(drifted)}/{len(pairs)} sim axes in {os.path.relpath(tsproj_path, REPO)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
