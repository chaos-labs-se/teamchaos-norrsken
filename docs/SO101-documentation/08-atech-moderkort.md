# SO-101 via Atechs 10-portsmoderkort

> **Testat på hårdvaran 2026-12-04:** se [../atech-hardvarutest.md](../atech-hardvarutest.md).
> Kortets sida med ESP32-chippet är **baksidan** (port 7-10). Port 4 sitter på
> framsidan. Armmodulen satt först på fel sida, och då svarade inget servo.

Läst 2026-12-04. Källan är Atechs Python-SDK `atech` **1.0.0a16** (PyPI), vars
källkod, modulkatalog och inbyggda guide vi har läst rad för rad, plus
<https://atech.dev/llms.txt>. SDK:ns GitHub-repo är inte publikt. **Inget här är
testat på vår hårdvara än.** Det som bara är vår slutsats står som "ej verifierat".

## Vad som ändras

Tidigare: follower-armen satt på Waveshare-kortet, som via USB pratade direkt med
LeRobot på datorn. Nu:

```
laptop (Python: atech.Board eller egen kod)
   │  USB-C, en JSON-rad per meddelande
   ▼
Atech 10-port-moderkort (ESP32-S3, vår firmware)
   ├── port 4: Robot Arm-modulen ("Robot Arm Integrator", katalog-id robot_arm)
   │        └── 3-poligt servokablage → SO-101 follower (STS3215, ID 1-6)
   ├── strömmodul (power jack) → matar servona, se Ström nedan
   └── övriga portar: sensorer, knapp, ljus, skärm ...
```

Konsekvenser:

| | Waveshare + LeRobot | Atech-kortet |
|---|---|---|
| Vem pratar med servona | LeRobot på laptopen | Firmware på ESP32:an |
| Enheter | Grader och 0-100 (kalibrerat) | **Råa steg 0-4095**, ingen kalibrering |
| `lerobot-calibrate`, `lerobot-teleoperate`, `lerobot-record` | Fungerar | **Fungerar inte** direkt (se "LeRobot och Qualia") |
| Mjuka rörelser, gränser, säkerhet | Vår harness | Vår harness, och kan även ligga i firmware |
| Sensorer | Bara kameror på laptopen | Atech-moduler på samma kort som armen |
| Offline | Laptopen kör allt | Firmware kan köra sparade rörelser helt utan laptop |

## Kortet: 10-Port Double-Sided Medium Board

Från `catalog/data/boards/10port.yaml` (hämtat ur kortets schema):

- ESP32-S3-WROOM-1, 8 MB flash, 512 KB RAM, Arduino-ramverket.
- **Dubbelsidigt:** portar 1-6 på framsidan, 7-10 på baksidan. Port 10 är USB-C och tar ingen modul.
- **Bara port 4 har UART.** Robot Arm-modulen kräver UART, så **armen måste sitta i port 4**. `atech validate` vägrar annars.
- Dubbelbreda moduler (skärm, högtalare, mikrofon, kamera, knapp med ring, microSD) får bara sitta i paren 1-2, 2-3, 4-5, 5-6 och 7-8. Eftersom 4 är upptagen av armen återstår 1-2, 2-3, 5-6 och 7-8.
- Analogt finns på portar 2, 3, 6, 7, 9 (ADC2 slutar fungera när WiFi är på, gäller GPIO 11-20).
- 14 inbyggda statuslysdioder (WS2812 på GPIO 42).

| Port | Sida | GPIO (A / B) | Gränssnitt |
|---|---|---|---|
| 1 | fram | 41 / 40 | i2c, digital |
| 2 | fram | 17 / 18 | i2c, digital, analog |
| 3 | fram | 5 / 4 | i2c, digital, analog |
| **4** | fram | **44 / 43** (U0RXD/U0TXD) | i2c, digital, **uart** |
| 5 | fram | 39 / 38 | i2c, digital |
| 6 | fram | 7 / 16 | i2c, digital, analog |
| 7 | bak | 2 / 1 | i2c, digital, analog |
| 8 | bak | 35 / 36 | i2c, digital |
| 9 | bak | 6 / 15 | i2c, digital, analog |
| 10 | bak | USB-C | reserverad |

