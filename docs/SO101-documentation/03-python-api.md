# LeRobot Python-API för SO-101 (för vår harness)

> **Obs:** när followern sitter på Atech-kortet (se `08-atech-moderkort.md`) pratar LeRobot inte med armen. Det här gäller när servokabeln sitter i Waveshare-kortet, och för leader-armen.

Läst 2026-12-04.

Verifierat mot källkoden: release **v0.7.0** (PyPI, 2026-11-05) och `main` vid commit `56d1c5b` (2026-12-03). Filerna nedan är identiska i båda. Allt här är läst i koden om inget annat sägs. "Ej verifierat" betyder att vi inte har testat det på en riktig arm.

## Var koden finns

| Vad | Modul | Klasser |
|---|---|---|
| Follower-arm | `lerobot.robots.so_follower` | `SO101Follower`, `SO101FollowerConfig` (alias för `SOFollower`, `SOFollowerRobotConfig`) |
| Leader-arm | `lerobot.teleoperators.so_leader` | `SO101Leader`, `SO101LeaderConfig` |
| Motorbuss | `lerobot.motors` | `SerialMotorsBus`, `Motor`, `MotorNormMode`, `MotorCalibration` |
| Kameror | `lerobot.cameras.opencv`, `lerobot.cameras.realsense` | `OpenCVCamera(Config)`, `RealSenseCamera(Config)` |
| Kinematik | `lerobot.model.kinematics` (även `lerobot.model`) | `RobotKinematics` |
| EE-processorer | `lerobot.robots.so_follower.robot_kinematic_processor` | `InverseKinematicsEEToJoints` m.fl. |
| Fel | `lerobot.utils.errors` | `DeviceNotConnectedError`, `DeviceAlreadyConnectedError` |
| Timing | `lerobot.utils.robot_utils` | `precise_sleep(seconds)` |

Äldre kod och tutorials använder `lerobot.robots.so101_follower` och `FeetechMotorsBus`. Modulen `so101_follower` finns inte längre. `lerobot.motors.feetech.FeetechMotorsBus` finns kvar som **deprecated** alias för `SerialMotorsBus` (varnar, tas bort i en kommande release). `SO100Follower`, `SO101Follower` och `SOFollower` är samma klass.

## Config: `SO101FollowerConfig`

```python
from lerobot.robots.so_follower import SO101Follower, SO101FollowerConfig
```

| Fält | Typ | Default | Betydelse |
|---|---|---|---|
| `port` | `str` | krävs | T.ex. `"COM5"` |
| `id` | `str \| None` | `None` | Namn på kalibreringsfilen (`<id>.json`) |
| `calibration_dir` | `Path \| None` | `None` | Annan mapp för kalibreringen |
| `disable_torque_on_disconnect` | `bool` | `True` | Torque av vid `disconnect()`, armen faller |
| `max_relative_target` | `float \| dict[str, float] \| None` | `None` | Max steg per `send_action` relativt nuvarande position |
| `cameras` | `dict[str, CameraConfig]` | `{}` | Kameror som läses i `get_observation()` |
| `use_degrees` | `bool` | `True` | Leder i grader, annars -100..100 |
| `position_p_coefficient` | `int` | `16` | P-förstärkning, skrivs till servona vid connect |
| `position_i_coefficient` | `int` | `0` | I-förstärkning |
| `position_d_coefficient` | `int` | `32` | D-förstärkning |
| `num_read_retries` | `int` | `2` | Extra försök när `sync_read` får korrupt paket |

Robotens namn (`SOFollower.name`) är `"so_follower"`. Kalibreringen läses därför från `HF_LEROBOT_CALIBRATION/robots/so_follower/<id>.json`, på Windows `%USERPROFILE%\.cache\huggingface\lerobot\calibration\robots\so_follower\<id>.json`. Se 02-lerobot-installation.md.

## Livscykel

```python
robot = SO101Follower(config)   # laddar kalibreringsfilen om den finns, öppnar ingenting
robot.connect(calibrate=True)   # öppnar port, ev. kalibrering, kameror, configure()
obs = robot.get_observation()
sent = robot.send_action({...})
robot.disconnect()              # torque av (om disable_torque_on_disconnect), stänger port och kameror
```

