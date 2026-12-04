# SO-101: hårdvara

Läst 2026-12-04. Referens för att köra armen, inte en byggguide. Siffror utan
källa är markerade som overifierade. Källor längst ner.

## Kort om armen

- **SO-101 (SO-ARM101)** är en öppen, 3D-printad 6-axlig arm (5 leder + gripper)
  från TheRobotStudio och Hugging Face. Styrs med LeRobot (`pip install 'lerobot[feetech]'`).
- **SO-101 vs SO-100:** SO-101 är efterföljaren. Enligt TheRobotStudio har den
  "improved wiring, is easier to assemble (no gear removal) and uses updated
  motors for the leader arm". SO-100-dokumentationen är markerad deprecated.
  I LeRobot är `so100_follower` och `so101_follower` numera samma klass (`SOFollower`).
- Sex motorer per arm, alla Feetech STS3215 seriella bus-servon, daisy-kedjade
  på en gemensam buss.

## Leader vs follower

| | Follower | Leader |
|---|---|---|
| Roll | Armen som gör jobbet, styrs av mjukvara | Handstyrd "joystick" för teleoperation |
| Motorer | 6 x STS3215 1/345 (7.4V C001, eller 12V C018/C047 i Pro-kit) | Blandade utväxlingar, alltid 7.4V |
| Gripper | Två käftar | Handtag med trigger |
| LeRobot-typ | `--robot.type=so101_follower` | `--teleop.type=so101_leader` |
| Relevant för oss (alt A) | Ja, det är den agenten styr | Bara om vi vill spela in demos eller flytta armen för hand |

Leaderns utväxlingar gör att den bär sin egen vikt men ändå är lätt att röra för hand.

## Leder, motor-ID och utväxling

| ID | Joint-namn (LeRobot) | Follower | Leader | URDF-gräns (ca) |
|---|---|---|---|---|
| 1 | `shoulder_pan` | 1/345 | 1/191 (C044) | ±110° |
| 2 | `shoulder_lift` | 1/345 | 1/345 (C001) | ±100° |
| 3 | `elbow_flex` | 1/345 | 1/191 (C044) | ±97° |
| 4 | `wrist_flex` | 1/345 | 1/147 (C046) | ±95° |
| 5 | `wrist_roll` | 1/345 | 1/147 (C046) | -157° till +163° |
| 6 | `gripper` | 1/345 | 1/147 (C046) | -10° till +100° |

- URDF-gränserna är omräknade från radianer i `Simulation/SO101/so101_new_calib.urdf`
  (new calib: noll = mitten av ledens rörelseomfång). Verkliga gränser sätts av kalibreringen.
- `wrist_roll` räknas av LeRobot som "full turn"-motor: hela 0-4095 används, den
  spelas inte in under kalibreringen.
- I LeRobot normaliseras gripper till 0-100 (0 = stängd, 100 = öppen). Övriga leder
  i grader (`use_degrees=True` är default i nuvarande main) eller -100..100.

## Servot: Feetech STS3215

| Egenskap | 7.4V-version (C001, C044, C046) | 12V-version (C018, C047) |
|---|---|---|
| Matning | 6-7.4V nominellt (kit levererar 5V-nätdel) | 12V (datablad: 4-14V) |
| Stall torque | 16.5 kg·cm vid 6V (TheRobotStudio). Återförsäljare säger 19.5 kg·cm, oklart vid vilken spänning | 30 kg·cm |
| Stall-ström | 2 A vid 6V (återförsäljare) | 2.7 A vid 12V (en återförsäljare, overifierat) |
| Tomgångsfart | 0.238 s/60° vid 6V (återförsäljare) | ej verifierat |
| Encoder | 12-bit magnetisk, 4096 steg/varv (0-4095 = 360°) | samma |
| Protokoll | Half-duplex TTL seriell, default 1 000 000 baud | samma |
| Model number | 777 (LeRobot kontrollerar detta) | ej verifierat om samma |

- Upplösning: 360/4096 ≈ 0.088° per steg.
- Firmware: alla servon på samma buss bör ha samma firmwareversion. LeRobot-issues
  rapporterar 3.9 vs 3.10 som felorsak. Uppdatering görs bara i Feetechs Windows-verktyg (FD).