Strömmodulen (power jack) har ingen firmware och står inte i `project.yaml`, men
den tar en fysisk port. Lämna den porten tom i projektet.

Port 4 delar stift med ESP32:ans UART0. Om chipets boot-utskrift på TX-stiftet
vid omstart stör servobussen är **ej verifierat**; servona kör 1 Mbit/s och
boot-loggen 115200, så det blir troligen bara skräp som ignoreras.

## Ström: viktigast av allt

Ur modulens `caution` och SDK-guiden:

- Robot Arm-modulen skickar kortets **högspänningsskena (märkt 12 V) rakt till servona, oreglerat.** Skenan matas av power jack-modulen (eller en USB-C PD-strömmodul). **Vanliga USB-C-modulen matar den inte.**
- Spänningen ska matcha armen: **12 V-nätdel till 12 V-arm, 5 V till 5 V-arm. Aldrig över 12 V.** 12 V på en 7,4 V/5 V-arm förstör servona. Se `01-hardvara.md` om vilka kit som har vilka servon.
- Bara USB-C i kortet: ESP32:an startar men armen är strömlös och svarar inte. Det är väntat.
- Firmware slår på torque i `setup()`. **Armen blir stel så fort kortet startar och rör sig så fort något säger åt den.** Håll räckvidden fri innan ström och uppladdning.
- Drar man ur power jack faller armen (samma som tidigare). Det är fortfarande vårt riktiga nödstopp.
- Strömbudget: Waveshare-uppsättningen använde 5 V 4 A+ respektive 12 V 5 A+. Om power jack-modulen och kortets skena klarar den strömmen när sex servon jobbar samtidigt är **ej verifierat**. Fråga Atech på plats.

## Robot Arm-modulen (`robot_arm`)

Drivrutin: `robot_arm.h/.cpp` i SDK:n, klassen `RobotArm`.

- Halv duplex UART, 1 Mbit/s, servo-ID 1-6 (samma ID som LeRobot satte), TX på linje A via 330 Ω, RX på linje B.
- Läser och skriver Feetech-registren direkt: `Torque_Enable` (40), `Goal_Position` (42), `Goal_Time` (44), `Goal_Speed` (46), `Present_Position` (56), `Present_Load` (60), `Present_Voltage` (62), `Present_Temperature` (63).
- **Skriver inte** PID, `Acceleration`, momentgränser eller kalibrering. Se "Vad LeRobot gjorde som Atech inte gör".
- Spelar in rörelser i RAM (max 2000 bilder) och sparar dem i flash, **10 platser** (slot 0-9), som överlever strömavbrott.

### Åtgärder från laptopen (instansnamn `arm`)

| Åtgärd | Värde | Gör |
|---|---|---|
| `arm_move_joint` | `{"id":1-6,"position":0-4095,"timeMs":ms}` | En led. Felar om servot inte svarar |
| `arm_move_all` | `{"positions":[p1..p6],"timeMs":ms}` | Alla sex samtidigt (sync write, broadcast). **`ok` betyder skickat, inte framme.** Värden klipps bara till 0-4095 |
| `arm_read` | inget | Svarar med eventet `arm_positions` = `[p1..p6]`, `-1` för led som inte svarade |
| `arm_center_all` | ms (standard 1000) | Alla leder till 2048 |
| `arm_set_torque` | `true`/`false` | Torque på eller av för alla. **Av = armen faller** |
| `arm_play_slot` | 0-9 | Spelar upp sparad rörelse. **Blockerar** firmware tills den är klar |

Ordningen i listorna är ID 1-6: `shoulder_pan`, `shoulder_lift`, `elbow_flex`,
`wrist_flex`, `wrist_roll`, `gripper`.

