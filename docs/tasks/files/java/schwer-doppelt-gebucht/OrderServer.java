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
