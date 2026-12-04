# SO-101-dokumentation

Samlad referens för SO-101-armen (SO-ARM101, TheRobotStudio och Hugging Face)
inför Fixathon. Läst och sammanställd 2026-12-04 mot LeRobot **v0.7.0**
(`main` vid commit `56d1c5b`) och SO-ARM100-repot vid commit `141aea7`.
Inget här är testat på en riktig arm än; det som är verifierat i kod eller
simulering står i respektive fil.

## Filerna

| Fil | Vad |
|---|---|
| [01-hardvara.md](01-hardvara.md) | Leader och follower, servon (STS3215, 7,4 V och 12 V), ID 1-6, strömförsörjning, kablage, register, säkerhet |
| [02-lerobot-installation.md](02-lerobot-installation.md) | Installation (även Windows), hitta port, sätta motor-ID, kalibrera, teleoperera, kameror |
| [03-python-api.md](03-python-api.md) | Styra armen från Python: `SOFollower`, `get_observation`, `send_action`, enheter, råa register, komplett exempelskript, IK |
| [04-kinematik-och-simulering.md](04-kinematik-och-simulering.md) | URDF/MJCF, ledgränser, sim mot verklig arm, IK på Windows (`mink`, `ikpy`), MuJoCo, Isaac/LeIsaac, kamerakalibrering |
| [05-imitationsinlarning.md](05-imitationsinlarning.md) | Alternativ B: spela in, Qualia, träna ACT/SmolVLA/π0.5, köra policy på fjärr-GPU, publika dataset |
| [06-agentstyrning.md](06-agentstyrning.md) | Alternativ A: befintliga agent/MCP-projekt för SO-101, kamera till koordinat, säkerhetslager, förslag på arkitektur |
| [07-felsokning.md](07-felsokning.md) | 20 vanliga fel med symptom, orsak och åtgärd, plus checklista |
| [08-atech-moderkort.md](08-atech-moderkort.md) | **Vår nuvarande uppsättning:** followern via Atechs 10-portskort (ESP32-S3) och Robot Arm-modulen. Ström, portar, firmware, JSON-protokoll, råa steg till grader, sensorer, säkerhet i firmware |
| [sim-model/](sim-model/) | Officiell SO-101-modell (URDF, MJCF, STL-meshar, `scene.xml`), Apache-2.0. Laddar i MuJoCo |

## Det viktigaste på en sida

**Atech-kortet (nuvarande uppsättning, se 08)**
- Followern styrs nu av firmware på Atechs ESP32-kort, inte av LeRobot. `lerobot-calibrate/teleoperate/record` fungerar inte direkt; flytta servokabeln till Waveshare-kortet för dem.
- Robot Arm-modulen måste sitta i **port 4** (enda UART-porten på 10-portskortet).
- Servona får power jack-modulens spänning **oreglerat**: 12 V till 12 V-arm, 5 V till 5 V-arm. USB-C ensam ger ingen servoström.
- Positioner är råa steg 0-4095. LeRobots kalibreringsfil räknar om till grader.
- Armen blir stel direkt när firmware startar.

**Hårdvara och ström**
- Sex leder, ID 1-6: `shoulder_pan`, `shoulder_lift`, `elbow_flex`, `wrist_flex`, `wrist_roll`, `gripper`.
- Standardkit: 7,4 V-servon på **5 V**-nätdel. Pro-kit: followern har 12 V-servon på **12 V**, leadern alltid 5 V. Fel nätdel ger "Input voltage error" eller brända servon. **Märk nätdelarna på plats.**
- Torque av eller strömavbrott: **armen faller**. Den fysiska strömbrytaren är det riktiga nödstoppet.
- Gripdonet kan förstöras om det håller ett objekt med full kraft länge. Släpp eller sänk kraften.
- Ingen officiell spec för räckvidd och last; ungefär 0,4 m räckvidd, några hundra gram.

**Mjukvara**
- Python **3.12+**, `pip install "lerobot[feetech,hardware]==0.7.0"`. Lås versionen i hela laget.
- Klassen ligger i `lerobot.robots.so_follower`; `SO101Follower` är samma klass som `SOFollower`.
- Kalibreringsfil: `~/.cache/huggingface/lerobot/calibration/robots/so_follower/<id>.json` (äldre guider säger `so101_follower`). Använd samma `id` överallt.
- `connect()` kan stanna och vänta på tangentbordet om kalibreringen saknas. I harnessen: `connect(calibrate=False)` och kontrollera `is_calibrated` själva.
- `send_action()` returnerar direkt och interpolerar inte. Stora hopp körs i full fart, så **harnessen måste interpolera**.
- `max_relative_target` begränsar varje anrop, inte hastigheten, och måste vara float.
- Grader: 0° är mitten av det kalibrerade intervallet, ingen klampning i mjukvara. Gripdonet 0-100.

**Kinematik och simulering**
- LeRobots IK (`RobotKinematics`) kräver `placo`, som **saknar Windows-wheels**. På Windows: `mink` (MuJoCo) eller `ikpy`, båda testade mot modellen här. Arkitekturen i 06 nämner placo; byt till `mink`/`ikpy` eller kör i WSL.
- Snabbaste vägen till sim på en Windows-laptop: MuJoCo med `sim-model/scene.xml`. Isaac Sim/LeIsaac kräver NVIDIA-GPU och i praktiken Linux.
- "new calib"-modellens nollor motsvarar LeRobots gradläge, men räkna med några graders offset per led. Kontrollera tecken och offset på riktiga armen (rutin i 04).
- Kamera ovanifrån: ArUco-markörer och homografi räcker för bordsplanet.

**Qualia och alternativ B**
- Qualia tränar ACT och π0.5 och tar emot LeRobot v3-dataset. Modellerna körs med `lerobot==0.4.4`, så B kräver **en andra miljö**.
- Om vi loggar alt A-körningar som LeRobot-dataset kan de laddas upp till Qualia, ett sätt att använda sponsorns produkt även i A.

**Närmaste förebild för vår plan:** Googles arkiverade `robotics-pointing-sample` på SO-101 (kalibreringsbräda, VLM pekar ut objektet, MuJoCo räknar ut ledvinklar, fast svävhöjd). Se 06.

## Öppna frågor till plats

Utöver frågorna i [../track3-alt-a.md](../track3-alt-a.md):
- Standard- eller Pro-kit (5 V eller 12 V på followern)?
- Är armarna redan kalibrerade, och med vilken LeRobot-version och vilket `id`?
- Vilken LeRobot-version kör arrangören och Qualia?