`timeMs` skrivs till `Goal_Time` med `Goal_Speed = 0`. **Om STS3215 respekterar
`Goal_Time` är ej verifierat.** Feetechs egna bibliotek styr STS-serien med
hastighet och acceleration, och hastighet 0 betyder maxfart. Testa först med en
liten rörelse. Om armen hoppar i full fart: interpolera i små steg från laptopen,
eller lägg en egen åtgärd i firmware som skriver `Goal_Speed` och `Acceleration`.

## Enheter: råa steg och LeRobots kalibrering

Atech-firmware jobbar i råa steg (4096 per varv, 2048 = mitten av servots
varv). LeRobots kalibrering skriver `Homing_Offset` och `Min/Max_Position_Limit`
till servots EEPROM. De ligger kvar när armen flyttas till Atech-kortet, så
`Present_Position` blir samma råa värde som LeRobot läser. Därför kan vi
återanvända LeRobots kalibreringsfil (`~/.cache/huggingface/lerobot/calibration/robots/so_follower/<id>.json`)
för att räkna om, med samma formler som LeRobot (se `03-python-api.md`):

```python
import json

def load_cal(path):
    return json.load(open(path))          # {"shoulder_pan": {"range_min":..,"range_max":..}, ...}

JOINTS = ["shoulder_pan", "shoulder_lift", "elbow_flex", "wrist_flex", "wrist_roll", "gripper"]

def raw_to_deg(cal, name, raw):
    c = cal[name]; mid = (c["range_min"] + c["range_max"]) / 2
    return (raw - mid) * 360 / 4095

def deg_to_raw(cal, name, deg):
    c = cal[name]; mid = (c["range_min"] + c["range_max"]) / 2
    raw = round(deg * 4095 / 360 + mid)
    return max(c["range_min"], min(c["range_max"], raw))   # klampa själva

def gripper_to_raw(cal, pct):                              # 0-100 som i LeRobot
    c = cal["gripper"]
    return round(c["range_min"] + pct / 100 * (c["range_max"] - c["range_min"]))
```

- Då gäller sim-modellen och IK i `04-kinematik-och-simulering.md` fortfarande, eftersom de bygger på LeRobots gradläge.
- Servona har kvar `Min/Max_Position_Limit` i EEPROM och vägrar gå utanför dem även om firmware skickar värden utanför. Klampa ändå i harnessen.
- Har armen **aldrig** kalibrerats med LeRobot (eller kalibrerats om på en annan dator) stämmer inte filen. Kalibrera då via Waveshare-kortet först (se nedan), eller gör en egen kalibrering: läs `arm_read` i ändlägena för varje led.
- `wrist_roll` har hela varvet som range, så dess mitt är var den stod vid kalibreringen.

## Vad LeRobot gjorde som Atech inte gör

LeRobots `configure()` (vid varje `connect()`) skrev PID, `Acceleration=254`, och
för gripdonet `Max_Torque_Limit=500`, `Protection_Current=250`,
`Overload_Torque=25`. Atech-drivrutinen skriver inget av detta.

- PID, momentgränser och skydd ligger i EEPROM. Om armen har körts med LeRobot tidigare finns de **troligen** kvar (ej verifierat på vår arm).
- `Acceleration` ligger i RAM och nollställs till servots standard vid strömavbrott. Rörelser kan alltså kännas annorlunda än under LeRobot.
- **Gripdonet:** utan LeRobots momentgräns kan ett grepp med full kraft länge bränna servot (se `01-hardvara.md`). Stäng inte gripdonet hårdare än objektet kräver, och läs `Present_Load`/temperatur om vi lägger till en sådan åtgärd.

## Ett projekt för armen

```bash
pip install atech                     # Python 3.10+. Gärna egen venv
atech list-boards                     # kontrollera att 10port finns
atech new arm_harness --board 10port
```

