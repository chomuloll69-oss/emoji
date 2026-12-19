#!/usr/bin/env python3
"""Add Poppins text glyphs into the Noto 3D emoji font. Emoji data stays untouched."""
import sys
from fontTools.ttLib import TTFont, newTable
from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib.tables._g_l_y_f import Glyph

args = sys.argv[1:] or ["Noto-3D-192.ttf", "Poppins-Regular.ttf", "Noto3D-Poppins.ttf"]
emoji_path, text_path, out_path = args

with open(emoji_path, "rb") as f:
    if f.read(40).startswith(b"version https://git-lfs"):
        sys.exit("That is still the Git LFS pointer. Download the real ~229 MB file.")

base, text = TTFont(emoji_path), TTFont(text_path)
if "CFF " in base or "CFF2" in base or "gvar" in base:
    sys.exit("Unsupported emoji font layout. Send me the output of: ttx -l " + emoji_path)

order = list(base.getGlyphOrder())
# load per-glyph tables BEFORE adding glyphs
base["hmtx"]
if "vmtx" in base: base["vmtx"]
if "sbix" in base: base["sbix"]
if "glyf" in base:
    for name in order: base["glyf"][name]
else:  # bitmap-only font: give every existing glyph an empty outline
    base["glyf"] = glyf = newTable("glyf")
    glyf.glyphs = {n: Glyph() for n in order}
    glyf.glyphOrder = order[:]
    base["loca"] = newTable("loca")
    maxp = base["maxp"]
    maxp.tableVersion = 0x00010000
    for a in ("maxZones", "maxTwilightPoints", "maxStorage", "maxFunctionDefs",
              "maxInstructionDefs", "maxStackElements", "maxSizeOfInstructions",
              "maxComponentElements", "maxPoints", "maxContours",
              "maxCompositePoints", "maxCompositeContours", "maxComponentDepth"):
        setattr(maxp, a, 1 if a == "maxZones" else 0)

scale = base["head"].unitsPerEm / text["head"].unitsPerEm
glyphs, cmap = text.getGlyphSet(), text.getBestCmap()
new, added = {}, {}
for cp, src in cmap.items():
    name = "txt." + src
    if name not in added:
        rec = DecomposingRecordingPen(glyphs)
        glyphs[src].draw(rec)
        pen = TTGlyphPen(None)
        rec.replay(TransformPen(pen, (scale, 0, 0, scale, 0, 0)))
        added[name] = (pen.glyph(), round(glyphs[src].width * scale))
    new[cp] = name

if len(order) + len(added) > 65535:
    sys.exit("Too many glyphs for one font (limit 65535).")

full = order + list(added)
base.setGlyphOrder(full)
base["glyf"].glyphOrder = full
for name, (g, width) in added.items():
    base["glyf"].glyphs[name] = g
    g.recalcBounds(base["glyf"])
    base["hmtx"][name] = (width, getattr(g, "xMin", 0))
    if "vmtx" in base:
        base["vmtx"][name] = (base["head"].unitsPerEm, 0)

for table in base["cmap"].tables:  # Poppins wins for digits, space, # and *
    if table.isUnicode() and table.format != 14:
        limit = 0xFFFF if table.format in (4, 6) else 0x10FFFF
        table.cmap.update({c: n for c, n in new.items() if c <= limit})

for tag in ("hdmx", "LTSH", "DSIG"):
    if tag in base: del base[tag]

base.save(out_path)
print("Done:", out_path, "-", len(added), "text glyphs added")
