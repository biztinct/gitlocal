import { session } from "@web/session";

// A different person can sign in straight to the office without visiting /my.
try {
    const account = JSON.parse(localStorage.getItem("pbme.account"));
    if (account && session.uid && account.owner !== session.uid) {
        localStorage.removeItem("pbme.home");
        localStorage.removeItem("pbme.account");
    }
} catch { /* No offline storage in this browser. */ }