`arm_harness/project.yaml`, ett utgångsläge (portarna ska ändras till där
modulerna faktiskt sitter; byt modul-id mot det ni har):

```yaml
name: arm_harness
board: 10port
modules:
  - {id: robot_arm,       instance: arm,   port: 4}
  - {id: button,          instance: stop,  port: 1}    # nödknapp, se nedan
  - {id: distance_sensor, instance: tof,   port: 3}    # avstånd 8x8, se Sensorer
  - {id: neopixel,        instance: led,   port: 6}    # status
  # strömmodulen (power jack) sitter i en egen port och står inte här
```

Modul-id:n ovan är SDK-katalogens (`atech list-modules`), som skiljer sig från
namnen i `llms.txt`. `atech info <id>` visar varje moduls API. Sedan:

```bash
atech view arm_harness        # 3D-bild av projektet i webbläsaren, jämför med kortet
atech validate arm_harness
atech build arm_harness       # första gången laddas ESP32-kompilatorn ner, ca 2,4 GB
atech upload arm_harness      # över USB-C. ARMEN BLIR STEL EFTER UPPLADDNING
atech check                   # vilka moduler svarade
atech send arm_read           # ska ge sex tal
```

**Svarar inget servo trots ström?** På Robot Arm V1.0-modulen svarade servona i
Atechs test bara när kortet sände på linje B. Lägg till `swap_lines: true`:

```yaml
  - {id: robot_arm, instance: arm, port: 4, swap_lines: true}
```

Utan egen `code: loop:` kör firmware en standardvisning av sensorerna på
utgångarna. **Armen rörs aldrig av standardvisningen.**

## Från Python

```python
from atech import Board, ActionRejected, NoAcknowledgement

with Board.connect() as board:                       # eller port="COM5"
    pos = board.query("arm_read", reply="arm_positions")      # [p1..p6]
    board.call("arm_move_joint", {"id": 1, "position": pos[0] + 50, "timeMs": 500})
    board.call("arm_move_all", {"positions": pos, "timeMs": 800})
    dist = board.latest("tof_min_distance")          # senaste avstånd i mm, eller None
```

- `call` väntar på kvittens och kastar `ActionRejected` (`ok:false`, t.ex. "servo did not answer") eller `NoAcknowledgement`.
- `query` = `call` plus värdet av svarseventet. Använd för all återläsning.
- `send` skriver bara och säger inget. Använd inte.
- **Skicka en åtgärd i taget och vänta på kvittens.** En flod av okvitterade kan svämma över kortets buffert.
- **Ett program per port.** Harnessen måste äga porten; `atech monitor` i en annan terminal ger `PortUnavailableError`. På Windows kan `atech free-port` inte döda andra program, stäng dem själva.
- Event-nycklar för en sensor bygger på instansnamnet; `atech describe arm_harness` listar exakt vilka.
- Testa utan kort: SDK:n har `MockTransport` (`Board(MockTransport())`), där `push_event` låtsas vara kortet och `sent` visar vad vi skickade. Bra för enhetstester av harnessen.

### Mjuk rörelse från laptopen

Eftersom `timeMs` kanske ignoreras: interpolera på laptopen i små steg.

```python
import time

def move_smooth(board, target, seconds=1.5, hz=25):
    start = board.query("arm_read", reply="arm_positions")
    if -1 in start:
        raise RuntimeError(f"led svarar inte: {start}")
    steps = max(1, int(seconds * hz))
    for i in range(1, steps + 1):
        t = i / steps
        s = t * t * (3 - 2 * t)                       # mjuk start och stopp
        p = [round(a + (b - a) * s) for a, b in zip(start, target)]
        board.call("arm_move_all", {"positions": p, "timeMs": int(1000 / hz)})
        time.sleep(1 / hz)
```

Varje `call` tar en rundresa över USB. Vilken takt som går i praktiken är **ej
verifierat**; mät och sänk `hz` om kvittenser uteblir.

## Säkerhet i firmware

