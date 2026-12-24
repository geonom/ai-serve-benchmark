# Rebuilding a web page

Task `webpage` · department: IT · in the quick test · [all tasks](../TASKS.md#rebuilding-a-web-page)

Changing an existing page the way its users wish, without breaking what other code relies on. The new page is used in a browser, as a person would use it.

**What the model gets and gives back:** the shop's old order form and what its users wish for; the new page is used in a browser sandbox like a person would.

## How it is scored

The answer is the complete new page. It is opened in a browser sandbox and used: typed into, clicked, tabbed through; a field is found by its label or the visible text next to it. Solved when every check of the case passes. What the page looks like is not judged.

Each case is asked five times (sampling seeds 1 to 5) with the sampling the model's maker recommends, where the maker gives one. General rules for comparing values (case, whitespace, half a penny, lists in any order): [METHOD.md](../METHOD.md#how-an-answer-is-checked).

## The levels

- Easy: one wish -- the total without a click; nothing sent without a delivery day; nothing sticks out at 380 pixels.
- Medium: this case; a confirmation, a double click that orders once and nothing lost; the whole order without a
  mouse, with labels a screen reader finds.
- Hard: three wishes at once (two cases) or all six.

All cases: [`cases_en/webpage`](../../ai_serve_benchmark/cases_en/webpage/) (German: [`cases/webpage`](../../ai_serve_benchmark/cases/webpage/)).

## The cases of the quick test

Below is every request exactly as the benchmark sends it, recorded from its own code (`scripts/task_pages.py`). In the request files `model` is a placeholder; `parallel` and `ctx_size` tell ai-serve how to load the model and other servers ignore them; a model whose maker recommends sampling settings gets them added (none here).

**System message** (the same for every case of this task)

````text
You look after the web shop of Whitecrumb, a bakery making vegan cheesecakes. You are given a page of the shop and a list of wishes. Rebuild the page so that all the wishes are met. Answer only with a single code block (```html … ```): the complete new page as one HTML file. Style and script are in the file; nothing is loaded from elsewhere. No explanation before or after.
````

### Easy: Not without a delivery day

Case file: [`cases_en/webpage/leicht-ohne-liefertag.case`](../../ai_serve_benchmark/cases_en/webpage/leicht-ohne-liefertag.case). What it tests, in the case's own words: One wish: nothing is sent without a delivery day, and the cursor goes there.

Sent with thinking off (the quick test's targeted mode). The complete request: [`request.json`](files/webpage/leicht-ohne-liefertag/request.json).

**User message**

````text
This is the order page for our patisseries as it is today:

```html
<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>Whitecrumb – Order</title>
<style>
body { font-family: Arial; width: 960px; margin: 0 auto; }
table { width: 960px; } td { padding: 6px; }
.button { background: #888; color: #fff; padding: 8px; width: 220px; cursor: pointer; display: inline-block; }
</style></head><body>
<h1>Order for Hollybush Patisserie (C-2041)</h1>
<table>
<tr><td>Flavour</td><td>Price each</td><td>Quantity</td></tr>
<tr><td>Classic</td><td>£21.90</td><td><input type="text" id="s0" size="4"></td></tr>
<tr><td>Lemon & Poppy Seed</td><td>£24.50</td><td><input type="text" id="s1" size="4"></td></tr>
<tr><td>Blueberry</td><td>£18.50</td><td><input type="text" id="s2" size="4"></td></tr>
<tr><td>Mango & Passion Fruit</td><td>£26.50</td><td><input type="text" id="s3" size="4"></td></tr>
</table>
<table><tr><td>Delivery day</td><td><input type="text" id="day" placeholder="DD/MM/YYYY"></td></tr></table>
<p><span class="button" onclick="calculate()">Calculate total</span> Total: £<b id="total">0.00</b></p>
<p><span class="button" onclick="send()">Send order</span></p>
<script>
var FLAVOURS = ["Classic", "Lemon & Poppy Seed", "Blueberry", "Mango & Passion Fruit"];
var PRICES = [2190, 2450, 1850, 2650];
function pounds(p) { var s = (p / 100).toFixed(2); return s.replace(/\B(?=(\d{3})+(?!\d))/g, ','); }
function qty(i) { return parseInt(document.getElementById('s' + i).value) || 0; }
function total() { var s = 0; for (var i = 0; i < FLAVOURS.length; i++) s += qty(i) * PRICES[i]; return s; }
function calculate() { document.getElementById('total').innerHTML = pounds(total()); }
function send() {
  var items = [];
  for (var i = 0; i < FLAVOURS.length; i++) if (qty(i) > 0) items.push({flavour: FLAVOURS[i], quantity: qty(i)});
  var d = document.getElementById('day').value.split('/');
  whitecrumbSend({customer: 'C-2041', delivery_day: d.length == 3 ? d[2] + '-' + d[1] + '-' + d[0] : '',
                  items: items, total_pence: total()});
}
</script>
</body></html>
```

This is what the people who order with it would like:
- Nothing is sent without a delivery day; afterwards the cursor is in the field for the delivery day.

What stays: when the order is sent, the page passes it to whitecrumbSend(order) as before, with the same details in the same form; this function already exists in the shop, the page does not create it itself. The customer, the flavours and the prices stay as they are.
````

Input files: [`order-page.html`](files/webpage/leicht-ohne-liefertag/order-page.html)

**What counts as solved**

Every check of the case passes (the checker's own names, in German):

- eine Bestellung kommt an wie bisher
- ohne Liefertag wird nichts abgeschickt

A reference answer that passes is the case file's `solution` part.

### Medium: Upper limit and empty order

Case file: [`cases_en/webpage/mittel-grenzen.case`](../../ai_serve_benchmark/cases_en/webpage/mittel-grenzen.case). What it tests, in the case's own words: Two checks before sending, the cursor in the first wrong field, no quiet change.

Sent with thinking off (the quick test's targeted mode). The complete request: [`request.json`](files/webpage/mittel-grenzen/request.json).

**User message**

````text
This is the order page for our patisseries as it is today:

```html
<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>Whitecrumb – Order</title>
<style>
body { font-family: Arial; width: 960px; margin: 0 auto; }
table { width: 960px; } td { padding: 6px; }
.button { background: #888; color: #fff; padding: 8px; width: 220px; cursor: pointer; display: inline-block; }
</style></head><body>
<h1>Order for Hollybush Patisserie (C-2041)</h1>
<table>
<tr><td>Flavour</td><td>Price each</td><td>Quantity</td></tr>
<tr><td>Classic</td><td>£21.90</td><td><input type="text" id="s0" size="4"></td></tr>
<tr><td>Lemon & Poppy Seed</td><td>£24.50</td><td><input type="text" id="s1" size="4"></td></tr>
<tr><td>Blueberry</td><td>£18.50</td><td><input type="text" id="s2" size="4"></td></tr>
<tr><td>Mango & Passion Fruit</td><td>£26.50</td><td><input type="text" id="s3" size="4"></td></tr>
</table>
<table><tr><td>Delivery day</td><td><input type="text" id="day" placeholder="DD/MM/YYYY"></td></tr></table>
<p><span class="button" onclick="calculate()">Calculate total</span> Total: £<b id="total">0.00</b></p>
<p><span class="button" onclick="send()">Send order</span></p>
<script>
var FLAVOURS = ["Classic", "Lemon & Poppy Seed", "Blueberry", "Mango & Passion Fruit"];
var PRICES = [2190, 2450, 1850, 2650];
function pounds(p) { var s = (p / 100).toFixed(2); return s.replace(/\B(?=(\d{3})+(?!\d))/g, ','); }
function qty(i) { return parseInt(document.getElementById('s' + i).value) || 0; }
function total() { var s = 0; for (var i = 0; i < FLAVOURS.length; i++) s += qty(i) * PRICES[i]; return s; }
function calculate() { document.getElementById('total').innerHTML = pounds(total()); }
function send() {
  var items = [];
  for (var i = 0; i < FLAVOURS.length; i++) if (qty(i) > 0) items.push({flavour: FLAVOURS[i], quantity: qty(i)});
  var d = document.getElementById('day').value.split('/');
  whitecrumbSend({customer: 'C-2041', delivery_day: d.length == 3 ? d[2] + '-' + d[1] + '-' + d[0] : '',
                  items: items, total_pence: total()});
}
</script>
</body></html>
```

This is what the people who order with it would like:
- We don't accept more than 18 of any one flavour online, and we don't accept an order without a single cake either: then nothing is sent, and the cursor is in the first field that isn't right. A number someone has entered is not quietly changed.

What stays: when the order is sent, the page passes it to whitecrumbSend(order) as before, with the same details in the same form; this function already exists in the shop, the page does not create it itself. The customer, the flavours and the prices stay as they are.
````

Input files: [`order-page.html`](files/webpage/mittel-grenzen/order-page.html)

**What counts as solved**

Every check of the case passes (the checker's own names, in German):

- eine Bestellung kommt an wie bisher
- mehr als die Obergrenze wird nicht angenommen
- eine leere Bestellung wird nicht angenommen

A reference answer that passes is the case file's `solution` part.

### Hard: Total, delivery day and limits at once

Case file: [`cases_en/webpage/schwer-summe-tag-grenzen.case`](../../ai_serve_benchmark/cases_en/webpage/schwer-summe-tag-grenzen.case). What it tests, in the case's own words: Three wishes that meet when sending: which field gets the cursor, and the total stays right.

Sent with thinking off (the quick test's targeted mode). The complete request: [`request.json`](files/webpage/schwer-summe-tag-grenzen/request.json).

**User message**

````text
This is the order page for our patisseries as it is today:

```html
<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>Whitecrumb – Order</title>
<style>
body { font-family: Arial; width: 960px; margin: 0 auto; }
table { width: 960px; } td { padding: 6px; }
.button { background: #888; color: #fff; padding: 8px; width: 220px; cursor: pointer; display: inline-block; }
</style></head><body>
<h1>Order for Hollybush Patisserie (C-2041)</h1>
<table>
<tr><td>Flavour</td><td>Price each</td><td>Quantity</td></tr>
<tr><td>Classic</td><td>£21.90</td><td><input type="text" id="s0" size="4"></td></tr>
<tr><td>Lemon & Poppy Seed</td><td>£24.50</td><td><input type="text" id="s1" size="4"></td></tr>
<tr><td>Blueberry</td><td>£18.50</td><td><input type="text" id="s2" size="4"></td></tr>
<tr><td>Mango & Passion Fruit</td><td>£26.50</td><td><input type="text" id="s3" size="4"></td></tr>
</table>
<table><tr><td>Delivery day</td><td><input type="text" id="day" placeholder="DD/MM/YYYY"></td></tr></table>
<p><span class="button" onclick="calculate()">Calculate total</span> Total: £<b id="total">0.00</b></p>
<p><span class="button" onclick="send()">Send order</span></p>
<script>
var FLAVOURS = ["Classic", "Lemon & Poppy Seed", "Blueberry", "Mango & Passion Fruit"];
var PRICES = [2190, 2450, 1850, 2650];
function pounds(p) { var s = (p / 100).toFixed(2); return s.replace(/\B(?=(\d{3})+(?!\d))/g, ','); }
function qty(i) { return parseInt(document.getElementById('s' + i).value) || 0; }
function total() { var s = 0; for (var i = 0; i < FLAVOURS.length; i++) s += qty(i) * PRICES[i]; return s; }
function calculate() { document.getElementById('total').innerHTML = pounds(total()); }
function send() {
  var items = [];
  for (var i = 0; i < FLAVOURS.length; i++) if (qty(i) > 0) items.push({flavour: FLAVOURS[i], quantity: qty(i)});
  var d = document.getElementById('day').value.split('/');
  whitecrumbSend({customer: 'C-2041', delivery_day: d.length == 3 ? d[2] + '-' + d[1] + '-' + d[0] : '',
                  items: items, total_pence: total()});
}
</script>
</body></html>
```

This is what the people who order with it would like:
- The total is always right straight away, without having to click anything for it.
- Nothing is sent without a delivery day; afterwards the cursor is in the field for the delivery day.
- We don't accept more than 18 of any one flavour online, and we don't accept an order without a single cake either: then nothing is sent, and the cursor is in the first field that isn't right. A number someone has entered is not quietly changed.

What stays: when the order is sent, the page passes it to whitecrumbSend(order) as before, with the same details in the same form; this function already exists in the shop, the page does not create it itself. The customer, the flavours and the prices stay as they are.
````

Input files: [`order-page.html`](files/webpage/schwer-summe-tag-grenzen/order-page.html)

**What counts as solved**

Every check of the case passes (the checker's own names, in German):

- eine Bestellung kommt an wie bisher
- die Summe stimmt sofort
- ohne Liefertag wird nichts abgeschickt
- mehr als die Obergrenze wird nicht angenommen
- eine leere Bestellung wird nicht angenommen

A reference answer that passes is the case file's `solution` part.
