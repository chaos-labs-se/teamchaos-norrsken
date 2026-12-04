# teamchaos-norrsken

Team Chaos bidrag till Norrsken Fixathon, utmaningen **Physical AI**
(partners: NVIDIA, Nebius, Flox, Atech och Qualia).

**Preliminärt val:** Track 3 "Robots for Good" (Qualia), Alternativ A
"Put an agent in control". En kodagent tar kontroll över en robotarm genom en
harness vi bygger, och skapar återanvändbara skills för att hitta objekt och
styra armen.

Armen är en **SO-101**, och vi styr den med Hugging Faces
[LeRobot](https://github.com/huggingface/lerobot).

**Ny dator? Följ [docs/setup.md](docs/setup.md)** från början till slut:
installation, armen, kalibreringen, demon och kameratestet (Ubuntu och
Linux Mint).

**Tillbaka efter en paus? Läget står i [docs/status.md](docs/status.md).**

## Dokumenten

| Fil | Vad |
|---|---|
| [docs/status.md](docs/status.md) | **Läget:** beslut, hårdvara, vad som är klart, nästa steg, öppna frågor och hur vi synkar |
| [docs/atech-hardvarutest.md](docs/atech-hardvarutest.md) | Testprotokoll för Atech-moderkortet: vad vi mätte, varför armen inte svarade, diagnosverktygen |
| [docs/setup.md](docs/setup.md) | **Kom igång på en ny Linux-dator:** installation, koppla in armen, kalibreringen, första rörelsen, demon, kameratestet, felsökning |
| [harness/](harness/) | Vår kod för armen: `forsta_rorelse.py`, `demo_hej.py`, `slapp.py`, `kameratest.py` |
| [docs/track3-alt-a.md](docs/track3-alt-a.md) | Varför Track 3 A, vad SO-101 betyder för planen, riskerna, skiss på harnessen och ett förslag på tidsplan |
| [docs/uppdraget.md](docs/uppdraget.md) | Sammanfattning av utmaningen: alla tre spåren, vad som ska levereras, verktyg och resurser |
| [docs/SO101-documentation/](docs/SO101-documentation/README.md) | Referens för SO-101-armen: hårdvara, LeRobot, Python-API, simulering (med modellfiler), imitationsinlärning, agentstyrning, felsökning |

## Snabbstart

```bash
git clone git@github.com:lskld/teamchaos-norrsken.git
cd teamchaos-norrsken
python3 -m venv .venv
source .venv/bin/activate
```

Installera sedan enligt [docs/setup.md](docs/setup.md), steg 3. När armen är
inkopplad (steg 4):

```bash
python harness/forsta_rorelse.py
python -u harness/demo_hej.py
```

## Källor

- Utmaningens Notion-sida:
  <https://app.notion.com/p/norrskenfoundation/Physical-AI-4294b2eeb66380239cd2e9101cf2a8d6>
- Lagets lista över fria API:er, dataset och simulatorer för Physical AI:
  `free-apis-physicalai.md` i `lskld/team-chaos-knowledgebank`
