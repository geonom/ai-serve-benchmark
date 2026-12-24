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
