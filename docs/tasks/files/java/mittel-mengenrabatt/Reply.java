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