Atechs firmware ger oss något Waveshare-uppsättningen inte hade: kod som körs
nära servona även om laptopen hänger sig.

- **Nödknapp som fryser armen** (inte torque av, som tappar armen). I `project.yaml`, ej testat:

  ```yaml
  code:
    loop: |
      static bool frozen = false;
      if (stop.wasPressed()) {
        uint16_t p[6];
        if (arm.readAll(p) == 6) arm.moveAll(p, 0);   // håll nuvarande läge
        frozen = true;
        Serial.printf("{\"type\":\"event\",\"payload\":{\"event_type\":\"state\",\"key\":\"estop\",\"value\":true}}\n");
      }
  ```

  Begränsning: de inbyggda `arm_move_*`-åtgärderna körs ändå om laptopen skickar dem. Harnessen ska lyssna på `estop` och sluta. För en spärr i firmware: kopiera `robot_arm`-modulen till `my_modules/robot_arm/` (`modules_path: ./my_modules` i `project.yaml`, samma id ersätter den inbyggda) och låt handlarna vägra när en global flagga är satt. Lägg gärna gränser per led i samma handlare.
- **Avståndssensorn som zonvakt:** VL53L5CX ger 8x8 zoner i mm. Pekar den över arbetsytan kan firmware frysa armen när något (en hand) kommer närmare än en gräns.
- **Ingen `delay()` i `loop`.** En åtgärd hanteras per varv; blockerande kod fördröjer allt, även nödstoppet. Obs: `arm_play_slot` blockerar själv under uppspelningen.
- Det fysiska nödstoppet är fortfarande att dra ur strömmen till power jack.

## Sensorer som kan vara värda något för oss

Bara moduler som finns i katalogen (`atech list-modules`); använd bara dem vi faktiskt har.

| Modul (id) | Användning för armen |
|---|---|
| Distance Sensor (`distance_sensor`), 8x8 zoner, mm | Säkerhetszon, "ligger det något på platsen?", bekräfta att ett grepp lyfte objektet |
| Button (`button`) | Nödstopp/frys, start av sparad rörelse (offline-demo) |
| Knob (`rotary_encoder`, 2 portar) | Välj uppgift eller slot, justera hastighet |
| LED Grid (`neopixel`) / Screen (`st7735_tft`, `st7789_tft`) | Status: redo, rör sig, nödstopp, fel |
| Speaker / Microphone (`speaker`, `microphone`, 2 portar vardera) | Ljudsignal före rörelse; klapp eller röst som trigger |
| Orientation Sensor (`icm40608`) | Monterad på gripdonet: lutning, skak, kollision (ej testat) |
| Camera (`camera`, 2 portar, SPI) | Stillbilder. För datorseende är en USB-kamera på laptopen troligen bättre |
| microSD (`micro_sd_card`, 2 portar) | Logga körningar på kortet |
| Load Cell | Hade varit bra för greppkraft, men "coming January", finns troligen inte på plats |

Kamerorna för `locate` (ovanifrån) sitter fortfarande på laptopen enligt
`06-agentstyrning.md`; Atech-kortet ändrar inte den delen.

## Offline-bonusen

- `atech build` kompilerar offline efter första nedladdningen (ca 2,4 GB, gör det på bra WiFi innan).
- Rörelser kan spelas in (`startRecording` / `captureFrame` / `stopRecording`), sparas i flash-slot 0-9 och spelas upp med en knapp, helt utan laptop. Kombinerat med harnessens sparade planer är det ett starkt offline-svar. Inspelning kräver egen kod i `loop` (anropa `captureFrame()` varje varv); torque på en enskild led kan slås av med `arm.setTorque(id, false)` för att föra den för hand.

## LeRobot och Qualia (alt B)

LeRobots kommandon förutsätter att laptopen pratar direkt med servobussen. Med
Atech-kortet emellan finns tre vägar:

