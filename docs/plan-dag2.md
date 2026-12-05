# Plan för dag 2

Förslag 2026-12-05 morgon. Storyn är ett beslut för hela laget, resten kan
börja direkt.

## Målet: sorteraren med personlighet

Armen ser föremålen på bordet och känner igen dem. Metall och plast: den
nickar och lägger föremålet i rätt låda. Bananskal: den skakar på "huvudet"
och låter det ligga. Det träffar arrangörens exempel om sortering för
återvinning, och gesterna gör videon minnesvärd.

**Track 3 A i det här:** kodagenten byggde färdigheterna (`se`, `gest`,
`plocka`, `slapp_i`) som vanlig Python i `harness/`. När armen sorterar
körs bara den koden, utan språkmodell och utan nät. Det är offline-bonusen,
och det är därför armen är snabb.

## Hur det hänger ihop

```
armen i tittläget, handledskameran ner mot bordet
   │  bild
   ▼
se.hitta ────────── föremål = det som skiljer sig från bilden av tomt bord
   │  pixel
   ▼
kalibrering ─────── fyra punkter på bordet -> pixel till bordskoordinat (cm)
   │
se.klassa ───────── CLIP lokalt: "metall", "plast", "bananskal" (~0,1 s)
   │
gest ────────────── nicka (ja) eller skaka (nej), tidsstyrda banor
   │
plocka, slapp_i ─── IK med rättad gradförskjutning, sedan till lådan
```

**Tittläget:** armen ställer sig högt med handledskameran ner mot bordet,
samma läge varje gång. Då pekar varje pixel ut en punkt på bordet, och fyra
utmätta punkter räcker för att räkna om pixel till centimeter. Det löser
avståndet som greppet missade med 6-8 cm: handledskameran ser bara riktning
när armen rör sig, men i ett fast läge ovanför ett plant bord blir
riktningen en punkt.

**Reserv för sista centimetrarna:** den visuella styrningen i
`harness/greppa.py`, när gradförskjutningen är rättad.

**Varför CLIP:** en liten bildmodell som klassar en bildruta mot textetiketter
utan träning, körs på laptopens processor, inget nät. Fungerar den dåligt på
våra föremål är reserven färg (gult = banan, blank = folie).

## Förberett utan armen

| Vad | Läge |
|---|---|
| `harness/se.py`: hitta föremål mot tomt bord och klassa dem med CLIP | Skrivet, provkört på påhittade bilder |
| `harness/gest.py`: ja (nicka), nej (skaka), fundera, glad | Skrivet, provkört mot en låtsasarm |
| Gradförskjutningen i greppets kinematik och P = 32 som val i `anslut()` | Kvar, redo att mätas på armen |

Föremål att sortera: aluminiumfolie (bollen), en liten plastsak (kork,
lock) och ett bananskal. Allt måste vara smalare än gripdonets öppning.

## Vid armen

| # | Vad | Tid |
|---|---|---|
| 1 | Robotkameran håller: `python harness/kameratest.py`. Annars kör kameran och armen på laptopen där den fungerar | 5 min |
| 2 | Gesterna på armen: `python -u harness/gest.py alla` | 10 min |
| 3 | **Precision:** spetsen till fem utmätta punkter på bordet, mät felet med linjal före och efter rättningen och P = 32. Mål under 1,5 cm | 30 min |
| 4 | **Tittläget:** välj läget, spara bilden av tomt bord (`se.py --tomt`), kalibrera fyra punkter, kontrollera att pixel blir rätt centimeter | 30 min |
| 5 | Igenkänningen i tittläget med de riktiga föremålen (`se.py`), justera etiketterna | 15 min |
| 6 | `plocka(x, y)` och `slapp_i(lada)` | 1 h |
| 7 | Hela loopen `harness/sortera.py`, mät hur många av 10 som lyckas | 1 h |
| 8 | Filma: helheten, en nick, en skakning, kodagenten som skriver en färdighet | 30 min |

Prioritera så att det alltid finns något att visa: gesterna och
igenkänningen fungerar även om greppet inte blir stabilt. Då blir videon
"armen känner igen och reagerar", och plocka är en bonus.

## Beslut för laget

- **Storyn:** sortering med personlighet (förslaget) eller "räck mig
  medicinburken" från [track3-alt-a.md](track3-alt-a.md).
- **Vem gör vad:** igenkänning och loop, greppet och precisionen, video och
  berättelse. Tre spår som kan gå parallellt.
- **Sluttid:** när ska videon och inlämningen vara klara?
