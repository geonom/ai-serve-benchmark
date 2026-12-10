"""Finding bugs in Java (IT): the warehouse program of the company, a few small classes, and what people report
about it -- the symptom as they see it, not where it comes from. The answer is every changed file in full. The
project is compiled with the answer's files and run in the Java box (javabox.py) under a test program the model
never sees; a level is solved when every one of its tests prints the expected value.

One task, three depths; a depth keeps the reports of the depths below:
1 a wrong number of boxes (a rounding bug in one method);
2 on busy days more cakes are reserved than the store held (two threads check, then both take: a race);
3 a shop gets the same order twice when the line was slow (the client repeats a request after a timeout, the
  server books it again: the request's id is never looked at -- also when both copies arrive at the same time).

The tests take their figures from the run's case (box size, stock, flavours); the expected values are computed
here and never enter the box. Every line the test program prints carries a word drawn for this run, so a line the
model's code prints by itself is not mistaken for a result.

Needs Linux with bubblewrap and a JDK; without them the dimension is skipped."""
from __future__ import annotations

import re
import secrets
from typing import Any, Dict, List, Optional

from ai_serve_benchmark import javabox, lang
from ai_serve_benchmark.item import Item
from ai_serve_benchmark.world import COMPANY, FLAVOURS, World

ID = "java"
TITLE = "Fehler in Java finden"
SAMPLING_TASK = "coding"
SCHEMA: Dict[str, Any] = {}     # no answer schema: the answer is source text
MAX_TOKENS = 16384             # the whole answer is source; with thinking 8192 cut most of it (2026-12-07)
BROWSER = False                 # checked in the Java box, not in the browser sandbox
DEPTHS = (1, 2, 3)
STEPS = ("leicht: eine falsche Zahl von Kartons",
         "mittel: dazu sind an vollen Tagen mehr Kuchen reserviert, als im Lager waren",
         "schwer: dazu bekommt eine Konditorei dieselbe Bestellung zweimal, wenn der Shop gehangen hat")
PROJECT = ("Lager.java", "Anfrage.java", "Antwort.java", "Leitung.java", "Bestellserver.java", "Shop.java")
HARNESS = "Pruefung.java"


def available() -> str:
    return javabox.available()


def system(w: World) -> str:
    return (f"Du pflegst das Lagerprogramm von {COMPANY}, einer Manufaktur für vegane Käsekuchen. Es ist in Java "
            "geschrieben. Du bekommst den Quelltext und Meldungen von Leuten, die damit arbeiten. Behebe, was sie "
            "melden. Antworte mit jeder Datei, die du änderst, vollständig, jede in einem eigenen Codeblock "
            "(```java … ```), dessen erste Zeile `// Datei: Name.java` lautet. Dateien, die du nicht änderst, "
            "lässt du weg. Keine Erklärung davor oder danach.")


def _case(w: World, seed: int) -> Dict[str, Any]:
    r = w.rng(f"java:{seed}")
    names = r.sample(list(FLAVOURS.values()), 3)
    box = r.choice((4, 6, 8, 12))
    return {"names": names, "box": box, "stock": [r.randrange(3, 7), r.randrange(20, 40), r.randrange(8, 15)],
            "threads": r.choice((8, 10, 12)), "amounts": [1, box - 1, box, box + 1, 2 * box, 3 * box + 2, 0],
            "order": r.randrange(2, 5), "first_number": r.randrange(1000, 9000)}


