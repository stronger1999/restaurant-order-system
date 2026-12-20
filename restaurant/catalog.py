"""Category, dish, PLN price and description. Photo order follows the two menu sheets."""

DISHES = [
    (
        "Mains",
        "Lamb Couscous",
        "46.00",
        "Steamed semolina, slow-cooked lamb, chickpeas and seasonal vegetables.",
    ),
    (
        "Grill",
        "Chicken Brochettes",
        "36.00",
        "Lemon and garlic chicken skewers, charred over an open flame.",
    ),
    (
        "Mains",
        "Chicken with Olives",
        "39.00",
        "Braised chicken, green olives and preserved lemon in a saffron sauce.",
    ),
    (
        "Starters",
        "Bourek",
        "19.00",
        "Crisp pastry rolls with minced beef and parsley, served with lemon.",
    ),
    (
        "Starters",
        "Chorba Frik",
        "18.00",
        "A tomato and cracked wheat soup with lamb, chickpeas and coriander.",
    ),
    (
        "Starters",
        "Hmiss",
        "17.00",
        "Fire-roasted peppers and tomatoes with olive oil and warm flatbread.",
    ),
    (
        "Grill",
        "Chicken Burger",
        "29.99",
        "Crispy chicken, lettuce and house sauce in a toasted bun with fries.",
    ),
    (
        "Mains",
        "Pasta Alfredo",
        "34.99",
        "Fettuccine tossed with butter, cream, black pepper and Parmesan.",
    ),
    (
        "Desserts",
        "Baklawa",
        "16.00",
        "Layers of pastry and pistachios soaked in orange blossom honey.",
    ),
    (
        "Desserts",
        "Mhalbi",
        "15.00",
        "Chilled rice pudding scented with orange blossom and pistachios.",
    ),
    ("Drinks", "Mint Tea", "10.00", "Green tea steeped with fresh mint, served hot."),
    (
        "Drinks",
        "House Lemonade",
        "13.00",
        "Fresh lemon juice, mint and ice with a touch of cane sugar.",
    ),
]
PHOTOS = {dish[1]: i for i, dish in enumerate(DISHES)}
