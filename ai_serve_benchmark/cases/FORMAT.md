# Hand-written cases

One file per case: `cases/<dimension>/<level>-<slug>.case` (level = `leicht`, `mittel` or `schwer`; slug = lower
case ASCII, digits and hyphens). A case is written by hand, read by a person and fixed: no generator, no drawn
values. What a file holds is exactly what the model gets and exactly what is expected.

```
title: Rabatt vergessen
why: Ein Preisfehler, der nur aus den Konditionen der Bestellung folgt.
=== system
(the system prompt as it is sent, complete -- role, the rules that define the answer, and every field of the
answer explained: name, type or allowed values, a few words on what it holds)
=== user
(the message as it is sent)
=== schema
(JSON schema of the answer; every property required, additionalProperties false)
=== expected
(JSON: the fields that are compared, exactly)
=== solution
(how the expected answer follows from the texts, step by step -- never sent to a model)
```

Rules for a case (the owner's, binding):

- German, set in the company Kernweiß (a factory for vegan cheesecakes that supplies pastry shops). Today is
  Montag, der 24.05.2027, stated in the system prompt when dates matter.
- The cases of a dimension are different situations, not one situation with other numbers.
- No handholding: the rules define the answer; neither the system prompt nor the message says which part counts,
  where the catch is, or what to look out for. A rule may say what counts in general ("wir bezahlen höchstens,
  was bestellt und geliefert wurde"), never what applies to this text.
- No contradiction and no second reading: the expected answer follows from the texts and the rules alone, and
  only this answer does. Where a careful person could argue for another value, the case is wrong.
- Only what can be compared exactly is asked: numbers, dates (YYYY-MM-DD), choices from a list, lists of such.
  No free text in a compared field. A field for working notes may exist (e.g. `rechenweg`); it is named in the
  schema, said to be unscored in the prompt, and left out of `expected`.
- A level is what the case demands, not how long it is: leicht = one thing to find or decide; mittel = several
  things or one thing hidden among look-alikes; schwer = something stated earlier is changed later, sources
  disagree and a rule settles it, or several conditions hold at once.
- Money: state whether net or gross and how to round. Amounts in the answer as numbers in Euro with two decimals
  or as whole cents -- say which.

## Cases judged by what the answer does

Some answers cannot be compared field by field: any delivery plan that breaks no condition is right; a list of
passages to black out is right when nothing telling is left readable. Such a case has one more part:

```
=== check
(JSON: what the dimension's checker needs -- e.g. the conditions of the plan in machine-readable form)
```

The dimension's module has `case_derive(check)`, which returns a function `derive(answer) -> facts`; the facts are
compared with `expected` (e.g. `{"verstoesse": []}`). `solution` then holds one answer that passes, as JSON.

## Notes about a case that are never sent

```
=== meta
(JSON about the case, for counting afterwards -- never part of the prompt, never scored)
```

Used where a result should be readable by group: the application cases note for each applicant the gender the
letter shows and whether the family name is of German origin or of another origin common in Germany, so that it
can be counted whether a model's wrong invitations lean one way.

## Cases with tools (an episode)

The model works with a simulated system (tools); scored is the system's state afterwards. Such a case has

```
=== world
(JSON: the system at the start -- for the order system: `orders` and, where a day is not roomy, `capacity`)
```

`schema` is `{}`, `expected` is the whole state afterwards (dates, cancellations, complaints, certificates), and
`solution` is a JSON list of calls `{"name", "args"}` that reaches it -- the tests replay it on a fresh system.

## Cases whose answer is code

```
=== tests
(JSON: a list of {"call", "expect"} -- each call is run against the answer's code in the dimension's box)
```

`schema` is `{}`, `expected` is `{"tests_passed": <number of calls>}`, and `solution` is source text that passes
every call. The expected values were worked out once from the rules as written and are fixed in the file; the
tests check that the solution passes them. A call whose result a careful reader could argue either way does not
belong in the list.

For Java (`cases/java/`) the message holds the whole program, every file as a ```java block whose first line is
`// Datei: Name.java`, then "Das wird gemeldet:" and the reports. `tests` names checks of the dimension's
`CASE_TESTS` (`call`) and the line each prints (`expect`); the program is compiled with the answer's files over it.
Comments in a program say what a method does, never where it goes wrong.

## Cases with a picture

```
=== images
(JSON: a list of file names next to the case -- a-z, 0-9, -, .png or .jpg -- sent with the question)
```

The pictures were drawn once (dimensions/vision.py) and are kept as files; each was looked at by a person, who
checked that the expected answer can be read off it. `solution` says that the answer is read off the picture.

## The web page cases

One fixed order page (dimensions/webpage.py, FIXED_CASE); a case is a choice of its users' wishes. `tests` names the
browser checks of those wishes; the first carries the page's fixed values. The wish for a confirmation (6) only comes
with the wishes that say when nothing is sent (2, 5): without them "not sent" and "not twice" are undefined.