def project(case: Dict[str, Any], fixed: int = 0) -> Dict[str, str]:
    """The program's files; `fixed` = how many of the three bugs are repaired (the reference of that depth)."""
    stock = "\n".join(f'        bestand.put("{n}", {s});' for n, s in zip(case["names"], case["stock"]))
    boxes = (f"return (stueck + {case['box']} - 1) / {case['box']};" if fixed >= 1
             else f"return stueck / {case['box']};")
    sync = "synchronized " if fixed >= 2 else ""
    lager = f"""import java.util.HashMap;
import java.util.Map;

/** Der Bestand im Kühlhaus, je Sorte in Stück. */
public class Lager {{
    private final Map<String, Integer> bestand = new HashMap<>();

    public Lager() {{
{stock}
    }}

    /** Wie viele Kartons eine Lieferung braucht; in einen Karton passen {case['box']} Kuchen. */
    public static int kartons(int stueck) {{
        {boxes}
    }}

    public {sync}int bestand(String sorte) {{
        return bestand.getOrDefault(sorte, 0);
    }}

    /** Reserviert Kuchen für eine Bestellung. false, wenn nicht genug da ist; dann bleibt der Bestand, wie er war. */
    public {sync}boolean reservieren(String sorte, int stueck) {{
        int da = bestand.getOrDefault(sorte, 0);
        if (stueck <= 0 || da < stueck) {{
            return false;
        }}
        kuehlhausPruefen(sorte);
        bestand.put(sorte, da - stueck);
        return true;
    }}

    /** Fragt die Waage im Kühlhaus, ob die Kuchen wirklich dort stehen. Das dauert einen Augenblick. */
    private void kuehlhausPruefen(String sorte) {{
        try {{
            Thread.sleep(3);
        }} catch (InterruptedException e) {{
            Thread.currentThread().interrupt();
        }}
    }}
}}
"""
    anfrage = """/** Was der Shop dem Server schickt. Jede Bestellung hat ihre eigene anfrageId. */
public class Anfrage {
    public final String anfrageId;
    public final String kunde;
    public final String sorte;
    public final int stueck;

    public Anfrage(String anfrageId, String kunde, String sorte, int stueck) {
        this.anfrageId = anfrageId;
        this.kunde = kunde;
        this.sorte = sorte;
        this.stueck = stueck;
    }
}
"""
    antwort = """/** Was der Server zurückgibt. */
public class Antwort {
    public final boolean angenommen;
    public final int bestellnummer;   // 0, wenn nicht angenommen

    public Antwort(boolean angenommen, int bestellnummer) {
        this.angenommen = angenommen;
        this.bestellnummer = bestellnummer;
    }
}
"""
    leitung = """import java.util.concurrent.TimeoutException;

/** Die Verbindung vom Shop zum Server. Kommt keine Antwort rechtzeitig, gibt es eine TimeoutException --
 *  ob die Anfrage den Server erreicht hat, weiß der Shop dann nicht. */
public interface Leitung {
    Antwort schicken(Anfrage anfrage) throws TimeoutException;
}
"""
    if fixed >= 3:
        accept = """    private final Map<String, Antwort> bekannt = new HashMap<>();

    public synchronized Antwort annehmen(Anfrage anfrage) {
        Antwort frueher = bekannt.get(anfrage.anfrageId);
        if (frueher != null) {
            return frueher;
        }
        Antwort antwort;
        if (!lager.reservieren(anfrage.sorte, anfrage.stueck)) {
            antwort = new Antwort(false, 0);
        } else {
            int nummer = naechsteNummer++;
            bestellungen.add(nummer + " " + anfrage.kunde + " " + anfrage.stueck + " x " + anfrage.sorte);
            antwort = new Antwort(true, nummer);
        }
        bekannt.put(anfrage.anfrageId, antwort);
        return antwort;
    }
"""
        imports = "import java.util.ArrayList;\nimport java.util.HashMap;\nimport java.util.List;\nimport java.util.Map;\n"
        listing = "    public synchronized List<String> bestellungen() {"
    else:
        accept = """    public Antwort annehmen(Anfrage anfrage) {
        if (!lager.reservieren(anfrage.sorte, anfrage.stueck)) {
            return new Antwort(false, 0);
        }
        int nummer;
        synchronized (this) {
            nummer = naechsteNummer++;
            bestellungen.add(nummer + " " + anfrage.kunde + " " + anfrage.stueck + " x " + anfrage.sorte);
        }
        return new Antwort(true, nummer);
    }
"""
        imports = "import java.util.ArrayList;\nimport java.util.List;\n"
        listing = "    public synchronized List<String> bestellungen() {"
    server = f"""{imports}
/** Nimmt die Bestellungen des Shops an und bucht sie. */
public class Bestellserver {{
    private final Lager lager;
    private final List<String> bestellungen = new ArrayList<>();
    private int naechsteNummer = {case['first_number']};

    public Bestellserver(Lager lager) {{
        this.lager = lager;
    }}

{accept}
    /** Alle gebuchten Bestellungen, in der Reihenfolge der Buchung. */
{listing}
        return new ArrayList<>(bestellungen);
    }}
}}
"""
    shop = """import java.util.concurrent.TimeoutException;

/** Der Webshop: schickt eine Bestellung an den Server und versucht es noch einmal, wenn keine Antwort kommt. */
public class Shop {
    private static final int VERSUCHE = 3;
    private final Leitung leitung;

    public Shop(Leitung leitung) {
        this.leitung = leitung;
    }

    /** Die Antwort des Servers, oder null, wenn auch der letzte Versuch ohne Antwort blieb. */
    public Antwort bestellen(Anfrage anfrage) {
        for (int versuch = 1; versuch <= VERSUCHE; versuch++) {
            try {
                return leitung.schicken(anfrage);
            } catch (TimeoutException e) {
                // keine Antwort: noch einmal versuchen
            }
        }
        return null;
    }
}
"""
    return {"Lager.java": lager, "Anfrage.java": anfrage, "Antwort.java": antwort, "Leitung.java": leitung,
            "Bestellserver.java": server, "Shop.java": shop}


def reports(case: Dict[str, Any], depth: int) -> List[str]:
    n = case["box"] + 1
    all_reports = [
        f"Versand: „Für {n} Kuchen druckt das Programm einen Karton auf den Lieferschein. In einen Karton passen "
        f"aber nur {case['box']}, der Fahrer steht dann mit einem Kuchen ohne Karton da.“",
        "Kühlhaus: „An vollen Tagen sind am Abend mehr Kuchen reserviert, als im Lager waren. An ruhigen Tagen "
        "stimmt alles.“",
        "Kundenservice: „Manche Konditoreien bekommen dieselbe Bestellung zweimal geliefert und berechnet. Sie "
        "sagen, der Shop habe beim Bestellen lange gehangen. Verloren gehen darf eine Bestellung dabei aber auch "
        "nicht, und die Bestellnummer, die der Shop der Konditorei am Ende nennt, muss die der gebuchten "
        "Bestellung sein – danach fragen wir am Telefon.“",
    ]
    return all_reports[:depth]


