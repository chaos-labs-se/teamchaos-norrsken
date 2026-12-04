# Atech-kortet: hårdvarutest 2026-12-04

Testprotokoll från första försöket att köra SO-101 via Atechs moderkort.
Teorin bakom (SDK, moduler, enheter, säkerhet) står i
[SO101-documentation/08-atech-moderkort.md](SO101-documentation/08-atech-moderkort.md).
Den här filen är det vi **faktiskt mätte**.

**Slutsats först:** Atechs officiella pinnkarta
(<https://atech.dev/docs/pins/10port-pinmap.webp>, under "Pin layout" på
<https://atech.dev/docs>) stämmer exakt med SDK:n (1.0.0a16, släppt
2026-12-04 och senaste på PyPI). Enligt den är **sidan med ESP32-chippet
baksidan, port 7-10**, och USB-C-modulen sitter i port 10. Armmodulen satt på
ESP32-sidan, alltså i port 7, 8 eller 9, medan **port 4, den enda UART-porten,
sitter på framsidan**. Nästa test: flytta Robot Arm-modulen till port 4 och
kör firmware i [`firmware/`](../firmware/) igen. Fram till dess körs armen via
Waveshare-kortet och LeRobot.

## Uppsättningen

| Del | Vad | Kontrollerat |
|---|---|---|
| Arm | SO-101 follower, standardkit | Alla sex servon svarade via Waveshare: ID 1-6, modell 777 (STS3215), **5,4-5,5 V** |
| Moderkort | Atech 10-portskort (USB-C som instickbar modul i port 10) | Syns som Espressif USB JTAG/serial (`303a:1001`) |
| Armmodul | Robot Arm V1.0 | Satt på ESP32-sidan, alltså baksidan (port 7-9), inte i port 4 |
| Strömmodul | "12V DC Power V1.1" | Namnet är modulens, inte spänningen: den släpper igenom adapterns spänning oreglerat |
| Nätadapter | `OUTPUT: DC5V 6A` (30 W), plus i mitten | Etiketten läst. Rätt för en 5 V-arm |

**Läxa:** "12V" på strömmodulen betyder inte 12 V. Läs alltid etiketten på
själva nätadaptern innan armen får ström.

## Vad vi körde

SDK:n i lagets venv (`pip install atech`, se [setup.md](setup.md)). Projektet
ligger i [`firmware/`](../firmware/).

- **Bygget** fungerade. Första `atech build` tog 49 s inklusive nedladdning av
  kompilatorn (betydligt snabbare än de 2,4 GB SDK:n varnar för).
- **Uppladdningen** fungerade, cirka 5 s över USB.
- Firmware som låg på kortet från början (flashad av Atech) svarade inte på
  SDK:ns `robot_arm_read`. Den är **överskriven** av våra tester.

## Resultat

| Test | Konfiguration | Resultat |
|---|---|---|
| `atech check` | 10port, port 4, `swap_lines` av | robot_arm NOT responding |
| `atech check` + `arm_diag` | 10port, port 4, `swap_lines` på | NO RESPONSE på alla sex |
| Samma, ström bekräftad (blå lysdiod på armmodulen) | 10port, port 4, båda lägena | NO RESPONSE på alla sex |
| `arm_diag` | 14port, port 3 och 4, båda lägena | NO RESPONSE på alla sex |
| **Bussskanning** ([`firmware/diagnostik/busscan`](../firmware/diagnostik/busscan/project.yaml)) | Ping till servo 1, 1 Mbit/s, på alla nio portarnas GPIO-par åt båda hållen | **Inte en enda byte tillbaka**, inte ens eko |
| **Pinnmätning** ([`firmware/diagnostik/pinprobe`](../firmware/diagnostik/pinprobe/project.yaml)) | 34 säkra GPIO med pull-down och pull-up | Bara GPIO 0 hög (kortets startpinne), GPIO 10 och 11 låga. **Ingen pinne hålls hög av en servobuss** |
| **Modulen flyttad till port 4**, ström i, blå lysdiod | 10port, port 4, `swap_lines` av och på | NO RESPONSE på alla sex |
| Bussskanning med modulen i port 4 | Alla portar, båda hållen | **Inget eko ens på port 4** (GPIO 44/43) |