Vad `connect()` gör, i ordning:

1. `bus.connect()`: öppnar porten (1 000 000 baud, 50 ms timeout per försök) och kontrollerar att alla 6 motorer svarar med rätt modell och samma firmware. Fel ger `ConnectionError` ("Make sure you are using the correct port").
2. Om `calibrate=True` och `bus.is_calibrated` är falskt: kör `calibrate()`. **Den är interaktiv (`input()`)**, se nedan.
3. Ansluter kamerorna (blockerar i `warmup_s` per kamera).
4. `configure()`: med torque av skrivs `Return_Delay_Time=0`, `Acceleration=254`, `Maximum_Acceleration=254`, position-läge, PID-värdena, och för gripdonet `Max_Torque_Limit=500`, `Protection_Current=250`, `Overload_Torque=25`. Därefter **slås torque på** för alla motorer, armen håller sin position.

`bus.is_calibrated` jämför värdena i motorernas EEPROM (`Homing_Offset`, `Min/Max_Position_Limit`) med JSON-filen.

**För en icke-interaktiv harness:**

```python
if not robot.calibration_fpath.is_file():
    raise RuntimeError(f"Saknar kalibrering: {robot.calibration_fpath}")
robot.connect(calibrate=False)
if not robot.is_calibrated:
    raise RuntimeError("Motorerna har en annan kalibrering än vår fil. Kör lerobot-calibrate med vårt id och tryck Enter.")
```

Utan kalibreringsfil och med `calibrate=False` går `connect()` igenom, men första läsningen kastar `RuntimeError: ... has no calibration registered`.

Det går också att skriva filens kalibrering till motorerna från kod, som `lerobot-calibrate` gör när man trycker Enter. Det kräver torque av, så armen faller under tiden:

```python
robot.bus.disable_torque()
robot.bus.write_calibration(robot.calibration)
robot.bus.enable_torque()
```

Context manager finns också: `with SO101Follower(config) as robot:` anropar `connect()` (med `calibrate=True`) och `disconnect()`. `__del__` anropar `disconnect()` om roboten fortfarande är ansluten, så även en krasch eller garbage collection släpper torque.

## `get_observation()`

Returnerar en platt dict:

```python
{
    "shoulder_pan.pos": float,
    "shoulder_lift.pos": float,
    "elbow_flex.pos": float,
    "wrist_flex.pos": float,
    "wrist_roll.pos": float,
    "gripper.pos": float,
    "<kameranamn>": np.ndarray,          # (height, width, 3), uint8, RGB som default
    "<kameranamn>_depth": np.ndarray,    # bara RealSense med use_depth=True, (h, w, 1)
}
```

- Lederna läses med en `sync_read("Present_Position")`. Blockerar på seriebussen.
- Kamerabilder hämtas med `cam.read_latest()`: **icke-blockerande**, ger senaste bilden från kamerans bakgrundstråd. Kastar `TimeoutError` om bilden är äldre än 500 ms och `RuntimeError` om ingen bild finns än.
- `robot.observation_features` och `robot.action_features` beskriver nycklarna, även utan anslutning.

## `send_action()`

```python
sent = robot.send_action({"shoulder_pan.pos": 10.0, "gripper.pos": 80.0})
```

- Nycklar: `"<motor>.pos"`. Motorer: `shoulder_pan` (ID 1), `shoulder_lift` (2), `elbow_flex` (3), `wrist_flex` (4), `wrist_roll` (5), `gripper` (6).
- **Delvisa actions är tillåtna.** Bara de motorer som finns i dicten skrivs. Nycklar som inte slutar på `.pos` ignoreras.
- Om `max_relative_target` är satt läses nuvarande position först och målet klipps (se nedan).
- Skrivs med `sync_write("Goal_Position")`: **icke-blockerande**, ingen kvittens från motorerna, ett tappat paket märks inte.
- Returnerar den action som faktiskt skickades (efter klippning).
- Funktionen väntar inte på att armen kommer fram. Servot kör mot målet med full acceleration (`Acceleration=254` från `configure()`). Ett stort hopp i målvärde blir därför en snabb, ryckig rörelse. **Interpolera själva.**

