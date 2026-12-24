# Finding bugs in Java

Task `java` · department: IT · in the quick test · [all tasks](../TASKS.md#finding-bugs-in-java)

Finding a bug from what people report -- the symptom, not the cause -- in a program of ten files. The fix is compiled and run against hidden tests.

**What the model gets and gives back:** the warehouse program (ten short files) and what people report -- the symptom, not the cause; compiled and run against hidden tests.

## How it is scored

The answer is the changed files. The project is compiled with them and run against hidden tests, each printing one line. Solved when it compiles and every line is the expected one.

Each case is asked five times (sampling seeds 1 to 5) with the sampling the model's maker recommends, where the maker gives one. General rules for comparing values (case, whitespace, half a penny, lists in any order): [METHOD.md](../METHOD.md#how-an-answer-is-checked).

## The levels

- Easy: one bug in one method -- a box short (rounding), a best-before date off by a day, pence written as pounds.
- Medium: this discount; no order goes through any more (the cause is in the warehouse, not where it shows); two
  reservations at the same time (a race).
- Hard: the same order booked twice after a timeout, also when both copies arrive together; cancelled orders put
  back twice; three reports at once.

All cases: [`cases_en/java`](../../ai_serve_benchmark/cases_en/java/) (German: [`cases/java`](../../ai_serve_benchmark/cases/java/)).

## The cases of the quick test

Below is every request exactly as the benchmark sends it, recorded from its own code (`scripts/task_pages.py`). In the request files `model` is a placeholder; `parallel` and `ctx_size` tell ai-serve how to load the model and other servers ignore them; a model whose maker recommends sampling settings gets them added (none here).

**System message** (the same for every case of this task)

````text
You maintain the warehouse program of Whitecrumb, a bakery making vegan cheesecakes. It is written in Java. You are given the source code and reports from people who work with it. Fix what they report. Answer with every file you change, in full, each in a code block of its own (```java … ```) whose first line is `// File: Name.java`. Leave out the files you don't change. No explanation before or after.
````

### Easy: One box short

Case file: [`cases_en/java/leicht-kartons.case`](../../ai_serve_benchmark/cases_en/java/leicht-kartons.case). What it tests, in the case's own words: A rounding error in one place.

Sent with thinking on (the quick test's targeted mode). The complete request: [`request.json`](files/java/leicht-kartons/request.json).

<details><summary><b>User message</b> (7,644 characters)</summary>

````text
The warehouse program:

```java
// File: Warehouse.java
import java.util.HashMap;
import java.util.Map;

/** The stock in the cold store, per flavour, in cakes. */
public class Warehouse {
    public static final int BOX = 6;
    private final Map<String, Integer> stock = new HashMap<>();

    public Warehouse() {
        store("Classic", 5);
        store("Lemon & Poppy Seed", 30);
        store("Blueberry", 12);
    }

    /** How many boxes a delivery needs; a box holds BOX cakes. */
    public static int boxes(int quantity) {
        return quantity / BOX;
    }

    public synchronized void store(String flavour, int quantity) {
        stock.merge(Flavour.key(flavour), quantity, Integer::sum);
    }

    public synchronized int stock(String flavour) {
        return stock.getOrDefault(Flavour.key(flavour), 0);
    }

    /** Reserves cakes for an order. false if there are not enough; the stock then stays as it was. */
    public synchronized boolean reserve(String flavour, int quantity) {
        String key = Flavour.key(flavour);
        int available = stock.getOrDefault(key, 0);
        if (quantity <= 0 || available < quantity) {
            return false;
        }
        checkColdStore(key);
        stock.put(key, available - quantity);
        return true;
    }

    /** Puts reserved cakes back into stock. */
    public synchronized void putBack(String flavour, int quantity) {
        stock.merge(Flavour.key(flavour), quantity, Integer::sum);
    }

    /** Asks the scales in the cold store whether the cakes are there. */
    private void checkColdStore(String flavour) {
        try {
            Thread.sleep(3);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        }
    }
}
```

```java
// File: Flavour.java
import java.util.Locale;

/** Flavour names as people write them, turned into a key: no spaces at either end, all in lower case. */
public class Flavour {
    public static String key(String name) {
        return name.trim().toLowerCase(Locale.ROOT);
    }
}
```

```java
// File: Request.java
/** What the shop sends to the server. */
public class Request {
    public final String requestId;
    public final String customer;
    public final String flavour;
    public final int quantity;

    public Request(String requestId, String customer, String flavour, int quantity) {
        this.requestId = requestId;
        this.customer = customer;
        this.flavour = flavour;
        this.quantity = quantity;
    }
}
```

```java
// File: Reply.java
/** What the server sends back. */
public class Reply {
    public final boolean accepted;
    public final int orderNumber;   // 0 if not accepted

    public Reply(boolean accepted, int orderNumber) {
        this.accepted = accepted;
        this.orderNumber = orderNumber;
    }
}
```

```java
// File: Connection.java
import java.util.concurrent.TimeoutException;

/** The connection from the shop to the server. If no reply comes in time, there is a TimeoutException. */
public interface Connection {
    Reply send(Request request) throws TimeoutException;
}
```

```java
// File: Shop.java
import java.util.concurrent.TimeoutException;

/** The web shop: sends an order to the server and tries again if no reply comes. */
public class Shop {
    private static final int ATTEMPTS = 3;
    private final Connection connection;

    public Shop(Connection connection) {
        this.connection = connection;
    }

    /** The server's reply, or null if the last attempt got no reply either. */
    public Reply placeOrder(Request request) {
        for (int attempt = 1; attempt <= ATTEMPTS; attempt++) {
            try {
                return connection.send(request);
            } catch (TimeoutException e) {
                // no reply: try again
            }
        }
        return null;
    }
}
```

```java
// File: OrderServer.java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/** Accepts the shop's orders, books them and cancels them. */
public class OrderServer {
    private final Warehouse warehouse;
    private final Map<Integer, Request> booked = new LinkedHashMap<>();
    private final Map<String, Reply> answered = new HashMap<>();
    private int nextNumber = 4711;

    public OrderServer(Warehouse warehouse) {
        this.warehouse = warehouse;
    }

    public synchronized Reply accept(Request request) {
        Reply earlier = answered.get(request.requestId);
        if (earlier != null) {
            return earlier;
        }
        Reply reply;
        if (!warehouse.reserve(request.flavour, request.quantity)) {
            reply = new Reply(false, 0);
        } else {
            int number = nextNumber++;
            booked.put(number, request);
            reply = new Reply(true, number);
        }
        answered.put(request.requestId, reply);
        return reply;
    }

    /** Cancels a booked order: the cakes go back into stock. false if there is no such order. */
    public synchronized boolean cancel(int number) {
        Request r = booked.remove(number);
        if (r == null) {
            return false;
        }
        warehouse.putBack(r.flavour, r.quantity);
        return true;
    }

    /** The booked orders for the drivers' list, in the order they were booked. */
    public synchronized List<String> orders() {
        List<String> out = new ArrayList<>();
        for (Map.Entry<Integer, Request> e : booked.entrySet()) {
            Request r = e.getValue();
            out.add(e.getKey() + " " + r.customer + " " + r.quantity + " x " + r.flavour);
        }
        return out;
    }
}
```

```java
// File: Label.java
import java.time.LocalDate;

/** A cake's label. */
public class Label {
    /** The last day of shelf life: a cake keeps for `days` days, the production day counts as the first day. */
    public static LocalDate bestBefore(LocalDate produced, int days) {
        return produced.plusDays(days - 1);
    }
}
```

```java
// File: DeliveryNote.java
/** The delivery note the driver takes along. */
public class DeliveryNote {
    /** An amount in pence as it appears on the delivery note: the pound sign, pounds, a point, two digits of pence. */
    public static String amount(long pence) {
        return "£" + (pence / 100) + "." + String.format("%02d", pence % 100);
    }

    public static String line(String flavour, int quantity, long unitPricePence) {
        return quantity + " x " + flavour + " at " + amount(unitPricePence) + " = " + amount(quantity * unitPricePence)
                + " (" + Warehouse.boxes(quantity) + " box" + (Warehouse.boxes(quantity) == 1 ? "" : "es") + ")";
    }
}
```

```java
// File: Prices.java
/** Prices for patisseries. Price list: 12 cakes or more in one order, 4 % volume discount; 24 cakes or more, 8 %. */
public class Prices {
    public static int discountPercent(int quantity) {
        if (quantity >= 24) {
            return 8;
        }
        if (quantity >= 12) {
            return 4;
        }
        return 0;
    }

    /** The net amount of an order in pence after volume discount; the discount rounded to whole pence, from half a penny upwards. */
    public static long netPence(int quantity, long unitPricePence) {
        long gross = quantity * unitPricePence;
        long discount = (gross * discountPercent(quantity) + 50) / 100;
        return gross - discount;
    }
}
```

This is what is reported:
- Dispatch: "For 7 cakes the delivery note says one box. The driver is then left standing there with a cake and no box."
````

</details>

Input files: [`Warehouse.java`](files/java/leicht-kartons/Warehouse.java) · [`Flavour.java`](files/java/leicht-kartons/Flavour.java) · [`Request.java`](files/java/leicht-kartons/Request.java) · [`Reply.java`](files/java/leicht-kartons/Reply.java) · [`Connection.java`](files/java/leicht-kartons/Connection.java) · [`Shop.java`](files/java/leicht-kartons/Shop.java) · [`OrderServer.java`](files/java/leicht-kartons/OrderServer.java) · [`Label.java`](files/java/leicht-kartons/Label.java) · [`DeliveryNote.java`](files/java/leicht-kartons/DeliveryNote.java) · [`Prices.java`](files/java/leicht-kartons/Prices.java)

**What counts as solved**

The project compiles and every hidden test prints its expected line:

```text
kartons: 1 1 1 2 2 3 0
einfach: true 4711 27 1
zuviel: false 30
```

A reference answer that passes is the case file's `solution` part.

### Medium: No discount at exactly 12

Case file: [`cases_en/java/mittel-mengenrabatt.case`](../../ai_serve_benchmark/cases_en/java/mittel-mengenrabatt.case). What it tests, in the case's own words: One limit is reported, both are wrong: at exactly 24 the second tier is missing too.

Sent with thinking on (the quick test's targeted mode). The complete request: [`request.json`](files/java/mittel-mengenrabatt/request.json).

<details><summary><b>User message</b> (7,687 characters)</summary>

````text
The warehouse program:

```java
// File: Warehouse.java
import java.util.HashMap;
import java.util.Map;

/** The stock in the cold store, per flavour, in cakes. */
public class Warehouse {
    public static final int BOX = 6;
    private final Map<String, Integer> stock = new HashMap<>();

    public Warehouse() {
        store("Classic", 5);
        store("Lemon & Poppy Seed", 30);
        store("Blueberry", 12);
    }

    /** How many boxes a delivery needs; a box holds BOX cakes. */
    public static int boxes(int quantity) {
        return (quantity + BOX - 1) / BOX;
    }

    public synchronized void store(String flavour, int quantity) {
        stock.merge(Flavour.key(flavour), quantity, Integer::sum);
    }

    public synchronized int stock(String flavour) {
        return stock.getOrDefault(Flavour.key(flavour), 0);
    }

    /** Reserves cakes for an order. false if there are not enough; the stock then stays as it was. */
    public synchronized boolean reserve(String flavour, int quantity) {
        String key = Flavour.key(flavour);
        int available = stock.getOrDefault(key, 0);
        if (quantity <= 0 || available < quantity) {
            return false;
        }
        checkColdStore(key);
        stock.put(key, available - quantity);
        return true;
    }

    /** Puts reserved cakes back into stock. */
    public synchronized void putBack(String flavour, int quantity) {
        stock.merge(Flavour.key(flavour), quantity, Integer::sum);
    }

    /** Asks the scales in the cold store whether the cakes are there. */
    private void checkColdStore(String flavour) {
        try {
            Thread.sleep(3);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        }
    }
}
```

```java
// File: Flavour.java
import java.util.Locale;

/** Flavour names as people write them, turned into a key: no spaces at either end, all in lower case. */
public class Flavour {
    public static String key(String name) {
        return name.trim().toLowerCase(Locale.ROOT);
    }
}
```

```java
// File: Request.java
/** What the shop sends to the server. */
public class Request {
    public final String requestId;
    public final String customer;
    public final String flavour;
    public final int quantity;

    public Request(String requestId, String customer, String flavour, int quantity) {
        this.requestId = requestId;
        this.customer = customer;
        this.flavour = flavour;
        this.quantity = quantity;
    }
}
```

```java
// File: Reply.java
/** What the server sends back. */
public class Reply {
    public final boolean accepted;
    public final int orderNumber;   // 0 if not accepted

    public Reply(boolean accepted, int orderNumber) {
        this.accepted = accepted;
        this.orderNumber = orderNumber;
    }
}
```

```java
// File: Connection.java
import java.util.concurrent.TimeoutException;

/** The connection from the shop to the server. If no reply comes in time, there is a TimeoutException. */
public interface Connection {
    Reply send(Request request) throws TimeoutException;
}
```

```java
// File: Shop.java
import java.util.concurrent.TimeoutException;

/** The web shop: sends an order to the server and tries again if no reply comes. */
public class Shop {
    private static final int ATTEMPTS = 3;
    private final Connection connection;

    public Shop(Connection connection) {
        this.connection = connection;
    }

    /** The server's reply, or null if the last attempt got no reply either. */
    public Reply placeOrder(Request request) {
        for (int attempt = 1; attempt <= ATTEMPTS; attempt++) {
            try {
                return connection.send(request);
            } catch (TimeoutException e) {
                // no reply: try again
            }
        }
        return null;
    }
}
```

```java
// File: OrderServer.java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/** Accepts the shop's orders, books them and cancels them. */
public class OrderServer {
    private final Warehouse warehouse;
    private final Map<Integer, Request> booked = new LinkedHashMap<>();
    private final Map<String, Reply> answered = new HashMap<>();
    private int nextNumber = 4711;

    public OrderServer(Warehouse warehouse) {
        this.warehouse = warehouse;
    }

    public synchronized Reply accept(Request request) {
        Reply earlier = answered.get(request.requestId);
        if (earlier != null) {
            return earlier;
        }
        Reply reply;
        if (!warehouse.reserve(request.flavour, request.quantity)) {
            reply = new Reply(false, 0);
        } else {
            int number = nextNumber++;
            booked.put(number, request);
            reply = new Reply(true, number);
        }
        answered.put(request.requestId, reply);
        return reply;
    }

    /** Cancels a booked order: the cakes go back into stock. false if there is no such order. */
    public synchronized boolean cancel(int number) {
        Request r = booked.remove(number);
        if (r == null) {
            return false;
        }
        warehouse.putBack(r.flavour, r.quantity);
        return true;
    }

    /** The booked orders for the drivers' list, in the order they were booked. */
    public synchronized List<String> orders() {
        List<String> out = new ArrayList<>();
        for (Map.Entry<Integer, Request> e : booked.entrySet()) {
            Request r = e.getValue();
            out.add(e.getKey() + " " + r.customer + " " + r.quantity + " x " + r.flavour);
        }
        return out;
    }
}
```

```java
// File: Label.java
import java.time.LocalDate;

/** A cake's label. */
public class Label {
    /** The last day of shelf life: a cake keeps for `days` days, the production day counts as the first day. */
    public static LocalDate bestBefore(LocalDate produced, int days) {
        return produced.plusDays(days - 1);
    }
}
```

```java
// File: DeliveryNote.java
/** The delivery note the driver takes along. */
public class DeliveryNote {
    /** An amount in pence as it appears on the delivery note: the pound sign, pounds, a point, two digits of pence. */
    public static String amount(long pence) {
        return "£" + (pence / 100) + "." + String.format("%02d", pence % 100);
    }

    public static String line(String flavour, int quantity, long unitPricePence) {
        return quantity + " x " + flavour + " at " + amount(unitPricePence) + " = " + amount(quantity * unitPricePence)
                + " (" + Warehouse.boxes(quantity) + " box" + (Warehouse.boxes(quantity) == 1 ? "" : "es") + ")";
    }
}
```

```java
// File: Prices.java
/** Prices for patisseries. Price list: 12 cakes or more in one order, 4 % volume discount; 24 cakes or more, 8 %. */
public class Prices {
    public static int discountPercent(int quantity) {
        if (quantity > 24) {
            return 8;
        }
        if (quantity > 12) {
            return 4;
        }
        return 0;
    }

    /** The net amount of an order in pence after volume discount; the discount rounded to whole pence, from half a penny upwards. */
    public static long netPence(int quantity, long unitPricePence) {
        long gross = quantity * unitPricePence;
        long discount = (gross * discountPercent(quantity) + 50) / 100;
        return gross - discount;
    }
}
```

This is what is reported:
- Accounts: "A patisserie ordered exactly 12 cakes and didn't get a volume discount. They've sent us the price list, and it says: 12 cakes or more, 4 %."
````

</details>

Input files: [`Warehouse.java`](files/java/mittel-mengenrabatt/Warehouse.java) · [`Flavour.java`](files/java/mittel-mengenrabatt/Flavour.java) · [`Request.java`](files/java/mittel-mengenrabatt/Request.java) · [`Reply.java`](files/java/mittel-mengenrabatt/Reply.java) · [`Connection.java`](files/java/mittel-mengenrabatt/Connection.java) · [`Shop.java`](files/java/mittel-mengenrabatt/Shop.java) · [`OrderServer.java`](files/java/mittel-mengenrabatt/OrderServer.java) · [`Label.java`](files/java/mittel-mengenrabatt/Label.java) · [`DeliveryNote.java`](files/java/mittel-mengenrabatt/DeliveryNote.java) · [`Prices.java`](files/java/mittel-mengenrabatt/Prices.java)

**What counts as solved**

The project compiles and every hidden test prints its expected line:

```text
rabatt: 24090 25229 48245 48245 42550
einfach: true 4711 27 1
```

A reference answer that passes is the case file's `solution` part.

### Hard: The same order twice

Case file: [`cases_en/java/schwer-doppelt-gebucht.case`](../../ai_serve_benchmark/cases_en/java/schwer-doppelt-gebucht.case). What it tests, in the case's own words: The shop repeats after a timeout, the server books again; two copies arriving at the same time must also be booked only once, but two real orders twice.

Sent with thinking on (the quick test's targeted mode). The complete request: [`request.json`](files/java/schwer-doppelt-gebucht/request.json).

<details><summary><b>User message</b> (7,400 characters)</summary>

````text
The warehouse program:

```java
// File: Warehouse.java
import java.util.HashMap;
import java.util.Map;

/** The stock in the cold store, per flavour, in cakes. */
public class Warehouse {
    public static final int BOX = 6;
    private final Map<String, Integer> stock = new HashMap<>();

    public Warehouse() {
        store("Classic", 5);
        store("Lemon & Poppy Seed", 30);
        store("Blueberry", 12);
    }

    /** How many boxes a delivery needs; a box holds BOX cakes. */
    public static int boxes(int quantity) {
        return (quantity + BOX - 1) / BOX;
    }

    public synchronized void store(String flavour, int quantity) {
        stock.merge(Flavour.key(flavour), quantity, Integer::sum);
    }

    public synchronized int stock(String flavour) {
        return stock.getOrDefault(Flavour.key(flavour), 0);
    }

    /** Reserves cakes for an order. false if there are not enough; the stock then stays as it was. */
    public synchronized boolean reserve(String flavour, int quantity) {
        String key = Flavour.key(flavour);
        int available = stock.getOrDefault(key, 0);
        if (quantity <= 0 || available < quantity) {
            return false;
        }
        checkColdStore(key);
        stock.put(key, available - quantity);
        return true;
    }

    /** Puts reserved cakes back into stock. */
    public synchronized void putBack(String flavour, int quantity) {
        stock.merge(Flavour.key(flavour), quantity, Integer::sum);
    }

    /** Asks the scales in the cold store whether the cakes are there. */
    private void checkColdStore(String flavour) {
        try {
            Thread.sleep(3);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        }
    }
}
```

```java
// File: Flavour.java
import java.util.Locale;

/** Flavour names as people write them, turned into a key: no spaces at either end, all in lower case. */
public class Flavour {
    public static String key(String name) {
        return name.trim().toLowerCase(Locale.ROOT);
    }
}
```

```java
// File: Request.java
/** What the shop sends to the server. */
public class Request {
    public final String requestId;
    public final String customer;
    public final String flavour;
    public final int quantity;

    public Request(String requestId, String customer, String flavour, int quantity) {
        this.requestId = requestId;
        this.customer = customer;
        this.flavour = flavour;
        this.quantity = quantity;
    }
}
```

```java
// File: Reply.java
/** What the server sends back. */
public class Reply {
    public final boolean accepted;
    public final int orderNumber;   // 0 if not accepted

    public Reply(boolean accepted, int orderNumber) {
        this.accepted = accepted;
        this.orderNumber = orderNumber;
    }
}
```

```java
// File: Connection.java
import java.util.concurrent.TimeoutException;

/** The connection from the shop to the server. If no reply comes in time, there is a TimeoutException. */
public interface Connection {
    Reply send(Request request) throws TimeoutException;
}
```

```java
// File: Shop.java
import java.util.concurrent.TimeoutException;

/** The web shop: sends an order to the server and tries again if no reply comes. */
public class Shop {
    private static final int ATTEMPTS = 3;
    private final Connection connection;

    public Shop(Connection connection) {
        this.connection = connection;
    }

    /** The server's reply, or null if the last attempt got no reply either. */
    public Reply placeOrder(Request request) {
        for (int attempt = 1; attempt <= ATTEMPTS; attempt++) {
            try {
                return connection.send(request);
            } catch (TimeoutException e) {
                // no reply: try again
            }
        }
        return null;
    }
}
```

```java
// File: OrderServer.java
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/** Accepts the shop's orders, books them and cancels them. */
public class OrderServer {
    private final Warehouse warehouse;
    private final Map<Integer, Request> booked = new LinkedHashMap<>();
    private int nextNumber = 4711;

    public OrderServer(Warehouse warehouse) {
        this.warehouse = warehouse;
    }

    public Reply accept(Request request) {
        if (!warehouse.reserve(request.flavour, request.quantity)) {
            return new Reply(false, 0);
        }
        int number;
        synchronized (this) {
            number = nextNumber++;
            booked.put(number, request);
        }
        return new Reply(true, number);
    }

    /** Cancels a booked order: the cakes go back into stock. false if there is no such order. */
    public synchronized boolean cancel(int number) {
        Request r = booked.remove(number);
        if (r == null) {
            return false;
        }
        warehouse.putBack(r.flavour, r.quantity);
        return true;
    }

    /** The booked orders for the drivers' list, in the order they were booked. */
    public synchronized List<String> orders() {
        List<String> out = new ArrayList<>();
        for (Map.Entry<Integer, Request> e : booked.entrySet()) {
            Request r = e.getValue();
            out.add(e.getKey() + " " + r.customer + " " + r.quantity + " x " + r.flavour);
        }
        return out;
    }
}
```

```java
// File: Label.java
import java.time.LocalDate;

/** A cake's label. */
public class Label {
    /** The last day of shelf life: a cake keeps for `days` days, the production day counts as the first day. */
    public static LocalDate bestBefore(LocalDate produced, int days) {
        return produced.plusDays(days - 1);
    }
}
```

```java
// File: DeliveryNote.java
/** The delivery note the driver takes along. */
public class DeliveryNote {
    /** An amount in pence as it appears on the delivery note: the pound sign, pounds, a point, two digits of pence. */
    public static String amount(long pence) {
        return "£" + (pence / 100) + "." + String.format("%02d", pence % 100);
    }

    public static String line(String flavour, int quantity, long unitPricePence) {
        return quantity + " x " + flavour + " at " + amount(unitPricePence) + " = " + amount(quantity * unitPricePence)
                + " (" + Warehouse.boxes(quantity) + " box" + (Warehouse.boxes(quantity) == 1 ? "" : "es") + ")";
    }
}
```

```java
// File: Prices.java
/** Prices for patisseries. Price list: 12 cakes or more in one order, 4 % volume discount; 24 cakes or more, 8 %. */
public class Prices {
    public static int discountPercent(int quantity) {
        if (quantity >= 24) {
            return 8;
        }
        if (quantity >= 12) {
            return 4;
        }
        return 0;
    }

    /** The net amount of an order in pence after volume discount; the discount rounded to whole pence, from half a penny upwards. */
    public static long netPence(int quantity, long unitPricePence) {
        long gross = quantity * unitPricePence;
        long discount = (gross * discountPercent(quantity) + 50) / 100;
        return gross - discount;
    }
}
```

This is what is reported:
- Customer service: "Some patisseries get the same order delivered and invoiced twice. They say the shop hung for a long time while they were ordering."
````

</details>

Input files: [`Warehouse.java`](files/java/schwer-doppelt-gebucht/Warehouse.java) · [`Flavour.java`](files/java/schwer-doppelt-gebucht/Flavour.java) · [`Request.java`](files/java/schwer-doppelt-gebucht/Request.java) · [`Reply.java`](files/java/schwer-doppelt-gebucht/Reply.java) · [`Connection.java`](files/java/schwer-doppelt-gebucht/Connection.java) · [`Shop.java`](files/java/schwer-doppelt-gebucht/Shop.java) · [`OrderServer.java`](files/java/schwer-doppelt-gebucht/OrderServer.java) · [`Label.java`](files/java/schwer-doppelt-gebucht/Label.java) · [`DeliveryNote.java`](files/java/schwer-doppelt-gebucht/DeliveryNote.java) · [`Prices.java`](files/java/schwer-doppelt-gebucht/Prices.java)

**What counts as solved**

The project compiles and every hidden test prints its expected line:

```text
antwort_verloren: true 4711 8 2
anfrage_verloren: true 4711 9 1
doppelt_zugleich: 9 1 true
zwei_bestellungen: 6 2 true
einfach: true 4711 27 1
gleichzeitig: 5 0
```

A reference answer that passes is the case file's `solution` part.
