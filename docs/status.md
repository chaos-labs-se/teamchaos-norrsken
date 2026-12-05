# Läget

Här synkar laget: vad som är beslutat, vad som är klart och vad som är
nästa steg. Uppdatera filen när något blir klart eller ändras.

**Senast uppdaterad:** 2026-12-05, 12:20.

## Läget dag 2 (2026-12-05, 12:20)

**Sorteraren fungerar en hel runda:** armen tittar med handledskameran,
känner igen föremålen, plockar metall och plast och släpper dem i lådan.
Folien och bubbelplasten är sorterade på egen hand. Story och plan i
[plan-dag2.md](plan-dag2.md).

Så körs det (venv aktiverad, i repots rot):

```bash
python -u harness/live.py --se          # egen flik: äger kameran, livebild på http://127.0.0.1:8090
python -u harness/sortera.py            # sorterar tills bordet är klart
python -u harness/demo_hej.py --varv 0  # rörelsedemon i loop, Ctrl-C stoppar
```

Nya delar i `harness/`:

| Fil | Vad |
|---|---|
| `se.py` | Hitta föremål mot en bild av tomt bord, klassa med CLIP lokalt (metall, plast, papper, elektronik). Skuggfilter, stora okända blir "okänt" |
| `live.py` | Livebild i webbläsaren, `--se` ritar ut igenkänningen. Skriver `bilder/live.jpg` som de andra skripten läser. Öppnar kameran igen om USB tappar |
| `lar_in.py` | Lär in ett läge för hand (momentet släpps, Enter sparar) till `harness/poser.json` |
| `kalibrera.py`, `kalibrering.json` | Pixel i tittläget till cm på bordet, från kryssen på papperet |
| `plocka.py` | Från tittläget: ovanför, ner, greppa, upp. `till_lage()` byter läge i två steg (se nedan) |
| `sortera.py` | Loopen: titta (tre bildrutor röstar), plocka närmaste metall/plast till lådan, skaka nej åt resten |
| `gest.py` | ja, nej, fundera, glad |
| `precision.py` | Mät spetsen mot kryss (parkerad) |

**Lärdomar:**

- **Handleden** går i överlastskydd (statusbit 32) när den ska vikas långt
  samtidigt som resten rör sig, och har fastnat runt 13-28°. `till_lage()`
  tar den därför för sig, men från lådan till tittläget fastnar den ändå.
  Lösning på gång: lär in lådan med gripdonet pekande nedåt.
- **Axeln** gick i överlastskydd med P = 32 i det utsträckta mittläget. Vi
  kör P = 16.
- **Gamla mål efter handflytt:** flyttas armen för hand med momentet av står
  servonas mål kvar, och armen rycker dit när momentet slås på.
  `anslut()` sätter nu målet till där armen står först.
- **Rättningen av gradförskjutningen** ligger i `greppa.py` (`Kinematik`)
  och fungerar i praktiken: första plocket träffade folien.
- **Bilden av tomt bord** ska tas när armen stått still i tittläget en stund,
  med lådan på plats och utan skuggor från folk.
- **Robotkameran** tappade en gång på 1,5 timme. Discord var inte orsaken.

**Nästa steg:** lär in ett viloläge `hem` som sorteraren avslutar i, lär in
lådan igen med gripdonet nedåt, kör sorteraren med mobilen (ska få ett nej),
filma.

## Beslut

- **Spår: Track 3 "Robots for Good" (Qualia), Alternativ A "Put an agent in
  control".** Preliminärt. Motivering och plan i
  [track3-alt-a.md](track3-alt-a.md).
- **Armen är SO-101.** Referensen är
  [SO101-documentation/](SO101-documentation/README.md).
- **Två vägar till armen**, se nedan. Atech-kortet är planen eftersom det ger
  nödstopp och offline-uppspelning i firmware. Waveshare och LeRobot är
  reserven och används för kalibrering.
- **Python i en venv i repot** (`.venv/`, gitignorerad), CPU-PyTorch på
  datorer utan NVIDIA. Se [setup.md](setup.md).

## Hårdvara vi har

