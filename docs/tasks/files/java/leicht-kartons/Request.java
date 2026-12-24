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
