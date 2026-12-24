"""Deterministic placeholder artwork.

No photograph is used anywhere in this project. Each SKU gets an SVG composed
from its category hue, a category glyph and parameters derived from a hash of
its SKU: three composition variants, a shifted background, an accent shape and
a dot pattern. The same SKU always draws the same picture, and the whole
catalogue reads as one visual system. Everything is vector, a few KB per image,
generated on request and cached by ETag.
"""

from __future__ import annotations

import hashlib
from functools import lru_cache
from xml.sax.saxutils import escape

GLYPHS: dict[str, str] = {
    "electronics": '<rect x="18" y="26" width="64" height="40" rx="4"/>'
                   '<circle cx="50" cy="76" r="3"/>'
                   '<path d="M34 56 h32"/>',
    "home": '<path d="M18 52 L50 26 L82 52"/>'
            '<path d="M28 50 v26 h44 v-26"/>'
            '<path d="M44 76 v-16 h12 v16"/>',
    "kitchen": '<path d="M24 44 h52 v18 a10 10 0 0 1 -10 10 h-32 a10 10 0 0 1 -10 -10 z"/>'
               '<path d="M18 44 h64"/>'
               '<path d="M43 34 h14"/>'
               '<path d="M24 50 h-5 M76 50 h5"/>',
    "clothing": '<path d="M38 24 h24 l14 10 -8 12 -6 -4 v34 h-24 v-34 l-6 4 -8 -12 z"/>',
    "books": '<rect x="24" y="30" width="52" height="13" rx="2"/>'
             '<rect x="20" y="46" width="56" height="13" rx="2"/>'
             '<rect x="26" y="62" width="48" height="13" rx="2"/>',
    "sports": '<circle cx="50" cy="50" r="26"/>'
              '<path d="M50 24 v52 M24 50 h52"/>'
              '<path d="M32 32 a26 26 0 0 1 0 36" opacity="0.5"/>',
    "toys": '<rect x="20" y="48" width="30" height="28" rx="3"/>'
            '<rect x="52" y="54" width="26" height="22" rx="3"/>'
            '<circle cx="28" cy="43" r="4"/>'
            '<circle cx="42" cy="43" r="4"/>'
            '<circle cx="60" cy="49" r="4"/>',
    "beauty": '<rect x="38" y="28" width="24" height="11" rx="2"/>'
              '<path d="M34 43 h32 v29 a6 6 0 0 1 -6 6 h-20 a6 6 0 0 1 -6 -6 z"/>'
              '<path d="M40 58 h20"/>',
    "tools": '<rect x="24" y="30" width="34" height="13" rx="2"/>'
             '<path d="M41 43 v33"/>'
             '<path d="M58 30 l10 8 -6 6"/>',
    "groceries": '<path d="M26 46 h48 l-6 30 h-36 z"/>'
                 '<path d="M38 46 a12 12 0 0 1 24 0"/>'
                 '<path d="M40 54 v14 M50 54 v14 M60 54 v14"/>',
    "office": '<rect x="26" y="28" width="40" height="48" rx="2"/>'
              '<path d="M34 42 h24 M34 50 h24 M34 58 h16"/>'
              '<path d="M66 34 v40"/>',
    "garden": '<path d="M34 62 h32 l-4 16 h-24 z"/>'
              '<path d="M50 62 v-24"/>'
              '<path d="M50 44 c-10 0 -15 -7 -15 -15 c10 0 15 7 15 15"/>'
              '<path d="M50 40 c10 0 15 -7 15 -15 c-10 0 -15 7 -15 15"/>',
    "pets": '<ellipse cx="50" cy="62" rx="16" ry="13"/>'
            '<circle cx="33" cy="41" r="7"/>'
            '<circle cx="47" cy="34" r="7"/>'
            '<circle cx="62" cy="39" r="7"/>',
    "automotive": '<circle cx="50" cy="50" r="24"/>'
                  '<circle cx="50" cy="50" r="8"/>'
                  '<path d="M50 26 v16 M50 58 v16 M26 50 h16 M58 50 h16"/>',
}

FALLBACK_GLYPH = '<rect x="24" y="24" width="52" height="52" rx="6"/><path d="M36 50 h28"/>'


def _bits(key: str) -> list[int]:
    return list(hashlib.sha256(key.encode("utf-8")).digest())