## Enheter och normalisering

Bara `Goal_Position` och `Present_Position` normaliseras. Alla andra register är alltid råa värden.

STS3215 har 4096 steg per varv (12 bitar).

| Läge | Används för | Formel (från `_normalize`) | Klipps i mjukvara? |
|---|---|---|---|
| `DEGREES` | Lederna när `use_degrees=True` (default) | `(raw - mid) * 360 / 4095`, där `mid = (range_min + range_max) / 2` | Nej, men servots `Min/Max_Position_Limit` (från kalibreringen) begränsar |
| `RANGE_M100_100` | Lederna när `use_degrees=False` | `range_min` blir -100, `range_max` blir +100 | Ja, till [-100, 100] |
| `RANGE_0_100` | Alltid `gripper` | `range_min` blir 0, `range_max` blir 100 | Ja, till [0, 100] |

Konsekvenser:

- 0° är **mitten av det inspelade rörelseomfånget**, inte en geometrisk nolla. Varje kalibrering kan flytta nollan något. Spara inte absoluta vinklar mellan omkalibreringar.
- `wrist_roll` har hela varvet som range (0 till 4095), så 0° är ungefär läget armen hölls i under kalibreringen.
- Vilket håll som är "öppet" för gripdonet beror på kalibreringen. Ej verifierat: testa `0` och `100` försiktigt och skriv ner det.
- Leadern (`SO101Leader`) använder samma lägen, därför kan dess värden skickas direkt till followern.

## `max_relative_target`

Från `ensure_safe_goal_position` i `lerobot/robots/utils.py`:

- För varje motor: `safe = present + clamp(goal - present, -cap, +cap)`. En varning loggas varje gång något klipps.
- **Måste vara `float`** om det är ett tal. `max_relative_target=10` (int) ger `TypeError`, skriv `10.0`. (Via CLI parsas det rätt.)
- Som dict måste nycklarna vara **exakt** samma motorer som i actionen, annars `ValueError`. En dict med alla 6 motorer fungerar alltså inte ihop med en delvis action. Använd float om ni skickar delvisa actions.
- Det är ett tak per anrop, **inte en hastighetsgräns**. 5.0° per anrop i en 50 Hz-loop tillåter 250°/s. Ett enda anrop med stort mål flyttar armen 5° och sedan står den där. Klippningen gör ett extra `sync_read` per `send_action`, vilket ungefär halverar maxfrekvensen.
- Bra som skyddsnät under vår egen interpolering, inte som ersättning för den.

## Rå registeråtkomst: `robot.bus`

`robot.bus` är en `SerialMotorsBus` (rustypot under huven). Registernamn matchas utan hänsyn till versaler.

```python
bus = robot.bus

# Läsa
bus.sync_read("Present_Position")                    # {motor: grader/0..100}
bus.sync_read("Present_Position", normalize=False)   # råa steg 0..4095
bus.sync_read("Present_Load")                        # rå last
bus.sync_read("Present_Temperature")
bus.sync_read("Present_Voltage")
bus.sync_read("Present_Current")
bus.sync_read("Moving")                              # 1 om motorn rör sig
bus.read("P_Coefficient", "shoulder_lift")           # en motor, väntar på svar

# Skriva
bus.sync_write("Goal_Position", {"gripper": 50.0})   # normaliserat, utan kvittens
bus.write("Goal_Position", "gripper", 50.0)          # en motor, med kvittens (långsammare)

# Torque
bus.disable_torque()                    # alla
bus.disable_torque(["gripper"])         # vissa
bus.enable_torque("gripper")
with bus.torque_disabled():             # av i blocket, på igen efteråt (även vid exception)
    bus.write("P_Coefficient", "shoulder_lift", 12)
```

Signaturer (v0.7.0):

```python
read(data_name, motor, *, normalize=True, num_retry=0)
write(data_name, motor, value, *, normalize=True, num_retry=0)
sync_read(data_name, motors=None, *, normalize=True, num_retry=0) -> dict[str, int | float]
sync_write(data_name, values: int | float | dict[str, int | float], *, normalize=True, num_retry=0)
enable_torque(motors=None, num_retry=0)
disable_torque(motors=None, num_retry=0)
torque_disabled(motors=None)   # context manager
```