## Styrkort, USB och ström

**Styrkort:** Waveshare Bus Servo Adapter (A) (eller motsvarande Feetech-kort).

| Egenskap | Värde |
|---|---|
| Ingång | 5.5 x 2.1 mm DC-jack eller skruvplint. Waveshare anger 9-12.6V, "actually 5-8.4V can also be input". Spänningen går rakt ut till servona, så den ska matcha servot |
| Dator | USB-C. USB ger **inte** ström till servona, båda kablarna behövs |
| Jumpers | Två jumpers ska sitta på **B** (USB-läge). Annars hittas inga motorer |
| Servoutgångar | 3-pin buss, teoretiskt upp till 253 servon |
| Port på datorn | Windows `COMx`, Linux `/dev/ttyACM0`/`ttyACM1`, macOS `/dev/tty.usbmodem...` |

**Nätdel:**

| Arm | Servon | Nätdel |
|---|---|---|
| Standardkit (båda armarna) | 7.4V | 5V (TheRobotStudio BOM, Seeed) |
| Pro-kit follower | 12V | 12V, minst 5A ("12V 5A+") |
| Leader (alltid) | 7.4V | 5V |

- **Blanda aldrig ihop nätdelarna.** 12V på 7.4V-servon ger `Input voltage error`,
  blinkande röd LED och risk att bränna motorerna. Märk nätdel och arm på plats.
- Kolla spänningen med multimeter om något är konstigt; en användare hade en "12V"-adapter som gav 16V.
- Koppla bara in/ur kablar med strömmen av.

**Kablage:** styrkortet kopplas till motor 1 (`shoulder_pan`) i basen, sedan
kedjas 1 → 2 → 3 → 4 → 5 → 6 med 3-pin kablar. Ett glapp tidigt i kedjan tar
ned alla motorer efter. Motorns LED släckt = kabeln före är troligen lös.

## Mått, räckvidd och vikt

Ingen officiell spec finns från TheRobotStudio eller Hugging Face. Det här är
härlett eller från tredjepartssidor:

| Storhet | Värde | Säkerhet |
|---|---|---|
| Överarm (axel 2 → 3) | ca 113 mm | URDF |
| Underarm (axel 3 → 4) | ca 135 mm | URDF |
| Handled → gripperns TCP (axel 4 → gripper_frame) | ca 160 mm | URDF, grovt summerat |
| Räckvidd från axel 2 | ca 0.4 m (summa av ovan) | Egen uträkning från URDF |
| Axel 2 över bordet | ca 0.12 m | URDF, grovt |
| Räckvidd enligt tredjepart | ~500 mm | roboticscenter.ai, overifierat |
| Payload | ~500 g enligt tredjepart, beror på pose och temperatur | Overifierat. Räkna med betydligt mindre utsträckt |
| Vikt (arm) | ca 0.63 kg (summan av URDF-länkmassor) | URDF. Tredjepart säger ~800 g |
| Gripperöppning | ej verifierat i mm | Mät på plats |

**Praktiskt för oss:** planera arbetsytan till ungefär en halvcirkel 15-30 cm
framför basen. Längre ut tappar armen precision och moment (axel 2 bär allt).

## Kameror

TheRobotStudio har STL-filer för fästen (i `Optional/`):

- **Overhead:** fäste för webbkamera och för 32x32 UVC-kameramodul. Passar vårt
  upplägg med fast kamera ovanifrån + ArUco.
- **Handled (wrist):** 32x32 UVC hex-nut (SO101), 32x32 UVC integrated, 32x32 UVC plug-on,
  RealSense D405, RealSense D435/D435i, Vinmooog-webbkamera.
- Robonine-kit levereras med handledskamera och en ArUco-kub.
- LeRobot: `lerobot-find-cameras opencv` listar index. Undvik USB-hubbar för kameror.

## BOM och kostnad (TheRobotStudio README)