1. **Flytta servokabeln** tillbaka till Waveshare-kortet för kalibrering, teleoperation och inspelning, och tillbaka till Atech för demo. Enklast och säkrast.
2. **Egen LeRobot-`Robot`-klass** som pratar med Atech via `atech.Board` och räknar om enheterna ovan. Då fungerar `lerobot-record` och därmed Qualia. Mer jobb, ej verifierat.
3. **Seriell brygga i firmware** (`host_actions: false` i `project.yaml` släpper USB-serieporten till egen kod) som skickar bytes rakt mellan USB och servobussen, så att LeRobot tror att kortet är en Waveshare. Idé, inte testad.

## Felsökning

| Symptom | Trolig orsak | Åtgärd |
|---|---|---|
| `atech check` säger att armen inte svarar, inga servon i boot-loggen | Ingen ström i power jack | Nätdel i power jack, rätt spänning |
| Ström finns men inget servo svarar | TX/RX omvända på V1.0-modulen | `swap_lines: true`, ladda upp igen |
| `arm_positions` har `-1` på en led | Den leden svarar inte: kabel, ID, överhettning | Kolla kablaget i kedjan, temperatur; `printDiagnostics()` skriver larmflaggor vid start |
| `validate` vägrar robot_arm | Fel port | Bara port 4 har UART på 10-portskortet |
| Kortet syns inte | Laddkabel utan data, hubb | Datakabel direkt i datorn. Windows: "USB Serial Device (COM n)", ingen drivrutin behövs |
| `PortUnavailableError` | Annat program håller porten (monitor, webbläsarflik med Web Serial, Arduino) | Stäng det |
| Uppladdning misslyckas | Porten upptagen eller kortet hängt | Dra ur och i, tryck reset, stäng andra flikar på atech.dev |
| Armen rycker i full fart | `timeMs` ignoreras troligen | Interpolera från laptopen (se ovan) |
| Åtgärder försvinner | För många okvitterade, eller blockerande `loop` | `call` i stället för `send`, ingen `delay()` |
| Kortet offline efter uppladdning | Startar om | Vänta upp till 60 s, sedan dra ur och i |

## Agenten och Atech

- `atech guide` är skriven för kodagenter; `atech new` lägger den som `CLAUDE.md` och `AGENTS.md` i projektmappen.
- Atechs MCP-server är **bara dokumentationsuppslag**, den styr inget kort: `claude mcp add --transport http atech https://atech.dev/mcp`.
- SDK:n har också `atech sim-assets` som skriver MuJoCo/URDF/USD för kort och moduler. Måtten för Robot Arm-modulen är gissningar (märkta PLACEHOLDER); armen själv finns i `sim-model/`.

## Frågor till Atech på plats

- Vilken version av Robot Arm-modulen har vi (V1.0 behöver troligen `swap_lines`)?
- Vilken strömmodul ska vi använda, och klarar skenan strömmen för sex servon?
- Respekterar firmware/servona `timeMs`, eller ska vi interpolera själva?
- Är armen kalibrerad med LeRobot, och med vilket `id`?

## Källor

- `atech` 1.0.0a16 på PyPI, läst ur wheel-filen: `atech/docs/guide.md`, `atech/docs/protocol.md`, `atech/docs/flashing.md`, `atech/catalog/data/boards/10port.yaml`, `atech/catalog/data/modules/robot_arm/{module.yaml,robot_arm.h,robot_arm.cpp,sim.yaml}`, `atech/runtime/{board.py,transport.py}`: <https://pypi.org/project/atech/>
- Atech, referens för agenter: <https://atech.dev/llms.txt>
- Atech, översikt och butik: <https://atech.dev/>, <https://atech.dev/shop>
- Atech MCP: <https://atech.dev/mcp>
- Atech dokumentation: <https://atech.dev/docs>
- Product Hunt-sida: <https://www.producthunt.com/posts/atech>
- LeRobots normalisering och `configure()`: se `03-python-api.md` i den här mappen
