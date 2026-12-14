"""Seed data ported from the front end's mock data (apt-ecommerce/packages/mock-data) so the web/mobile apps
can be pointed at the real API with the same catalogue. Images are the front end's design assets, served from /static."""
from __future__ import annotations

LAUNCH_CATEGORIES = [
    # name, slug, visual type
    ("Drones", "drones", "drone"),
    ("Batteries", "batteries", "battery"),
    ("Motors", "motors", "motor"),
    ("Power Modules", "power-modules", "module"),
    ("Chargers", "chargers", "charger"),
    ("Technical Toys", "technical-toys", "toy"),
    ("Life's Deals", "lifes-deals", "module"),
]

# category name -> list of (key, label, type, unit, filterable, required)
SPEC_TEMPLATES: dict[str, list[tuple[str, str, str, str | None, bool, bool]]] = {
    "Drones": [
        ("frame", "Frame", "text", None, False, False),
        ("camera", "Camera", "enum", None, True, False),
        ("motor_kv", "Motor KV", "numeric", "KV", True, False),
        ("battery", "Battery", "text", None, False, False),
        ("flight_time", "Flight time", "numeric", "min", True, False),
        ("weight", "Weight", "numeric", "g", True, False),
        ("range", "Range", "numeric", "km", True, False),
    ],
    "Batteries": [
        ("capacity", "Capacity", "numeric", "mAh", True, True),
        ("voltage", "Voltage", "enum", None, True, True),
        ("discharge", "Discharge", "numeric", "C", True, False),
        ("connector", "Connector", "enum", None, True, False),
    ],
    "Motors": [
        ("motor_kv", "Motor KV", "numeric", "KV", True, True),
        ("stator", "Stator", "enum", None, True, False),
        ("shaft", "Shaft", "enum", None, False, False),
        ("weight", "Weight", "numeric", "g", True, False),
    ],
    "Chargers": [
        ("input", "Input", "text", None, False, False),
        ("charge_power", "Charge power", "numeric", "W", True, False),
        ("cell_count", "Cell count", "enum", None, True, False),
        ("modes", "Modes", "text", None, False, False),
    ],
    "Power Modules": [
        ("current", "Current", "numeric", "A", True, False),
        ("firmware", "Firmware", "enum", None, True, False),
        ("input", "Input", "enum", None, True, False),
        ("mount", "Mount", "text", None, False, False),
    ],
    "Technical Toys": [
        ("skill_level", "Skill level", "enum", None, True, False),
        ("age", "Age", "enum", None, True, False),
        ("controller", "Controller", "enum", None, True, False),
        ("build_time", "Build time", "text", None, False, False),
    ],
}