| Del | Antal (två armar) | Styckpris US |
|---|---|---|
| STS3215 7.4V 1/345 (C001) | 7 | $13.89 |
| STS3215 7.4V 1/191 (C044) | 2 | $13.89 |
| STS3215 7.4V 1/147 (C046) | 3 | $13.89 |
| Styrkort | 2 | $10.6 |
| USB-C-kabel (2-pack) | 1 | $7 |
| Nätdel | 2 | $10 |
| Bordsklämmor (4-pack) | 1 | $9 |
| Skruvmejselset | 1 | $6 |
| **Summa** | | **$229.88** (EU €226.3) |

En follower ensam: $121.94 (EU €124.3). Utskrivna delar och 12V-servon tillkommer.
Färdiga kit säljs av bl.a. Seeed, WowRobo, Robonine, PartaBot, Autodiscovery (EU).

## Monteringsdetaljer som påverkar driften

- Basen ska sitta fast med bordsklämma. Lös bas ger fel i allt.
- Motorhorn: den övre fästs med M3x6-skruv. Ett horn som lossnar ger glapp som
  ser ut som mjukvarufel.
- Fel motor på fel plats (t.ex. en 1/147 i en follower-led) ger svag led eller
  konstigt beteende. Leaderns motorer har utväxlingen tryckt på sig, 12V-servona ofta inte.
- Varje motor måste ha rätt ID (1-6) och 1 000 000 baud innan kedjan kopplas ihop
  (`lerobot-setup-motors`, en motor i taget, börjar med gripper).
- Valfritt "Compliant Gripper" i TPU 95A ger bättre grepp.

## Viktiga register (STS3215)

Adresser från LeRobots Feetech-tabell (v0.4.0). EPROM sparas över strömavbrott,
SRAM nollställs.

| Register | Adress, bytes | Kommentar |
|---|---|---|
| `ID` | 5, 1 | EPROM. 1-6 på SO-101 |
| `Baud_Rate` | 6, 1 | EPROM. Index, 0 = 1 000 000 |
| `Return_Delay_Time` | 7, 1 | LeRobot sätter 0 (fabrik 250 = 500 µs) |
| `Min_Position_Limit` / `Max_Position_Limit` | 9 / 11, 2 | Skrivs av kalibreringen |
| `Max_Temperature_Limit` | 13, 1 | |
| `Max_Torque_Limit` | 16, 2 | 0-1000. LeRobot sätter 500 på gripper |
| `Phase` | 18, 1 | LeRobot nollar bit 4 (multi-turn-visning) |
| `P_Coefficient` / `D_Coefficient` / `I_Coefficient` | 21 / 22 / 23, 1 | LeRobot default P=16, D=32, I=0. Fabrik P=32 |
| `Protection_Current` | 28, 2 | LeRobot sätter 250 på gripper |
| `Homing_Offset` | 31, 2 | Sign-magnitude, max ±2047. Källan till "Magnitude exceeds 2047" |
| `Operating_Mode` | 33, 1 | 0 = position, 1 = velocity, 2 = PWM, 3 = step |
| `Overload_Torque` | 36, 1 | Moment (%) vid överlast. LeRobot sätter 25 på gripper |
| `Torque_Enable` | 40, 1 | SRAM. 1 = håller position, 0 = slapp |
| `Acceleration` | 41, 1 | LeRobot sätter 254 |
| `Goal_Position` | 42, 2 | Mål, 0-4095 |
| `Goal_Velocity` | 46, 2 | |
| `Torque_Limit` | 48, 2 | SRAM-kopia av momentgräns |
| `Lock` | 55, 1 | Måste vara 0 för att skriva EPROM |
| `Present_Position` | 56, 2 | Läs |
| `Present_Load` / `Present_Voltage` / `Present_Temperature` / `Present_Current` | 60 / 62 / 63 / 69 | Bra för övervakning i säkerhetslagret |
| `Status` | 65, 1 | Felbitar |
| `Moving` | 66, 1 | 1 medan servot rör sig |

**Felbitar i statuspaketet** (Feetech SDK): bit 0 spänning (`Input voltage error`),
bit 1 vinkelsensor, bit 2 överhettning (`Overheat error`), bit 3 överström
(`OverEle error`), bit 5 överlast (`Overload error`).

