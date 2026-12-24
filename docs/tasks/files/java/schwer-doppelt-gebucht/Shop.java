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
