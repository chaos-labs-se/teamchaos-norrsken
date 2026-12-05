# Läget

Här synkar laget: vad som är beslutat, vad som är klart och vad som är
nästa steg. Uppdatera filen när något blir klart eller ändras.

**Senast uppdaterad:** 2026-12-05, kväll. Fixathon är slut och inlämnat.

## Slutläget dag 2 (2026-12-05)

**Inlämnat:** Google Slides-presentationen och en demovideo från
handledskameran. I videon tar armen plasten, släpper den i lådan och skakar
nej åt mobilen, med statusrad på engelska. Videorna ligger lokalt i
`bilder/film/` (gitignorerad).

**Så körs det** (venv aktiverad, i repots rot):

```bash
python -u harness/live.py --se                  # egen flik: äger kameran, livebild på http://127.0.0.1:8090
python -u harness/ny_tomt.py                    # efter ändringar i bild: tittläget, tomt bord, kalibrering
python -u harness/sortera.py --torr             # titta och berätta planen, armen rör sig inte
python -u harness/sortera.py --plocka plast     # demon: plast till lådan, nej åt elektronik
python -u harness/ga_till.py titta --utan-enter # tillbaka till startläget, nollställer överlastskydd
```

**Uppställningen:** tittläget (`titta` i `poser.json`) ligger högt och är
också viloläget. Lådan står till höger om armen (`lada_metall`, gripdonet
nedåt). Papperet med fyra kryss ligger 4,8 cm längre fram än uppmätt; det
står i `harness/papper.json`, och `kalibrera.py --papper-flyttat` mäter en ny
flytt med den gamla kalibreringen.

Filer i `harness/`:

| Fil | Vad |
|---|---|
| `se.py` | Hitta föremål mot en bild av tomt bord, klassa med OpenCLIP lokalt. Rätar upp bilden mot kryssen, filtrerar skuggor (men inte skrynkligt som folie) |
| `live.py` | Livebild med igenkänningen, fast exponering, sorterarens status längst ner (engelska) |
| `sortera.py` | Loopen: titta, plocka (plast först), lådan, nej åt det som inte ska plockas. Spärrzon runt lådan, räckviddskoll, högst två försök per föremål |
| `plocka.py` | Grepp med uppmätt rättning (`KORR_CM`), lägesbyten i två steg, rättar in sig mot målet |
| `ga_till.py` | Kör armen till ett inlärt läge |
| `ny_tomt.py` | Ny bild av tomt bord och kalibrering i ett svep |
| `kalibrera.py` | Pixel till cm från papperets fyra kryss, med formkontroll så att fel kryss inte sparas |
| `lar_in.py` | Lär in ett läge för hand, med Enter eller `--vanta SEK` |

**Lärdomar dag 2:**

- **Siktet var 5 cm fel.** Modellen trodde att spetsen var 5 cm närmare och
  4 cm mer åt vänster än den var. Det syntes som att klon tog lådkanten och
  sköt folien framför sig. Uppmätt genom att föra spetsen till ett kryss för
  hand och jämföra med modellen (`KORR_CM` i `plocka.py`).
- **Gripdonets läge säger inget om mjuka saker:** bubbelplasten trycks ihop
  så att klon står på 1-2 fast den sitter där. Sorteraren går därför alltid
  till lådan, och nästa titt avgör om något ligger kvar.
- **5 V räcker inte långt ut:** armbågen går i överlastskydd när den lyfter
  mer än cirka 25-28 cm från basen. Lägg det som ska plockas närmare.
- **Bilden av tomt bord** måste tas om så fort något flyttas i bild, och
  armen måste stå exakt i tittläget (1,6° i axeln blev 12 pixlar).
- **Fast exponering:** automatiken mätte på det svarta bordet och brände ut
  papperet.
- **Handledskameran** tappar USB ofta medan armen rör sig, troligen kabeln.
  `live.py` kopplar upp igen själv.

**Om arbetet fortsätter:** grepp som verifieras med kameran, fler klasser och
lådor, 7,4 V till servona för längre räckvidd.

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
