"""Theme configurations. A theme is pure data; static/art.js knows how to draw each layer."""

def _t(id, name, desc, sky, ink, accent, font, layers, effects, ground="#ffffff"):
    return {"id": id, "name": name, "description": desc,
            "config": {"sky": sky, "ink": ink, "accent": accent, "font": font,
                       "layers": layers, "effects": effects, "ground": ground}}

THEMES = [
    _t("golden", "Luxury Golden", "Champagne gold on midnight navy", ["#080d1c", "#1b2646"], "#f8f3e9", "#d8b66b",
       "cormorant", ["stars", "baubles", "frame", "goldhills"], ["sparkle"], "#141d36"),
    _t("snowfall", "Snowfall Wonderland", "Quiet blue hills under fresh snow", ["#274a78", "#a9c8e4"], "#ffffff", "#ffffff",
       "playfair", ["moon", "hills", "pines"], ["snow"], "#eef5fc"),
    _t("cabin", "Cozy Cabin", "Warm windows on a cold evening", ["#1d1730", "#6b3f4e"], "#fff4e0", "#f2b155",
       "lora", ["stars", "hills", "pines", "cabin"], ["snow"], "#d9d3e4"),
    _t("romantic", "Romantic Christmas", "Rose dusk and floating hearts", ["#3d0b22", "#a63a52"], "#fff0f2", "#f4b6c2",
       "greatvibes", ["hearts", "lights", "hills"], ["sparkle"], "#5c1530"),
    _t("cute", "Cute Christmas", "A happy snowman and candy stripes", ["#bfe6ef", "#fdeef0"], "#5a1d2b", "#b42335",
       "fredoka", ["lights", "hills", "snowman", "gifts"], ["snow"], "#ffffff"),
    _t("minimal", "Minimal White", "One tree, lots of calm", ["#fbf9f4", "#eee9df"], "#1f2a24", "#174d3a",
       "jost", ["onetree"], [], "#e4ded2"),
    _t("vintage", "Vintage Christmas", "Aged paper, holly and ink", ["#efe0bd", "#d9c08f"], "#3b2415", "#8c2f22",
       "im_fell", ["frame", "holly", "paper"], [], "#b99c68"),
    _t("forest", "Magical Forest", "Deep pines and drifting lights", ["#04140f", "#174d3a"], "#eafff2", "#ffe59a",
       "dancing", ["stars", "pines", "fireflies"], ["sparkle"], "#0b2c22"),
    _t("nightsky", "Night Sky", "Aurora and one bright star", ["#050818", "#17205a"], "#eef1ff", "#9fe8d0",
       "josefin", ["aurora", "stars", "bigstar", "hills", "pines"], ["stars"], "#1b2450"),
    _t("redgold", "Festive Red & Gold", "Classic garland and ornaments", ["#6d0f1c", "#b42335"], "#fff6df", "#f0cd7a",
       "playfair", ["garland", "baubles", "frame", "gifts"], ["lights"], "#4d0a13"),
    _t("cartoon", "Cartoon Christmas", "Bold shapes, bright and playful", ["#2f7fd6", "#8fd0ff"], "#ffffff", "#ffe45c",
       "baloo", ["sun", "hills", "tree", "snowman", "gifts"], ["snow"], "#ffffff"),
    _t("cinematic", "Cinematic Winter", "Mountain dawn in wide frame", ["#0e1a2b", "#c97b5a"], "#f8f3e9", "#f3c7a0",
       "cormorant", ["stars", "mountains", "pines", "letterbox"], ["snow"], "#1a2533"),
]

FONTS = {
    "greatvibes": ("Elegant script", "Great Vibes"), "dancing": ("Elegant script", "Dancing Script"),
    "playfair": ("Modern serif", "Playfair Display"), "cormorant": ("Modern serif", "Cormorant Garamond"),
    "lora": ("Modern serif", "Lora"), "im_fell": ("Modern serif", "IM Fell English"),
    "jost": ("Minimal sans-serif", "Jost"), "josefin": ("Minimal sans-serif", "Josefin Sans"),
    "caveat": ("Handwritten", "Caveat"), "kalam": ("Handwritten", "Kalam"),
    "fredoka": ("Playful", "Fredoka"), "baloo": ("Playful", "Baloo 2"),
}

EFFECTS = ["snow", "gentle", "lights", "stars", "treelights", "sparkle"]

SUGGESTIONS = [
    "May your Christmas be filled with happiness, love and beautiful memories.",
    "Wishing you a warm, joyful Christmas and a bright new year.",
    "You make every season brighter. Merry Christmas!",
    "Sending you cake, carols and the biggest Christmas hug.",
    "Thank you for being family. Have a blessed Christmas.",
]
