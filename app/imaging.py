"""Deterministic illustrated product artwork.

No photograph is used anywhere in this project. Every SKU gets a drawn still
life: a recognisable object for what the product is (a mug, a chair, a shirt, a
pair of headphones), in a colourway derived from a hash of the SKU, on a soft
studio background with a shadow. The same SKU always draws the same picture,
and a grid of them reads as a catalogue rather than a set of placeholders.

Objects are drawn in a 200 x 200 box with four palette slots:
    b  body        a  accent        k  ink (stroke)        l  light (highlight)
"""

from __future__ import annotations

import hashlib
import re
from functools import lru_cache
from xml.sax.saxutils import escape

# ---------------------------------------------------------------------------
# The object library

OBJECTS: dict[str, str] = {
    "mug": '<path d="M52 74 h84 v54 a26 26 0 0 1 -26 26 h-32 a26 26 0 0 1 -26 -26 z" fill="{b}" stroke="{k}" stroke-width="4"/>'
           '<path d="M136 88 a22 22 0 0 1 0 44" fill="none" stroke="{k}" stroke-width="4"/>'
           '<ellipse cx="94" cy="74" rx="42" ry="9" fill="{l}" stroke="{k}" stroke-width="3"/>',
    "bowl": '<path d="M40 92 h120 a60 60 0 0 1 -60 58 a60 60 0 0 1 -60 -58 z" fill="{b}" stroke="{k}" stroke-width="4"/>'
            '<ellipse cx="100" cy="92" rx="60" ry="14" fill="{l}" stroke="{k}" stroke-width="3"/>',
    "plate": '<ellipse cx="100" cy="112" rx="78" ry="26" fill="{b}" stroke="{k}" stroke-width="4"/>'
             '<ellipse cx="100" cy="108" rx="58" ry="18" fill="{l}" stroke="{k}" stroke-width="2"/>',
    "pan": '<ellipse cx="86" cy="104" rx="56" ry="34" fill="{b}" stroke="{k}" stroke-width="4"/>'
           '<ellipse cx="86" cy="100" rx="42" ry="24" fill="{l}" stroke="{k}" stroke-width="2"/>'
           '<path d="M140 104 h44 a8 8 0 0 1 0 16 h-44" fill="{a}" stroke="{k}" stroke-width="4"/>',
    "pot": '<path d="M46 82 h108 v46 a26 26 0 0 1 -26 26 h-56 a26 26 0 0 1 -26 -26 z" fill="{b}" stroke="{k}" stroke-width="4"/>'
           '<rect x="40" y="70" width="120" height="14" rx="7" fill="{a}" stroke="{k}" stroke-width="4"/>'
           '<path d="M92 58 h16" stroke="{k}" stroke-width="5" stroke-linecap="round"/>'
           '<path d="M46 100 h-8 M154 100 h8" stroke="{k}" stroke-width="5" stroke-linecap="round"/>',
    "kettle": '<path d="M62 96 h76 a22 22 0 0 1 22 22 v22 a22 22 0 0 1 -22 22 h-76 a22 22 0 0 1 -22 -22 v-22 a22 22 0 0 1 22 -22 z" fill="{b}" stroke="{k}" stroke-width="4"/>'
              '<path d="M100 96 v-26 a14 14 0 0 1 28 0 v10" fill="none" stroke="{k}" stroke-width="5"/>'
              '<path d="M140 104 l30 -14" stroke="{k}" stroke-width="5" stroke-linecap="round"/>'
              '<path d="M62 96 h76" stroke="{k}" stroke-width="3"/>',
    "knife": '<path d="M40 120 l96 -54 a10 10 0 0 1 14 8 l-4 22 l-92 40 z" fill="{b}" stroke="{k}" stroke-width="4"/>'
             '<rect x="26" y="126" width="42" height="16" rx="8" transform="rotate(18 47 134)" fill="{a}" stroke="{k}" stroke-width="4"/>',
    "board": '<rect x="40" y="60" width="120" height="92" rx="10" fill="{b}" stroke="{k}" stroke-width="4"/>'
             '<path d="M58 78 v56 M142 78 v56" stroke="{l}" stroke-width="4" stroke-linecap="round"/>'
             '<circle cx="100" cy="146" r="7" fill="{l}" stroke="{k}" stroke-width="3"/>',
    "blender": '<path d="M74 40 h52 l-6 62 h-40 z" fill="{b}" stroke="{k}" stroke-width="4"/>'
               '<rect x="66" y="102" width="68" height="58" rx="10" fill="{a}" stroke="{k}" stroke-width="4"/>'
               '<circle cx="100" cy="130" r="12" fill="{l}" stroke="{k}" stroke-width="3"/>',
    "toaster": '<rect x="42" y="78" width="116" height="76" rx="16" fill="{b}" stroke="{k}" stroke-width="4"/>'
               '<path d="M74 78 v-14 h26 v14 M112 78 v-14 h26 v14" fill="{l}" stroke="{k}" stroke-width="4"/>'
               '<circle cx="146" cy="112" r="7" fill="{a}" stroke="{k}" stroke-width="3"/>',
    "headphones": '<path d="M50 112 v-12 a50 50 0 0 1 100 0 v12" fill="none" stroke="{k}" stroke-width="10" stroke-linecap="round"/>'
                  '<rect x="34" y="104" width="30" height="56" rx="14" fill="{b}" stroke="{k}" stroke-width="4"/>'
                  '<rect x="136" y="104" width="30" height="56" rx="14" fill="{b}" stroke="{k}" stroke-width="4"/>',
    "earbuds": '<rect x="58" y="86" width="84" height="62" rx="18" fill="{b}" stroke="{k}" stroke-width="4"/>'
               '<path d="M58 110 h84" stroke="{k}" stroke-width="3"/>'
               '<circle cx="82" cy="132" r="9" fill="{a}" stroke="{k}" stroke-width="3"/>'
               '<circle cx="118" cy="132" r="9" fill="{a}" stroke="{k}" stroke-width="3"/>'
               '<path d="M74 64 a12 12 0 0 1 22 0 v22" fill="none" stroke="{k}" stroke-width="6"/>'
               '<path d="M104 64 a12 12 0 0 1 22 0 v22" fill="none" stroke="{k}" stroke-width="6"/>',
    "speaker": '<rect x="52" y="46" width="96" height="120" rx="16" fill="{b}" stroke="{k}" stroke-width="4"/>'
               '<circle cx="100" cy="86" r="22" fill="{l}" stroke="{k}" stroke-width="3"/>'
               '<circle cx="100" cy="136" r="14" fill="{a}" stroke="{k}" stroke-width="3"/>',
    "phone": '<rect x="66" y="34" width="68" height="132" rx="14" fill="{b}" stroke="{k}" stroke-width="4"/>'
             '<rect x="74" y="48" width="52" height="98" rx="6" fill="{l}" stroke="{k}" stroke-width="2"/>'
             '<circle cx="100" cy="156" r="5" fill="{a}"/>',
    "laptop": '<path d="M44 60 h112 v72 h-112 z" fill="{b}" stroke="{k}" stroke-width="4"/>'
              '<rect x="52" y="68" width="96" height="56" fill="{l}" stroke="{k}" stroke-width="2"/>'
              '<path d="M28 132 h144 l10 16 h-164 z" fill="{a}" stroke="{k}" stroke-width="4"/>',
    "monitor": '<rect x="34" y="52" width="132" height="82" rx="8" fill="{b}" stroke="{k}" stroke-width="4"/>'
               '<rect x="42" y="60" width="116" height="66" fill="{l}" stroke="{k}" stroke-width="2"/>'
               '<path d="M100 134 v18 M76 160 h48" stroke="{k}" stroke-width="6" stroke-linecap="round"/>',
    "keyboard": '<rect x="26" y="82" width="148" height="58" rx="10" fill="{b}" stroke="{k}" stroke-width="4"/>'
                '<path d="M40 96 h14 M64 96 h14 M88 96 h14 M112 96 h14 M136 96 h20 M40 112 h14 M64 112 h14 M88 112 h14 M112 112 h14 M136 112 h20 M60 128 h80" stroke="{l}" stroke-width="5" stroke-linecap="round"/>',
    "camera": '<rect x="38" y="74" width="124" height="80" rx="12" fill="{b}" stroke="{k}" stroke-width="4"/>'
              '<circle cx="100" cy="114" r="26" fill="{l}" stroke="{k}" stroke-width="4"/>'
              '<circle cx="100" cy="114" r="13" fill="{a}" stroke="{k}" stroke-width="3"/>'
              '<rect x="66" y="62" width="30" height="14" rx="5" fill="{a}" stroke="{k}" stroke-width="3"/>',
    "watch": '<rect x="74" y="70" width="52" height="60" rx="12" fill="{b}" stroke="{k}" stroke-width="4"/>'
             '<rect x="84" y="82" width="32" height="36" rx="4" fill="{l}" stroke="{k}" stroke-width="2"/>'
             '<path d="M84 70 l6 -34 h20 l6 34 M84 130 l6 34 h20 l6 -34" fill="{a}" stroke="{k}" stroke-width="4"/>',
    "cable": '<path d="M44 62 a26 26 0 0 1 52 0 v76 a26 26 0 0 1 -52 0" fill="none" stroke="{k}" stroke-width="10" stroke-linecap="round"/>'
             '<path d="M104 74 h56 a10 10 0 0 1 10 10 v34 a10 10 0 0 1 -10 10 h-56" fill="none" stroke="{a}" stroke-width="10" stroke-linecap="round"/>'
             '<rect x="30" y="52" width="24" height="18" rx="6" fill="{b}" stroke="{k}" stroke-width="3"/>',
    "charger": '<rect x="62" y="66" width="76" height="68" rx="14" fill="{b}" stroke="{k}" stroke-width="4"/>'
               '<path d="M84 66 v-22 M116 66 v-22" stroke="{k}" stroke-width="7" stroke-linecap="round"/>'
               '<rect x="86" y="134" width="28" height="12" rx="4" fill="{a}" stroke="{k}" stroke-width="3"/>',
    "chair": '<path d="M60 40 h80 v74 h-80 z" fill="{b}" stroke="{k}" stroke-width="4"/>'
             '<path d="M54 114 h92 v16 h-92 z" fill="{a}" stroke="{k}" stroke-width="4"/>'
             '<path d="M64 130 v40 M136 130 v40" stroke="{k}" stroke-width="6" stroke-linecap="round"/>',
    "lamp": '<path d="M66 96 h68 l-14 -56 h-40 z" fill="{a}" stroke="{k}" stroke-width="4"/>'
            '<path d="M100 96 v50" stroke="{k}" stroke-width="6"/>'
            '<path d="M70 156 h60" stroke="{k}" stroke-width="8" stroke-linecap="round"/>'
            '<ellipse cx="100" cy="104" rx="14" ry="5" fill="{l}" opacity="0.9"/>',
    "shelf": '<rect x="46" y="40" width="108" height="120" rx="6" fill="{b}" stroke="{k}" stroke-width="4"/>'
             '<path d="M46 80 h108 M46 120 h108" stroke="{k}" stroke-width="4"/>'
             '<rect x="58" y="56" width="12" height="22" fill="{a}"/><rect x="76" y="52" width="12" height="26" fill="{l}"/>'
             '<rect x="58" y="94" width="40" height="24" fill="{l}"/>',
    "table": '<rect x="34" y="96" width="132" height="14" rx="6" fill="{b}" stroke="{k}" stroke-width="4"/>'
             '<path d="M52 110 v46 M148 110 v46" stroke="{k}" stroke-width="7" stroke-linecap="round"/>'
             '<path d="M52 128 h96" stroke="{k}" stroke-width="4"/>',
    "mirror": '<ellipse cx="100" cy="100" rx="52" ry="66" fill="{l}" stroke="{k}" stroke-width="5"/>'
              '<path d="M76 62 a34 34 0 0 1 22 -8" stroke="#ffffff" stroke-width="6" opacity="0.7" fill="none"/>',
    "vase": '<path d="M78 60 h44 l-6 24 a34 34 0 0 1 12 26 a34 34 0 0 1 -28 34 h-0 a34 34 0 0 1 -28 -34 a34 34 0 0 1 12 -26 z" fill="{b}" stroke="{k}" stroke-width="4"/>'
            '<path d="M74 60 h52" stroke="{k}" stroke-width="6" stroke-linecap="round"/>',
    "frame": '<rect x="50" y="46" width="100" height="108" rx="4" fill="{a}" stroke="{k}" stroke-width="4"/>'
             '<rect x="64" y="60" width="72" height="80" fill="{l}" stroke="{k}" stroke-width="2"/>',
    "clock": '<circle cx="100" cy="100" r="56" fill="{b}" stroke="{k}" stroke-width="4"/>'
             '<circle cx="100" cy="100" r="44" fill="{l}" stroke="{k}" stroke-width="2"/>'
             '<path d="M100 68 v34 l22 14" stroke="{k}" stroke-width="6" stroke-linecap="round" fill="none"/>',
    "basket": '<path d="M44 88 h112 l-12 62 h-88 z" fill="{b}" stroke="{k}" stroke-width="4"/>'
              '<path d="M70 88 a30 30 0 0 1 60 0" fill="none" stroke="{k}" stroke-width="5"/>'
              '<path d="M70 100 v44 M100 100 v44 M130 100 v44" stroke="{l}" stroke-width="4"/>',
}
OBJECTS.update({
    "tshirt": '<path d="M76 44 h48 l34 24 -14 22 -14 -8 v74 h-80 v-74 l-14 8 -14 -22 z" fill="{b}" stroke="{k}" stroke-width="4"/>'
              '<path d="M84 44 a16 10 0 0 0 32 0" fill="none" stroke="{k}" stroke-width="4"/>',
    "shirt": '<path d="M76 44 h48 l34 24 -12 20 -16 -9 v75 h-60 v-75 l-16 9 -12 -20 z" fill="{b}" stroke="{k}" stroke-width="4"/>'
             '<path d="M100 44 v108" stroke="{k}" stroke-width="3"/>'
             '<path d="M92 44 l8 12 8 -12" fill="{a}" stroke="{k}" stroke-width="3"/>',
    "sweater": '<path d="M74 46 h52 l32 22 -12 26 -14 -8 v70 h-64 v-70 l-14 8 -12 -26 z" fill="{b}" stroke="{k}" stroke-width="4"/>'
               '<path d="M78 66 h44 M78 80 h44" stroke="{l}" stroke-width="4"/>',
    "trousers": '<path d="M70 40 h60 l8 116 h-28 l-10 -62 -10 62 h-28 z" fill="{b}" stroke="{k}" stroke-width="4"/>'
                '<path d="M70 40 h60" stroke="{k}" stroke-width="5"/>',
    "jacket": '<path d="M74 44 h52 l34 26 -10 24 -16 -8 v76 h-68 v-76 l-16 8 -10 -24 z" fill="{b}" stroke="{k}" stroke-width="4"/>'
              '<path d="M100 44 v118" stroke="{k}" stroke-width="4"/>'
              '<path d="M88 60 l-8 14 M112 60 l8 14" stroke="{k}" stroke-width="3"/>',
    "sneaker": '<path d="M34 132 h60 l30 -34 a12 12 0 0 1 20 6 l6 18 a18 18 0 0 1 -18 22 h-98 a10 10 0 0 1 0 -12 z" fill="{b}" stroke="{k}" stroke-width="4"/>'
               '<path d="M34 146 h128" stroke="{k}" stroke-width="6"/>'
               '<path d="M70 118 l10 14 M88 104 l10 14" stroke="{l}" stroke-width="4"/>',
    "boot": '<path d="M62 46 h44 v58 l34 22 a16 16 0 0 1 -8 30 h-70 a12 12 0 0 1 -12 -12 v-98 z" fill="{b}" stroke="{k}" stroke-width="4"/>'
            '<path d="M50 150 h96" stroke="{k}" stroke-width="7"/>',
    "cap": '<path d="M40 118 a60 60 0 0 1 120 0 z" fill="{b}" stroke="{k}" stroke-width="4"/>'
           '<path d="M40 118 h96 a16 16 0 0 1 0 22 h-96 a11 11 0 0 1 0 -22 z" fill="{a}" stroke="{k}" stroke-width="4"/>',
    "bag": '<path d="M56 84 h88 l10 78 h-108 z" fill="{b}" stroke="{k}" stroke-width="4"/>'
           '<path d="M80 84 a20 24 0 0 1 40 0" fill="none" stroke="{k}" stroke-width="5"/>',
    "book": '<path d="M58 44 h74 a10 10 0 0 1 10 10 v108 h-84 a10 10 0 0 1 -10 -10 v-98 a10 10 0 0 1 10 -10 z" fill="{b}" stroke="{k}" stroke-width="4"/>'
            '<path d="M58 44 v118" stroke="{k}" stroke-width="4"/>'
            '<path d="M76 70 h50 M76 88 h50 M76 106 h32" stroke="{l}" stroke-width="4"/>',
    "bookstack": '<rect x="40" y="58" width="120" height="22" rx="4" fill="{b}" stroke="{k}" stroke-width="4"/>'
                 '<rect x="48" y="84" width="106" height="22" rx="4" fill="{a}" stroke="{k}" stroke-width="4"/>'
                 '<rect x="36" y="110" width="126" height="22" rx="4" fill="{l}" stroke="{k}" stroke-width="4"/>'
                 '<path d="M56 58 v22 M66 84 v22 M52 110 v22" stroke="{k}" stroke-width="3"/>',
    "ball": '<circle cx="100" cy="104" r="52" fill="{b}" stroke="{k}" stroke-width="4"/>'
            '<path d="M100 52 v104 M48 104 h104" stroke="{l}" stroke-width="4"/>'
            '<circle cx="100" cy="104" r="20" fill="none" stroke="{k}" stroke-width="3"/>',
    "dumbbell": '<rect x="70" y="94" width="60" height="16" rx="6" fill="{a}" stroke="{k}" stroke-width="4"/>'
                '<rect x="44" y="72" width="24" height="60" rx="8" fill="{b}" stroke="{k}" stroke-width="4"/>'
                '<rect x="132" y="72" width="24" height="60" rx="8" fill="{b}" stroke="{k}" stroke-width="4"/>',
    "kettlebell": '<path d="M78 84 a22 22 0 0 1 44 0" fill="none" stroke="{k}" stroke-width="10"/>'
                  '<path d="M100 84 a48 48 0 1 1 -0.1 0 z" fill="{b}" stroke="{k}" stroke-width="4"/>',
    "mat": '<rect x="34" y="86" width="132" height="46" rx="20" fill="{b}" stroke="{k}" stroke-width="4"/>'
           '<ellipse cx="54" cy="109" rx="12" ry="23" fill="{l}" stroke="{k}" stroke-width="3"/>'
           '<path d="M80 96 h60" stroke="{l}" stroke-width="4"/>',
    "helmet": '<path d="M44 118 a56 56 0 0 1 112 0 v20 h-112 z" fill="{b}" stroke="{k}" stroke-width="4"/>'
              '<path d="M44 118 h112" stroke="{k}" stroke-width="4"/>'
              '<path d="M74 96 h52" stroke="{l}" stroke-width="6"/>',
    "plush": '<circle cx="100" cy="88" r="34" fill="{b}" stroke="{k}" stroke-width="4"/>'
             '<circle cx="70" cy="58" r="16" fill="{a}" stroke="{k}" stroke-width="4"/>'
             '<circle cx="130" cy="58" r="16" fill="{a}" stroke="{k}" stroke-width="4"/>'
             '<circle cx="88" cy="84" r="5" fill="{k}"/><circle cx="112" cy="84" r="5" fill="{k}"/>'
             '<path d="M100 96 v8 M92 106 a10 8 0 0 0 16 0" fill="none" stroke="{k}" stroke-width="3"/>'
             '<path d="M72 118 a28 24 0 0 0 56 0 z" fill="{b}" stroke="{k}" stroke-width="4"/>',
    "blocks": '<rect x="40" y="104" width="52" height="52" rx="6" fill="{b}" stroke="{k}" stroke-width="4"/>'
              '<rect x="100" y="104" width="52" height="52" rx="6" fill="{a}" stroke="{k}" stroke-width="4"/>'
              '<rect x="70" y="52" width="52" height="52" rx="6" fill="{l}" stroke="{k}" stroke-width="4"/>',
    "puzzle": '<path d="M44 60 h40 a10 10 0 0 1 0 20 v40 h-40 z" fill="{b}" stroke="{k}" stroke-width="4"/>'
              '<path d="M84 80 a10 10 0 0 1 20 0 v40 h40 v-40 a10 10 0 0 0 -20 0" fill="{a}" stroke="{k}" stroke-width="4"/>'
              '<path d="M44 120 h40 v40 h-40 z" fill="{l}" stroke="{k}" stroke-width="4"/>',
    "bottle": '<rect x="84" y="34" width="32" height="20" rx="6" fill="{k}"/>'
              '<path d="M78 54 h44 v22 l10 14 v76 a10 10 0 0 1 -10 10 h-44 a10 10 0 0 1 -10 -10 v-76 l10 -14 z" fill="{b}" stroke="{k}" stroke-width="4"/>'
              '<rect x="78" y="104" width="44" height="34" fill="{l}" opacity="0.85"/>',
    "jar": '<rect x="72" y="40" width="56" height="18" rx="6" fill="{a}" stroke="{k}" stroke-width="4"/>'
           '<path d="M70 58 h60 v78 a14 14 0 0 1 -14 14 h-32 a14 14 0 0 1 -14 -14 z" fill="{b}" stroke="{k}" stroke-width="4"/>'
           '<rect x="80" y="82" width="40" height="28" fill="{l}" opacity="0.8"/>',
    "tube": '<path d="M82 34 h36 v132 a18 18 0 0 1 -36 0 z" fill="{b}" stroke="{k}" stroke-width="4"/>'
            '<rect x="80" y="30" width="40" height="14" rx="5" fill="{a}" stroke="{k}" stroke-width="4"/>'
            '<path d="M88 100 h24 M88 114 h24" stroke="{l}" stroke-width="4"/>',
    "box": '<rect x="52" y="58" width="96" height="100" rx="6" fill="{b}" stroke="{k}" stroke-width="4"/>'
           '<path d="M52 82 h96" stroke="{k}" stroke-width="4"/>'
           '<rect x="70" y="98" width="60" height="30" fill="{l}"/>'
           '<path d="M52 58 l12 -16 h72 l12 16" fill="{a}" stroke="{k}" stroke-width="4"/>',
    "tin": '<rect x="58" y="62" width="84" height="86" rx="10" fill="{b}" stroke="{k}" stroke-width="4"/>'
           '<ellipse cx="100" cy="62" rx="42" ry="10" fill="{l}" stroke="{k}" stroke-width="3"/>'
           '<rect x="72" y="92" width="56" height="30" fill="{l}" opacity="0.7"/>',
    "hammer": '<rect x="86" y="56" width="16" height="100" rx="6" fill="{a}" stroke="{k}" stroke-width="4"/>'
              '<path d="M56 42 h64 a10 10 0 0 1 10 10 v18 h-84 v-18 a10 10 0 0 1 10 -10 z" fill="{b}" stroke="{k}" stroke-width="4"/>',
    "drill": '<path d="M56 76 h64 a12 12 0 0 1 12 12 v22 a12 12 0 0 1 -12 12 h-40 l-8 34 h-24 l6 -34 a14 14 0 0 1 -10 -14 v-20 a12 12 0 0 1 12 -12 z" fill="{b}" stroke="{k}" stroke-width="4"/>'
             '<path d="M132 92 l30 8 v12 l-30 8" fill="{a}" stroke="{k}" stroke-width="4"/>'
             '<rect x="70" y="120" width="22" height="46" rx="8" fill="{a}" stroke="{k}" stroke-width="4"/>',
    "wrench": '<path d="M120 40 a26 26 0 1 0 18 44 l-40 40 a18 18 0 1 1 -14 -14 l40 -40 a26 26 0 0 0 -4 -30 z" fill="{b}" stroke="{k}" stroke-width="4"/>',
    "screws": '<circle cx="70" cy="80" r="18" fill="{b}" stroke="{k}" stroke-width="4"/>'
              '<circle cx="118" cy="104" r="16" fill="{a}" stroke="{k}" stroke-width="4"/>'
              '<path d="M60 130 l16 -16 M108 150 l16 -16" stroke="{k}" stroke-width="8" stroke-linecap="round"/>',
    "glasses": '<path d="M44 96 h44 a16 16 0 0 1 0 32 h-44 a16 16 0 0 1 0 -32 z" fill="{b}" stroke="{k}" stroke-width="4"/>'
               '<path d="M112 96 h44 a16 16 0 0 1 0 32 h-44 a16 16 0 0 1 0 -32 z" fill="{b}" stroke="{k}" stroke-width="4"/>'
               '<path d="M88 108 h24 M44 100 l-14 -12 M156 100 l14 -12" stroke="{k}" stroke-width="4"/>',
    "gloves": '<path d="M62 90 h20 v-34 a10 10 0 0 1 20 0 v34 h6 v-26 a10 10 0 0 1 20 0 v26 h6 a14 14 0 0 1 14 14 v34 a22 22 0 0 1 -22 22 h-38 a22 22 0 0 1 -22 -22 z" fill="{b}" stroke="{k}" stroke-width="4"/>',
    "plantpot": '<path d="M62 118 h76 l-10 56 h-56 z" fill="{b}" stroke="{k}" stroke-width="4"/>'
                '<path d="M100 118 v-40" stroke="{k}" stroke-width="5"/>'
                '<path d="M100 96 c-22 0 -30 -16 -30 -32 c22 0 30 16 30 32 z" fill="{a}" stroke="{k}" stroke-width="4"/>'
                '<path d="M100 88 c22 0 30 -16 30 -32 c-22 0 -30 16 -30 32 z" fill="{a}" stroke="{k}" stroke-width="4"/>',
    "wateringcan": '<path d="M56 92 h70 v50 a14 14 0 0 1 -14 14 h-42 a14 14 0 0 1 -14 -14 z" fill="{b}" stroke="{k}" stroke-width="4"/>'
                   '<path d="M126 104 l34 -18 v14 l-34 14" fill="{a}" stroke="{k}" stroke-width="4"/>'
                   '<path d="M72 92 a22 16 0 0 1 40 0" fill="none" stroke="{k}" stroke-width="5"/>',
    "trowel": '<path d="M96 44 h14 v70 h-14 z" fill="{a}" stroke="{k}" stroke-width="4"/>'
              '<path d="M92 114 h22 l-4 44 a7 7 0 0 1 -14 0 z" fill="{b}" stroke="{k}" stroke-width="4"/>',
    "lantern": '<path d="M76 60 h48 v20 h-48 z" fill="{a}" stroke="{k}" stroke-width="4"/>'
               '<path d="M70 80 h60 v62 a30 30 0 0 1 -60 0 z" fill="{b}" stroke="{k}" stroke-width="4"/>'
               '<path d="M100 92 v40" stroke="{l}" stroke-width="4"/>',
    "petbowl": '<path d="M48 106 h104 a52 32 0 0 1 -104 0 z" fill="{b}" stroke="{k}" stroke-width="4"/>'
               '<ellipse cx="100" cy="106" rx="52" ry="16" fill="{l}" stroke="{k}" stroke-width="3"/>'
               '<circle cx="84" cy="104" r="5" fill="{a}"/><circle cx="104" cy="100" r="4" fill="{a}"/><circle cx="118" cy="106" r="5" fill="{a}"/>',
    "bone": '<path d="M64 84 a16 16 0 1 1 18 18 l36 36 a16 16 0 1 1 -18 18 a16 16 0 0 1 -18 -18 a16 16 0 0 1 -18 -18 a16 16 0 0 1 0 -36 z" fill="{b}" stroke="{k}" stroke-width="4"/>',
    "wheel": '<circle cx="100" cy="100" r="58" fill="{k}" opacity="0.85"/>'
             '<circle cx="100" cy="100" r="34" fill="{b}" stroke="{k}" stroke-width="4"/>'
             '<circle cx="100" cy="100" r="12" fill="{a}" stroke="{k}" stroke-width="4"/>',
    "spray": '<rect x="86" y="34" width="28" height="18" rx="5" fill="{k}"/>'
             '<path d="M76 52 h48 v16 l-6 6 v72 a10 10 0 0 1 -10 10 h-26 a10 10 0 0 1 -10 -10 v-72 l-6 -6 z" fill="{b}" stroke="{k}" stroke-width="4"/>'
             '<path d="M124 58 l20 -8" stroke="{k}" stroke-width="5" stroke-linecap="round"/>'
             '<rect x="84" y="94" width="32" height="26" fill="{l}" opacity="0.8"/>',
    "notebook": '<rect x="52" y="40" width="96" height="120" rx="8" fill="{b}" stroke="{k}" stroke-width="4"/>'
                '<path d="M52 60 h96" stroke="{k}" stroke-width="3"/>'
                '<path d="M70 84 h60 M70 100 h60 M70 116 h36" stroke="{l}" stroke-width="4"/>'
                '<rect x="46" y="40" width="12" height="120" fill="{a}" stroke="{k}" stroke-width="3"/>',
    "pen": '<path d="M88 148 l-6 22 l22 -14 z" fill="{a}" stroke="{k}" stroke-width="4"/>'
           '<rect x="86" y="40" width="28" height="108" rx="10" fill="{b}" stroke="{k}" stroke-width="4"/>'
           '<path d="M86 62 h28" stroke="{k}" stroke-width="3"/>',
    "paperstack": '<rect x="46" y="52" width="108" height="96" rx="4" fill="{b}" stroke="{k}" stroke-width="4"/>'
                  '<rect x="56" y="44" width="108" height="96" rx="4" fill="{l}" stroke="{k}" stroke-width="4"/>'
                  '<path d="M72 72 h70 M72 88 h70 M72 104 h48" stroke="{k}" stroke-width="3"/>',
    "toolbox": '<rect x="44" y="80" width="112" height="72" rx="10" fill="{b}" stroke="{k}" stroke-width="4"/>'
               '<path d="M44 104 h112" stroke="{k}" stroke-width="4"/>'
               '<path d="M82 80 v-14 h36 v14" fill="none" stroke="{k}" stroke-width="5"/>'
               '<rect x="92" y="96" width="16" height="16" rx="3" fill="{a}" stroke="{k}" stroke-width="3"/>',
    "seedpacket": '<path d="M66 48 h68 v104 h-68 z" fill="{b}" stroke="{k}" stroke-width="4"/>'
                  '<path d="M66 48 l34 14 34 -14" fill="{a}" stroke="{k}" stroke-width="4"/>'
                  '<circle cx="100" cy="98" r="20" fill="{l}" stroke="{k}" stroke-width="3"/>',
    "hose": '<circle cx="100" cy="100" r="46" fill="none" stroke="{k}" stroke-width="16"/>'
            '<circle cx="100" cy="100" r="46" fill="none" stroke="{b}" stroke-width="10"/>'
            '<path d="M132 132 l24 24" stroke="{k}" stroke-width="10" stroke-linecap="round"/>',
})



