"""The invented company every test is set in: Kernweiß, a factory for vegan cheesecakes. It supplies pastry shops
(Konditoreien), which finish the cakes for their own customers' orders. Departments: sales, customer service,
accounting, purchasing, production, quality assurance, IT, marketing.

All concrete values (who orders, numbers, dates) are drawn from a seed: the same seed gives the same world on every
machine, another seed gives other values for the same tasks."""
from __future__ import annotations

import datetime as dt
import random
from dataclasses import dataclass
from typing import List

COMPANY = "Kernweiß"
# id -> how people write it
FLAVOURS = {"klassik": "Klassik", "zitrone_mohn": "Zitrone-Mohn", "blaubeere": "Blaubeere",
            "schoko_haselnuss": "Schoko-Haselnuss", "mango_maracuja": "Mango-Maracuja"}
DIAMETERS = (16, 20, 26)
PACKAGING = {"einzelkarton": "Einzelkarton", "transportkiste_6": "6er-Transportkiste",
             "mehrweg_kuehlbox": "Mehrweg-Kühlbox"}
CERTIFICATES = {"hygiene": "Hygienebescheinigung der Lebensmittelüberwachung", "bio": "Bio-Zertifikat",
                "vegan": "V-Label"}
WEEKDAYS = ("Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag")
_SHOPS = (("Konditorei Blütenzucker", "Leipzig"), ("Café Zuckerbogen", "Kassel"), ("Tortenatelier Windrose", "Kiel"),
          ("Konditorei Sandmann & Töchter", "Erfurt"), ("Backstube Morgenrot", "Freiburg"),
          ("Patisserie Lindenhof", "Bamberg"), ("Konditorei Silberlöffel", "Münster"))
_PEOPLE = ("Jana Weber", "Mehmet Aydin", "Sophie Martin", "Lukas Brandt", "Aylin Kaya", "Tom Fischer", "Lea Novak",
           "Carla Jensen", "Noah Petersen", "Ida Hoffmann", "Emre Demir", "Greta Lindqvist", "Paul Sommer",
           "Hanna Wolff", "Jonas Richter", "Mila Krüger", "Felix Brandl", "Nora Albrecht")


def days(n: int) -> dt.timedelta:
    return dt.timedelta(days=n)


@dataclass(frozen=True)
class Customer:
    name: str
    city: str
    contact: str
    number: str          # "K-1234"


class World:
    def __init__(self, seed: int = 1) -> None:
        self.seed = seed
        r = self.rng("world")
        # a Monday, so "Freitag" or "übermorgen" in a mail can be computed
        self.today = dt.date(2027, 3, 1) + days(7 * r.randrange(0, 30))
        shops = r.sample(_SHOPS, len(_SHOPS))
        people = r.sample(_PEOPLE, len(_PEOPLE))
        numbers = r.sample(range(1000, 10000), len(shops))          # no two customers share a number
        self.customers: List[Customer] = [Customer(n, c, people[i], f"K-{numbers[i]}")
                                          for i, (n, c) in enumerate(shops)]
        self.people = people[len(shops):]              # private persons, journalists ...

    def day(self, n: int) -> dt.date:
        """The date n days from today -- never a Sunday (nothing is delivered then): moved one day further away."""
        d = self.today + days(n)
        return d + days(1 if n >= 0 else -1) if d.weekday() == 6 else d

    def rng(self, key: str) -> random.Random:
        """An own stream per item: adding an item never changes another one's values."""
        return random.Random(f"kernweiss:{self.seed}:{key}")     # str seeds are hashed with SHA-512: stable

    def order_number(self, key: str) -> str:
        return f"KW-{self.rng('order:' + key).randrange(10000, 100000)}"

    def invoice_number(self, key: str) -> str:
        return f"RE-{self.rng('invoice:' + key).randrange(100000, 1000000)}"

    def customer(self, key: str) -> Customer:
        return self.rng("customer:" + key).choice(self.customers)

    def person(self, key: str) -> str:
        return self.rng("person:" + key).choice(self.people)

    # --- how dates are written in mails -----------------------------------------------------------------------------

    def date_long(self, d: dt.date) -> str:
        return d.strftime("%d.%m.%Y")

    def date_weekday(self, d: dt.date) -> str:
        """"Freitag, den 19.03." -- without the year, as people write it."""
        return f"{WEEKDAYS[d.weekday()]}, den {d.strftime('%d.%m.')}"

    def today_line(self) -> str:
        return f"Heute ist {WEEKDAYS[self.today.weekday()]}, der {self.date_long(self.today)}."


def euro(cents: int) -> str:
    """German money format: 1.284,50"""
    whole, frac = divmod(abs(cents), 100)
    return ("-" if cents < 0 else "") + f"{whole:,}".replace(",", ".") + f",{frac:02d}"
