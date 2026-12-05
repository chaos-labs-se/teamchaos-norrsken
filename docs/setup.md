# Kom igång på en ny Linux-dator

Från noll till att armen kör demon, steg för steg. Allt här är kört och
kontrollerat 2026-12-04 på Linux (Ubuntu 24.04-bas, Python 3.12) med LeRobot
0.7.0 och vår SO-101-follower, utom där det står "inte testat".

Gäller Ubuntu 24.04 och Linux Mint 22 (samma bas). Läget och besluten står i
[status.md](status.md), referensen för armen i
[SO101-documentation/](SO101-documentation/README.md).

**När du är klar har du:** en venv med LeRobot, armen inkopplad, vår
kalibrering laddad, armen som öppnar gripdonet och kör demon, och ett
kameratest.

## 0. Säkerhet först

- **Nätadaptern ska vara 5 V.** Etiketten säger `OUTPUT: DC5V 6A`. Vår arm är
  standardkitet (servona mäter 5,4-5,5 V). 12 V förstör servona. Står det 12V
  på en modul är det modulens namn, läs alltid etiketten på adaptern.
- **Spänn fast basen** i bordet innan armen rör sig. I mittläget sticker
  underarmen ut, och en lös arm välter.
- **Momentet:** våra skript släpper inte momentet när de avslutas, för då
  faller armen. Den håller sitt läge tills du kör `harness/slapp.py` (håll i
  armen) eller drar ur strömmen.
- **Nödstopp:** Ctrl-C i skripten stoppar armen där den är. Det riktiga
  nödstoppet är att dra ur 5 V-adaptern, och då faller armen.

## 1. Paket och behörighet (en gång per dator)

```bash
python3 --version
```

Ska vara 3.12 eller nyare (LeRobot kräver det). Installera sedan:

```bash
sudo apt install git python3-venv ffmpeg
```

Gruppen `dialout` behövs för att öppna armens serieport:

```bash
groups | grep -w dialout || sudo usermod -aG dialout "$USER"
```

Gick du med i gruppen nu: logga ut och in igen (eller starta om) innan steg 4.

## 2. Hämta repot

```bash
cd ~
git clone git@github.com:lskld/teamchaos-norrsken.git
cd teamchaos-norrsken
```

Har du det redan: `git pull`.

## 3. Python-miljön