@lru_cache(maxsize=4096)
def product_art(sku: str, category: str, hue: int, brand: str) -> str:
    """The SVG for one SKU. Same inputs, same bytes, forever."""
    b = _bits(sku)
    variant = b[0] % 3
    blob_x = 210 + (b[1] / 255) * 380
    blob_y = 170 + (b[2] / 255) * 300
    blob_r = 200 + (b[3] / 255) * 120
    rotate = -5 + (b[4] / 255) * 10
    hue_shift = -12 + (b[5] / 255) * 24
    dots = 2 + b[6] % 3
    accent_hue = (hue + 165) % 360

    base = f"hsl({hue:.0f} 32% 94%)"
    mid = f"hsl({hue + hue_shift:.0f} 26% 85%)"
    ink = f"hsl({hue:.0f} 34% 22%)"
    accent = f"hsl({accent_hue:.0f} 42% 58%)"
    glyph = GLYPHS.get(category, FALLBACK_GLYPH)

    dot_marks = "".join(
        f'<circle cx="{556 + i * 32}" cy="676" r="6" fill="{ink}" opacity="{0.18 + 0.1 * (b[8 + i] % 5)}"/>'
        for i in range(dots)
    )

    if variant == 0:
        stage = (f'<circle cx="{blob_x:.0f}" cy="{blob_y:.0f}" r="{blob_r:.0f}" fill="{accent}" opacity="0.18"/>'
                 f'<g transform="translate(400 372) scale(3.9) rotate({rotate:.1f}) translate(-50 -50)">{glyph}</g>')
    elif variant == 1:
        stage = (f'<rect x="0" y="0" width="{150 + b[1] % 60}" height="800" fill="{accent}" opacity="0.16"/>'
                 f'<circle cx="{560 + b[2] % 90}" cy="{200 + b[3] % 120}" r="{120 + b[4] % 60}" fill="{ink}" opacity="0.05"/>'
                 f'<g transform="translate(470 390) scale(3.4) rotate({rotate:.1f}) translate(-50 -50)">{glyph}</g>')
    else:
        stage = (f'<path d="M{180 + b[1] % 80} 700 V{330 + b[2] % 90} a{220 + b[3] % 60} {220 + b[3] % 60} 0 0 1 {440 + b[4] % 40} 0 V700 Z" '
                 f'fill="{accent}" opacity="0.15"/>'
                 f'<g transform="translate(400 380) scale(3.6) rotate({rotate:.1f}) translate(-50 -50)">{glyph}</g>')

    label = escape(brand.upper()[:22])
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 800" width="800" height="800" role="img" aria-label="{label} product artwork">
<defs>
<linearGradient id="bg" x1="0" y1="0" x2="0.5" y2="1">
<stop offset="0" stop-color="{base}"/><stop offset="1" stop-color="{mid}"/>
</linearGradient>
<pattern id="grid" width="46" height="46" patternUnits="userSpaceOnUse" patternTransform="rotate({rotate:.1f})">
<path d="M0 0 H46" stroke="{ink}" stroke-opacity="0.045" stroke-width="1"/>
</pattern>
</defs>
<rect width="800" height="800" fill="url(#bg)"/>
<rect width="800" height="800" fill="url(#grid)"/>
<g fill="none" stroke="{ink}" stroke-width="3" stroke-linecap="round" stroke-linejoin="round" opacity="0.92">
{stage}
</g>
<text x="46" y="714" font-family="Helvetica Neue, Helvetica, Arial, sans-serif" font-size="21"
      letter-spacing="3.2" fill="{ink}" opacity="0.72">{label}</text>
<text x="46" y="748" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="14"
      letter-spacing="1.1" fill="{ink}" opacity="0.4">{sku}</text>
{dot_marks}
</svg>
"""


@lru_cache(maxsize=64)
def category_banner(slug: str, name: str, hue: int) -> str:
    """A wide banner in the same system, used on department headers."""
    b = _bits(slug)
    rotate = -4 + (b[0] / 255) * 8
    glyph = GLYPHS.get(slug, FALLBACK_GLYPH)
    ink = f"hsl({hue:.0f} 34% 22%)"
    accent = f"hsl({(hue + 165) % 360:.0f} 40% 58%)"
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 320" width="1200" height="320" role="img" aria-label="{escape(name)} artwork">
<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1">
<stop offset="0" stop-color="hsl({hue:.0f} 34% 92%)"/><stop offset="1" stop-color="hsl({hue + 18:.0f} 28% 82%)"/>
</linearGradient></defs>
<rect width="1200" height="320" fill="url(#g)"/>
<circle cx="{900 + b[1] % 80}" cy="120" r="210" fill="{accent}" opacity="0.18"/>
<rect x="640" y="-40" width="180" height="420" fill="{ink}" opacity="0.05" transform="rotate({rotate:.1f} 730 170)"/>
<g transform="translate(960 160) scale(2.1) rotate({rotate:.1f}) translate(-50 -50)" fill="none"
   stroke="{ink}" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" opacity="0.8">
{glyph}
</g>
</svg>
"""


def placeholder(hue: int = 210) -> str:
    return product_art("MZ-PLACEHOLDER", "electronics", hue, "Marzouk")