# ---------------------------------------------------------------------------
# Which object is this product? Matched on the product name first, then the
# subcategory, then the department.

NOUN_OBJECT: list[tuple[tuple[str, ...], str]] = [
    (("earbud", "ear bud"), "earbuds"),
    (("headphone", "headset"), "headphones"),
    (("speaker", "soundbar", "turntable", "radio", "microphone"), "speaker"),
    (("laptop",), "laptop"),
    (("monitor",), "monitor"),
    (("keyboard", "trackball"), "keyboard"),
    (("mouse", "webcam", "dock", "hub", "ssd", "stand"), "charger"),
    (("smartphone", "phone case", "phone mount", "tablet"), "phone"),
    (("power bank", "charger", "adapter", "puck", "cable", "clip"), "cable"),
    (("camera", "gimbal", "filter", "shutter", "panel"), "camera"),
    (("tripod",), "table"),
    (("watch", "band", "ring", "strap", "tracker"), "watch"),
    (("mug", "cup", "tumbler", "teapot"), "mug"),
    (("bowl", "serving"), "bowl"),
    (("plate", "dish"), "plate"),
    (("pan", "griddle", "wok", "saute"), "pan"),
    (("pot", "dutch oven", "stock", "steamer", "slow cooker", "rice cooker"), "pot"),
    (("kettle", "frother"), "kettle"),
    (("knife", "shears", "honing", "peeler"), "knife"),
    (("board", "mat", "scraper"), "board"),
    (("blender", "processor", "mixer"), "blender"),
    (("toaster", "fryer"), "toaster"),
    (("loaf", "cake", "muffin", "pie", "tin", "tray"), "board"),
    (("cutlery", "servers"), "plate"),
    (("chair", "stool", "ottoman", "bench"), "chair"),
    (("shelf", "bookcase", "rack", "console", "divider"), "shelf"),
    (("table", "desk"), "table"),
    (("lamp", "light", "lantern", "strip", "chime"), "lamp"),
    (("mirror",), "mirror"),
    (("vase", "candle", "holder"), "vase"),
    (("frame", "hooks", "bookends"), "frame"),
    (("clock",), "clock"),
    (("basket", "hamper", "box", "tray", "organiser", "bin"), "basket"),
    (("duvet", "sheet", "pillow", "blanket", "runner", "protector", "bed"), "bookstack"),
    (("shirt", "tee", "polo", "top", "cardigan"), "shirt"),
    (("hoodie", "sweater", "fleece", "knit"), "sweater"),
    (("trouser", "jean", "short", "jogger", "pant"), "trousers"),
    (("jacket", "coat", "shell", "gilet", "parka", "trench"), "jacket"),
    (("sneaker", "shoe", "trainer", "loafer", "flip flop", "sandal"), "sneaker"),
    (("boot",), "boot"),
    (("cap", "beanie", "hat"), "cap"),
    (("scarf", "sock", "belt", "wallet"), "bag"),
    (("tote", "bag", "backpack", "pouch"), "bag"),
    (("book", "novel", "poem", "anthology", "guide", "atlas", "dictionary", "almanac", "manual"), "book"),
    (("ball", "medicine"), "ball"),
    (("dumbbell", "barbell"), "dumbbell"),
    (("kettlebell", "slam"), "kettlebell"),
    (("band", "rope", "roller", "stick", "bar", "wheel"), "mat"),
    (("mat", "cushion", "bolster", "towel"), "mat"),
    (("helmet",), "helmet"),
    (("pump", "computer", "cage", "tape", "multi-tool"), "charger"),
    (("poles", "stove", "compass", "starter"), "trowel"),
    (("headlamp", "light", "lantern"), "lamp"),
    (("dry bag", "vest", "cap"), "bag"),
    (("brick", "tile", "block", "gear", "marble", "robot"), "blocks"),
    (("puzzle",), "puzzle"),
    (("game", "dice", "trivia"), "box"),
    (("plush", "keyring", "blanket"), "plush"),
    (("bike", "scooter"), "wheel"),
    (("kite", "bubble", "chalk", "sand"), "ball"),
    (("serum", "essence", "oil", "spray", "mist", "cleanser", "shampoo", "conditioner", "lotion"), "bottle"),
    (("cream", "mask", "balm", "butter", "scrub", "wax"), "jar"),
    (("perfume", "parfum"), "bottle"),
    (("lipstick", "liner", "mascara", "pencil"), "tube"),
    (("brush", "roller", "stone", "scrunchie", "clip"), "pen"),
    (("hammer", "mallet", "chisel"), "hammer"),
    (("drill", "driver", "sander", "grinder", "saw", "jigsaw", "router", "gun"), "drill"),
    (("wrench", "pliers", "spanner", "file"), "wrench"),
    (("screw", "plug", "bolt", "washer", "bracket", "tie", "hinge"), "screws"),
    (("glasses", "goggle", "visor"), "glasses"),
    (("glove", "pad", "knee"), "gloves"),
    (("respirator", "defender"), "glasses"),
    (("vinegar", "molasses", "syrup", "cleaner", "soap", "liquid", "softener"), "bottle"),
    (("rice", "lentil", "chickpea", "oats", "granola", "muesli", "nuts", "almond", "coffee", "tea", "flour", "sugar", "salt"), "bag"),
    (("pasta", "cracker", "bar", "chocolate", "popcorn", "cereal", "tahini", "jam", "honey"), "box"),
    (("paper", "towel", "liner", "roll"), "paperstack"),
    (("notebook", "pad", "sketchbook", "journal"), "notebook"),
    (("pen", "highlighter", "pencil", "eraser", "ruler", "marker"), "pen"),
    (("envelope", "card", "label", "cartridge", "ink", "toner"), "paperstack"),
    (("planter", "saucer", "window box"), "plantpot"),
    (("seed", "soil", "compost", "fertiliser", "tonic", "tray"), "seedpacket"),
    (("trowel", "fork", "bulb", "weeder"), "trowel"),
    (("shear", "pruner", "rake", "hoe"), "knife"),
    (("watering", "nozzle", "hose", "reel", "mister", "twine"), "wateringcan"),
    (("feeder", "stool", "cover", "lights"), "lantern"),
    (("harness", "leash", "collar", "coat", "clicker"), "bag"),
    (("bowl", "feeder", "fountain"), "petbowl"),
    (("toy", "bone", "wand", "tunnel", "scratcher", "post"), "bone"),
    (("filter", "pump", "net", "thermometer", "gravel"), "tin"),
    (("mitt", "cloth", "microfibre", "towel"), "gloves"),
    (("wax", "shine", "cleaner", "remover", "lube"), "spray"),
    (("inflator", "gauge", "starter", "jump"), "charger"),
    (("shade", "liner", "organiser", "sunshade"), "basket"),
    (("rope", "triangle", "kit", "vest", "extinguisher"), "toolbox"),
    (("lock", "mount", "suit"), "wheel"),
]

