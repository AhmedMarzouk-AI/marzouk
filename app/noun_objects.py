"""Which object a catalogue noun is, exactly.

`app/imaging.choose_object` guesses from keywords, which is fine for a free-text
title but wrong for the catalogue's own nouns: "Adjustable Dumbbell" ends with
"table", "Table Lamp" starts with "table", and a blender sold by "Ironpot"
matched "pot". Every noun the catalogue can generate is listed here, so a product
shows the photograph — and the specification table — of the thing it actually is.

Keys are the exact nouns in `app/catalogue_data.py`; values are object types from
`app/imaging.OBJECTS`.
"""

from __future__ import annotations

NOUN_OBJECTS: dict[str, str] = {
    # electronics
    "Wireless Earbuds": "earbuds", "Over-Ear Headphones": "headphones",
    "Portable Speaker": "speaker", "Soundbar": "speaker", "Studio Monitors": "speaker",
    "Smartphone": "phone", "Tablet": "phone", "Rugged Phone Case": "phone", "Power Bank": "charger",
    "Laptop": "laptop", '27" Monitor': "monitor", "Mechanical Keyboard": "keyboard",
    "Wireless Mouse": "electronics", "Docking Station": "electronics",
    "Mirrorless Camera": "camera", "Action Camera": "camera", "Travel Tripod": "electronics",
    "Gimbal Stabiliser": "electronics",
    "Smartwatch": "watch", "Fitness Band": "watch", "Smart Ring": "watch", "Heart-Rate Strap": "watch",
    "USB-C Cable": "cable", "65 W GaN Charger": "charger", "HDMI 2.1 Cable": "cable",
    "Cable Organiser Set": "cable",
    # home
    "Accent Chair": "chair", "Bookshelf": "shelf", "Side Table": "table", "Bench": "chair",
    "Bed Frame": "bed",
    "Duvet Set": "bedding", "Sheet Set": "bedding", "Pillow Pair": "bedding", "Throw Blanket": "bedding",
    "Wall Mirror": "mirror", "Ceramic Vase": "vase", "Picture Frame": "frame", "Wall Clock": "clock",
    "Storage Basket": "basket", "Shoe Rack": "shelf", "Wardrobe Organiser": "basket",
    "Under-Bed Box": "box",
    "Table Lamp": "lamp", "Pendant Shade": "lamp", "LED Strip": "lamp", "Night Light": "lamp",
    # kitchen
    "Frying Pan": "pan", "Saucepan": "pan", "Dutch Oven": "pot", "Wok": "pan", "Griddle": "pan",
    "Loaf Tin": "tin", "Cake Pan": "pan", "Baking Mat": "mat", "Cooling Rack": "shelf",
    "Blender": "blender", "Air Fryer": "pot", "Electric Kettle": "kettle", "Toaster": "toaster",
    "Hand Mixer": "blender",
    "Dinner Plate Set": "plate", "Mug Set": "mug", "Cutlery Set": "plate", "Serving Bowl": "bowl",
    "Chef's Knife": "knife", "Cutting Board": "board", "Y-Peeler": "knife", "Kitchen Scale": "electronics",
    # clothing
    "Oxford Shirt": "shirt", "Heavyweight T-Shirt": "tshirt", "Knit Sweater": "sweater",
    "Hoodie": "sweater", "Linen Shirt": "shirt",
    "Chino Trousers": "trousers", "Wide-Leg Jeans": "trousers", "Cargo Shorts": "trousers",
    "Joggers": "trousers",
    "Rain Shell": "jacket", "Quilted Jacket": "jacket", "Wool Coat": "jacket", "Bomber Jacket": "jacket",
    "Canvas Sneakers": "sneaker", "Leather Boots": "boot", "Running Shoes": "sneaker", "Sandals": "sneaker",
    "Leather Belt": "bag", "Wool Scarf": "sweater", "Baseball Cap": "cap", "Canvas Tote": "bag",
    # books
    "Novel": "book", "Short Story Collection": "book", "Translated Novel": "book",
    "Essay Collection": "book", "Memoir": "book", "Popular Science": "book", "Business Book": "book",
    "Picture Book": "book", "Middle-Grade Adventure": "book", "Activity Book": "book",
    "Cookbook": "book", "Atlas": "book", "Dictionary": "book", "Study Guide": "book",
    "Poetry Collection": "book", "Bilingual Anthology": "book",
    # sports
    "Adjustable Dumbbell": "dumbbell", "Kettlebell": "kettlebell", "Resistance Band Set": "mat",
    "Jump Rope": "mat", "Ab Wheel": "wheel",
    "Hydration Vest": "bag", "Running Belt": "bag", "Reflective Jacket": "jacket",
    "Compression Socks": "sneaker",
    "Helmet": "helmet", "Bike Light Set": "lamp", "Floor Pump": "charger", "Saddle Bag": "bag",
    "Chain Lock": "wheel",
    "Yoga Mat": "mat", "Cork Block": "blocks", "Cotton Strap": "mat", "Bolster": "mat",
    "Camping Chair": "chair", "Headlamp": "lamp", "Dry Bag": "bag", "Trekking Poles": "poles",
    # toys
    "Brick Set": "blocks", "Magnetic Tiles": "blocks", "Wooden Blocks": "blocks", "Model Kit": "toolbox",
    "Jigsaw Puzzle": "puzzle", "Wooden Puzzle": "puzzle", "3D Puzzle": "puzzle",
    "Strategy Game": "box", "Party Game": "box", "Family Game": "box", "Card Game": "box",
    "Plush Toy": "plush", "Plush Set": "plush", "Weighted Plush": "plush",
    "Balance Bike": "wheel", "Scooter": "wheel", "Sand Set": "ball", "Kite": "ball",
    # beauty
    "Hyaluronic Serum": "tube", "Barrier Moisturiser": "tube", "Gel Cleanser": "tube",
    "Mineral SPF 50": "tube", "Retinol Night Cream": "jar",
    "Sulphate-Free Shampoo": "bottle", "Repair Conditioner": "bottle", "Scalp Serum": "tube",
    "Hair Oil": "bottle", "Deep Mask": "jar",
    "Eau de Parfum": "bottle", "Body Mist": "bottle", "Discovery Set": "bottle",
    "Satin Lipstick": "tube", "Volumising Mascara": "tube", "Skin Tint": "tube", "Brow Pencil": "pen",
    "Makeup Brush Set": "pen", "Gua Sha Stone": "tube", "Silk Scrunchie Set": "basket",
    "Heatless Curling Set": "tube",
    # tools
    "Claw Hammer": "hammer", "Screwdriver Set": "screws", "Adjustable Wrench": "wrench",
    "Combination Pliers": "wrench", "Hacksaw": "knife",
    "Cordless Drill": "drill", "Orbital Sander": "drill", "Angle Grinder": "drill", "Jigsaw": "drill",
    "Tape Measure": "cable", "Laser Level": "electronics", "Spirit Level": "wrench",
    "Digital Calipers": "wrench",
    "Screw Assortment": "screws", "Wall Plug Set": "screws", "Cable Tie Pack": "cable", "Hinge Pair": "screws",
    "Safety Glasses": "glasses", "Work Gloves": "gloves", "Ear Defenders": "headphones",
    "Respirator Mask": "gloves",
    # groceries
    "Olive Oil": "bottle", "Basmati Rice": "bag", "Dried Pasta": "box", "Red Lentils": "jar",
    "Chickpeas": "tin", "Sea Salt": "jar",
    "Whole Bean Coffee": "bag", "Ground Coffee": "bag", "Green Tea": "box", "Hibiscus Tea": "bag",
    "Cardamom Blend": "jar",
    "Roasted Almonds": "bag", "Dark Chocolate": "box", "Date Bars": "box", "Sourdough Crackers": "box",
    "Mixed Nuts": "bag",
    "Dish Soap": "bottle", "Laundry Liquid": "bottle", "Kitchen Towels": "paperstack",
    "Bin Liners": "box", "Surface Spray": "spray",
    "Rolled Oats": "bag", "Wildflower Honey": "jar", "Tahini": "jar", "Fig Jam": "jar", "Granola": "bag",
    # office
    "Hardcover Notebook": "notebook", "Gel Pen Set": "pen", "Highlighter Set": "pen",
    "Sticky Notes": "paperstack",
    "A4 Paper Ream": "paperstack", "Sketchbook": "notebook", "Envelopes": "paperstack",
    "Label Sheets": "paperstack",
    "Desk Mat": "mat", "Monitor Stand": "monitor", "Cable Tray": "electronics", "Pen Pot": "mug",
    "Footrest": "box",
    "Toner Cartridge": "box", "Ink Bottle Set": "bottle", "Photo Paper Pack": "paperstack",
    # garden
    "Ceramic Pot": "plantpot", "Hanging Planter": "plantpot", "Raised Bed": "plantpot",
    "Saucer Set": "plantpot", "Self-Watering Pot": "plantpot",
    "Hand Trowel": "trowel", "Pruning Shears": "knife", "Watering Can": "wateringcan",
    "Leaf Rake": "trowel", "Kneeler": "mat",
    "Seed Packet Set": "seedpacket", "Potting Mix": "bag", "Liquid Fertiliser": "bottle",
    "Coco Coir Block": "blocks",
    "Solar Lantern": "lantern", "Bird Feeder": "lantern", "Hose Reel": "hose", "Bench Cover": "basket",
    "Wind Chime": "lantern",
    # pets
    "No-Pull Harness": "bag", "Leather Leash": "bag", "Chew Toy": "bone", "Orthopaedic Bed": "basket",
    "Travel Bowl": "petbowl",
    "Scratching Post": "bone", "Litter Mat": "mat", "Play Tunnel": "bone", "Ceramic Bowl": "petbowl",
    "Window Perch": "petbowl",
    "Internal Filter": "electronics", "Gravel Set": "tin", "Fine Net": "tin", "LED Light Bar": "lamp",
    "Slicker Brush": "pen", "Nail Clippers": "screws", "Pet Shampoo": "bottle", "Grooming Glove": "gloves",
    # automotive
    "Wash Mitt": "gloves", "Ceramic Wax": "jar", "Microfibre Set": "gloves", "Tyre Inflator": "charger",
    "Glass Cleaner": "spray",
    "Seat Cover": "basket", "Phone Mount": "phone", "Boot Organiser": "box", "Sunshade": "basket",
    "Floor Mat Set": "mat",
    "Jump Starter": "charger", "Tow Rope": "cable", "Warning Triangle": "toolbox", "Tyre Gauge": "charger",
    "Tyre Repair Kit": "toolbox",
    "Chain Lube": "spray", "Bike Cover": "basket", "Disc Lock": "wheel", "Riding Gloves": "gloves",
}