Register som finns på STS3215 (från rustypots definition, adress i parentes): `Torque_Enable` (40), `Acceleration` (41), `Goal_Position` (42), `Goal_Time` (44), `Goal_Velocity`/`Goal_Speed` (46), `Torque_Limit` (48), `Lock` (55), `Present_Position` (56), `Present_Velocity` (58), `Present_Load` (60), `Present_Voltage` (62), `Present_Temperature` (63), `Moving` (66), `Present_Current` (69). EEPROM-delen (adress under 40) innehåller bl.a. `ID`, `Min/Max_Position_Limit`, `Max_Torque_Limit`, `P/D/I_Coefficient`, `Protection_Current`, `Homing_Offset`, `Operating_Mode`, `Overload_Torque`.

Gotchas:

- **Använd `enable_torque()`/`disable_torque()`, skriv inte `Torque_Enable` direkt.** Hjälparna skriver också `Lock` (stänger respektive öppnar EEPROM-låset). LeRobot skriver alltid EEPROM-register (PID, gränser, offset) inom `torque_disabled()`. Gör likadant.
- `write()` väntar på svar och rapporterar fel. `sync_write()` gör det inte. Använd `write` för konfiguration, `sync_write` i styrloopar.
- `configure()` körs vid varje `connect()` och skriver över PID, acceleration m.m. Egna inställningar måste göras efter `connect()`.
- Mjukare rörelser via register (ej verifierat på arm): sänk `Acceleration` (RAM-register) efter `connect()`, t.ex. `bus.write("Acceleration", m, 50)` för varje motor, eller använd `Goal_Velocity` som hastighetstak i position-läge enligt Feetechs manual. LeRobot använder inget av detta själv.
- Fel: `ConnectionError` om en motor inte svarar, `RuntimeError` om motorn vägrar (felstatus). Överlast-larm i status kastar **inte**.
- Bussen är inte gjord för flera trådar (ej verifierat, men inget lås finns i `SerialMotorsBus`). Låt en tråd äga roboten.

## Kameror i kod

Via roboten: lägg kameran i `cameras` och läs `obs["top"]`.

Fristående (t.ex. för kalibrering kamera till bord):

```python
from lerobot.cameras.opencv import OpenCVCamera, OpenCVCameraConfig
from lerobot.cameras import ColorMode

cfg = OpenCVCameraConfig(index_or_path=0, fps=30, width=640, height=480, color_mode=ColorMode.RGB)
with OpenCVCamera(cfg) as cam:
    frame = cam.read()                     # blockerande, ny bild från hårdvaran
    frame = cam.async_read(timeout_ms=200) # senaste okonsumerade bild, väntar högst 200 ms
    frame = cam.read_latest()              # direkt, kan vara gammal (max 500 ms)
```

- Bilder är `numpy` `(h, w, 3)` `uint8`, **RGB** som default. OpenCV-funktioner som `cv2.imshow` och ArUco-ritning förväntar sig BGR: sätt `color_mode=ColorMode.BGR` eller konvertera.
- `connect()` startar en bakgrundstråd och läser bilder i `warmup_s` sekunder.
- En kamera kan inte öppnas av två processer samtidigt. Kör inte `lerobot-find-cameras` medan harnessen kör.
- RealSense: `RealSenseCamera` har även `read_depth()`, `async_read_depth()` och `read_latest_depth()` (uint16).

## Minimalt komplett exempel

Ansluter, läser, flyttar `shoulder_pan` mjukt 15° och tillbaka, öppnar och stänger gripdonet och kopplar ner säkert. Ej testat på arm, men varje anrop finns i v0.7.0.