CATEGORY_FALLBACK = {
    "electronics": "headphones", "home": "chair", "kitchen": "mug", "clothing": "tshirt",
    "books": "book", "sports": "dumbbell", "toys": "blocks", "beauty": "bottle",
    "tools": "hammer", "groceries": "jar", "office": "notebook", "garden": "plantpot",
    "pets": "petbowl", "automotive": "wheel",
}


def choose_object(title: str, subcategory: str, category: str) -> str:
    """Word-boundary match, so "pants" is not a pan and "card" is not a cart."""
    haystack = f"{title} {subcategory}".lower()
    words = re.findall(r"[a-z]+", haystack)
    for keywords, obj in NOUN_OBJECT:
        for word in keywords:
            if re.search(r"\b" + re.escape(word) + r"\b", haystack):
                return obj
            # "saucepan" ends with "pan", "stockpot" with "pot"
            if any(w.endswith(word) and len(w) - len(word) <= 6 for w in words):
                return obj
    return CATEGORY_FALLBACK.get(category, "box")


def _bits(key: str) -> list[int]:
    return list(hashlib.sha256(key.encode("utf-8")).digest())


@lru_cache(maxsize=8192)
def product_art(sku: str, category: str, hue: int, brand: str,
                title: str = "", subcategory: str = "") -> str:
    """A drawn still life for one SKU: object, colourway, shadow, backdrop."""
    b = _bits(sku)
    obj_id = choose_object(title, subcategory, category)
    drawing = OBJECTS.get(obj_id, OBJECTS["box"])

    # A colourway per SKU, inside the department's family so a shelf looks related.
    # Roughly half the shelf is neutral (steel, charcoal, cream, stone); the rest
    # carries colour, so a department looks varied but still related.
    neutral = (b[7] % 100) < 46
    if neutral:
        body_hue = hue
        body_sat = 3 + (b[2] / 255) * 9
        body_light = 30 + (b[1] / 255) * 52
    else:
        body_hue = (hue - 55 + (b[0] / 255) * 110) % 360
        body_sat = 22 + (b[2] / 255) * 30
        body_light = 34 + (b[1] / 255) * 30
    accent_hue = (hue + 150 + (b[3] / 255) * 70) % 360
    body = f"hsl({body_hue:.0f} {body_sat:.0f}% {body_light:.0f}%)"
    accent = (f"hsl({accent_hue:.0f} 12% 58%)" if neutral else f"hsl({accent_hue:.0f} 34% 62%)")
    light = f"hsl({body_hue:.0f} {body_sat * 0.6:.0f}% {min(88, body_light + 26):.0f}%)"
    ink = f"hsl({body_hue:.0f} 28% 20%)"
    palette = {"b": body, "a": accent, "k": ink, "l": light}

    bg_top = f"hsl({hue:.0f} 30% 96%)"
    bg_bottom = f"hsl({(hue + 10) % 360:.0f} 24% 89%)"
    scale = 3.1 + (b[4] / 255) * 0.4
    tilt = -3 + (b[5] / 255) * 6
    lift = 372 + (b[6] / 255) * 14
    label = escape(brand.upper()[:22])

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 800" width="800" height="800" role="img" aria-label="{label} {escape(title or obj_id)} illustration">
<defs>
<linearGradient id="bg" x1="0" y1="0" x2="0.3" y2="1">
<stop offset="0" stop-color="{bg_top}"/><stop offset="1" stop-color="{bg_bottom}"/>
</linearGradient>
<radialGradient id="glow" cx="0.5" cy="0.45" r="0.55">
<stop offset="0" stop-color="#ffffff" stop-opacity="0.75"/><stop offset="1" stop-color="#ffffff" stop-opacity="0"/>
</radialGradient>
<filter id="soft" x="-30%" y="-30%" width="160%" height="160%">
<feDropShadow dx="0" dy="10" stdDeviation="10" flood-color="{ink}" flood-opacity="0.18"/>
</filter>
<filter id="blur"><feGaussianBlur stdDeviation="10"/></filter>
</defs>
<rect width="800" height="800" fill="url(#bg)"/>
<rect width="800" height="800" fill="url(#glow)"/>
<ellipse cx="400" cy="678" rx="205" ry="26" fill="{ink}" opacity="0.14" filter="url(#blur)"/>
<g transform="translate(400 {lift:.0f}) scale({scale:.2f}) rotate({tilt:.1f}) translate(-100 -100)"
   filter="url(#soft)">{drawing.format(**palette)}</g>