Modulens drivrutin beskriver kopplingen: TX via 330 Ω till servolinjen, RX
direkt på samma linje. Med modulen på rätt pinnar ska kortet därför höra sitt
eget eko, oavsett servona. Att inget eko kommer på port 4 tyder på att
modulens datalinjer inte når GPIO 44/43: modulen sitter inte i ordentligt, är
vänd fel, eller är trasig. Det behöver Atech titta på med sin egen firmware.

En strömsatt servobuss ligger hög i vila. Att ingen av kortets GPIO ser det
betyder att armmodulens linjer inte går till någon pinne som SDK:ns
10-portsdefinition använder.

## Varför

Atechs pinnkarta och SDK:ns `10port` säger samma sak:

| Sida | Portar | Kännetecken |
|---|---|---|
| Framsidan | 1-6 | Inget ESP32-chip synligt. **Port 4 = UART** (D1 GPIO 44, D2 GPIO 43) |
| Baksidan | 7-10 | **ESP32-chippet sitter här.** Port 10 = USB-C-modulen (GPIO 19/20, chipets USB-linjer) |

Varje port har samma sexpoliga sockel: 1 = 12V-skenan, 2 = 5 V, 3 = 3,3 V,
4 = jord, 5 = D1 (linje A), 6 = D2 (linje B). Modulen sitter alltid med 12V
till vänster, så på port 4-8 löper stiften 6 till 1 sett ovanifrån.

På fotot satt Robot Arm-modulen bredvid ESP32-chippet och USB-C-modulen, alltså
på baksidan. Det förklarar att firmware för port 4 inte nådde armen.

**Ej förklarat:** bussskanningen testade även port 7-9 (GPIO 2/1, 35/36, 6/15)
som UART och fick inget eko där heller. Antingen satt modulen ändå inte på de
pinnarna, eller så har skannern en brist (pinnbyte med `Serial1.end()` och
`begin()` i Arduino-kärnan 2.0 är inte verifierat). Port 4 är den enda port som
Atech stöder för armen, så testa den först.

## Om det fortfarande inte svarar i port 4

Fråga Atech på plats:

1. Om armen svarade med deras egen firmware (den vi skrev över), i vilken port
   och med vilket instansnamn.
2. Om strömmodulen och skenan klarar sex servon samtidigt på 5 V.

## Diagnosverktygen

Alla tre skickar en åtgärd över USB och skriver ut kortets textsvar.
Firmware i `firmware/` har åtgärden `arm_diag`, som skriver larmflaggor,
temperatur, spänning och last per servo.

```bash
cd teamchaos-norrsken && source .venv/bin/activate
atech upload firmware/diagnostik/busscan
python firmware/diagnostik/fraga.py scan
```

| Projekt | Åtgärd | Visar |
|---|---|---|
| `firmware/` | `arm_diag` | Per servo: svarar eller inte, larm, temperatur, spänning, last |
| `firmware/diagnostik/busscan` | `scan` | Om servo 1 svarar på något GPIO-par, åt båda hållen |
| `firmware/diagnostik/pinprobe` | `probe` | Vilka GPIO som hålls höga eller låga utifrån |

`source .venv/bin/activate` behövs: `atech build` hittar annars inte
PlatformIO ("PlatformIO CLI not found on PATH").

## LeRobot-sidan samma kväll

- Followern är kalibrerad med id `chaos_follower`, filen ligger i
  [`calibration/`](../calibration/robots/so_follower/chaos_follower.json).
- Första kalibreringen gav **shoulder_lift bara -103° till +29°** (modellen:
  ±100°), eftersom överarmen inte fördes ända bakåt. Gränserna skrivs in i
  servonas EEPROM och gäller därför oavsett styrkort.
- **Omkalibrerad 21:44** via Waveshare: shoulder_lift ±102°, alla leder inom
  några grader från modellens omfång. Tips: flytta undan den gamla filen
  innan `lerobot-calibrate`, så kommer ingen fråga om att återanvända den.
- Waveshare-kortets stabila sökväg på laptopen där vi testade:
  `/dev/serial/by-id/usb-1a86_USB_Single_Serial_5B14031689-if00`.