```python
"""so101_demo.py: minimal styrning av SO-101 via LeRobot 0.7.0."""
import math
import time

from lerobot.cameras.opencv import OpenCVCameraConfig
from lerobot.robots.so_follower import SO101Follower, SO101FollowerConfig
from lerobot.utils.robot_utils import precise_sleep

PORT = "COM5"
ROBOT_ID = "chaos_follower"
HZ = 50

config = SO101FollowerConfig(
    port=PORT,
    id=ROBOT_ID,
    use_degrees=True,
    max_relative_target=8.0,             # skyddsnät, float, inte int
    disable_torque_on_disconnect=True,
    cameras={"top": OpenCVCameraConfig(index_or_path=0, width=640, height=480, fps=30)},
)
robot = SO101Follower(config)


def read_joints() -> dict[str, float]:
    """Bara lederna, snabbare än get_observation() som även läser kameror."""
    pos = robot.bus.sync_read("Present_Position", num_retry=2)
    return {f"{m}.pos": v for m, v in pos.items()}


def move_to(target: dict[str, float], duration_s: float) -> None:
    """Interpolera från nuvarande läge till target med mjuk start och stopp (cosinus)."""
    start = read_joints()
    goal = {**start, **target}               # leder som inte nämns står still
    steps = max(1, int(duration_s * HZ))
    for i in range(1, steps + 1):
        t0 = time.perf_counter()
        a = 0.5 - 0.5 * math.cos(math.pi * i / steps)
        robot.send_action({k: start[k] + (goal[k] - start[k]) * a for k in goal})
        precise_sleep(max(0.0, 1.0 / HZ - (time.perf_counter() - t0)))


def wait_until_reached(target: dict[str, float], tol: float = 2.0, timeout_s: float = 2.0) -> bool:
    deadline = time.perf_counter() + timeout_s
    while time.perf_counter() < deadline:
        now = read_joints()
        if all(abs(now[k] - v) <= tol for k, v in target.items()):
            return True
        time.sleep(0.02)
    return False


if not robot.calibration_fpath.is_file():
    raise SystemExit(f"Saknar kalibrering: {robot.calibration_fpath}")

robot.connect(calibrate=False)
try:
    if not robot.is_calibrated:
        raise SystemExit("Motorernas kalibrering skiljer sig från filen, kör lerobot-calibrate.")

    home = read_joints()
    robot.send_action(home)                   # håll exakt där armen står
    print("Start:", {k: round(v, 1) for k, v in home.items()})

    obs = robot.get_observation()
    print("Bild:", obs["top"].shape, obs["top"].dtype)

    pan = home["shoulder_pan.pos"]
    move_to({"shoulder_pan.pos": pan + 15.0}, duration_s=1.5)
    wait_until_reached({"shoulder_pan.pos": pan + 15.0})
    move_to({"shoulder_pan.pos": pan}, duration_s=1.5)

    move_to({"gripper.pos": 90.0}, duration_s=0.8)   # öppna eller stäng: kontrollera riktning
    time.sleep(0.5)
    move_to({"gripper.pos": 10.0}, duration_s=0.8)

    move_to(home, duration_s=2.0)             # tillbaka till viloläget innan torque släpps
finally:
    # disable_torque_on_disconnect=True: torque av, armen faller fritt.
    # Se till att armen står i ett stabilt viloläge eller håll i den.
    robot.disconnect()
```

## End-effector-styrning: `RobotKinematics` och processorer

LeRobot har en IK/FK-hjälpare baserad på **placo** (som i sin tur använder Pinocchio).

```python
from lerobot.model.kinematics import RobotKinematics

kin = RobotKinematics(
    urdf_path="SO-ARM100/Simulation/SO101/so101_new_calib.urdf",
    target_frame_name="gripper_frame_link",
    joint_names=["shoulder_pan", "shoulder_lift", "elbow_flex", "wrist_flex", "wrist_roll", "gripper"],
)
T = kin.forward_kinematics(q_deg)                     # np.ndarray grader -> 4x4 pose (meter, URDF:ens basram)
q_new = kin.inverse_kinematics(q_deg, T_target)       # grader in, grader ut
```