# Category blueprints from the design (name, visual type, [(group, label)], [specification names]).
# "Batteries" and "Chargers" merge into the launch categories above (their groups become subcategories).
BLUEPRINTS: list[tuple[str, str, list[tuple[str, str]], list[str]]] = [
    ("Brushless Motors", "motor", [("Multirotor", "Efficiency"), ("Multirotor", "Heavy Lift"), ("Multirotor", "VTOL"), ("Fixed-Wing", "Efficiency"), ("Fixed-Wing", "Heavy Lift"), ("FPV", "Efficiency"), ("FPV", "Heavy Lift")],
     ["Motor type", "Stator size", "KV rating", "Supported voltage / cell count", "Continuous current", "Max power", "Weight", "Shaft diameter", "Mounting pattern", "Thrust data", "Recommended propeller"]),
    ("Propellers", "drone", [("Multirotor", "Efficiency"), ("Multirotor", "Heavy Lift"), ("Multirotor", "VTOL"), ("Fixed-Wing", "Efficiency"), ("Fixed-Wing", "Heavy Lift"), ("FPV", "Efficiency"), ("FPV", "Heavy Lift")],
     ["Diameter", "Pitch", "Blade count", "Material", "Rotation direction", "Hub / shaft size", "Folding / fixed", "Recommended motor", "Thrust test data"]),
    ("ESC (Electronic Speed Controllers)", "module", [("Multirotor", "Efficiency"), ("Multirotor", "Heavy Lift"), ("Multirotor", "VTOL"), ("Fixed-Wing", "Efficiency"), ("Fixed-Wing", "Heavy Lift"), ("FPV", "Efficiency"), ("FPV", "Heavy Lift")],
     ["Continuous current", "Burst current + duration", "Voltage / cell count", "Firmware", "Control protocol", "BEC output", "Connector", "Dimensions", "Cooling / IP rating"]),
    ("Batteries", "battery", [("LiPo Batteries", "Agriculture"), ("LiPo Batteries", "Heavy Lift"), ("LiPo Batteries", "FPV"), ("Li-ion Batteries", "Semi-solid"), ("Li-ion Batteries", "Cylindrical")], []),
    ("Cells", "battery", [("LiPo Cells", "Agriculture"), ("LiPo Cells", "Heavy Lift"), ("LiPo Cells", "FPV"), ("Li-ion Cells", "Semi-solid"), ("Li-ion Cells", "Cylindrical")],
     ["Chemistry", "Format", "Nominal voltage", "Capacity", "Max charge / discharge current", "Dimensions", "Weight", "Batch / lot"]),
    ("Chargers", "charger", [("Battery Chargers", "Balance charger"), ("Battery Chargers", "Smart charger"), ("Battery Chargers", "Multi-channel charger")], []),
    ("Avionics", "module", [("Flight Control", "Autopilot"), ("Flight Control", "Flight Controller"), ("GPS", "GNSS receiver"), ("GPS", "RTK GNSS")],
     ["Controller model", "Firmware compatibility", "IMU count", "Ports", "PWM outputs", "CAN / UART / I2C", "Power input", "Dimensions", "Weight"]),
    ("Telemetry", "module", [("Telemetry Systems", "Air unit"), ("Telemetry Systems", "Ground unit"), ("Telemetry Systems", "Radio modem")],
     ["Frequency band", "Legal region", "Output power", "Range conditions", "Data rate", "Interface", "Antenna", "Encryption", "Compatibility"]),
    ("Remote Control", "toy", [("Transmitters & Receivers", "Transmitter"), ("Transmitters & Receivers", "Receiver"), ("Transmitters & Receivers", "Antenna")],
     ["Channels", "Frequency band", "Protocol", "Receiver compatibility", "Output power", "Range conditions", "Battery", "Published latency", "Trainer port"]),
    ("Camera", "drone", [("RGB / Visible Light Cameras", "Mapping"), ("RGB / Visible Light Cameras", "Inspection"), ("Thermal / Infrared (IR) Cameras", "Thermal imaging"), ("Multispectral & Hyperspectral Cameras", "Multispectral"), ("Multispectral & Hyperspectral Cameras", "Hyperspectral"), ("LiDAR Systems", "LiDAR sensor"), ("FPV & Action Cameras", "FPV"), ("FPV & Action Cameras", "Action camera")],
     ["Sensor type", "Resolution", "Frame rate", "Lens / FOV", "Shutter", "Spectral bands", "Thermal resolution", "Interface", "Storage", "Gimbal compatibility", "Weight"]),
    ("Tethering System", "module", [("Tether Cable", "Power tether"), ("Tether Cable", "Data tether")],
     ["Cable length", "Conductor / data type", "Rated voltage / current", "Power", "Tensile strength", "Connector", "Weight per metre", "Reel compatibility"]),
    ("Power Converter", "module", [("AC to DC — Up Converter", "Step-up / boost"), ("AC to DC — Down Converter", "Step-down / buck")],
     ["Input / output voltage", "Continuous / peak current", "Power", "Isolation", "Efficiency", "Connector", "Cooling", "Protections", "Dimensions"]),
    ("Carry Case", "toy", [("Drone Carry Case", "Hard case"), ("Drone Carry Case", "Foam insert"), ("Battery Carry Case", "Safety storage")],
     ["External / internal dimensions", "Foam layout", "Material", "Verified IP rating", "Pressure valve", "Wheels", "Payload capacity"]),
    ("Composite Materials", "module", [("Carbon Fiber", "Sheet / plate"), ("Carbon Tube", "Round tube"), ("Carbon Tube", "Square tube"), ("Cloth", "Carbon fabric")],
     ["Material grade", "Weave", "Thickness / diameter", "Length", "Resin", "Tensile / flexural data", "Finish", "Tolerance"]),
    ("Airframe", "drone", [("FPV", "Freestyle"), ("FPV", "Racing"), ("Multicopter", "Quadcopter"), ("Multicopter", "Hexacopter"), ("Multicopter", "Octocopter")],
     ["Frame type", "Wheelbase", "Material", "Arm / tube diameter", "Documented payload", "Propeller size", "Mounting", "Landing gear", "Weight"]),
    ("Launcher", "toy", [("Pneumatic Launchers", "Compressed air"), ("Hydraulic Catapults", "Hydraulic"), ("Tube and Rail Launchers", "Tube"), ("Tube and Rail Launchers", "Rail")],
     ["Launch method", "Compatible aircraft mass", "Rail / tube length", "Launch energy / pressure", "Power source", "Portability", "Safety interlocks"]),
    ("Tools", "module", [("Precision Screwdrivers & Allen Keys", "Precision tools"), ("Soldering Stations", "Soldering"), ("Smoke Stopper", "Power-up safety")],
     ["Tool type", "Size range", "Bit standard", "Temperature", "Power", "ESD features", "Compatibility", "Accessories"]),
    ("Sensors", "module", [("Inertial Measurement Unit (IMU)", "Inertial measurement"), ("Barometer", "Altitude / pressure"), ("Optical Flow Sensor", "Position / flow"), ("Ultrasonic / ToF Sensors", "Range / distance")],
     ["Sensor type", "Range", "Accuracy", "Update rate", "Field of view", "Interface", "Operating voltage", "Environmental rating", "Weight", "Calibration"]),
]

