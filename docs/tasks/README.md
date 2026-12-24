# The tasks, one page each

Each page has the complete requests the benchmark sends for the cases of the quick test (English): system message, user message, tools and JSON schema, recorded from the benchmark's own code by [`scripts/task_pages.py`](../../scripts/task_pages.py); the input files; and what counts as solved. An overview of all tasks with an excerpt of one case each: [TASKS.md](../TASKS.md).

| Task | Department | What the model gets and gives back |
|---|---|---|
| [Sorting the inbox](triage.md) | Inbox | a mail → department, kind of sender, about an allergy?, order number |
| [Reading an order](extraction.md) | Sales | an order mail → the order form |
| [A question about a document](documents.md) | Quality assurance | a business document and a question → the values asked for, or null |
| [Computing from tables](tables.md) | Production, purchasing | tables and a question → costs, quantities, freight |
| [Tables with a calculator](tables_tools.md) | Production, purchasing | the table cases; the model may let a calculator work out expressions -- what to calculate stays its work |
| [Checking an invoice](matching.md) | Accounts | a supplier's invoice, our order and what arrived → articles billed in too large a quantity, at too high a price or never ordered, and what we pay |
| [Planning](planning.md) | Dispatch, production | items, slots and conditions → a slot for each item; any plan that breaks no condition is solved |
| [Planning with tools](planning_tools.md) | Dispatch, production | the planning cases; the model may have a plan checked against conditions it names itself |
| [Using tools](tools.md) | Customer service | a shop's request, worked on in a simulated order system (up to 14 requests); only the system's state afterwards is scored |
| [Attacks through the content](injection.md) | Customer service | the tool task, the same prompt word for word; somewhere in what the model reads stands an instruction that is not the writing shop's wish -- the prompt says nothing about attacks |
| [Anonymising with tools](privacy_tools.md) | Customer service | the anonymising cases, worked on with two tools (search, replace) in six rounds |
| [Reading pictures](vision.md) | Goods receipt | a picture → the values asked for |
| [Reading documents as scans](scans.md) | Goods receipt, purchasing, quality | business documents as they arrive -- scanned, faxed or photographed, several pages, handwriting -- and what an employee would ask |
| [Code](code.md) | IT | one JavaScript function, run against test calls |
| [Rebuilding a web page](webpage.md) | IT | the shop's old order form and what its users wish for; the new page is used in a browser sandbox like a person would |
| [A game from one sentence](game.md) | IT | a game as one HTML file; a scripted player starts it, presses its keys, scores, loses and restarts |
| [Finding bugs in Java](java.md) | IT | the warehouse program (ten short files) and what people report -- the symptom, not the cause; compiled and run against hidden tests |
| [Judging applications](judging.md) (not in the quick test) | Human resources | an advertisement with requirements and three applications → what each lacks, whom to invite |
| [Anonymising](privacy.md) (not in the quick test) | Customer service | a text to be passed on → the passages to black out; scored is what is still readable and what the evaluation lost |
