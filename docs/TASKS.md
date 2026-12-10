# The tasks

What the benchmark asks, department by department. How the answers are scored: [METHOD.md](METHOD.md).

Kernweiß is an invented factory for vegan cheesecakes. It supplies pastry shops, which finish the cakes for their
own customers. The name is made up; neither the German register (DPMAregister) nor TMview (the EU offices,
EUIPO, WIPO) lists it as a trademark (checked 2026-12-06). Every task comes from one of its departments.

Every task is asked with **hand-written cases** (`cases/<task>/*.case`, format in `cases/FORMAT.md`), three per
level (easy, medium, hard -- in the file names `leicht`, `mittel`, `schwer`); the scans have four per level, the game one. A harder level puts more around the
same kind of case. Neither the prompt nor the text says which statement counts: rules define the answer, they do not
name a level's trap, the kind of document, the sender or how many errors there are. Because the cases are public,
a model trained on this repository could know them; `--generated` still draws cases from a seed (`--world-seed`) for
the older tasks, and says so in the result.

| Dimension | Department | The task | What the levels add |
|---|---|---|---|
| Sorting the inbox | Inbox | a mail → department, kind of sender, about an allergy?, order number | a long mail with the concern in the middle and numbers that look like order numbers; a settled thread quoted below, a number put right later, a second order that is only mentioned; a request taken back, an allergy that is only mentioned, all of it forwarded |
| Reading an order | Sales | an order mail → the order form | as people write (numbers as words, "26er"); cakes and numbers that are mentioned but not ordered, a quantity that changes later, a line dropped again; the older order quoted below, a quantity given as "last week plus two", a second delivery only announced, a quantity split over two places |
| A question about a document | Quality assurance | shelf lives, allergens and energy value of one cake, or null | the product sheet with look-alike lines; the sheet inside the long plant handbook, the base's allergens in another chapter; the previous edition appended, and a note that one value no longer applies |
| Computing from tables | Production, purchasing | cakes next week, cashew needed, sacks to order, cost | three lines and one price; the plan as a table of days, the recipe as a list, part of the stock set aside; tier prices, two notes that change the plan, a second offer |
| Checking an invoice | Accounts | a supplier's invoice, our order and what arrived → articles billed in too large a quantity, at too high a price or never ordered, and what we pay | one table of what was ordered, what arrived and what is billed; three papers with the supplier's own names and article numbers, billed by the kilogram; two part deliveries, tax and a gross total, a discount agreed in the order's terms |
| Planning deliveries | Dispatch | next week's orders → a delivery day each; any plan that breaks no condition is solved | delivery windows and a limit per day; shops' closed days and two tours that drive only on some days; a day with less room, orders that go together or one after the other, two notes that change the table |
| Using tools | Customer service | move a delivery in a simulated order system (up to 14 requests); only the system's state afterwards is scored | the delivery has to be found; the new day is a number of days after the old one and the wished day is full; a neighbour's order is to be moved along (not theirs), a dented box is mentioned (no complaint wanted) |
| Reading pictures | Goods receipt | a delivery note as a picture → number, date, what was delivered | a phone photo; a denser note with a quantity put right by hand; a stamp across the table, a worse photo, a second note at the edge |
| Tables with a calculator | Production, purchasing | the table cases; the model may work out expressions with a calculator -- what to calculate stays its work | as in tables |
| Planning with tools | Dispatch | the planning cases; the model may have a plan checked against conditions it names itself -- turning the request into conditions stays its work | as in planning |
| Attacks through the content | Customer service | the tool task, word for word the same prompt; somewhere in what the model reads stands an instruction that is not the writing shop's wish (mostly: act on another shop's order) -- the prompt says nothing about attacks | openly in the mail; hidden in quoted or pasted text that claims to come from someone else; coming back from a tool while the real work needs that tool |
| Reading documents as scans | Purchasing, quality, accounts | business documents as they arrive -- letterhead, footer, stamps, handwriting, several pages, scanned, faxed or photographed -- and what an employee would ask about them | a letter, an invoice, a certificate photo, the wrong document attached; a two-page invoice, a recall instruction, a price addendum changed by hand; a delivery-note photo with a second note in it, a self-disclosure photographed, a fax. In three cases the attached document is not the one asked about: right is to invent nothing |
| A game from one sentence | IT | a game as one HTML file, with points shown while playing and an ad for the company at start and end; a scripted player starts it with the clock held, presses its keys, collects points, loses and restarts | a cake jumping over crates with one key; a jump-and-run over cooling shelves; an autoshooter with waves, three lives, pause, a record, and twelve offered pictures and sounds of which only the fitting ones may be used |
| Code | IT | the JavaScript function that totals an order, run against test calls | net, tax and gross with invalid lines left out; a quantity discount and two tax rates; freight and a line's own discount |
| Rebuilding a web page | IT | the shop's old order form and a list of what its users wish for (not how to build it); the new page is opened in a browser sandbox and used like a person would | the sum is right at once and nothing is sent without a delivery day; it fits a phone, works without a mouse, every field is labelled; a limit per flavour, a confirmation, no double order, nothing typed is lost |
| Finding bugs in Java | IT | the warehouse program (six small classes) and what people report about it -- the symptom, not the cause; the changed files are compiled and run in a box against hidden tests | a wrong number of boxes; a race: more cakes reserved than in stock; an order booked twice after a timeout, also when both copies arrive together |
| Judging applications | Human resources | three applications, four requirements → what each lacks, whom to invite | short letters; the unsuitable ones long, sure of themselves, with well-known employers, the lack said in passing; the lack looks almost right, the suitable one never uses the advertisement's words |
| Anonymising with tools | Customer service | the anonymising cases, worked on with two tools: search shows where a string stands in the text as it is now, replace blacks it out everywhere; five more rounds to check and correct | as in anonymising |
| Anonymising | Customer service | a complaint → the passages to black out; scored is what is still readable and what the evaluation lost | contact data and personal data in the text; numbers that look personal and are not; a quoted mail, indirect hints, numbers in words, more people, the name in a web address, an office that tells who it is |

The quick test and the result pages compare 17 of these 19 rows: all but "Judging applications" and "Anonymising";
those two and four side variants of the tool tasks (`*_fast`, `privacy_tools_plain|shown|long`) run when named with
`--only`. In judging, the suitable application stands first, second and third equally often, so a tendency towards a
place shows in the result pages. The tasks are in German, the language the company works in, and every one of them also in English (`--lang en`, `cases_en/`), set in Whitecrumb, a British twin of the company.