# type -> category, hsn
TYPE_CATEGORY = {"drone": "Drones", "battery": "Batteries", "motor": "Motors", "charger": "Chargers", "module": "Power Modules", "toy": "Technical Toys"}
TYPE_HSN = {"drone": "8806", "battery": "8507", "motor": "8501", "charger": "8504", "module": "8504", "toy": "9503"}
TYPE_WEIGHT = {"drone": 800, "battery": 250, "motor": 40, "charger": 600, "module": 60, "toy": 700}  # packed grams (placeholder until the owner supplies real weights)
TYPE_IMAGES = {
    "drone": ["aeroparthub-drone-racing.webp", "aeroparthub-mini-camera-drone.webp"],
    "battery": ["aeroparthub-battery-4s.webp", "aeroparthub-battery-6s.webp"],
    "motor": ["aeroparthub-brushless-motor.webp"],
    "charger": ["aeroparthub-balance-charger.webp"],
    "module": ["aeroparthub-power-module.webp"],
    "toy": ["aeroparthub-rover-kit.webp"],
}

# id, name, brand, category type, price (INR), original (INR) or None, rating, reviews, stock, threshold, sku, description, specs, flags
BASE_PRODUCTS = [
    (1, "AeroForge X5 FPV Racing Drone", "AeroForge", "drone", 18990, 22990, 4.8, 128, 6, 8, "AF-X5-01", "A 5-inch FPV racing drone setup with a low-latency camera and 6S-compatible power system for freestyle builds.", [("Frame", "5-inch carbon fibre"), ("Camera", "1200TVL low-latency"), ("Motor KV", "1750KV"), ("Battery", "6S LiPo compatible")], {"bestSeller": True}),
    (2, "VoltEdge 4S 1500mAh LiPo Battery", "VoltEdge", "battery", 2490, 2990, 4.7, 86, 34, 10, "VE-4S-1500", "A 4S 1500mAh LiPo pack for compatible RC and FPV builds, with an XT60 connector and 100C discharge rating.", [("Capacity", "1500mAh"), ("Voltage", "14.8V · 4S"), ("Discharge", "100C"), ("Connector", "XT60")], {"bestSeller": True}),
    (3, "TorqueLab 2207 1750KV Brushless Motor", "TorqueLab", "motor", 3290, None, 4.9, 64, 19, 6, "TL-2207-1750", "A 2207 1750KV brushless motor designed for responsive power in compatible FPV and custom aircraft builds.", [("Motor KV", "1750KV"), ("Stator", "2207"), ("Shaft", "M5"), ("Weight", "31.4g")], {}),
    (4, "PulsePro 6S Smart Balance Charger", "PulsePro", "charger", 6490, 7490, 4.6, 53, 8, 8, "PP-6S-01", "A smart balance charger for 1–6S packs, supporting AC 100–240V input and up to 200W charge power.", [("Input", "AC 100–240V"), ("Charge power", "200W"), ("Cell count", "1–6S"), ("Modes", "Balance · Storage")], {}),
    (5, "Nexus 45A 4-in-1 Power Module", "Nexus", "module", 4190, None, 4.8, 39, 0, 5, "NX-45A-4IN1", "A 4-in-1 power module rated for 45A continuous current, with BLHeli_32 firmware for compatible flight builds.", [("Current", "45A continuous"), ("Firmware", "BLHeli_32"), ("Input", "3–6S LiPo"), ("Mount", "30.5 × 30.5mm")], {"preOrder": True}),
    (6, "SkyScout Mini Camera Drone", "SkyScout", "drone", 12990, 14990, 4.7, 91, 21, 6, "SS-MINI-CAM", "A compact camera drone with 4K stabilized video, up to 22 minutes of flight time, and a stated 6km range.", [("Flight time", "22 minutes"), ("Camera", "4K stabilized"), ("Weight", "249g"), ("Range", "6km")], {"bestSeller": True}),
    (7, "Circuit Quest Rover Build Kit", "Circuit Quest", "toy", 2890, 3490, 4.9, 76, 17, 5, "CQ-ROVER-01", "A beginner-friendly rover build kit with Bluetooth control and an estimated 45–60 minute assembly time.", [("Skill level", "Beginner friendly"), ("Age", "10+"), ("Controller", "Bluetooth"), ("Build time", "45–60 min")], {}),
    (8, "VoltEdge 6S 2200mAh LiPo Battery", "VoltEdge", "battery", 3790, None, 4.8, 47, 3, 6, "VE-6S-2200", "A 6S 2200mAh LiPo pack with a 75C discharge rating and XT60 connector for compatible aircraft builds.", [("Capacity", "2200mAh"), ("Voltage", "22.2V · 6S"), ("Discharge", "75C"), ("Connector", "XT60")], {}),
]

