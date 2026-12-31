"""Bank text -> the shop's name and its group. The first match wins; edit the words freely. A group picked in the app beats this table."""
import re

FOOD, GROC, SHOP, TRAVEL, ROAD, BILLS = "Food and dining", "Groceries", "Shopping", "Travel", "Fuel and transport", "Bills"
HEALTH, FUN, FEES, BACK, EMI, SOFT, COFFEE, PETS, HOME = "Health", "Entertainment", "Fees and charges", "Cashback", "EMI", "Software", "Coffee", "Pets", "Home"
ALL = [FOOD, GROC, SHOP, COFFEE, PETS, ROAD, TRAVEL, SOFT, FUN, BILLS, HEALTH, HOME, EMI, FEES, BACK]

BRANDS = [(re.compile(p, re.I), name, g) for p, name, g in [
    # money moved by the bank itself
    (r"swiggy.*(cash ?back|\bcb\b)", "Swiggy cashback", BACK), (r"fuel surcharge.*rev", "Fuel surcharge refund", BACK), (r"cash ?back", "Cashback", BACK),
    (r"interest.*amortization|emi interest|offus emi,\s*int", "EMI interest", FEES), (r"offus emi,\s*procng", "EMI processing fee", FEES),
    (r"principal amount amortization|emi principal|offus emi,\s*prin", "EMI instalment", EMI), (r"aggregator\W+emi|offus\W+credit", "Moved to EMI", EMI),
    (r"fcy markup|forex", "Forex charges", FEES), (r"^dcc fee", "Foreign merchant fee", FEES), (r"annual fee|membership fee|joining fee", "Membership fee", FEES), (r"^[cis]gst\b|^gst\b", "GST on charges", FEES),
    # shops known across the country; the first match wins, so longer names come first
    (r"instamart|swiggy grocery", "Swiggy Instamart", GROC), (r"amazon.*(?:grocery|fresh)", "Amazon Grocery", GROC), (r"zepto", "Zepto", GROC),
    (r"blinkit", "Blinkit", GROC), (r"bigbasket", "BigBasket", GROC), (r"licious", "Licious", GROC), (r"country delight", "Country Delight", GROC),
    (r"dmart|avenue supermarts", "DMart", GROC), (r"jio ?mart", "JioMart", GROC), (r"reliance fresh", "Reliance Fresh", GROC),
    (r"dineout", "Swiggy Dineout", FOOD), (r"swiggy|bundl tech", "Swiggy", FOOD), (r"zomato", "Zomato", FOOD), (r"mc ?donald|hardcastle", "McDonald's", FOOD),
    (r"domino", "Domino's", FOOD), (r"\bkfc\b", "KFC", FOOD), (r"pizza hut", "Pizza Hut", FOOD), (r"burger king", "Burger King", FOOD), (r"subway", "Subway", FOOD),
    (r"baskin", "Baskin Robbins", FOOD),
    (r"starbucks", "Starbucks", COFFEE), (r"cafe coffee day", "Cafe Coffee Day", COFFEE), (r"third wave", "Third Wave Coffee", COFFEE),
    (r"blue tokai", "Blue Tokai Coffee", COFFEE), (r"tim hortons", "Tim Hortons", COFFEE),
    (r"amazon web services|\baws\b", "AWS", SOFT), (r"google cloud", "Google Cloud", SOFT), (r"openai", "OpenAI", SOFT), (r"anthropic|claude", "Anthropic", SOFT),
    (r"github", "GitHub", SOFT), (r"godaddy", "GoDaddy", SOFT), (r"microsoft", "Microsoft", SOFT), (r"adobe", "Adobe", SOFT),
    (r"netflix", "Netflix", FUN), (r"spotify", "Spotify", FUN), (r"hotstar", "JioHotstar", FUN), (r"sonyliv", "SonyLIV", FUN),
    (r"google ?(?:play|india digital)", "Google Play", FUN), (r"apple\.com|itunes", "Apple", FUN), (r"bookmyshow|bigtree", "BookMyShow", FUN),
    (r"district", "District", FUN), (r"pvr|inox", "PVR INOX", FUN),
    (r"amazon", "Amazon", SHOP), (r"flipkart", "Flipkart", SHOP), (r"myntra", "Myntra", SHOP), (r"ajio", "AJIO", SHOP), (r"meesho", "Meesho", SHOP),
    (r"nykaa", "Nykaa", SHOP), (r"tata ?cliq", "Tata CLiQ", SHOP), (r"croma", "Croma", SHOP), (r"reliance digital", "Reliance Digital", SHOP),
    (r"vijay sales", "Vijay Sales", SHOP), (r"westside", "Westside", SHOP), (r"zudio", "Zudio", SHOP), (r"life ?style internat", "Lifestyle", SHOP),
    (r"shoppers stop", "Shoppers Stop", SHOP), (r"pantaloons", "Pantaloons", SHOP), (r"\bikea\b", "IKEA", SHOP), (r"decathlon", "Decathlon", SHOP),
    (r"\btitan\b", "Titan", SHOP), (r"tanishq", "Tanishq", SHOP), (r"lenskart", "Lenskart", SHOP), (r"\bbata\b", "Bata", SHOP), (r"adidas", "Adidas", SHOP),
    (r"\bnike\b", "Nike", SHOP),
    (r"make ?my ?trip", "MakeMyTrip", TRAVEL), (r"goibibo", "Goibibo", TRAVEL), (r"cleartrip", "Cleartrip", TRAVEL), (r"yatra", "Yatra", TRAVEL),
    (r"irctc", "IRCTC", TRAVEL), (r"air india", "Air India", TRAVEL), (r"indigo", "IndiGo", TRAVEL), (r"akasa", "Akasa Air", TRAVEL), (r"redbus", "redBus", TRAVEL),
    (r"airbnb", "Airbnb", TRAVEL), (r"booking\.com", "Booking.com", TRAVEL), (r"\boyo\b", "OYO", TRAVEL), (r"marriott", "Marriott", TRAVEL),
    (r"\btaj\b", "Taj Hotels", TRAVEL),
    (r"\buber\b", "Uber", ROAD), (r"olacabs|\bola\b", "Ola", ROAD), (r"rapido", "Rapido", ROAD), (r"fastag", "FASTag", ROAD),
    (r"reliance bp|jio-?bp", "Jio-bp", ROAD),
    (r"tata ?play", "Tata Play", BILLS), (r"airtel", "Airtel", BILLS), (r"\bjio\b", "Jio", BILLS), (r"vodafone|\bvi\b", "Vi", BILLS), (r"bsnl", "BSNL", BILLS),
    (r"act fibernet", "ACT Fibernet", BILLS),
    (r"tata ?1mg", "Tata 1mg", HEALTH), (r"apollo pharm", "Apollo Pharmacy", HEALTH), (r"pharmeasy", "PharmEasy", HEALTH), (r"netmeds", "Netmeds", HEALTH),
    (r"practo", "Practo", HEALTH), (r"cult\.?fit", "Cultfit", HEALTH),
    (r"urban ?company", "Urban Company", HOME), (r"pepperfry", "Pepperfry", HOME),
]]
WORDS = [(re.compile(p, re.I), g) for p, g in [
    (r"\b(pets?|petcare|vet|veterinary|supertails|royal canin|pedigree|whiskas|drools)\b", PETS),
    (r"\b(coffee|cafe|café|roasters?)\b", COFFEE),
    (r"\b(petrol|petroleum|fuel|indian ?oil|iocl|bpcl|hpcl|shell|toll|parking|charging|metro|cabs?|motors|automobiles)\b", ROAD),
    (r"\b(hosting|domains?|software|cloud|saas)\b", SOFT),
    (r"\b(super ?market|hypermarket|kirana|provision|grocer\w*|fruits?|vegetables?|dairy)\b", GROC),
    (r"\b(restaurants?|foods?|kitchen|tea|sweets?|mithai|brew\w*|beverages\w*|bakery|dhaba|biryani|pizza)\b", FOOD),
    (r"\b(hotels?|resorts?|airlines?|airways|travels?|tours?)\b", TRAVEL),
    (r"\b(medical|pharmacy|hospital|clinic|chemist|diagnostics?|dental)\b", HEALTH), (r"\b(entertainment\w*|cinemas?|movies?)\b", FUN),
    (r"\b(retail|clothing|fashion|footwear|jewellers?|electronics)\b", SHOP), (r"\b(insurance|electricity|broadband|recharges?|prepaid|postpaid|gas)\b", BILLS),
    (r"\b(finance charge|late fee|surcharge|fee|interest)\b", FEES),
]]


def brand(text):
    return next(((n, g) for p, n, g in BRANDS if p.search(text)), None)


def group(text):
    """None when the text does not say: a person's name or a bare UPI ID. The app then shows no group."""
    b = brand(text)
    return b[1] if b else next((g for p, g in WORDS if p.search(text)), None)
