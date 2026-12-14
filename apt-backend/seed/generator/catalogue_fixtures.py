"""Curated catalogue fixtures: the category tree, product families and their specification generators, brand name parts.

Every brand, model and figure here is synthetic. Values are kept internally consistent (a motor's KV follows its cell count, a
pack's energy follows its voltage and capacity) but do not describe any real commercial product.

A family generator takes a `random.Random` and returns (descriptor, specs, price in rupees, weight in grams, (l, w, h) cm, use case).
Specs are (key, label, value, unit, type); the keys of one family never vary, so they double as its category's spec template.
"""
from __future__ import annotations

from dataclasses import dataclass
from random import Random
from typing import Callable

Spec = tuple[str, str, str, str | None, str]


def E(key: str, label: str, value: object, unit: str | None = None) -> Spec:
    return (key, label, str(value), unit, "enum")


def N(key: str, label: str, value: object, unit: str | None = None) -> Spec:
    return (key, label, str(value), unit, "numeric")


def T(key: str, label: str, value: object) -> Spec:
    return (key, label, str(value), None, "text")


def _volts(cells: int, per_cell: float = 3.7) -> str:
    return f"{cells * per_cell:.1f}"


# ───────────── drones ─────────────
def _drone(r: Random, kind: str, *, mins: tuple[int, int], cells: tuple[int, ...], grams: tuple[int, int], price: tuple[int, int], sensors: tuple[str, ...], use: str):
    s, w = r.choice(cells), r.randrange(*grams, 10)
    flight, cap = r.randint(*mins), int(w * r.uniform(2.2, 3.4) // 100 * 100)
    cam = r.choice(sensors)
    specs = [
        N("flight_time_min", "Flight Time", flight, "min"), N("takeoff_weight_g", "Take-off Weight", w, "g"), E("battery_cells", "Battery", f"{s}S"),
        N("battery_capacity_mah", "Battery Capacity", cap, "mAh"), E("camera", "Camera", cam), N("range_km", "Control Range", r.randint(1, 10), "km"),
    ]
    return f"{cam} {r.choice(kind)}", specs, r.randrange(*price, 500) - 1, w, (38, 34, 14), use


def camera_drone(r): return _drone(r, ("Camera Drone", "Folding Camera Drone", "Travel Drone", "Aerial Photography Drone", "Survey Camera Drone"), mins=(22, 42), cells=(2, 3, 4), grams=(250, 920), price=(18000, 120000), sensors=("2.7K", "4K", "4K HDR", "5.4K"), use="Aerial photography and travel video")
def fpv_drone(r): return _drone(r, ("FPV Drone", "FPV Racing Quad", "Freestyle FPV Quad", "Cinewhoop", "Long-Range FPV Drone"), mins=(5, 14), cells=(4, 6), grams=(280, 780), price=(14000, 62000), sensors=("1200TVL", "1080p HD", "4K Action"), use="Freestyle and racing practice")
def edu_drone(r): return _drone(r, ("Educational Drone", "STEM Training Drone", "Classroom Mini Drone", "Coding Drone", "Beginner Practice Drone"), mins=(8, 15), cells=(1, 2), grams=(80, 240), price=(4000, 16000), sensors=("720p", "1080p"), use="Classroom flight and block-based programming")


def agri_drone(r):
    tank = r.choice((10, 16, 20, 30))
    w = tank * 1000 + r.randrange(9000, 14000, 500)
    specs = [
        N("tank_capacity_l", "Spray Tank", tank, "L"), N("spray_width_m", "Spray Width", 3 + tank // 5, "m"), N("flight_time_min", "Flight Time (loaded)", r.randint(9, 18), "min"),
        N("takeoff_weight_g", "Take-off Weight", w, "g"), E("battery_cells", "Battery", r.choice(("12S", "14S"))), N("rotors", "Rotors", 6 if tank >= 16 else 4),
    ]
    return f"{tank}L {r.choice(('Agricultural Sprayer Drone', 'Crop Spraying Drone', 'Field Sprayer Hexacopter' if tank >= 16 else 'Field Sprayer Quadcopter', 'Orchard Spray Drone'))}", specs, 140000 + tank * 12000 + r.randrange(0, 20000, 1000) - 1, w, (120, 120, 60), "Precision crop spraying"


def inspection_drone(r):
    zoom, ip = r.choice((10, 20, 30)), r.choice(("IP43", "IP45", "IP54"))
    w = r.randrange(1800, 6400, 100)
    specs = [
        N("flight_time_min", "Flight Time", r.randint(30, 48), "min"), N("optical_zoom", "Optical Zoom", zoom, "x"), E("thermal", "Thermal Sensor", r.choice(("640x512", "320x256"))),
        E("ingress_rating", "Ingress Rating", ip), N("takeoff_weight_g", "Take-off Weight", w, "g"), N("range_km", "Control Range", r.randint(5, 15), "km"),
    ]
    return f"{zoom}x Zoom {r.choice(('Inspection Drone', 'Thermal Inspection Drone', 'Industrial Survey Drone', 'Tower Inspection Drone'))} {ip}", specs, r.randrange(150000, 420000, 1000) - 1, w, (60, 50, 30), "Power line, tower and rooftop inspection"


def diy_kit(r):
    size, s = r.choice((250, 330, 450, 550)), r.choice((3, 4))
    kv = int(9000 / s * (450 / size) ** 0.8 // 10 * 10)
    specs = [
        N("wheelbase_mm", "Wheelbase", size, "mm"), E("battery_cells", "Recommended Battery", f"{s}S"), N("kv", "Motor KV", kv, "KV"), T("in_the_box", "In the Box", "Frame, four motors, four ESCs, flight controller, propellers, power module"),
        E("skill_level", "Skill Level", r.choice(("Beginner", "Intermediate"))),
    ]
    return f"{size}mm {r.choice(('DIY Quadcopter Kit', 'Drone Build Kit', 'FPV Starter Kit', 'Learn-to-Build Drone Kit'))} ({s}S)", specs, r.randrange(6000, 22000, 100) - 1, size * 2, (45, 30, 12), "Build-your-own quadcopter learning"


# ───────────── drone components ─────────────
def motor(r):
    stator, s = r.choice((1404, 1806, 2204, 2207, 2306, 2806, 3110, 4114)), r.choice((3, 4, 6))
    d, h = stator // 100, stator % 100
    kv = int(5.2e7 / (d * d * h * s * 3.7 + 2000) // 10 * 10)
    kv = max(320, min(kv, 3800))
    weight = round(d * d * h / 320)
    specs = [
        N("kv", "KV Rating", kv, "KV"), E("cells", "Input", f"{s}S"), E("stator", "Stator Size", f"{d}{h:02d}"), N("max_thrust_g", "Max Thrust", d * d * h // 5 * s // 4 // 10 * 10, "g"),
        N("shaft_mm", "Shaft", 5 if d >= 22 else 2, "mm"),
    ]
    return f"{d}{h:02d} {kv}KV {s}S Brushless Motor", specs, 250 + d * h * 6 + r.randrange(0, 200, 50) - 1, max(weight, 8), (6, 6, 5), "Multirotor propulsion"


def esc(r):
    amps = r.choice((20, 30, 35, 45, 60, 80))
    s = r.choice(("2-4S", "3-6S"))
    specs = [N("continuous_a", "Continuous Current", amps, "A"), N("burst_a", "Burst Current (10 s)", amps + 10, "A"), E("cells", "Input", s), E("firmware", "Firmware", r.choice(("BLHeli_S", "AM32"))), E("protocol", "Protocol", "DShot600")]
    return f"{amps}A {s} Electronic Speed Controller", specs, 380 + amps * 22 - 1, 6 + amps // 4, (5, 3, 1), "Brushless motor control"


def propeller(r):
    size, pitch = r.choice(((5, 4.3), (6, 4), (7, 4), (8, 4.5), (9, 4.7), (10, 4.5), (13, 4.4)))
    blades, mat = r.choice((2, 3)) if size <= 7 else 2, r.choice(("Polycarbonate", "Glass-filled Nylon", "Carbon Composite"))
    specs = [N("diameter_in", "Diameter", size, "in"), N("pitch_in", "Pitch", pitch, "in"), N("blades", "Blades", blades), E("material", "Material", mat), E("pack", "Pack", "2 CW + 2 CCW")]
    return f"{size}x{pitch} {blades}-Blade {mat} {r.choice(('Propeller Set', 'Props (2 Pairs)', 'Propellers'))}", specs, 90 + size * size * (3 if mat == "Carbon Composite" else 1) - 1, size * 3, (size * 3, 4, 2), "Multirotor thrust"


def flight_controller(r):
    mcu = r.choice(("F405", "F722", "H743"))
    imu, uarts = r.choice(("ICM-42688 class", "BMI270 class")), {"F405": 5, "F722": 6, "H743": 8}[mcu]
    cells, mount = r.choice(("2-6S", "3-8S")), r.choice(("30.5 x 30.5 mm", "20 x 20 mm"))
    specs = [E("mcu", "Processor", f"STM32{mcu}"), E("imu", "IMU", imu), N("uarts", "UART Ports", uarts), E("cells", "Input", cells), E("mounting", "Mounting", mount)]
    return f"{mcu} {'Mini ' if mount.startswith('20') else ''}{r.choice(('Flight Controller', 'FC Board', 'Autopilot Controller'))} {cells}", specs, {"F405": 2600, "F722": 3900, "H743": 6800}[mcu] + r.randrange(0, 600, 100) - 1, 10, (5, 5, 2), "Flight stabilisation and autonomy"


def gps(r):
    gen, hz = r.choice(("M8", "M9", "M10")), r.choice((5, 10, 18))
    compass = r.choice(("Yes", "No"))
    specs = [E("receiver", "Receiver Class", f"{gen} multi-constellation"), N("update_rate_hz", "Update Rate", hz, "Hz"), E("compass", "Compass", compass), N("accuracy_m", "Horizontal Accuracy", 2.5 if gen == "M8" else 1.5, "m")]
    return f"{gen} {hz}Hz {r.choice(('GPS Module', 'GNSS Receiver', 'GPS Puck'))}{' with Compass' if compass == 'Yes' else ''}", specs, {"M8": 1100, "M9": 2200, "M10": 1700}[gen] + r.randrange(0, 400, 50) - 1, 18, (6, 6, 2), "Position hold and return-to-home"


def gimbal(r):
    axes, payload = r.choice((2, 3)), r.choice((100, 200, 350, 600))
    specs = [N("axes", "Axes", axes), N("payload_g", "Max Payload", payload, "g"), E("cells", "Input", "3-6S"), N("tilt_range_deg", "Tilt Range", 120, "°")]
    return f"{axes}-Axis Gimbal {payload}g", specs, 2500 * axes + payload * 9 - 1, payload // 2 + 120, (14, 12, 12), "Stabilised aerial video"


def frame(r):
    size = r.choice((210, 250, 330, 450, 550, 680))
    mat = r.choice(("Carbon Fibre", "Glass Fibre", "Nylon and Carbon"))
    specs = [N("wheelbase_mm", "Wheelbase", size, "mm"), E("material", "Material", mat), N("arm_thickness_mm", "Arm Thickness", r.choice((3, 4, 5)), "mm"), N("max_prop_in", "Max Propeller", size // 45, "in")]
    return f"{size}mm {mat} {r.choice(('Frame', 'Airframe Kit', 'X-Frame', 'Stretch-X Frame'))}", specs, 500 + size * (8 if mat == "Carbon Fibre" else 3) - 1, size // 2, (size // 8, size // 10, 6), "Multirotor airframe"


def landing_gear(r):
    height, style = r.choice((45, 80, 120, 190)), r.choice(("Skid", "Retractable", "Tall Leg"))
    specs = [N("height_mm", "Height", height, "mm"), E("style", "Style", style), E("material", "Material", r.choice(("Carbon Fibre", "Nylon", "Aluminium"))), N("load_kg", "Max Load", r.choice((1, 2, 5)), "kg")]
    return f"{height}mm {style} Landing Gear", specs, 220 + height * 4 + (1800 if style == "Retractable" else 0) - 1, height, (24, 10, 8), "Payload clearance and soft landings"


def radio(r):
    kind = r.choice(("Transmitter", "Receiver"))
    ch, proto = r.choice((6, 8, 10, 16)), r.choice(("ELRS 2.4 GHz", "FHSS 2.4 GHz", "ELRS 900 MHz"))
    specs = [E("device", "Device", kind), N("channels", "Channels", ch), E("protocol", "Protocol", proto), E("telemetry", "Telemetry", r.choice(("Yes", "No")))]
    price = 2500 + ch * 420 if kind == "Transmitter" else 450 + ch * 90
    return f"{ch}-Channel {proto.split()[0]} Radio {kind}", specs, price - 1, 420 if kind == "Transmitter" else 6, (22, 20, 10) if kind == "Transmitter" else (4, 3, 1), "Remote control link"


def telemetry(r):
    band, mw = r.choice((433, 915)), r.choice((100, 500, 1000))
    specs = [N("frequency_mhz", "Frequency", band, "MHz"), N("power_mw", "Transmit Power", mw, "mW"), N("range_km", "Line-of-sight Range", {100: 1, 500: 5, 1000: 10}[mw], "km"), E("interface", "Interface", "UART / USB")]
    return f"{band}MHz {mw}mW Telemetry Pair", specs, 1600 + mw * 3 - 1, 45, (10, 7, 3), "Ground station data link"


# ───────────── development boards ─────────────
def arduino(r):
    board, mcu, flash, sram, pins = r.choice((("Uno-class", "ATmega328P", 32, 2, 14), ("Nano-class", "ATmega328P", 32, 2, 14), ("Mega-class", "ATmega2560", 256, 8, 54), ("Leonardo-class", "ATmega32U4", 32, 2.5, 20)))
    usb = r.choice(("USB-C", "Micro USB"))
    specs = [E("mcu", "Microcontroller", mcu), N("clock_mhz", "Clock", 16, "MHz"), N("flash_kb", "Flash", flash, "KB"), N("sram_kb", "SRAM", sram, "KB"), N("digital_pins", "Digital I/O", pins), E("usb", "USB", usb), N("logic_v", "Logic Level", 5, "V")]
    return f"{board} {r.choice(('Arduino-Compatible Board', 'Starter Board', 'Controller Board', 'Board with Headers'))} {usb}", specs, 320 + pins * 14 + r.randrange(0, 150, 10) - 1, 28, (8, 6, 2), "Learning and prototyping electronics"


def esp32(r):
    chip, clock, sram, radio_ = r.choice((("ESP32", 240, 520, "Wi-Fi + BT Classic/LE"), ("ESP32-S3", 240, 512, "Wi-Fi + BLE 5"), ("ESP32-C3", 160, 400, "Wi-Fi + BLE 5")))
    flash = r.choice((4, 8, 16))
    specs = [E("mcu", "Chip", chip), N("clock_mhz", "Clock", clock, "MHz"), N("flash_mb", "Flash", flash, "MB"), N("sram_kb", "SRAM", sram, "KB"), E("wireless", "Wireless", radio_), N("logic_v", "Logic Level", 3.3, "V")]
    return f"{chip} {r.choice(('Development Board', 'DevKit', 'IoT Board', 'Mini Board', 'Breakout Board'))} {flash}MB", specs, 280 + flash * 35 + (150 if chip == "ESP32-S3" else 0) - 1, 12, (6, 3, 1), "Connected sensors and IoT projects"


def stm32(r):
    part, core, clock, flash, sram = r.choice((("STM32F103", "Cortex-M3", 72, 64, 20), ("STM32F401", "Cortex-M4", 84, 512, 96), ("STM32F411", "Cortex-M4", 100, 512, 128), ("STM32H743", "Cortex-M7", 480, 2048, 1024)))
    specs = [E("mcu", "Microcontroller", part), E("core", "Core", core), N("clock_mhz", "Clock", clock, "MHz"), N("flash_kb", "Flash", flash, "KB"), N("sram_kb", "SRAM", sram, "KB"), N("logic_v", "Logic Level", 3.3, "V")]
    return f"{part} {r.choice(('Development Board', 'Core Board', 'Evaluation Board', 'Mini Board', 'Control Board'))}", specs, 220 + clock * 4 + flash // 4 - 1, 14, (7, 3, 1), "Real-time control firmware"


def sbc(r):
    cores, ram = 4, r.choice((1, 2, 4, 8))
    family, clock = r.choice((("Raspberry Pi-compatible", 1800), ("Linux Single-Board", 1500), ("Raspberry Pi-compatible", 2400)))
    specs = [N("cores", "CPU Cores", cores), N("clock_mhz", "CPU Clock", clock, "MHz"), N("ram_gb", "RAM", ram, "GB"), E("ethernet", "Ethernet", "Gigabit"), N("gpio_pins", "GPIO Header", 40)]
    return f"{family} {r.choice(('Computer', 'Compute Board', 'Edge Node'))} {ram}GB {clock / 1000:g}GHz", specs, 2200 + ram * 900 + clock - 1, 48, (9, 6, 3), "Edge computing and ground stations"


def wireless(r):
    name, band, range_m = r.choice((("LoRa SX127x-class", "433 MHz", 3000), ("LoRa SX126x-class", "868 MHz", 4000), ("nRF24-class", "2.4 GHz", 100), ("Bluetooth LE", "2.4 GHz", 60), ("Wi-Fi ESP-01-class", "2.4 GHz", 90)))
    specs = [E("technology", "Technology", name), E("band", "Band", band), N("range_m", "Open-air Range", range_m, "m"), N("supply_v", "Supply", 3.3, "V"), E("interface", "Interface", "SPI" if "LoRa" in name or "nRF" in name else "UART")]
    return f"{name} Wireless Module {band}", specs, 140 + range_m // 8 + r.randrange(0, 120, 10) - 1, 6, (4, 3, 1), "Short and long range data links"


# ───────────── power ─────────────
def lipo(r):
    s, cap, c = r.choice((2, 3, 4, 6)), r.choice((650, 850, 1300, 1500, 2200, 3300, 5200, 10000)), r.choice((30, 45, 75, 100))
    v = _volts(s)
    weight = int(s * cap * 0.033) + 25
    specs = [E("cells", "Configuration", f"{s}S"), N("capacity_mah", "Capacity", cap, "mAh"), N("nominal_v", "Nominal Voltage", v, "V"), N("discharge_c", "Continuous Discharge", c, "C"), N("energy_wh", "Energy", round(float(v) * cap / 1000, 1), "Wh")]
    return f"{s}S {cap}mAh {c}C {r.choice(('LiPo Battery', 'LiPo Pack', 'Flight Battery'))}", specs, int(s * cap * 0.14) + c * 4 + 249, weight, (4 + cap // 700, 4, 2 + s // 2), "High-discharge flight power"


def liion(r):
    s, p = r.choice((1, 2, 3, 4, 6)), r.choice((1, 2, 3))
    cap, v = 3000 * p, _volts(s, 3.6)
    specs = [E("cells", "Configuration", f"{s}S{p}P"), N("capacity_mah", "Capacity", cap, "mAh"), N("nominal_v", "Nominal Voltage", v, "V"), N("max_current_a", "Max Current", 10 * p, "A"), N("energy_wh", "Energy", round(float(v) * cap / 1000, 1), "Wh")]
    return f"{s}S{p}P {cap}mAh Li-ion Pack", specs, s * p * 320 + 79, s * p * 48 + 10, (7, 2 * p + 1, 2 * s), "Long-endurance flight and portable power"


def charger(r):
    s_max, watts = r.choice((4, 6, 8)), r.choice((50, 80, 150, 200, 300))
    specs = [E("cells", "Supported Cells", f"1-{s_max}S"), N("power_w", "Max Power", watts, "W"), N("max_current_a", "Max Charge Current", max(5, watts // 20), "A"), E("chemistry", "Chemistries", "LiPo / Li-ion / LiFe / NiMH"), E("balance", "Balance Port", "XH")]
    return f"{watts}W 1-{s_max}S {r.choice(('Balance Charger', 'Smart Charger', 'LiPo Charger', 'Multi-Chemistry Charger'))}", specs, 900 + watts * 19 - 1, 180 + watts, (14, 11, 6), "Safe multi-chemistry charging"


def bms(r):
    s, amps = r.choice((2, 3, 4, 6, 10, 13)), r.choice((10, 20, 30, 60))
    specs = [E("cells", "Series Cells", f"{s}S"), N("max_current_a", "Max Current", amps, "A"), N("overcharge_v", "Over-charge Cut-off", 4.25, "V"), N("overdischarge_v", "Over-discharge Cut-off", 2.5, "V"), E("balancing", "Balancing", "Passive")]
    return f"{s}S {amps}A Battery Management System", specs, 120 + s * 45 + amps * 8 - 1, 20 + s * 3, (7, 5, 1), "Li-ion pack protection"


def regulator(r):
    vout, amps = r.choice((3.3, 5, 9, 12)), r.choice((1, 3, 5))
    topology = r.choice(("Linear LDO", "Buck")) if amps == 1 else "Buck"
    specs = [N("output_v", "Output Voltage", vout, "V"), N("max_current_a", "Max Current", amps, "A"), E("topology", "Topology", topology), E("input_range", "Input Range", f"{int(vout) + 2}-{28 if topology == 'Buck' else 18} V")]
    return f"{vout}V {amps}A {topology} Voltage Regulator", specs, 45 + amps * 40 - 1, 8, (4, 2, 1), "Stable rails for electronics"


def pdb(r):
    amps, s = r.choice((60, 100, 120, 200)), r.choice(("2-6S", "3-8S"))
    specs = [N("max_current_a", "Max Current", amps, "A"), E("cells", "Input", s), N("bec_v", "BEC Output", r.choice((5, 12)), "V"), N("esc_pads", "ESC Outputs", r.choice((4, 6, 8)))]
    return f"{amps}A {s} Power Distribution Board", specs, 220 + amps * 6 - 1, 18 + amps // 5, (6, 6, 1), "Battery power to ESCs and avionics"


def dcdc(r):
    kind = r.choice(("Step-Down Converter", "Step-Up Converter", "Power Adapter"))
    vout, watts = r.choice((5, 9, 12, 19, 24)), r.choice((15, 36, 60, 120))
    specs = [E("kind", "Type", kind), N("output_v", "Output Voltage", vout, "V"), N("power_w", "Rated Power", watts, "W"), E("input_range", "Input", "100-240 V AC" if kind == "Power Adapter" else "6-32 V DC"), N("efficiency_pct", "Efficiency", r.randint(85, 94), "%")]
    return f"{vout}V {watts}W {kind}", specs, 150 + watts * (9 if kind == "Power Adapter" else 5) - 1, 40 + watts * 2, (10, 5, 3), "Bench and field power conversion"


# ───────────── electronic components ─────────────
def resistor(r):
    value = r.choice((10, 47, 100, 220, 330, 470, 1000, 2200, 4700, 10000, 47000, 100000))
    label = f"{value / 1000:g}kΩ" if value >= 1000 else f"{value}Ω"
    watt, tol, pack = r.choice(("0.25", "0.5", "1")), r.choice((1, 5)), r.choice((50, 100))
    specs = [N("resistance_ohm", "Resistance", value, "Ω"), N("power_w", "Power Rating", watt, "W"), N("tolerance_pct", "Tolerance", tol, "%"), E("mounting", "Mounting", "Through-hole"), N("pack_qty", "Pack Quantity", pack)]
    return f"{label} {watt}W {tol}% Resistor (Pack of {pack})", specs, r.choice((19, 29, 39, 49)) + pack // 5, pack // 4 + 5, (8, 5, 1), "Current limiting and biasing"


def capacitor(r):
    value, volts = r.choice((10, 47, 100, 220, 470, 1000, 2200)), r.choice((16, 25, 35, 50))
    pack = r.choice((10, 20, 50))
    specs = [N("capacitance_uf", "Capacitance", value, "µF"), N("voltage_v", "Voltage Rating", volts, "V"), E("dielectric", "Type", "Aluminium Electrolytic"), N("tolerance_pct", "Tolerance", 20, "%"), N("pack_qty", "Pack Quantity", pack)]
    return f"{value}µF {volts}V Electrolytic Capacitor (Pack of {pack})", specs, 25 + pack * 2 + value // 60 + volts // 5, pack + 5, (8, 5, 2), "Supply smoothing and decoupling"


def inductor(r):
    value, amps, pack = r.choice((1, 4.7, 10, 22, 47, 100)), r.choice((1, 2, 3)), r.choice((5, 10, 20))
    specs = [N("inductance_uh", "Inductance", value, "µH"), N("current_a", "Saturation Current", amps, "A"), E("mounting", "Mounting", r.choice(("SMD", "Through-hole"))), N("pack_qty", "Pack Quantity", pack)]
    return f"{value}µH {amps}A Power Inductor (Pack of {pack})", specs, 30 + pack * amps * 3, pack * 2 + 5, (8, 5, 2), "Switching regulator design"


def diode(r):
    kind, volts, amps = r.choice((("Rectifier", 1000, 1), ("Schottky", 40, 3), ("Zener", 5.1, 0.2), ("Fast Recovery", 600, 2)))
    pack = r.choice((10, 25, 50))
    specs = [E("kind", "Type", kind), N("voltage_v", "Voltage Rating", volts, "V"), N("current_a", "Current Rating", amps, "A"), E("package", "Package", "DO-41" if amps >= 1 else "DO-35"), N("pack_qty", "Pack Quantity", pack)]
    return f"{volts}V {amps}A {kind} Diode (Pack of {pack})", specs, 20 + pack * 2, pack // 2 + 3, (6, 4, 1), "Protection and rectification"


def transistor(r):
    kind, pkg, volts, amps = r.choice((("NPN BJT", "TO-92", 40, 0.6), ("PNP BJT", "TO-92", 40, 0.6), ("N-Channel MOSFET", "TO-220", 55, 49), ("P-Channel MOSFET", "TO-220", 100, 23)))
    pack = r.choice((5, 10, 25))
    specs = [E("kind", "Type", kind), E("package", "Package", pkg), N("voltage_v", "Max Voltage", volts, "V"), N("current_a", "Max Current", amps, "A"), N("pack_qty", "Pack Quantity", pack)]
    return f"{kind} {volts}V {amps}A {pkg} (Pack of {pack})", specs, 30 + pack * (12 if pkg == "TO-220" else 2), pack * 2 + 3, (6, 5, 2), "Switching and amplification"


def ic(r):
    fn, pins, supply = r.choice((("Timer", 8, "4.5-16 V"), ("Dual Op-Amp", 8, "3-32 V"), ("Quad NAND Gate", 14, "2-6 V"), ("Shift Register", 16, "2-6 V"), ("Motor Driver", 16, "4.5-36 V"), ("ADC 12-bit", 16, "2.7-5.5 V")))
    pack = r.choice((1, 2, 5, 10))
    specs = [E("function", "Function", fn), N("pins", "Pins", pins), E("package", "Package", f"DIP-{pins}"), E("supply", "Supply Range", supply), N("pack_qty", "Pack Quantity", pack)]
    return f"{fn} IC DIP-{pins} (Pack of {pack})", specs, 25 + pack * (18 + pins), pack * 2 + 3, (6, 4, 1), "Circuit building blocks"


def relay_switch(r):
    kind = r.choice(("Relay Module", "Toggle Switch", "Tactile Switch", "Rocker Switch"))
    amps, ch = r.choice((3, 6, 10, 16)), r.choice((1, 2, 4, 8))
    specs = [E("kind", "Type", kind), N("current_a", "Current Rating", amps, "A"), N("channels", "Poles / Channels", ch), E("voltage", "Control / Rated Voltage", r.choice(("5 V DC", "12 V DC", "250 V AC")))]
    return f"{ch}-Way {amps}A {kind}", specs, 35 + ch * 40 + amps * 4, 10 + ch * 14, (6, 4, 3), "Switching loads"


def sensor(r):
    name, measures, iface = r.choice((("BMP280-class", "Pressure and Altitude", "I2C"), ("MPU6050-class", "6-Axis Motion", "I2C"), ("DHT22-class", "Temperature and Humidity", "1-Wire"), ("HC-SR04-class", "Ultrasonic Distance", "GPIO"), ("VL53L0X-class", "Laser Distance", "I2C"), ("Hall Effect", "Magnetic Field", "Analog")))
    specs = [E("family", "Family", name), E("measures", "Measures", measures), E("interface", "Interface", iface), E("supply", "Supply", "3.3-5 V")]
    return f"{name} {measures} Sensor", specs, 60 + r.randrange(0, 500, 10) - 1, 7, (4, 3, 1), "Sensing for robotics and drones"


def connector(r):
    kind, amps = r.choice((("XT30", 15), ("XT60", 30), ("XT90", 45), ("JST-XH", 3), ("Dupont 2.54mm", 2), ("Bullet 3.5mm", 40)))
    pairs = r.choice((2, 5, 10))
    specs = [E("kind", "Connector", kind), N("current_a", "Current Rating", amps, "A"), N("pairs", "Pairs", pairs), E("gender", "Contents", "Male and female")]
    return f"{kind} Connector ({pairs} Pairs)", specs, 30 + pairs * (8 + amps // 2), pairs * 6, (8, 6, 2), "Reliable power and signal joints"


# ───────────── tools and accessories ─────────────
def soldering(r):
    kind = r.choice(("Soldering Iron", "Soldering Station", "Portable USB-C Soldering Iron"))
    watts = r.choice((25, 40, 60, 75, 90))
    specs = [E("kind", "Type", kind), N("power_w", "Power", watts, "W"), N("max_temp_c", "Max Temperature", r.choice((400, 450, 480)), "°C"), E("temperature_control", "Temperature Control", "Digital" if kind != "Soldering Iron" else "Fixed")]
    base = {"Soldering Iron": 250, "Soldering Station": 1800, "Portable USB-C Soldering Iron": 2400}[kind]
    return f"{watts}W {kind}", specs, base + watts * 9 - 1, 90 if kind == "Soldering Iron" else 650, (22, 12, 8), "Assembly and rework"


def multimeter(r):
    counts, ranging = r.choice((2000, 4000, 6000, 20000)), r.choice(("Auto", "Manual"))
    specs = [N("counts", "Display Counts", counts), E("ranging", "Ranging", ranging), E("true_rms", "True RMS", "Yes" if counts >= 6000 else "No"), E("category", "Safety Category", r.choice(("CAT II 600V", "CAT III 600V", "CAT III 1000V")))]
    return f"{counts}-Count {ranging}-Ranging Digital Multimeter", specs, 450 + counts // 6 + (500 if ranging == "Auto" else 0) - 1, 310, (19, 9, 5), "Bench and field measurement"


def prototyping(r):
    kind, contents = r.choice((
        ("Breadboard", r.choice(("400 tie points", "830 tie points", "1660 tie points"))), ("Jumper Wire Set", r.choice(("65 wires, assorted", "120 wires, 20 cm", "40 wires, 30 cm"))),
        ("Screwdriver and Repair Kit", r.choice(("24 precision bits", "64 precision bits", "128 precision bits"))), ("Camera Mounting Bracket Set", "Vibration-damped mounts and screws"), ("Protective Hard Case", "Cut-foam interior"),
    ))
    size = r.choice(("Compact", "Standard", "Large"))
    k = {"Compact": 1, "Standard": 2, "Large": 3}[size]
    specs = [E("kind", "Type", kind), E("size", "Size", size), T("contents", "Contents", contents)]
    base = {"Breadboard": 70, "Jumper Wire Set": 90, "Screwdriver and Repair Kit": 420, "Camera Mounting Bracket Set": 180, "Protective Hard Case": 1400}[kind]
    return f"{size} {kind} ({contents})", specs, base * k - 1, 60 * k * (6 if kind == "Protective Hard Case" else 1), (10 * k + 6, 8 * k, 3 * k), "Prototyping, repair and storage"


@dataclass(frozen=True)
class Family:
    key: str
    name: str  # sub-category name
    make: Callable
    hsn: str
    gst: int
    icon: str  # placeholder drawing, see images.py
    photo: str | None = None  # existing project photo in static/images


F = Family
# Order matters: a profile takes the first N categories and fills sub-categories round by round.
CATALOGUE: tuple[tuple[str, tuple[Family, ...]], ...] = (
    ("Drones", (F("camdrone", "Camera Drones", camera_drone, "8806", 5, "drone", "aeroparthub-mini-camera-drone.webp"), F("fpv", "FPV Drones", fpv_drone, "8806", 5, "drone", "aeroparthub-drone-racing.webp"), F("edu", "Educational Drones", edu_drone, "8806", 5, "drone", "aeroparthub-categories-drone.png"))),
    ("Drone Propulsion", (F("motor", "Brushless Motors", motor, "8501", 18, "motor", "aeroparthub-brushless-motor.webp"), F("prop", "Propellers", propeller, "8807", 18, "prop"), F("esc", "Electronic Speed Controllers", esc, "8504", 18, "board"))),
    ("Flight Electronics", (F("fc", "Flight Controllers", flight_controller, "8807", 18, "board"), F("gps", "GPS Modules", gps, "8526", 18, "radio"), F("gimbal", "Gimbals", gimbal, "8807", 18, "motor"))),
    ("Development Boards", (F("arduino", "Arduino-Compatible Boards", arduino, "8473", 18, "board"), F("esp32", "ESP32 Boards", esp32, "8473", 18, "board"), F("stm32", "STM32 Boards", stm32, "8473", 18, "board"))),
    ("Batteries", (F("lipo", "LiPo Battery Packs", lipo, "8507", 18, "battery", "aeroparthub-battery-4s.webp"), F("liion", "Li-ion Battery Packs", liion, "8507", 18, "battery", "aeroparthub-battery-6s.webp"))),
    ("Commercial and Kit Drones", (F("agri", "Agricultural Drones", agri_drone, "8806", 5, "drone"), F("inspect", "Industrial Inspection Drones", inspection_drone, "8806", 5, "drone"), F("kit", "DIY Drone Kits", diy_kit, "8806", 5, "drone", "aeroparthub-rover-kit.webp"))),
    ("Airframes and Hardware", (F("frame", "Drone Frames", frame, "8807", 18, "drone"), F("gear", "Landing Gear", landing_gear, "8807", 18, "tool"))),
    ("Radio and Telemetry", (F("radio", "Radio Transmitters and Receivers", radio, "8526", 18, "radio"), F("telemetry", "Telemetry Systems", telemetry, "8526", 18, "radio"))),
    ("Computers and Wireless", (F("sbc", "Single-Board Computers", sbc, "8471", 18, "board"), F("wireless", "Wireless Modules", wireless, "8517", 18, "radio"))),
    ("Chargers and Protection", (F("charger", "Battery Chargers", charger, "8504", 18, "battery", "aeroparthub-balance-charger.webp"), F("bms", "Battery Management Systems", bms, "8537", 18, "board"))),
    ("Power Regulation", (F("vreg", "Voltage Regulators", regulator, "8504", 18, "chip"), F("pdb", "Power Distribution Boards", pdb, "8537", 18, "board", "aeroparthub-power-module.webp"), F("dcdc", "DC-DC Converters and Adapters", dcdc, "8504", 18, "board"))),
    ("Passive Components", (F("resistor", "Resistors", resistor, "8533", 18, "resistor"), F("capacitor", "Capacitors", capacitor, "8532", 18, "capacitor"), F("inductor", "Inductors", inductor, "8504", 18, "inductor"))),
    ("Semiconductors", (F("diode", "Diodes", diode, "8541", 18, "diode"), F("transistor", "Transistors", transistor, "8541", 18, "chip"), F("ic", "Integrated Circuits", ic, "8542", 18, "chip"))),
    ("Switches, Sensors and Connectors", (F("relay", "Relays and Switches", relay_switch, "8536", 18, "chip"), F("sensor", "Sensors", sensor, "9026", 18, "chip"), F("connector", "Connectors", connector, "8536", 18, "connector"))),
    ("Tools and Accessories", (F("solder", "Soldering Equipment", soldering, "8515", 18, "tool"), F("meter", "Multimeters", multimeter, "9030", 18, "tool"), F("proto", "Prototyping and Accessories", prototyping, "8205", 18, "tool"))),
)

# Larger profiles reuse the families under extra ranges
CATEGORY_RANGES = ("", " (Pro Range)")
SUBCATEGORY_RANGES = ("", " - Pro Series", " - Value Series")

BRAND_STEMS = ("Aero", "Kestrel", "Volt", "Nimbus", "Orbit", "Falcon", "Circuit", "Quanta", "Zephyr", "Helix", "Strato", "Ferro", "Lumen", "Tarang", "Vayu", "Cobalt", "Meridian", "Pinnacle", "Raptor", "Ion")
BRAND_TAILS = ("vyn", "Labs", "Dynamics", "Works", "tronix", "Forge", "Systems", "Craft", "Grid", "Wing")
SERIES = (
    "Swift", "Apex", "Core", "Nova", "Prime", "Edge", "Pulse", "Titan", "Lite", "Max", "Sprint", "Rugged", "Halo", "Vector", "Summit", "Drift",
    "Ember", "Glide", "Atlas", "Flux", "Comet", "Ridge", "Talon", "Aurora", "Matrix", "Sable", "Monsoon", "Trident",
)


def brand_names(n: int) -> list[str]:
    names = []
    for i in range(n):
        stem, tail = BRAND_STEMS[i % len(BRAND_STEMS)], BRAND_TAILS[(i // len(BRAND_STEMS) + i) % len(BRAND_TAILS)]
        name = f"{stem}{tail}" if tail[0].islower() else f"{stem} {tail}"
        names.append(name if name not in names else f"{name} {i}")
    return names