- Signatur: `inverse_kinematics(current_joint_pos, desired_ee_pose, position_weight=1.0, orientation_weight=0.01, max_iters=8)`. `current_joint_pos` är startgissning. Sätt `orientation_weight=0.0` för att bara styra position. Värden efter `len(joint_names)` (t.ex. gripdonet) kopieras oförändrade.
- IK:n är en mjuk optimering med 8 Newton-steg, inte en exakt lösare. Den returnerar alltid något, även för ouppnåeliga mål. Kontrollera resultatet med FK.
- **URDF krävs**, finns inte i pip-paketet. LeRobot rekommenderar `Simulation/SO101/so101_new_calib.urdf` i https://github.com/TheRobotStudio/SO-ARM100 (exemplet `isaac_teleop_to_so101` laddar den från HF-bucketen `lerobot/robot-urdfs`). Att URDF:ens nollor matchar LeRobots 0°-läge är inte verifierat. Kontrollera med FK i ett känt läge.
- Installation: `pip install "lerobot[kinematics]"` (placo `>=0.9.6,<0.9.16`). **placo har inga Windows-wheels på PyPI**, bara Linux och macOS. På våra Windows-laptops: kör IK i WSL2 eller på en Linux-maskin, eller skriv en egen enkel IK (5 leder: pan plus tre pitch-leder i ett plan plus roll, det går att lösa analytiskt med länklängderna från URDF:en).

Färdiga processorsteg i `lerobot.robots.so_follower.robot_kinematic_processor`:

| Steg | Gör |
|---|---|
| `InverseKinematicsEEToJoints(kinematics, motor_names, initial_guess_current_joints=True, orientation_weight=0.01)` | Action `ee.x, ee.y, ee.z` (meter), `ee.wx, ee.wy, ee.wz` (rotationsvektor), `ee.gripper_pos` blir `<motor>.pos` |
| `EEBoundsAndSafety(end_effector_bounds={"min": ..., "max": ...}, max_ee_step_m=0.05, raise_on_jump=True)` | Klipper EE-position till en box och stoppar för stora hopp |
| `EEReferenceAndDelta(kinematics, end_effector_step_sizes, motor_names, ...)` | Delta-kommandon (t.ex. från telefon/gamepad) relativt aktuell pose |
| `GripperVelocityToJoint(speed_factor=20.0, clip_min=0.0, clip_max=100.0, ...)` | Hastighetskommando för gripdon till position |
| `ForwardKinematicsJointsToEEObservation(kinematics, motor_names)` | Observation `<motor>.pos` blir `ee.*` |

Användning (från `examples/so100_to_so100_EE/replay.py`):

```python
from lerobot.processor import RobotProcessorPipeline, robot_action_observation_to_transition, transition_to_robot_action
from lerobot.robots.so_follower.robot_kinematic_processor import InverseKinematicsEEToJoints

motor_names = list(robot.bus.motors.keys())
ee_to_joints = RobotProcessorPipeline(
    steps=[InverseKinematicsEEToJoints(kinematics=kin, motor_names=motor_names)],
    to_transition=robot_action_observation_to_transition,
    to_output=transition_to_robot_action,
)
obs = robot.get_observation()
joint_action = ee_to_joints(({"ee.x": 0.20, "ee.y": 0.0, "ee.z": 0.10,
                              "ee.wx": 0.0, "ee.wy": 0.0, "ee.wz": 0.0,
                              "ee.gripper_pos": 50.0}, obs))
robot.send_action(joint_action)
```

För vår harness räcker troligen `RobotKinematics` direkt (eller egen IK) med vår egen interpolering och säkerhetslager. Processorpipelinen är mest gjord för teleop och inspelning.

## Gotchas, samlat