<text x="46" y="716" font-family="Helvetica Neue, Helvetica, Arial, sans-serif" font-size="20"
      letter-spacing="3" fill="{ink}" opacity="0.55">{label}</text>
<text x="46" y="746" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="13"
      letter-spacing="1" fill="{ink}" opacity="0.32">{sku}</text>
</svg>
"""


@lru_cache(maxsize=64)
def category_banner(slug: str, name: str, hue: int) -> str:
    """A wide banner in the same system, used on department headers."""
    b = _bits(slug)
    drawing = OBJECTS.get(CATEGORY_FALLBACK.get(slug, "box"), OBJECTS["box"])
    ink = f"hsl({hue:.0f} 30% 20%)"
    palette = {"b": f"hsl({hue:.0f} 30% 46%)", "a": f"hsl({(hue + 150) % 360:.0f} 34% 62%)",
               "k": ink, "l": f"hsl({hue:.0f} 26% 80%)"}
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 320" width="1200" height="320" role="img" aria-label="{escape(name)} illustration">
<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1">
<stop offset="0" stop-color="hsl({hue:.0f} 32% 94%)"/><stop offset="1" stop-color="hsl({(hue + 12) % 360:.0f} 26% 84%)"/>
</linearGradient></defs>
<rect width="1200" height="320" fill="url(#g)"/>
<circle cx="{880 + b[1] % 60}" cy="150" r="190" fill="#ffffff" opacity="0.5"/>
<ellipse cx="960" cy="288" rx="150" ry="14" fill="{ink}" opacity="0.12"/>
<g transform="translate(960 158) scale(1.15) rotate(-4) translate(-100 -100)">{drawing.format(**palette)}</g>
</svg>
"""