NAME_VARIANTS = {
    "drone": ["X6 Freestyle FPV Drone", "X7 Long-Range FPV Drone", "CineScout 3.5-inch Drone", "Mini 4K Camera Drone", "Ranger Survey Drone", "X8 Pro Racing Drone", "Scout Air 2 Camera Drone", "Swift 5-inch FPV Drone"],
    "battery": ["4S 1800mAh LiPo Battery", "6S 1300mAh LiPo Battery", "4S 2200mAh LiPo Battery", "6S 1800mAh LiPo Battery", "3S 3000mAh LiPo Battery", "6S 2600mAh LiPo Battery", "4S 1500mAh LiPo Battery", "6S 2200mAh LiPo Battery"],
    "motor": ["2207 1950KV Brushless Motor", "2306 1750KV Brushless Motor", "2306 2450KV Brushless Motor", "2207 1850KV Brushless Motor", "2507 1500KV Brushless Motor", "2205 2300KV Brushless Motor", "2806 1300KV Brushless Motor", "2306 1950KV Brushless Motor"],
    "charger": ["8S Dual-Port Smart Charger", "6S Compact Balance Charger", "10S Workshop Charger", "4S Travel Balance Charger", "Dual 6S Smart Charger", "8S Pro Balance Charger", "AC/DC Field Charger", "6S Touchscreen Charger"],
    "module": ["60A 4-in-1 Power Module", "55A Flight Stack Module", "35A Compact Power Module", "65A Pro ESC Module", "45A Flight Stack Module", "80A High-Current Module", "55A 4-in-1 Power Module", "45A Compact ESC Module"],
    "toy": ["Explorer Rover Build Kit", "Smart Bot Maker Kit", "Trailblazer Rover Kit", "Circuit Lab Starter Kit", "Robo Scout Build Kit", "Sensor Rover Workshop Kit", "Mini Rover Explorer Kit", "Inventor Robotics Kit"],
}

REVIEW_NAMES = ["Arjun M.", "Priya K.", "Rahul S.", "Sneha R.", "Vikram P.", "Ananya D.", "Karthik N.", "Meera J.", "Rohan T.", "Divya L.", "Aditya B.", "Ishita G.", "Suresh V.", "Neha C.", "Manoj A."]
REVIEW_TITLES = {5: ["Excellent quality", "Exactly as described", "Highly recommended", "Worth every rupee"], 4: ["Very good", "Solid build", "Good value", "Works well"], 3: ["Decent for the price", "Okay overall", "Average"]}
REVIEW_BODIES = {
    5: ["Arrived well packed and performed flawlessly on the first flight.", "Build quality is superb and the specs match the listing.", "Great product — setup was easy and it has been reliable."],
    4: ["Good product overall; one small nitpick with the packaging but it works great.", "Performs as expected. Would buy again.", "Nice build and fair price compared to alternatives."],
    3: ["Does the job, though I expected slightly better finish.", "Works fine but the documentation could be clearer."],
}
BENEFITS = [
    {"icon": "truck", "title": "Fast Dispatch", "text": "Orders ship through DTDC with tracking shared at dispatch."},
    {"icon": "shield", "title": "Secure Payments", "text": "UPI, cards and netbanking via Razorpay."},
    {"icon": "refresh", "title": "Replacement Support", "text": "Eligible items can be reviewed for replacement within the window."},
    {"icon": "headset", "title": "Product Guidance", "text": "Ask our assistant or support team for help choosing parts."},
]
