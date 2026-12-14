(() => {
  const eventName = "reservation:updated";
  const channel = "BroadcastChannel" in window
    ? new BroadcastChannel("reservation-platform-bookings")
    : null;
  const instanceId = `${Date.now()}-${Math.random().toString(36).slice(2)}`;

  function dispatch(detail) {
    window.dispatchEvent(new CustomEvent(eventName, { detail }));
  }

  if (channel) {
    channel.addEventListener("message", (event) => dispatch(event.data));
  }

  window.reservationSync = {
    instanceId,
    publish(detail = {}) {
      const message = { ...detail, source: instanceId, timestamp: Date.now() };
      dispatch(message);
      if (channel) {
        channel.postMessage(message);
      } else {
        window.localStorage.setItem(
          "reservation-platform-booking-update",
          JSON.stringify(message)
        );
      }
    },
    subscribe(handler) {
      const listener = (event) => handler(event.detail);
      window.addEventListener(eventName, listener);
      return () => window.removeEventListener(eventName, listener);
    },
  };

  if (!channel) {
    window.addEventListener("storage", (event) => {
      if (event.key === "reservation-platform-booking-update" && event.newValue) {
        dispatch(JSON.parse(event.newValue));
      }
    });
  }

  document.addEventListener("DOMContentLoaded", () => {
    if (document.querySelector('[data-reservation-sync="true"]')) {
      window.reservationSync.publish({ type: "booking-cancelled" });
    }
  });
})();