**LeRobot och register:** nuvarande LeRobot (2026) använder `SerialMotorsBus` ovanpå
`rustypot`; `FeetechMotorsBus` är deprecated men finns kvar ett tag. Exempel:

```python
bus.read("Present_Position", "gripper", normalize=False)
bus.write("Goal_Position", "gripper", 2048, normalize=False)
```

Follower-konfigurationen har `max_relative_target` (begränsar steg per kommando)
och `disable_torque_on_disconnect=True` (default). Båda är relevanta för säkerhetslagret.

## Säkerhet

- **Strömavbrott eller torque av = armen faller.** Utan `Torque_Enable=1` håller
  servona inget moment och armen sjunker ihop av sin egen vikt. LeRobot slår av
  torque vid `disconnect()` som default. Håll i armen eller ställ den i viloläge
  först (se viloposen i LeRobots kalibreringsdiagram).
- **Klämrisk:** gripperkäftarna och lederna vid armbåge/handled. Servona är svaga
  men räcker för att klämma fingrar. Händerna ur arbetsytan när agenten kör.
- **Överlast på griparen:** att trycka gripparen mot ett objekt länge kan förstöra
  servot (bekräftat av LeRobot-utvecklare). Därför sänker LeRobot gripperns
  `Max_Torque_Limit`, `Protection_Current` och `Overload_Torque`. Stäng inte gripparen helt
  runt objekt i långa perioder.
- **Överhettning:** servon som jobbar mot gravitation eller hinder blir varma.
  Ett servo i skyddsläge kopplar bort moment och kräver ofta strömcykel. Läs
  `Present_Temperature` och `Present_Load`.
- **Fel spänning:** fel nätdel kan förstöra servon (se ovan).
- **Hopp vid start:** första `Goal_Position` efter connect kan ge ett snabbt ryck
  om målet är långt från nuvarande läge. Använd `max_relative_target` och börja
  med att läsa `Present_Position`.
- Kyla: en användare rapporterade trasigt servo efter att armen stått i en kall bil över natten.

## Källor

- TheRobotStudio SO-ARM100 README (SO-101, BOM, servo-varianter, kamerafästen): https://github.com/TheRobotStudio/SO-ARM100
- SO-101 URDF/MuJoCo och README: https://github.com/TheRobotStudio/SO-ARM100/tree/main/Simulation/SO101
- LeRobot SO-101-guide: https://huggingface.co/docs/lerobot/so101
- LeRobot `so_follower.py` och `config_so_follower.py` (motor-ID, PID, gripper-gränser): https://github.com/huggingface/lerobot/tree/main/src/lerobot/robots/so_follower
- LeRobot `motors_bus.py` (baud, configure_motors, Phase): https://github.com/huggingface/lerobot/blob/main/src/lerobot/motors/motors_bus.py
- LeRobot Feetech-registertabell (v0.4.0): https://github.com/huggingface/lerobot/blob/v0.4.0/src/lerobot/motors/feetech/tables.py
- LeRobot firmware-guide: https://huggingface.co/docs/lerobot/feetech
- Feetech SDK, felbitar: https://github.com/Adam-Software/Feetech-Servo-SDK/blob/master/scservo_sdk/scservo_def.py
- Seeed SO-101-wiki (Standard vs Pro, nätdelar, servomodeller): https://wiki.seeedstudio.com/lerobot_so100m_new/
- Waveshare Bus Servo Adapter (A): https://docs.waveshare.com/Bus_Servo_Adapter_A
- STS3215 7.4V återförsäljardata: https://www.robotshop.com/products/magnetic-encoding-servo-sts3215-74v-19kgcm och https://www.mantech.co.za/datasheets/products/sts3215-200620a-1.pdf
- STS3215-C018 12V: https://evelta.com/sts3215-c018-12v-30kg-cm-dual-shaft-ttl-serial-servo-metal-gears-magnetic-encoder/
- Tredjepartsspec (räckvidd, payload, vikt; overifierat): https://www.roboticscenter.ai/en/hardware/so-101/specs
- Issue om trasigt gripperservo av överlast: https://github.com/huggingface/lerobot/issues/2819
- Issue om felaktig nätdel (16V): https://github.com/huggingface/lerobot/issues/3394
