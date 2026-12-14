import type { CategoryBlueprint } from "@aeroparthub/types";

export const CATEGORY_BLUEPRINTS: CategoryBlueprint[] = [
  {
    name: "Brushless Motors", visualType: "motor", description: "Motors organized by aircraft type and flight priority.",
    children: [
      { group: "Multirotor", label: "Efficiency" }, { group: "Multirotor", label: "Heavy Lift" }, { group: "Multirotor", label: "VTOL" },
      { group: "Fixed-Wing", label: "Efficiency" }, { group: "Fixed-Wing", label: "Heavy Lift" },
      { group: "FPV", label: "Efficiency" }, { group: "FPV", label: "Heavy Lift" },
    ],
    specifications: ["Motor type", "Stator size", "KV rating", "Supported voltage / cell count", "Continuous current", "Max power", "Weight", "Shaft diameter", "Mounting pattern", "Thrust data", "Recommended propeller"],
    units: "KV (rpm/V) · A · W · g · mm · V · S · gf/kgf",
    filters: ["KV", "Motor size", "Cell count", "Mounting", "Weight", "Documented thrust", "Manufacturer"],
  },
  {
    name: "Propellers", visualType: "drone", description: "Propeller options by airframe and intended flight profile.",
    children: [
      { group: "Multirotor", label: "Efficiency" }, { group: "Multirotor", label: "Heavy Lift" }, { group: "Multirotor", label: "VTOL" },
      { group: "Fixed-Wing", label: "Efficiency" }, { group: "Fixed-Wing", label: "Heavy Lift" },
      { group: "FPV", label: "Efficiency" }, { group: "FPV", label: "Heavy Lift" },
    ],
    specifications: ["Diameter", "Pitch", "Blade count", "Material", "Rotation direction", "Hub / shaft size", "Folding / fixed", "Recommended motor", "Thrust test data"],
    units: "inch/mm diameter · inch pitch · mm hub · g",
    filters: ["Diameter", "Pitch", "Blade count", "Material", "CW / CCW", "Folding", "Application"],
  },
  {
    name: "ESC (Electronic Speed Controllers)", visualType: "module", description: "Electronic speed controllers for multirotor, fixed-wing and FPV builds.",
    children: [
      { group: "Multirotor", label: "Efficiency" }, { group: "Multirotor", label: "Heavy Lift" }, { group: "Multirotor", label: "VTOL" },
      { group: "Fixed-Wing", label: "Efficiency" }, { group: "Fixed-Wing", label: "Heavy Lift" },
      { group: "FPV", label: "Efficiency" }, { group: "FPV", label: "Heavy Lift" },
    ],
    specifications: ["Continuous current", "Burst current + duration", "Voltage / cell count", "Firmware", "Control protocol", "BEC output", "Connector", "Dimensions", "Cooling / IP rating"],
    units: "A · V · S · BEC V/A · mm · g",
    filters: ["Current", "Voltage / cell count", "Protocol", "BEC", "Firmware", "Manufacturer"],
  },
  {
    name: "Batteries", visualType: "battery", description: "Battery chemistry and pack choices for different aircraft and missions.",
    children: [
      { group: "LiPo Batteries", label: "Agriculture" }, { group: "LiPo Batteries", label: "Heavy Lift" }, { group: "LiPo Batteries", label: "FPV" },
      { group: "Li-ion Batteries", label: "Semi-solid" }, { group: "Li-ion Batteries", label: "Cylindrical" },
    ],
    specifications: ["Chemistry", "Nominal voltage", "Capacity", "Cell count", "Continuous / burst discharge", "Connector", "Dimensions", "Weight", "Charge rate", "Energy"],
    units: "mAh/Ah · V · S · C · A · Wh · mm · g",
    filters: ["Chemistry", "Voltage / S", "Capacity", "Discharge", "Connector", "Use-case", "Dimensions"],
  },
  {
    name: "Cells", visualType: "battery", description: "Individual battery cells with chemistry, format and lot details.",
    children: [
      { group: "LiPo Cells", label: "Agriculture" }, { group: "LiPo Cells", label: "Heavy Lift" }, { group: "LiPo Cells", label: "FPV" },
      { group: "Li-ion Cells", label: "Semi-solid" }, { group: "Li-ion Cells", label: "Cylindrical" },
    ],
    specifications: ["Chemistry", "Format", "Nominal voltage", "Capacity", "Max charge / discharge current", "Dimensions", "Weight", "Batch / lot"],
    units: "V · mAh/Ah · A · mm · g",
    filters: ["Chemistry", "Cell format", "Capacity", "Discharge current", "Manufacturer"],
  },
  {
    name: "Chargers", visualType: "charger", description: "Charging hardware matched to chemistry, cell count and channel needs.",
    children: [
      { group: "Battery Chargers", label: "Balance charger" }, { group: "Battery Chargers", label: "Smart charger" },
      { group: "Battery Chargers", label: "Multi-channel charger" },
    ],
    specifications: ["Supported chemistry", "Cell count", "Charge current", "Max charge power", "Input voltage", "Balance current", "Channels", "Connector", "Protections"],
    units: "A · W · V · S · mA",
    filters: ["Chemistry", "Cell count", "Charge power", "Channels", "Input", "Manufacturer"],
  },
  {
    name: "Avionics", visualType: "module", description: "Flight-control and positioning electronics for aircraft builds.",
    children: [
      { group: "Flight Control", label: "Autopilot" }, { group: "Flight Control", label: "Flight Controller" },
      { group: "GPS", label: "GNSS receiver" }, { group: "GPS", label: "RTK GNSS" },
    ],
    specifications: ["Controller model", "Firmware compatibility", "IMU count", "Ports", "PWM outputs", "CAN / UART / I2C", "Power input", "Dimensions", "Weight"],
    units: "V · mm · g · port / output count",
    filters: ["Firmware", "Board size", "Outputs", "GPS / RTK compatibility", "Connectivity"],
  },
  {
    name: "Telemetry", visualType: "module", description: "Air-to-ground data links and radio modem components.",
    children: [
      { group: "Telemetry Systems", label: "Air unit" }, { group: "Telemetry Systems", label: "Ground unit" },
      { group: "Telemetry Systems", label: "Radio modem" },
    ],
    specifications: ["Frequency band", "Legal region", "Output power", "Range conditions", "Data rate", "Interface", "Antenna", "Encryption", "Compatibility"],
    units: "MHz/GHz · mW/W · km · kbps/Mbps · dBm",
    filters: ["Frequency", "Interface", "Range class", "Antenna", "Compatibility", "Region"],
  },
  {
    name: "Remote Control", visualType: "toy", description: "Radio transmitters, receivers and antennas for reliable control links.",
    children: [
      { group: "Transmitters & Receivers", label: "Transmitter" }, { group: "Transmitters & Receivers", label: "Receiver" },
      { group: "Transmitters & Receivers", label: "Antenna" },
    ],
    specifications: ["Channels", "Frequency band", "Protocol", "Receiver compatibility", "Output power", "Range conditions", "Battery", "Published latency", "Trainer port"],
    units: "channels · MHz/GHz · mW · ms · mAh · V",
    filters: ["Channels", "Protocol", "Receiver", "Frequency", "Manufacturer"],
  },
  {
    name: "Camera", visualType: "drone", description: "Visible, thermal, multispectral, LiDAR and FPV imaging systems.",
    children: [
      { group: "RGB / Visible Light Cameras", label: "Mapping" }, { group: "RGB / Visible Light Cameras", label: "Inspection" },
      { group: "Thermal / Infrared (IR) Cameras", label: "Thermal imaging" },
      { group: "Multispectral & Hyperspectral Cameras", label: "Multispectral" }, { group: "Multispectral & Hyperspectral Cameras", label: "Hyperspectral" },
      { group: "LiDAR Systems", label: "LiDAR sensor" }, { group: "FPV & Action Cameras", label: "FPV" },
      { group: "FPV & Action Cameras", label: "Action camera" },
    ],
    specifications: ["Sensor type", "Resolution", "Frame rate", "Lens / FOV", "Shutter", "Spectral bands", "Thermal resolution", "Interface", "Storage", "Gimbal compatibility", "Weight"],
    units: "MP · fps · degrees · nm/µm · mm · g · GB",
    filters: ["Type", "Resolution", "Interface", "Payload weight", "Lens / FOV", "Application"],
  },
  {
    name: "Tethering System", visualType: "module", description: "Power and data tether solutions for continuous ground connection.",
    children: [{ group: "Tether Cable", label: "Power tether" }, { group: "Tether Cable", label: "Data tether" }],
    specifications: ["Cable length", "Conductor / data type", "Rated voltage / current", "Power", "Tensile strength", "Connector", "Weight per metre", "Reel compatibility"],
    units: "m · V · A · W/kW · N · g/m",
    filters: ["Length", "Power", "Cable type", "Connector", "Reel"],
  },
  {
    name: "Power Converter", visualType: "module", description: "AC-to-DC conversion for step-up and step-down power requirements.",
    children: [
      { group: "AC to DC — Up Converter", label: "Step-up / boost" },
      { group: "AC to DC — Down Converter", label: "Step-down / buck" },
    ],
    specifications: ["Input / output voltage", "Continuous / peak current", "Power", "Isolation", "Efficiency", "Connector", "Cooling", "Protections", "Dimensions"],
    units: "V · A · W · % · mm · g",
    filters: ["Input / output voltage", "Power", "Isolation", "Mounting"],
  },
  {
    name: "Carry Case", visualType: "toy", description: "Protective storage for aircraft and battery equipment.",
    children: [
      { group: "Drone Carry Case", label: "Hard case" }, { group: "Drone Carry Case", label: "Foam insert" },
      { group: "Battery Carry Case", label: "Safety storage" },
    ],
    specifications: ["External / internal dimensions", "Foam layout", "Material", "Verified IP rating", "Pressure valve", "Wheels", "Payload capacity"],
    units: "mm · L · kg · verified IP rating",
    filters: ["Size", "Foam", "Verified waterproof rating", "Wheels", "Product fit"],
  },
  {
    name: "Composite Materials", visualType: "module", description: "Carbon sheets, tubes and cloth for structural projects.",
    children: [
      { group: "Carbon Fiber", label: "Sheet / plate" }, { group: "Carbon Tube", label: "Round tube" },
      { group: "Carbon Tube", label: "Square tube" }, { group: "Cloth", label: "Carbon fabric" },
    ],
    specifications: ["Material grade", "Weave", "Thickness / diameter", "Length", "Resin", "Tensile / flexural data", "Finish", "Tolerance"],
    units: "mm · m · g/m² · MPa · GPa",
    filters: ["Material", "Thickness / diameter", "Weave", "Length", "Finish"],
  },
  {
    name: "Airframe", visualType: "drone", description: "Airframe formats for FPV and multirotor aircraft.",
    children: [
      { group: "FPV", label: "Freestyle" }, { group: "FPV", label: "Racing" },
      { group: "Multicopter", label: "Quadcopter" }, { group: "Multicopter", label: "Hexacopter" },
      { group: "Multicopter", label: "Octocopter" },
    ],
    specifications: ["Frame type", "Wheelbase", "Material", "Arm / tube diameter", "Documented payload", "Propeller size", "Mounting", "Landing gear", "Weight"],
    units: "mm · inch · g · kg payload",
    filters: ["Frame type", "Wheelbase", "Material", "Payload class", "Prop size"],
  },
  {
    name: "Launcher", visualType: "toy", description: "Launch equipment categorized by mechanism and deployment format.",
    children: [
      { group: "Pneumatic Launchers", label: "Compressed air" }, { group: "Hydraulic Catapults", label: "Hydraulic" },
      { group: "Tube and Rail Launchers", label: "Tube" }, { group: "Tube and Rail Launchers", label: "Rail" },
    ],
    specifications: ["Launch method", "Compatible aircraft mass", "Rail / tube length", "Launch energy / pressure", "Power source", "Portability", "Safety interlocks"],
    units: "kg · mm/m · bar/psi · J",
    filters: ["Type", "Aircraft mass range", "Length", "Deployment type"],
  },
  {
    name: "Tools", visualType: "module", description: "Precision assembly, soldering and power-up safety tools.",
    children: [
      { group: "Precision Screwdrivers & Allen Keys", label: "Precision tools" },
      { group: "Soldering Stations", label: "Soldering" }, { group: "Smoke Stopper", label: "Power-up safety" },
    ],
    specifications: ["Tool type", "Size range", "Bit standard", "Temperature", "Power", "ESD features", "Compatibility", "Accessories"],
    units: "mm · °C · W · V",
    filters: ["Tool type", "Size", "Power", "Use-case", "Kit"],
  },
  {
    name: "Sensors", visualType: "module", description: "Position, pressure, inertial and distance-sensing components.",
    children: [
      { group: "Inertial Measurement Unit (IMU)", label: "Inertial measurement" },
      { group: "Barometer", label: "Altitude / pressure" }, { group: "Optical Flow Sensor", label: "Position / flow" },
      { group: "Ultrasonic / ToF Sensors", label: "Range / distance" },
    ],
    specifications: ["Sensor type", "Range", "Accuracy", "Update rate", "Field of view", "Interface", "Operating voltage", "Environmental rating", "Weight", "Calibration"],
    units: "m · mm/cm · Hz · degrees · V · g · verified IP rating",
    filters: ["Type", "Range", "Interface", "Accuracy", "Firmware compatibility"],
  },
];