# The extra nouns a subcategory can also draw on.
NOUN_OBJECTS.update({
    # electronics
    "Turntable": "electronics", "Radio": "speaker", "Bone-Conduction Headphones": "headphones",
    "Desk Microphone": "electronics", "Wireless Charger": "charger", "Tablet Keyboard Case": "phone",
    "SIM Ejector Kit": "electronics", "Webcam": "webcam", "Laptop Stand": "electronics",
    "External SSD": "electronics", "Trackball": "electronics", "Camera Bag": "bag",
    "ND Filter Set": "electronics", "Remote Shutter": "electronics", "Light Panel": "lamp",
    "Watch Strap": "watch", "Sleep Tracker": "watch", "Chest Strap": "watch", "USB-C Hub": "electronics",
    "MagSafe Puck": "charger", "Travel Adapter": "charger", "Cable Clips": "cable",
    # home
    "Dining Chair": "chair", "Console Table": "table", "Ottoman": "chair", "Coat Stand": "shelf",
    "Mattress Protector": "bedding", "Bed Runner": "bedding", "Pillowcase Pair": "bedding",
    "Candle Holder": "vase", "Bookends": "bookstack", "Wall Hooks": "screws", "Plant Stand": "shelf",
    "Drawer Divider": "box", "Laundry Hamper": "basket", "Jewellery Tray": "basket",
    "Floor Lamp": "lamp", "Reading Light": "lamp", "Clip Lamp": "lamp",
    # kitchen
    "Stock Pot": "pot", "Sauté Pan": "pan", "Roasting Tin": "pan", "Steamer Insert": "pot",
    "Muffin Tray": "tin", "Pie Dish": "plate", "Dough Scraper": "knife",
    "Food Processor": "blender", "Rice Cooker": "pot", "Milk Frother": "kettle", "Slow Cooker": "pot",
    "Side Plate Set": "plate", "Teapot": "kettle", "Salad Servers": "plate", "Glass Tumbler Set": "mug",
    "Bread Knife": "knife", "Paring Knife": "knife", "Kitchen Shears": "knife", "Honing Steel": "knife",
    # clothing
    "Polo Shirt": "shirt", "Flannel Shirt": "shirt", "Tank Top": "tshirt", "Cardigan": "sweater",
    "Pleated Trousers": "trousers", "Denim Shorts": "trousers", "Track Pants": "trousers",
    "Fleece Jacket": "jacket", "Parka": "jacket", "Gilet": "jacket", "Trench Coat": "jacket",
    "Chelsea Boots": "boot", "Trail Shoes": "sneaker", "Loafer": "sneaker", "Flip Flops": "sneaker",
    "Beanie": "cap", "Leather Wallet": "bag", "Silk Scarf": "sweater", "Wool Socks": "sneaker",
    # books
    "Graphic Novel": "book", "Novella": "book", "Historical Novel": "book", "Travel Writing": "book",
    "Science Essays": "book", "Biography": "book", "Board Book": "book", "Early Reader": "book",
    "Colouring Book": "book", "Field Guide": "book", "Home Repair Manual": "book",
    "World Almanac": "book", "Collected Poems": "book", "Prose Poems": "book",
    # sports
    "Medicine Ball": "ball", "Foam Roller": "mat", "Pull-Up Bar": "dumbbell", "Slam Ball": "ball",
    "Running Cap": "cap", "Reflective Vest": "bag", "Massage Stick": "mat", "Bike Computer": "watch",
    "Bar Tape": "cable", "Multi-Tool": "wrench", "Bottle Cage": "screws",
    "Meditation Cushion": "mat", "Yoga Wheel": "wheel", "Toe Towel": "mat",
    "Camp Stove": "pot", "Sleeping Pad": "mat", "Fire Starter": "lantern", "Compass": "watch",
    # toys
    "Gear Set": "blocks", "Marble Run": "blocks", "Robot Kit": "toolbox", "Wooden Puzzle Set": "puzzle",
    "Floor Puzzle": "puzzle", "Cooperative Game": "box", "Trivia Game": "box", "Dice Set": "box",
    "Plush Keyring": "plush", "Weighted Blanket": "basket", "Bubble Kit": "bottle", "Chalk Set": "pen",
    "Water Table": "blocks",
    # beauty
    "Eye Cream": "jar", "Clay Mask": "jar", "Lip Balm": "tube", "Essence": "bottle",
    "Leave-In Spray": "spray", "Curl Cream": "tube", "Dry Shampoo": "spray",
    "Solid Perfume": "tin", "Hair Mist": "spray", "Lip Liner": "pen", "Setting Spray": "spray",
    "Blush": "tin", "Jade Roller": "tube", "Sleep Mask": "gloves", "Travel Bottles": "bottle",
    # tools
    "Chisel Set": "screws", "Mallet": "hammer", "File Set": "screws", "Utility Knife": "knife",
    "Circular Saw": "drill", "Impact Driver": "drill", "Heat Gun": "drill", "Rotary Tool": "drill",
    "Angle Finder": "wrench", "Stud Finder": "electronics", "Micrometer": "wrench",
    "Anchor Bolt Set": "screws", "Washer Pack": "screws", "Bracket Pair": "screws",
    "Knee Pads": "gloves", "Hi-Vis Vest": "bag", "First Aid Kit": "toolbox",
    # groceries
    "Bulgur": "bag", "Freekeh": "bag", "Tahini Paste": "jar", "Pomegranate Molasses": "bottle",
    "Decaf Coffee": "bag", "Espresso Blend": "bag", "Mint Tea": "box", "Coffee Filters": "paperstack",
    "Roasted Chickpeas": "bag", "Fruit Leather": "box", "Sesame Bars": "box", "Popcorn": "bag",
    "Sponge Set": "gloves", "Fabric Softener": "bottle", "Broom": "trowel",
    "Muesli": "bag", "Date Syrup": "jar", "Peanut Butter": "jar", "Pancake Mix": "box",
    # office
    "Fountain Pen": "pen", "Pencil Set": "pen", "Eraser Pack": "paperstack", "Ruler": "paperstack",
    "Graph Pad": "paperstack", "Notebook Set": "notebook", "Card Stock": "paperstack",
    "Wrist Rest": "mat", "Desk Lamp": "lamp", "Drawer Organiser": "box",
    "Label Roll": "paperstack", "Photo Ink Set": "bottle",
    # garden
    "Window Box": "plantpot", "Plant Mister": "spray", "Pot Feet": "plantpot",
    "Bulb Planter": "trowel", "Hose Nozzle": "hose", "Garden Fork": "trowel", "Twine": "hose",
    "Seed Trays": "seedpacket", "Root Tonic": "bottle", "Compost Bag": "bag",
    "Garden Stool": "chair", "Door Mat": "mat", "Solar String Lights": "lantern",
    # pets
    "Dog Coat": "jacket", "Training Clicker": "electronics", "Slow Feeder Bowl": "petbowl",
    "Cat Bed": "basket", "Feather Wand": "bone", "Water Fountain": "petbowl",
    "Air Pump": "electronics", "Thermometer": "electronics", "Background Film": "paperstack",
    "Deshedding Tool": "pen", "Ear Cleaner": "bottle", "Grooming Table": "table",
    # automotive
    "Tyre Shine": "spray", "Wheel Brush": "gloves", "Tar Remover": "spray",
    "Steering Cover": "gloves", "Boot Liner": "mat", "Air Freshener": "spray",
    "Tyre Pressure Monitor": "charger", "Warning Vest": "bag", "Fire Extinguisher": "spray",
    "Tank Bag": "bag", "Rain Suit": "jacket", "Helmet Lock": "wheel",
})
