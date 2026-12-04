# Track 3, Alternativ A: agenten styr armen

Analys och förslag, 2026-12-04. Uppdaterad samma kväll när vi visste att
armen är en SO-101.

## Rekommendationen

Kör Track 3 A. Det mesta av jobbet är mjukvara och harness, där vi är starka,
och resultatet är lätt att visa på video. Största risken är inte koden utan
**tiden vid armen**, om vi delar den med andra lag.

## Armen: SO-101

SO-101 är den vanligaste öppna hobbyarmen, och Hugging Faces LeRobot är
byggt runt den. Det betyder för oss:

- **Arm-API:t finns redan.** `SO101Follower` i LeRobot sköter anslutning,
  läser lederna och tar emot ledpositioner i grader. Vi bygger bara lagren
  ovanpå. Installation och kodexempel: [setup.md](setup.md).
- **IK finns.** `RobotKinematics` med SO-101:ans URDF och
  `InverseKinematicsEEToJoints` gör om x, y, z till ledvinklar (extran
  `placo-dep`). Exempel i LeRobots `examples/so100_to_so100_EE/`.
- **En säkerhetsgräns är inbyggd.** `max_relative_target` begränsar hur
  långt varje kommando får flytta en led.
- **Leadern lär in poser.** För leadern till "hem", "ovanför låda A" och
  "överlämning", läs av ledvärdena och spara dem. Då behövs IK bara för
  själva greppet, och det är reservplanen om IK krånglar.
- **Begränsningar:** hobbyservon, så räkna med glapp och lätta objekt, inte
  millimeterprecision. Fem leder plus gripdon, så grepp ovanifrån är
  enklast.
- **Ärligt om B:** med SO-101 och en leader är B LeRobots standardväg till
  ACT. Därför lär många lag köra B efter tutorialen, och A sticker ut mer.

## Varför A och inte B

| | A: agent i kontroll | B: lära från demonstrationer |
|---|---|---|
| Huvudarbete | Harness, skills, kalibrering | Spela in demos, rensa i Qualia, träna ACT eller π0.5 |
| Armtid som behövs | Måttlig, mest för test och video | Mycket, varje demo spelas in på armen |
| GPU-träning | Ingen | Timmar, och kan misslyckas sent |
| Förutsägbarhet | Hög, vi styr varje steg | Låg, modellen generaliserar eller inte |
| Bonus | Offline-harness: följer nästan gratis av designen | Visa förbättring med renare data |
| Sponsorns produkt | Indirekt (se nedan) | Direkt, Qualia är kärnan |

B passar Qualias produkt bättre, men det är svårt att rädda på 24 timmar om
träningen inte konvergerar. A kan vi bygga stegvis och ha något som fungerar
tidigt.

## Riskerna

1. **Armtiden.** Har vi armarna för oss själva försvinner risken. Delar vi
   dem: ta reda på bokningen direkt och bygg mot en mock av `SO101Follower`
   eller en simulering (URDF i MuJoCo eller Isaac Sim) medan vi väntar, så
   att armtiden bara går till test och filmning.
2. **Kalibrering kamera till arm.** Att översätta en pixel i kamerabilden till
   en koordinat armen kan nå är det svåraste tekniska steget. Enklast: fast
   kamera ovanifrån, fyra ArUco-markörer på bordet och en homografi från bild
   till bordsplan. Då blir problemet tvådimensionellt plus en fast höjd.
3. **Greppen.** Gripdon och objekt avgör mer än koden. Välj objekt som är
   lätta att greppa och lätta att se: färgade klossar, en medicinburk, en
   kopp med handtag.
4. **Säkerhet.** En agent som styr en fysisk arm är ett säkerhetsproblem i sig.
   Harnessen ska därför sätta gränserna, inte agenten (se nedan). Det är
   dessutom en bra poäng att visa juryn.

## Skiss på harnessen

```
kamera ovanifrån
   │
   ▼
locate(objekt) ──── OpenCV (färg, ArUco), VLM som reserv för fri text
   │  pixel
   ▼
kalibrering ─────── homografi pixel -> bordskoordinat i mm
   │  (x, y)
   ▼
säkerhetslager ──── arbetsyta, maxfart, förbjudna zoner, nödstopp
   │
   ▼
arm-API ─────────── move_to(x, y, z), gripper(open/close), home()
   │                IK i LeRobot (RobotKinematics) eller sparade poser
   ▼
SO101Follower ───── LeRobot, ledpositioner i grader, max_relative_target
```

**Skills ovanpå:** `locate`, `pick`, `place`, `hand_over`. Varje skill är en
vanlig Python-funktion i `skills/`, med docstring och test mot mocken.

**Agentens roll:** kodagenten använder skillsen via ett CLI (eller en
MCP-server), ser kamerabilden, och skriver eller förbättrar skills när en
uppgift misslyckas. Agenten skickar aldrig råa ledvinklar; allt går genom
säkerhetslagret.

**Offline-bonusen:** en `runner` som kör en sparad plan (en lista skills i
JSON eller YAML) utan agent. Det agenten lärt sig finns kvar som kod, så
harnessen fungerar utan uppkoppling.

**Logga varje körning:** bild före, vald skill, koordinater, utfall. Det ger
oss tillförlitlighetssiffror till videon ("8 av 10 lyckade grepp") och ett
sätt att knyta in Qualia, om deras plattform kan ta emot våra körningar.

## Storyn

- **Förstahandsval: "Räck mig medicinburken".** Någon med nedsatt rörlighet ber
  om ett föremål med röst eller text, agenten hittar det och räcker fram det.
  Starkt på video och träffar arrangörens exempel om tillgänglighet.
- **Reserv: sortering för återvinning.** Armen sorterar småobjekt (batterier,
  skruvar, kapsyler) i rätt låda. Lättare att få stabilt, mindre
  känslomässigt.

Samma harness bär båda, så valet kan vänta tills vi sett armen.

## Frågor att ställa på plats

Besvarat: armen är SO-101, styrs med LeRobot via USB direkt till vår dator,
och URDF finns. De öppna frågorna står i [status.md](status.md).

- Ingår en kamera, och får vi montera vår egen ovanför bordet?
- Har vi armarna för oss själva, eller bokar man armtid?
- Hur får vi tillgång till Qualia, och kan den ta emot loggar från
  agentstyrda körningar och inte bara demonstrationer?

## Förslag på tidsplan (24 timmar)

| Timmar | Mål |
|---|---|
| 0-2 | Svar på frågorna ovan, boka armtid, sätt upp mock eller simulering |
| 2-8 | Arm-API, kamera, kalibrering med ArUco, säkerhetslager |
| 8-14 | Skills `locate`, `pick`, `place`, agentloopen |
| 14-18 | Offline-runnern, storyn end-to-end, loggning |
| 18-22 | Mät tillförlitligheten, filma videon |
| 22-24 | Buffert och inlämning |

Prioritera en liten lösning som fungerar trovärdigt framför en ambitiös som
inte blir klar.
