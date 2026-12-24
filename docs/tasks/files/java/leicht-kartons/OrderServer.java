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