| Vad | Status |
|---|---|
| SO-101 follower | **Standardkit, 5 V-arm.** Alla sex servon svarar via Waveshare (ID 1-6, 5,4-5,5 V). Kalibrerad, alla leder inom några grader från modellens omfång |
| SO-101, arm nummer två | Troligen leadern, inte bekräftad |
| Waveshare-styrkort | Fungerar. Behöver USB-C med data till laptopen |
| Atech 10-portsmoderkort | Fått av Atech på plats. Firmware byggd och flashad, **armen svarar inte än**, se [atech-hardvarutest.md](atech-hardvarutest.md) |
| Atech-moduler | Robot Arm V1.0, 12V DC Power V1.1, USB-C |
| Nätadapter | `DC5V 6A`, rätt för armen. **"12V" på strömmodulen är modulens namn, inte spänningen** |
| USB-kamera | "USB2.0_CAM1": **glapp**, kopplade in och ur sig 17 gånger på 11 s. Testas på en annan dator med `harness/kameratest.py` |
| Kamera ovanifrån | Inte ordnad än |

## Klart

- [x] Repot med uppdraget och analysen av Track 3 A
- [x] LeRobot 0.7.0 installerat och kontrollerat på en laptop (Linux, CPU)
- [x] Followern hittad, alla servon svarar, spänningen uppmätt till 5,4-5,5 V
- [x] Followern kalibrerad om 21:44 med fullt omfång (shoulder_lift ±102°), filen i
      [`calibration/`](../calibration/robots/so_follower/chaos_follower.json)
- [x] Första rörelsen från Python: [`harness/forsta_rorelse.py`](../harness/forsta_rorelse.py)
      läser lederna i grader och öppnar och stänger gripdonet
- [x] Första demon: [`harness/demo_hej.py`](../harness/demo_hej.py), armen vaknar,
      ser sig omkring, nickar, vinkar, klappar och somnar (kört 2026-12-04 kväll)
- [x] Demon snabbare med tidsstyrda banor: 17 s, `--fart` upp till 3
- [x] `harness/slapp.py` släpper momentet, `harness/kameratest.py` testar kameran
- [x] [setup.md](setup.md) är en komplett guide för en ny Linux-dator
- [x] Atechs SDK installerat, firmware byggd och flashad
      ([`firmware/`](../firmware/)), diagnosverktyg för servobussen

## Nästa steg

1. **Kör armen via Waveshare och LeRobot.** Atech-kortet svarar inte ens med
   modulen i port 4 (inget eko på bussen). Atech behöver titta på modulen med
   sin egen firmware. Se [atech-hardvarutest.md](atech-hardvarutest.md).
2. Spara namngivna poser (hem, överlämning, ovanför lådorna).
3. Kamera ovanifrån och kalibrering mellan kamera och bord med ArUco.
4. Skills `locate`, `pick`, `place` och agentloopen.
5. Nödstopp på Atech-kortet (knapp, eventuellt avståndssensor).
6. Välj story: "Räck mig medicinburken" eller sortering för återvinning.

## Öppna frågor

- Servo 3 (elbow_flex) gav "Parsing error" vid anslutning två gånger i rad.
  `anslut()` försöker nu igen, men kolla kabeln vid armbågen.
- Varför ger Robot Arm-modulen inget eko i port 4 (kontakt, vändning eller trasig modul)?
- Svarade armen med Atechs egen firmware (den vi skrev över)?
- Klarar Atechs strömmodul sex servon samtidigt på 5 V?
- Är den andra armen en leader?
- Fungerar USB-kameran på en annan dator, eller är kabeln trasig?
- Får vi montera en kamera ovanför bordet?
- Hur får vi tillgång till Qualia?

## Så synkar vi

- `git pull` innan du börjar och `git push` när du är klar med något.
- Kör `main` direkt så länge vi är få och jobbar i olika filer. Krockar vi
  går vi över till grenar.
- Ändrar du något i installationen eller hittar en fallgrop: skriv in den i
  [setup.md](setup.md), under Felsökning.
- Committa kalibreringsfilerna, men aldrig nycklar eller tokens (Nebius,
  Qualia med flera). De hör hemma i en `.env` som inte committas.