1. **Torque av vid disconnect: armen faller.** Gäller `disconnect()`, `with`-blockets slut, `__del__` och Ctrl+C via `finally`. Kör till ett viloläge först. Alternativet `disable_torque_on_disconnect=False` låter servona hålla kvar efter att porten stängts (de blir varma).
2. **`connect()` kan blockera på `input()`** om kalibreringsfil saknas eller inte matchar motorerna. Använd `calibrate=False` plus egen kontroll i harnessen.
3. **`send_action` är icke-blockerande och interpolerar inte.** Stora hopp ger full fart och full acceleration. Interpolera i 30 till 50 Hz.
4. **`max_relative_target`** måste vara `float`, klipper per anrop och är ingen hastighetsgräns. Dict-varianten kräver exakt samma nycklar som actionen.
5. **Looptakt:** `lerobot-teleoperate` kör 60 Hz, `lerobot-record` 30 Hz. Varje `sync_read` och kamerahämtning tar tid. Använd `precise_sleep` och mät. `get_observation()` med kameror är långsammare än `bus.sync_read` direkt.
6. **0° är mitten av kalibrerat omfång,** inte en fysisk referens. Ny kalibrering kan flytta alla vinklar. Lås kalibreringsfilen i repot.
7. **Delad arm:** någon annan kan ha kalibrerat om. Kontrollera `robot.is_calibrated` efter connect.
8. **Startögonblicket:** `configure()` slår på torque i slutet av `connect()`. Om servot då rör sig mot ett gammalt `Goal_Position` är inte verifierat. Ha handen nära första gången, och skicka nuvarande läge som första action.
9. **`DEGREES` klipps inte i mjukvara.** Bara servots egna positionsgränser stoppar. Vår harness ska ha egna ledgränser.
10. **Gripdonet** har sänkt maxmoment (50 %) och överlastskydd från `configure()`. Det är bra för servot men greppet blir svagare. Ändra inte i onödan.
11. **Offline/mock:** LeRobot har ingen SO-101-simulator i paketet (`sim`-roboten kör gym-miljöer som LIBERO). `MockRobot` finns bara i repots `tests/`. Bygg vår mock mot samma gränssnitt: `connect()`, `get_observation()`, `send_action()`, `disconnect()`, `is_connected`, nycklarna `"<motor>.pos"`.

## Där docs och kod inte stämmer

- Äldre docs/blogginlägg: `from lerobot.robots.so101_follower import ...` och `FeetechMotorsBus`. Nu `lerobot.robots.so_follower` och `SerialMotorsBus`.
- Kommentaren i configen säger att `use_degrees=True` är "for backward compatibility", men det är default.
- SO-101-sidan i docs säger att man installerar "the Feetech SDK". Sedan v0.7.0 går all Feetech-kommunikation via `rustypot`.
- Inte en motsägelse men lätt att missa: `normalize` och `num_retry` är keyword-only i `read`/`write`/`sync_read`/`sync_write`.
- Basklassens docstring för `Camera.read_latest()` kallar den "guaranteed frame", men den kastar `TimeoutError` om bilden är äldre än `max_age_ms` (500). `cameras.mdx` beskriver det korrekt.

## Källor

- https://github.com/huggingface/lerobot (commit `56d1c5b`, 2026-12-03, och tagg `v0.7.0`)
- https://github.com/huggingface/lerobot/blob/main/src/lerobot/robots/so_follower/so_follower.py
- https://github.com/huggingface/lerobot/blob/main/src/lerobot/robots/so_follower/config_so_follower.py
- https://github.com/huggingface/lerobot/blob/main/src/lerobot/robots/so_follower/robot_kinematic_processor.py
- https://github.com/huggingface/lerobot/blob/main/src/lerobot/robots/robot.py
- https://github.com/huggingface/lerobot/blob/main/src/lerobot/robots/utils.py
- https://github.com/huggingface/lerobot/blob/main/src/lerobot/motors/motors_bus.py
- https://github.com/huggingface/lerobot/blob/main/src/lerobot/motors/feetech/feetech.py
- https://github.com/huggingface/lerobot/blob/main/src/lerobot/teleoperators/so_leader/so_leader.py
- https://github.com/huggingface/lerobot/tree/main/src/lerobot/cameras
- https://github.com/huggingface/lerobot/blob/main/src/lerobot/model/kinematics.py
- https://github.com/huggingface/lerobot/blob/main/examples/so100_to_so100_EE/replay.py
- https://github.com/huggingface/lerobot/blob/main/docs/source/cameras.mdx
- https://github.com/huggingface/lerobot/blob/main/docs/source/backwardcomp.mdx
- https://github.com/pollen-robotics/rustypot/blob/main/src/servo/feetech/sts3215.rs (registertabell)
- https://github.com/TheRobotStudio/SO-ARM100 (URDF: `Simulation/SO101/so101_new_calib.urdf`)
- https://pypi.org/project/placo/