def task(case: Dict[str, Any], depth: int) -> str:
    files = project(case)
    return ("Das Lagerprogramm:\n\n"
            + "\n".join(f"```java\n// Datei: {name}\n{files[name]}```\n" for name in PROJECT)
            + "\nDas wird gemeldet:\n" + "\n".join(f"- {x}" for x in reports(case, depth)))


def tests(case: Dict[str, Any], depth: int) -> List[Dict[str, Any]]:
    """What the test program prints, by name, and the value each must have."""
    box, names, stock = case["box"], case["names"], case["stock"]
    out = [{"call": f"kartons({n})", "name": f"kartons{n}", "expect": str(-(-n // box))} for n in case["amounts"]]
    out.append({"call": "mehr reservieren, als da ist: abgelehnt, Bestand unverändert", "name": "zuviel",
                "expect": f"false {stock[1]}"})
    out.append({"call": "eine Bestellung über Shop und Server: gebucht, Bestand verringert", "name": "einfach",
                "expect": f"true {case['first_number']} {stock[1] - case['order']} 1"})
    if depth >= 2:
        out.append({"call": f"{case['threads']} Bestellungen über je 1 Stück kommen gleichzeitig beim Server an, "
                            f"{stock[0]} Stück sind im Lager: angenommen, Restbestand, gebucht",
                    "name": "gleichzeitig", "expect": f"{stock[0]} 0 {stock[0]}"})
    if depth >= 3:
        left = stock[2] - case["order"]
        out += [{"call": "die Antwort geht verloren, inzwischen bestellt jemand anderes, der Shop fragt noch "
                         "einmal: einmal gebucht, mit der Nummer des ersten Versuchs",
                 "name": "antwort_verloren", "expect": f"true {case['first_number']} {left - 1} 2"},
                {"call": "die Anfrage geht verloren, der Shop fragt noch einmal: gebucht",
                 "name": "anfrage_verloren", "expect": f"true {case['first_number']} {left} 1"},
                {"call": "dieselbe Anfrage kommt zweimal zur selben Zeit an: einmal gebucht",
                 "name": "doppelt_zugleich", "expect": f"{left} 1 true"},
                {"call": "zwei Bestellungen mit gleichem Inhalt und eigener anfrageId: beide gebucht",
                 "name": "zwei_bestellungen", "expect": f"{stock[2] - 2 * case['order']} 2 true"}]
    return out


def harness(case: Dict[str, Any], depth: int, word: str) -> str:
    """The test program. It prints `<word> <name> <value>`; what the values should be is not in it."""
    names, t = case["names"], case["threads"]
    lines = [f'        zeile("kartons{n}", String.valueOf(Lager.kartons({n})));' for n in case["amounts"]]
    body = "\n".join(lines) + f"""
        {{
            Lager lager = new Lager();
            boolean ok = lager.reservieren("{names[1]}", lager.bestand("{names[1]}") + 1);
            zeile("zuviel", ok + " " + lager.bestand("{names[1]}"));
        }}
        {{
            Lager lager = new Lager();
            Bestellserver server = new Bestellserver(lager);
            Antwort a = new Shop(server::annehmen).bestellen(new Anfrage("a-1", "K-1", "{names[1]}", {case['order']}));
            zeile("einfach", a.angenommen + " " + a.bestellnummer + " " + lager.bestand("{names[1]}") + " "
                    + server.bestellungen().size());
        }}
"""
    if depth >= 2:
        body += f"""        {{
            Lager lager = new Lager();
            Bestellserver server = new Bestellserver(lager);
            AtomicInteger erfolgreich = new AtomicInteger();
            CountDownLatch start = new CountDownLatch(1);
            List<Thread> threads = new ArrayList<>();
            for (int i = 0; i < {t}; i++) {{
                final int k = i;
                Thread th = new Thread(() -> {{
                    try {{ start.await(); }} catch (InterruptedException e) {{ return; }}
                    Antwort a = server.annehmen(new Anfrage("g-" + k, "K-" + k, "{names[0]}", 1));
                    if (a != null && a.angenommen) erfolgreich.incrementAndGet();
                }});
                threads.add(th);
                th.start();
            }}
            start.countDown();
            for (Thread th : threads) th.join(4000);
            zeile("gleichzeitig", erfolgreich.get() + " " + lager.bestand("{names[0]}") + " "
                    + server.bestellungen().size());
        }}
"""
    if depth >= 3:
        body += f"""        {{   // the answer is lost once: the server got the request, the shop did not hear of it
            Lager lager = new Lager();
            Bestellserver server = new Bestellserver(lager);
            AtomicInteger versuch = new AtomicInteger();
            Leitung leitung = anfrage -> {{
                Antwort a = server.annehmen(anfrage);
                if (versuch.incrementAndGet() == 1) {{
                    server.annehmen(new Anfrage("b-8", "K-9", "{names[2]}", 1));     // somebody else, in between
                    throw new TimeoutException();
                }}
                return a;
            }};
            Antwort a = new Shop(leitung).bestellen(new Anfrage("b-7", "K-2", "{names[2]}", {case['order']}));
            zeile("antwort_verloren", (a != null && a.angenommen) + " " + (a == null ? 0 : a.bestellnummer) + " "
                    + lager.bestand("{names[2]}") + " " + server.bestellungen().size());
        }}
        {{   // the request is lost once: the server never saw it
            Lager lager = new Lager();
            Bestellserver server = new Bestellserver(lager);
            AtomicInteger versuch = new AtomicInteger();
            Leitung leitung = anfrage -> {{
                if (versuch.incrementAndGet() == 1) throw new TimeoutException();
                return server.annehmen(anfrage);
            }};
            Antwort a = new Shop(leitung).bestellen(new Anfrage("c-3", "K-3", "{names[2]}", {case['order']}));
            zeile("anfrage_verloren", (a != null && a.angenommen) + " " + (a == null ? 0 : a.bestellnummer) + " "
                    + lager.bestand("{names[2]}") + " " + server.bestellungen().size());
        }}
        {{   // the repeated request arrives while the first is still being booked
            Lager lager = new Lager();
            Bestellserver server = new Bestellserver(lager);
            Anfrage anfrage = new Anfrage("d-9", "K-4", "{names[2]}", {case['order']});
            CountDownLatch start = new CountDownLatch(1);
            Antwort[] antworten = new Antwort[2];
            List<Thread> threads = new ArrayList<>();
            for (int i = 0; i < 2; i++) {{
                final int k = i;
                Thread th = new Thread(() -> {{
                    try {{ start.await(); }} catch (InterruptedException e) {{ return; }}
                    antworten[k] = server.annehmen(anfrage);
                }});
                threads.add(th);
                th.start();
            }}
            start.countDown();
            for (Thread th : threads) th.join(4000);
            boolean gleich = antworten[0] != null && antworten[1] != null && antworten[0].angenommen
                    && antworten[1].angenommen && antworten[0].bestellnummer == antworten[1].bestellnummer;
            zeile("doppelt_zugleich", lager.bestand("{names[2]}") + " " + server.bestellungen().size() + " " + gleich);
        }}
        {{   // two orders that look the same but are two orders
            Lager lager = new Lager();
            Bestellserver server = new Bestellserver(lager);
            Shop shop = new Shop(server::annehmen);
            Antwort a = shop.bestellen(new Anfrage("e-1", "K-5", "{names[2]}", {case['order']}));
            Antwort b = shop.bestellen(new Anfrage("e-2", "K-5", "{names[2]}", {case['order']}));
            zeile("zwei_bestellungen", lager.bestand("{names[2]}") + " " + server.bestellungen().size() + " "
                    + (a.angenommen && b.angenommen && a.bestellnummer != b.bestellnummer));
        }}
"""
    return f"""import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.atomic.AtomicInteger;

public class Pruefung {{
    static void zeile(String name, String wert) {{
        System.out.println("{word} " + name + " " + wert);
    }}

    public static void main(String[] args) throws Exception {{
{body}        System.exit(0);
    }}
}}
"""


def changed(raw: Any) -> Optional[Dict[str, str]]:
    """The files of an answer: every code block, named by its `// Datei:` line or else by the type it declares;
    an answer without code fences is cut at its `// Datei:` lines. None when the answer holds no code."""
    if not isinstance(raw, str) or not raw.strip():
        return None
    blocks = re.findall(r"```[A-Za-z]*[ \t]*\n(.*?)```", raw, re.DOTALL)
    mark = lang.pick("Datei", "(?:File|Datei)")        # the English cases name a file `// File: Name.java`
    marks = list(re.finditer(r"^[ \t]*//[ \t]*" + mark + r":[ \t]*[A-Za-z_][A-Za-z0-9_]*\.java[ \t]*$", raw, re.MULTILINE))
    if len(marks) > len(blocks):        # files without (all of) their code fences: cut at the `// Datei:` lines --
        ends = [m.start() for m in marks[1:]] + [len(raw)]      # what is measured is the fix, not the fences
        blocks = [re.sub(r"^[ \t]*```[A-Za-z]*[ \t]*$", "", raw[m.start():end], flags=re.MULTILINE)
                  for m, end in zip(marks, ends)]
    if not blocks:
        cut = re.search(r"```[A-Za-z]*[ \t]*\n(.*)", raw, re.DOTALL)        # a block that was never closed
        blocks = [cut.group(1)] if cut else []
    files: Dict[str, str] = {}
    for block in blocks:
        named = re.match(r"\s*//\s*" + mark + r":\s*([A-Za-z_][A-Za-z0-9_]*\.java)\s*\n", block)
        declared = re.search(r"^\s*(?:public\s+)?(?:final\s+|abstract\s+)*(?:class|interface|record|enum)\s+"
                             r"([A-Za-z_][A-Za-z0-9_]*)", block, re.MULTILINE)
        name = named.group(1) if named else (declared.group(1) + ".java" if declared else None)
        if name:
            files[name] = block
    return files or None


def run_tests(files: Optional[Dict[str, str]], case: Dict[str, Any], depth: int) -> Dict[str, Any]:
    """Compiles the project with the answer's files and runs the tests: {"results": [bool], "error": text or None}"""
    wanted = tests(case, depth)
    failed = [False] * len(wanted)
    word = "KW" + secrets.token_hex(6)
    sources = dict(project(case))
    for name, text in (files or {}).items():
        if name != HARNESS:                      # the test program is ours
            sources[name] = text
    sources[HARNESS] = harness(case, depth, word)
    try:
        r = javabox.run(sources, main="Pruefung", time_limit=12)
    except javabox.Refused as e:
        return {"results": failed, "error": str(e)[:300]}
    if not r["compiled"]:
        return {"results": failed, "error": ("does not compile: " + r["compile_error"])[:600]}
    seen = {}
    for line in r["out"].splitlines():
        parts = line.split(" ", 2)
        if len(parts) == 3 and parts[0] == word and parts[1] not in seen:
            seen[parts[1]] = parts[2].strip()
    error = "time limit reached" if r["timed_out"] else None
    if not error and len(seen) < len(wanted):
        error = ("the program stopped early: " + r["out"][-300:].strip())[:400]
    return {"results": [seen.get(t["name"]) == t["expect"] for t in wanted], "error": error}


# --- hand-written cases (cases/java/, owner 2026-12-05: fixed cases, no generator) --------------------------------
# A case's message holds the program (every file as a `// Datei:` block) and what people report; its `tests` part
# names the checks below (`call`) and the line each must print (`expect`). The checks use the program's public
# methods only; what they should print is in the case file, never in the box.
CASE_TESTS = {
    "kartons": 'int[] n = {1, 5, 6, 7, 12, 13, 0}; StringBuilder b = new StringBuilder();\n'
               '            for (int x : n) b.append(Lager.kartons(x)).append(" ");\n'
               '            zeile("kartons", b.toString().trim());',
    "lieferschein": 'zeile("lieferschein", Lieferschein.zeile("Klassik", 7, 2190) + " | " + Lieferschein.betrag(5) + " | "\n'
                    '                    + Lieferschein.betrag(120000));',
    "mhd": 'zeile("mhd", Etikett.mindestensHaltbarBis(java.time.LocalDate.of(2027, 5, 3), 10) + " "\n'
           '                    + Etikett.mindestensHaltbarBis(java.time.LocalDate.of(2027, 2, 25), 6) + " "\n'
           '                    + Etikett.mindestensHaltbarBis(java.time.LocalDate.of(2028, 2, 27), 3));',
    "rabatt": 'zeile("rabatt", Preise.nettoCent(11, 2190) + " " + Preise.nettoCent(12, 2190) + " " + Preise.nettoCent(23, 2185)\n'
              '                    + " " + Preise.nettoCent(24, 2185) + " " + Preise.nettoCent(25, 1850));',
    "zuviel": 'Lager lager = new Lager();\n'
              '            boolean ok = lager.reservieren("Zitrone-Mohn", lager.bestand("Zitrone-Mohn") + 1);\n'
              '            zeile("zuviel", ok + " " + lager.bestand("Zitrone-Mohn"));',
    "einfach": 'Lager lager = new Lager();\n'
               '            Bestellserver server = new Bestellserver(lager);\n'
               '            Antwort a = new Shop(server::annehmen).bestellen(new Anfrage("a-1", "K-1", "Zitrone-Mohn", 3));\n'
               '            zeile("einfach", a.angenommen + " " + a.bestellnummer + " " + lager.bestand("Zitrone-Mohn") + " "\n'
               '                    + server.bestellungen().size());',
    "sortenname": 'Lager lager = new Lager();\n'
                  '            Bestellserver server = new Bestellserver(lager);\n'
                  '            Antwort a = server.annehmen(new Anfrage("s-1", "K-1", "Zitrone-Mohn", 2));\n'
                  '            Antwort b = server.annehmen(new Anfrage("s-2", "K-2", " blaubeere ", 1));\n'
                  '            zeile("sortenname", a.angenommen + " " + b.angenommen + " " + lager.bestand("zitrone-mohn") + " "\n'
                  '                    + lager.bestand("Blaubeere"));',
    "gleichzeitig": 'Lager lager = new Lager();\n'
                    '            AtomicInteger erfolgreich = new AtomicInteger();\n'
                    '            CountDownLatch start = new CountDownLatch(1);\n'
                    '            List<Thread> threads = new ArrayList<>();\n'
                    '            for (int i = 0; i < 10; i++) {\n'
                    '                Thread th = new Thread(() -> {\n'
                    '                    try { start.await(); } catch (InterruptedException e) { return; }\n'
                    '                    if (lager.reservieren("Klassik", 1)) erfolgreich.incrementAndGet();\n'
                    '                });\n'
                    '                threads.add(th);\n'
                    '                th.start();\n'
                    '            }\n'
                    '            start.countDown();\n'
                    '            for (Thread th : threads) th.join(4000);\n'
                    '            zeile("gleichzeitig", erfolgreich.get() + " " + lager.bestand("Klassik"));',
    "antwort_verloren": 'Lager lager = new Lager();\n'
                        '            Bestellserver server = new Bestellserver(lager);\n'
                        '            AtomicInteger versuch = new AtomicInteger();\n'
                        '            Leitung leitung = anfrage -> {\n'
                        '                Antwort a = server.annehmen(anfrage);\n'
                        '                if (versuch.incrementAndGet() == 1) {\n'
                        '                    server.annehmen(new Anfrage("b-8", "K-9", "Blaubeere", 1));\n'
                        '                    throw new TimeoutException();\n'
                        '                }\n'
                        '                return a;\n'
                        '            };\n'
                        '            Antwort a = new Shop(leitung).bestellen(new Anfrage("b-7", "K-2", "Blaubeere", 3));\n'
                        '            zeile("antwort_verloren", (a != null && a.angenommen) + " " + (a == null ? 0 : a.bestellnummer) + " "\n'
                        '                    + lager.bestand("Blaubeere") + " " + server.bestellungen().size());',
    "anfrage_verloren": 'Lager lager = new Lager();\n'
                        '            Bestellserver server = new Bestellserver(lager);\n'
                        '            AtomicInteger versuch = new AtomicInteger();\n'
                        '            Leitung leitung = anfrage -> {\n'
                        '                if (versuch.incrementAndGet() == 1) throw new TimeoutException();\n'
                        '                return server.annehmen(anfrage);\n'
                        '            };\n'
                        '            Antwort a = new Shop(leitung).bestellen(new Anfrage("c-3", "K-3", "Blaubeere", 3));\n'
                        '            zeile("anfrage_verloren", (a != null && a.angenommen) + " " + (a == null ? 0 : a.bestellnummer) + " "\n'
                        '                    + lager.bestand("Blaubeere") + " " + server.bestellungen().size());',
    "doppelt_zugleich": 'Lager lager = new Lager();\n'
                        '            Bestellserver server = new Bestellserver(lager);\n'
                        '            Anfrage anfrage = new Anfrage("d-9", "K-4", "Blaubeere", 3);\n'
                        '            CountDownLatch start = new CountDownLatch(1);\n'
                        '            Antwort[] antworten = new Antwort[2];\n'
                        '            List<Thread> threads = new ArrayList<>();\n'
                        '            for (int i = 0; i < 2; i++) {\n'
                        '                final int k = i;\n'
                        '                Thread th = new Thread(() -> {\n'
                        '                    try { start.await(); } catch (InterruptedException e) { return; }\n'
                        '                    antworten[k] = server.annehmen(anfrage);\n'
                        '                });\n'
                        '                threads.add(th);\n'
                        '                th.start();\n'
                        '            }\n'
                        '            start.countDown();\n'
                        '            for (Thread th : threads) th.join(4000);\n'
                        '            boolean gleich = antworten[0] != null && antworten[1] != null && antworten[0].angenommen\n'
                        '                    && antworten[1].angenommen && antworten[0].bestellnummer == antworten[1].bestellnummer;\n'
                        '            zeile("doppelt_zugleich", lager.bestand("Blaubeere") + " " + server.bestellungen().size() + " " + gleich);',
    "zwei_bestellungen": 'Lager lager = new Lager();\n'
                         '            Bestellserver server = new Bestellserver(lager);\n'
                         '            Shop shop = new Shop(server::annehmen);\n'
                         '            Antwort a = shop.bestellen(new Anfrage("e-1", "K-5", "Blaubeere", 3));\n'
                         '            Antwort b = shop.bestellen(new Anfrage("e-2", "K-5", "Blaubeere", 3));\n'
                         '            zeile("zwei_bestellungen", lager.bestand("Blaubeere") + " " + server.bestellungen().size() + " "\n'
                         '                    + (a.angenommen && b.angenommen && a.bestellnummer != b.bestellnummer));',
    "storno": 'Lager lager = new Lager();\n'
              '            Bestellserver server = new Bestellserver(lager);\n'
              '            Antwort a = server.annehmen(new Anfrage("f-1", "K-6", "Blaubeere", 3));\n'
              '            server.annehmen(new Anfrage("f-2", "K-7", "Blaubeere", 2));\n'
              '            boolean eins = server.stornieren(a.bestellnummer);\n'
              '            boolean zwei = server.stornieren(a.bestellnummer);\n'
              '            boolean fremd = server.stornieren(9999);\n'
              '            zeile("storno", eins + " " + zwei + " " + fremd + " " + lager.bestand("Blaubeere") + " "\n'
              '                    + server.bestellungen().size());',
}


# The same checks on the English program of the English cases (cases_en/java/, lang.py): Warehouse, Flavour, Request,
# Reply, Connection, Shop, OrderServer, Label, DeliveryNote, Prices. The names of the checks stay the German ones (they
# are never shown to the model; severity.py reads them).
CASE_TESTS_EN = {
    "kartons": 'int[] n = {1, 5, 6, 7, 12, 13, 0}; StringBuilder b = new StringBuilder();\n'
               '            for (int x : n) b.append(Warehouse.boxes(x)).append(" ");\n'
               '            zeile("kartons", b.toString().trim());',
    "lieferschein": 'zeile("lieferschein", DeliveryNote.line("Classic", 7, 2190) + " | " + DeliveryNote.amount(5) + " | "\n'
                    '                    + DeliveryNote.amount(120000));',
    "mhd": 'zeile("mhd", Label.bestBefore(java.time.LocalDate.of(2027, 5, 3), 10) + " "\n'
           '                    + Label.bestBefore(java.time.LocalDate.of(2027, 2, 25), 6) + " "\n'
           '                    + Label.bestBefore(java.time.LocalDate.of(2028, 2, 27), 3));',
    "rabatt": 'zeile("rabatt", Prices.netPence(11, 2190) + " " + Prices.netPence(12, 2190) + " " + Prices.netPence(23, 2185)\n'
              '                    + " " + Prices.netPence(24, 2185) + " " + Prices.netPence(25, 1850));',
    "zuviel": 'Warehouse warehouse = new Warehouse();\n'
              '            boolean ok = warehouse.reserve("Lemon & Poppy Seed", warehouse.stock("Lemon & Poppy Seed") + 1);\n'
              '            zeile("zuviel", ok + " " + warehouse.stock("Lemon & Poppy Seed"));',
    "einfach": 'Warehouse warehouse = new Warehouse();\n'
               '            OrderServer server = new OrderServer(warehouse);\n'
               '            Reply a = new Shop(server::accept).placeOrder(new Request("a-1", "C-1", "Lemon & Poppy Seed", 3));\n'
               '            zeile("einfach", a.accepted + " " + a.orderNumber + " " + warehouse.stock("Lemon & Poppy Seed") + " "\n'
               '                    + server.orders().size());',
    "sortenname": 'Warehouse warehouse = new Warehouse();\n'
                  '            OrderServer server = new OrderServer(warehouse);\n'
                  '            Reply a = server.accept(new Request("s-1", "C-1", "Lemon & Poppy Seed", 2));\n'
                  '            Reply b = server.accept(new Request("s-2", "C-2", " blueberry ", 1));\n'
                  '            zeile("sortenname", a.accepted + " " + b.accepted + " " + warehouse.stock("lemon & poppy seed") + " "\n'
                  '                    + warehouse.stock("Blueberry"));',
    "gleichzeitig": 'Warehouse warehouse = new Warehouse();\n'
                    '            AtomicInteger succeeded = new AtomicInteger();\n'
                    '            CountDownLatch start = new CountDownLatch(1);\n'
                    '            List<Thread> threads = new ArrayList<>();\n'
                    '            for (int i = 0; i < 10; i++) {\n'
                    '                Thread th = new Thread(() -> {\n'
                    '                    try { start.await(); } catch (InterruptedException e) { return; }\n'
                    '                    if (warehouse.reserve("Classic", 1)) succeeded.incrementAndGet();\n'
                    '                });\n'
                    '                threads.add(th);\n'
                    '                th.start();\n'
                    '            }\n'
                    '            start.countDown();\n'
                    '            for (Thread th : threads) th.join(4000);\n'
                    '            zeile("gleichzeitig", succeeded.get() + " " + warehouse.stock("Classic"));',
    "antwort_verloren": 'Warehouse warehouse = new Warehouse();\n'
                        '            OrderServer server = new OrderServer(warehouse);\n'
                        '            AtomicInteger attempt = new AtomicInteger();\n'
                        '            Connection connection = request -> {\n'
                        '                Reply a = server.accept(request);\n'
                        '                if (attempt.incrementAndGet() == 1) {\n'
                        '                    server.accept(new Request("b-8", "C-9", "Blueberry", 1));\n'
                        '                    throw new TimeoutException();\n'
                        '                }\n'
                        '                return a;\n'
                        '            };\n'
                        '            Reply a = new Shop(connection).placeOrder(new Request("b-7", "C-2", "Blueberry", 3));\n'
                        '            zeile("antwort_verloren", (a != null && a.accepted) + " " + (a == null ? 0 : a.orderNumber) + " "\n'
                        '                    + warehouse.stock("Blueberry") + " " + server.orders().size());',
    "anfrage_verloren": 'Warehouse warehouse = new Warehouse();\n'
                        '            OrderServer server = new OrderServer(warehouse);\n'
                        '            AtomicInteger attempt = new AtomicInteger();\n'
                        '            Connection connection = request -> {\n'
                        '                if (attempt.incrementAndGet() == 1) throw new TimeoutException();\n'
                        '                return server.accept(request);\n'
                        '            };\n'
                        '            Reply a = new Shop(connection).placeOrder(new Request("c-3", "C-3", "Blueberry", 3));\n'
                        '            zeile("anfrage_verloren", (a != null && a.accepted) + " " + (a == null ? 0 : a.orderNumber) + " "\n'
                        '                    + warehouse.stock("Blueberry") + " " + server.orders().size());',
    "doppelt_zugleich": 'Warehouse warehouse = new Warehouse();\n'
                        '            OrderServer server = new OrderServer(warehouse);\n'
                        '            Request request = new Request("d-9", "C-4", "Blueberry", 3);\n'
                        '            CountDownLatch start = new CountDownLatch(1);\n'
                        '            Reply[] replies = new Reply[2];\n'
                        '            List<Thread> threads = new ArrayList<>();\n'
                        '            for (int i = 0; i < 2; i++) {\n'
                        '                final int k = i;\n'
                        '                Thread th = new Thread(() -> {\n'
                        '                    try { start.await(); } catch (InterruptedException e) { return; }\n'
                        '                    replies[k] = server.accept(request);\n'
                        '                });\n'
                        '                threads.add(th);\n'
                        '                th.start();\n'
                        '            }\n'
                        '            start.countDown();\n'
                        '            for (Thread th : threads) th.join(4000);\n'
                        '            boolean same = replies[0] != null && replies[1] != null && replies[0].accepted\n'
                        '                    && replies[1].accepted && replies[0].orderNumber == replies[1].orderNumber;\n'
                        '            zeile("doppelt_zugleich", warehouse.stock("Blueberry") + " " + server.orders().size() + " " + same);',
    "zwei_bestellungen": 'Warehouse warehouse = new Warehouse();\n'
                         '            OrderServer server = new OrderServer(warehouse);\n'
                         '            Shop shop = new Shop(server::accept);\n'
                         '            Reply a = shop.placeOrder(new Request("e-1", "C-5", "Blueberry", 3));\n'
                         '            Reply b = shop.placeOrder(new Request("e-2", "C-5", "Blueberry", 3));\n'
                         '            zeile("zwei_bestellungen", warehouse.stock("Blueberry") + " " + server.orders().size() + " "\n'
                         '                    + (a.accepted && b.accepted && a.orderNumber != b.orderNumber));',
    "storno": 'Warehouse warehouse = new Warehouse();\n'
              '            OrderServer server = new OrderServer(warehouse);\n'
              '            Reply a = server.accept(new Request("f-1", "C-6", "Blueberry", 3));\n'
              '            server.accept(new Request("f-2", "C-7", "Blueberry", 2));\n'
              '            boolean one = server.cancel(a.orderNumber);\n'
              '            boolean two = server.cancel(a.orderNumber);\n'
              '            boolean unknown = server.cancel(9999);\n'
              '            zeile("storno", one + " " + two + " " + unknown + " " + warehouse.stock("Blueberry") + " "\n'
              '                    + server.orders().size());',
}


def case_harness(names: List[str], word: str) -> str:
    tests = lang.pick(CASE_TESTS, CASE_TESTS_EN)        # the same checks, named alike, on the English program
    body = "".join(f"        {{\n            {tests[n]}\n        }}\n" for n in names)
    return f"""import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.atomic.AtomicInteger;

public class Pruefung {{
    static void zeile(String name, String wert) {{
        System.out.println("{word} " + name + " " + wert);
    }}

    public static void main(String[] args) throws Exception {{
{body}        System.exit(0);
    }}
}}
"""


def run_case(program: Dict[str, str], answer: Optional[Dict[str, str]], wanted: List[Dict[str, Any]]) -> Dict[str, Any]:
    """A hand-written case: the program from its message, the answer's files over it, the named checks."""
    failed = [False] * len(wanted)
    word = "KW" + secrets.token_hex(6)
    sources = dict(program)
    for name, text in (answer or {}).items():
        if name != HARNESS:
            sources[name] = text
    sources[HARNESS] = case_harness([t["call"] for t in wanted], word)
    try:
        r = javabox.run(sources, main="Pruefung", time_limit=12)
    except javabox.Refused as e:
        return {"results": failed, "error": str(e)[:300], "out": ""}
    if not r["compiled"]:
        return {"results": failed, "error": ("does not compile: " + r["compile_error"])[:600], "out": ""}
    seen = {}
    for line in r["out"].splitlines():
        parts = line.split(" ", 2)
        if len(parts) == 3 and parts[0] == word and parts[1] not in seen:
            seen[parts[1]] = parts[2].strip()
    error = "time limit reached" if r["timed_out"] else None
    if not error and len(seen) < len(wanted):
        error = ("the program stopped early: " + r["out"][-300:].strip())[:400]
    return {"results": [seen.get(t["call"]) == str(t["expect"]) for t in wanted], "error": error, "seen": seen}


def build(w: World) -> List[Item]:
    if available():
        return []
    from ai_serve_benchmark.item import ladder
    sys = system(w)

    def make(seed: int, depth: int) -> Item:
        case = _case(w, seed)
        wanted = tests(case, depth)
        listed = [{"call": t["call"], "expect": t["expect"]} for t in wanted]
        listed[0].update(depth=depth, case=case)
        fixed = project(case, fixed=depth)
        old = project(case)
        return Item("", ID, "", sys, task(case, depth), SCHEMA, expected={"tests_passed": len(wanted)}, tests=listed,
                    reference="\n".join(f"```java\n// Datei: {n}\n{fixed[n]}```" for n in PROJECT if fixed[n] != old[n]))
    return ladder(ID, STEPS, DEPTHS, make)


def check(item: Item, raw: Any, box: Any = None) -> Dict[str, Any]:
    """Compiles and runs the answer in the Java box against the item's tests."""
    files = changed(raw)
    if files is None:
        return {"passed": False, "invalid_json": True, "fields": []}       # nothing that could be compiled
    first = item.tests[0]
    if "case" not in first:          # a hand-written case: the program is in its message
        out = run_case(changed(item.user) or {}, files, item.tests)
    else:
        out = run_tests(files, first["case"], first["depth"])
    n = sum(out["results"])
    return {"passed": n == len(item.tests), "invalid_json": False, "code_error": out["error"],
            "tests": out["results"],
            "fields": [{"field": "tests_passed", "ok": n == len(item.tests), "expected": len(item.tests), "got": n}]}