Ubuntu stoppar `pip install` i systemets Python (`externally-managed-environment`),
så allt ligger i en venv i repot. `.venv/` är gitignorerad.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
```

**`source .venv/bin/activate` behövs i varje ny terminal.** Annars blir det
`command not found` på `lerobot-...` och `atech`.

### Utan NVIDIA-grafikkort (de flesta laptops)

PyTorch från CPU-indexet först, annars laddas flera GB CUDA-bibliotek ner i
onödan:

```bash
pip install --index-url https://download.pytorch.org/whl/cpu torch torchvision
pip install 'lerobot[feetech,core_scripts]==0.7.0'
pip install --force-reinstall --no-deps --index-url https://download.pytorch.org/whl/cpu 'torchcodec>=0.3,<0.18'
```

Sista raden behövs: LeRobot drar in torchcodec från PyPI, som är ett
CUDA-bygge och inte går att ladda utan NVIDIA (`OSError: Could not load this
library: .../libtorchcodec_image.so`).

### Med NVIDIA-grafikkort

```bash
pip install 'lerobot[feetech,core_scripts]==0.7.0'
```

Kräver NVIDIA-drivrutin 580.65 eller nyare. Äldre: se CUDA-avsnittet i
[LeRobots installationsguide](https://huggingface.co/docs/lerobot/installation).

### Kinematik (för greppskriptet)

`harness/greppa.py` räknar ut ledvinklar med ikpy och armens URDF:

```bash
pip install ikpy
```

### Igenkänning (för `harness/se.py`)

CLIP, en liten bildmodell som körs lokalt. Första körningen laddar ner
modellen (cirka 600 MB), gör det på ett bra nät:

```bash
pip install open_clip_torch
```

### Kontroll

```bash
lerobot-info
pip check
```

Ska visa LeRobot 0.7.0, PyTorch och torchcodec, och `No broken requirements found`.

## 4. Koppla in armen

Armen styrs via **Waveshare Bus Servo Adapter (A)**, kortet som sitter på
armen. Atech-kortet används inte just nu (se steg 9).

1. **Byglarna** (gula) på Waveshare-kortet ska sitta på **B** (USB-läge).
2. **Servokabeln** från armen i ett av de två vita uttagen märkta `D V G` (de
   är parallella). Kontakten är kodad: svart till G, röd till V, vit till D.
   **Inte** i stifthuvudet `TX RX GND`, det är UART.
3. **5 V-adaptern** i det runda jacket. Att kortet säger "DC 9~12.6V" spelar
   ingen roll, vår arm ska ha 5 V.
4. **USB-C-kabel med data** från Waveshare-kortet direkt till laptopen (ingen
   hubb). Strömmen till servona räcker inte, utan datakabel syns armen inte.

Kontrollera:

```bash
ls -l /dev/serial/by-id/
```

Ska visa `usb-1a86_USB_Single_Serial_5B14031689-if00`. Namnet kommer från
kortets serienummer och är **samma på alla datorer**, så skripten hittar armen
utan inställningar. Syns inget: `lsusb` ska visa `QinHeng Electronics USB Single
Serial`, annars är det kabeln.

Snabbtest att alla sex servon svarar: läser lederna i grader. Armen blir stel
(momentet slås på) men rör sig inte:

```bash
python harness/forsta_rorelse.py --oppna 0
```

## 5. Kalibreringen

**Du behöver inte kalibrera.** Followerns kalibrering ligger i repot
(`calibration/robots/so_follower/chaos_follower.json`) och gränserna sitter
dessutom i servona. Skripten i `harness/` läser filen därifrån automatiskt.

För LeRobots egna kommandon (`lerobot-teleoperate`, `lerobot-record` med
flera) pekar du dem till repots kalibrering:

```bash
export HF_LEROBOT_CALIBRATION="$PWD/calibration"
```

Behöver armen kalibreras om (till exempel efter byte av servo): flytta undan
den gamla filen först, annars frågar kommandot om den ska återanvändas och
bara Enter behåller den gamla.

```bash
mv calibration/robots/so_follower/chaos_follower.json /tmp/
export HF_LEROBOT_CALIBRATION="$PWD/calibration"
lerobot-calibrate --robot.type=so101_follower --robot.port=/dev/serial/by-id/usb-1a86_USB_Single_Serial_5B14031689-if00 --robot.id=chaos_follower
```

Så går det till: ställ armen i mittläget (basen rakt fram, överarmen lodrätt,
underarmen vågrätt, handleden rak, gripdonet vågrätt), Enter, för varje led
**ända ut åt båda hållen** (särskilt shoulder_lift bakåt), Enter. Jämför med
modellen: varje led ska ha 190-220 graders omfång. Committa den nya filen.

## 6. Första rörelsen

Läser lederna i grader, öppnar gripdonet och stänger det igen:

```bash
python harness/forsta_rorelse.py
```

Förväntat: en rad `före:` med sex leder, `öppnar gripdonet ... nådde ...`,
`stänger ...`, `efter:`. Armen blir stel (momentet på) och bara gripdonet rör sig.

## 7. Demon

Armen vaknar, ser sig omkring, nickar, vinkar, klappar och somnar. Cirka 17 s,
nedräkning 5 s innan start, Ctrl-C stoppar.

```bash
python -u harness/demo_hej.py
python -u harness/demo_hej.py --fart 2     # dubbelt så snabbt, max 3
```

Släpp momentet efteråt om du vill föra armen för hand (håll i den):

```bash
python harness/slapp.py
```

## 8. Kameran

Vår USB-kamera (`USB2.0_CAM1`) har glapp: den kopplade in och ur sig 17 gånger
på 11 sekunder. Testa den, eller en annan kamera:

```bash
python harness/kameratest.py --lista
python harness/kameratest.py
python harness/kameratest.py --namn Logitech
```

Testet läser bilder i 20 s, säger om kameran håller och sparar en testbild i
`bilder/` (gitignorerad). Det läser bara kameran med rätt namn, aldrig
laptopens egen. Bildläsningen är **inte testad** med vår kamera, eftersom den
inte höll anslutningen.

Se live när kameran kommer och går medan du vrider på kabeln:

```bash
journalctl -k -f | grep --line-buffered -E 'USB2.0_CAM1|USB disconnect'
```

`lerobot-find-cameras opencv` fungerar också, men tar bilder med **alla**
kameror, även laptopens och rummets.

## 9. Greppa bollen med handledskameran (pågående)

Kameran sitter på handleden. Skriptet går till ett tittläge, letar efter
folibollen och närmar sig den 1 cm i taget med kameran som återkoppling.

```bash
python -u harness/greppa.py --titta
```

Titta på bilden i `bilder/greppa/` och ange bollens läge (x,y) från
kandidatlistan:

```bash
python -u harness/greppa.py --boll 330,250
```

Läget 2026-12-04: armen följer bollen ner till cirka 3 cm över bordet, sedan
avbryter släpspärren (shoulder_lift sjunker 8-10 grader under tyngden med de
mjuka servona). Greppet är inte testat hela vägen. Detaljer i skriptets
början och i commit-meddelandet.

## 10. Atech-kortet (parkerat)

Atech gav oss ett 10-portsmoderkort med en Robot Arm-modul. Inget servo svarade
genom det, inte ens i port 4. Allt vi provade och vad som behövs från Atech
står i [atech-hardvarutest.md](atech-hardvarutest.md). Vill du prova:

```bash
pip install atech
atech build firmware && atech upload firmware
python firmware/diagnostik/fraga.py arm_diag
```

Kör med venv:en aktiverad, annars hittar `atech build` inte PlatformIO.
Flytta tillbaka servokabeln och 5 V-adaptern till Waveshare-kortet efteråt.

## Var allt finns

| Sökväg | Vad |
|---|---|
| `harness/forsta_rorelse.py` | Ansluter med kalibreringen, läser leder, flyttar en led säkert. Funktionerna `anslut`, `leder`, `flytta` är grunden för harnessen |
| `harness/demo_hej.py` | Demon med tidsstyrda banor (`Bana.glid`) |
| `harness/slapp.py` | Släpper momentet |
| `harness/kameratest.py` | Kameratest |
| `harness/greppa.py`, `harness/boll.py` | Greppa folibollen med handledskameran: IK med ikpy, visuell styrning, bolldetektor |
| `calibration/` | Followerns kalibrering |
| `firmware/` | Atech-projektet och diagnosverktygen |
| `docs/status.md` | Läget, nästa steg, öppna frågor |

## Felsökning

| Symptom | Orsak och åtgärd |
|---|---|
| `externally-managed-environment` | Systemets Python. Använd venv:en (steg 3) |
| `lerobot-...: command not found`, `atech: command not found` | Venv:en är inte aktiverad: `source .venv/bin/activate` |
| `Could not load this library: ...libtorchcodec...` | CUDA-bygget av torchcodec, byt till CPU-bygget (steg 3) |
| Inget i `/dev/serial/by-id/` | Ingen datakabel, kabeln är en laddkabel, eller hubb. `lsusb` ska visa QinHeng |
| `Permission denied` på porten | Inte med i `dialout`, eller inte utloggad efter `usermod` (steg 1) |
| `lerobot-find-port` hittar inte armen | Kommandot startades innan kortet kopplades in. Behövs inte: använd `/dev/serial/by-id/...` |
| `Parsing error` från ett servo vid anslutning | Tillfällig störning på bussen. `anslut()` försöker själv tre gånger. Händer det ofta: kolla kablarna i kedjan, senast servo 3 (armbågen) |
| Kalibreringen frågar om den gamla filen | Flytta undan filen först (steg 5) |
| Armen når inte hela vägen i en led | Kalibreringens omfång för litet. Kalibrera om och för leden ända ut |
| Armen faller när skriptet avslutas | Momentet släpptes. Våra skript låter det vara kvar; `slapp.py` släpper det med flit |
| Armen rör sig långsamt | `max_relative_target` räknas från där servot är och bromsar. Demon använder tidsstyrda banor i stället |
| `atech build`: "PlatformIO CLI not found on PATH" | Venv:en är inte aktiverad |
| Kameran syns en sekund och försvinner | Glapp i kabel eller kontakt (steg 8) |
