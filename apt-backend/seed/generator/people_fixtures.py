"""Synthetic people, places and free text. Names are random combinations, mail uses a reserved domain and phone numbers start
with 5, a range Indian mobile numbers never use, so nothing here can reach or identify a real person."""
from __future__ import annotations

FIRST_NAMES = ("Aarav", "Ananya", "Vikram", "Meera", "Rohan", "Ishita", "Karthik", "Divya", "Arjun", "Sneha", "Farhan", "Priya", "Nikhil", "Lakshmi", "Sameer", "Tanvi", "Joseph", "Harpreet", "Zoya", "Devika", "Manoj", "Revathi", "Aditya", "Nandini")
LAST_NAMES = ("Sharma", "Iyer", "Reddy", "Nair", "Banerjee", "Patel", "Khan", "Menon", "Gupta", "D'Souza", "Kulkarni", "Singh", "Chatterjee", "Pillai", "Bose", "Verma", "Rao", "Fernandes", "Joshi", "Das")
# (city, state name as in utils.india_util, PIN prefix)
CITIES = (
    ("Bengaluru", "Karnataka", "560"), ("Mysuru", "Karnataka", "570"), ("Chennai", "Tamil Nadu", "600"), ("Coimbatore", "Tamil Nadu", "641"), ("Hyderabad", "Telangana", "500"),
    ("Kochi", "Kerala", "682"), ("Mumbai", "Maharashtra", "400"), ("Pune", "Maharashtra", "411"), ("Ahmedabad", "Gujarat", "380"), ("New Delhi", "Delhi", "110"),
    ("Jaipur", "Rajasthan", "302"), ("Kolkata", "West Bengal", "700"), ("Bhubaneswar", "Odisha", "751"), ("Chandigarh", "Chandigarh", "160"),
)
STREETS = ("MG Road", "Station Road", "Lake View Street", "Industrial Area Phase 2", "Temple Road", "Ring Road", "Park Avenue", "College Road")
AREAS = ("Indiranagar", "Gandhi Nagar", "Shanti Colony", "Tech Park Layout", "Green Meadows", "Old Town", "")

# persona key -> (display name, what it is for). Each gets a password so a tester can sign in as it.
PERSONAS = (
    ("frequent", "Frequent Buyer", "many orders, reviews and a wishlist"),
    ("new", "New Customer", "registered recently, no orders, no address"),
    ("noorders", "Window Shopper", "older account that never ordered"),
    ("addresses", "Many Addresses", "several saved addresses"),
    ("abandoned", "Abandoned Cart", "a cart left idle with an offer"),
    ("inactive", "Inactive Account", "disabled account; sign-in must fail"),
    ("business", "Business Buyer", "B2B account with a GSTIN, bulk orders and quotes"),
)
STAFF = (("owner_admin", "owner"), ("inventory_manager", "inventory"), ("order_manager", "orders"), ("support", "support"))

REVIEW_TEXT = {
    5: (("Excellent build", "Does exactly what the listing says and arrived well packed."), ("Highly recommended", "Fit and finish are very good. Would order again."), ("Great value", "Performed reliably through several weekends of testing.")),
    4: (("Good product", "Works well. Documentation could be a little clearer."), ("Solid choice", "Minor cosmetic marks, performance is fine.")),
    3: (("Does the job", "Average for the price. Usable for hobby projects."), ("Mixed feelings", "Works, but I had to redo one connection.")),
    2: (("Below expectation", "Quality control could be better; one item in the pack was loose."),),
    1: (("Not for me", "Did not suit my build and was harder to set up than expected."),),
}
RATING_WEIGHTS = (3, 5, 12, 35, 45)  # for 1..5 stars

TICKET_TOPICS = (
    ("order_help", "Question about my order", "Can you tell me when it will reach me?"),
    ("product_question", "Compatibility question", "Will this work with a 4S pack?"),
    ("payment", "Payment did not go through", "The payment page closed before I finished."),
    ("shipping", "Delivery address change", "Please confirm the delivery address on the order."),
    ("account", "Updating account details", "How do I change my phone number?"),
)
