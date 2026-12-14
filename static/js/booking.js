document.addEventListener("DOMContentLoaded", () => {
  const el = document.getElementById("calendar");
  if (!el) return;

  const authenticated = el.dataset.authenticated === "true";
  const msgBox = document.getElementById("booking-message");

  function showMessage(text, type) {
    msgBox.className = `alert alert-${type}`;
    msgBox.textContent = text;
  }

  function goToLogin() {
    const next = encodeURIComponent(window.location.pathname);
    window.location.href = `${el.dataset.loginUrl}?next=${next}`;
  }

  async function post(url, body) {
    const res = await fetch(url, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-CSRFToken": el.dataset.csrf,
      },
      body: JSON.stringify(body || {}),
    });
    const data = await res.json().catch(() => ({}));
    return { ok: res.ok, status: res.status, data };
  }

  const calendar = new FullCalendar.Calendar(el, {
    locale: "fr",
    initialView: window.innerWidth < 768 ? "timeGridDay" : "timeGridWeek",
    headerToolbar: {
      left: "prev,next today",
      center: "title",
      right: "timeGridWeek,timeGridDay",
    },
    allDaySlot: false,
    nowIndicator: true,
    height: "auto",
    slotMinTime: el.dataset.open,
    slotMaxTime: el.dataset.close,
    slotDuration: { minutes: parseInt(el.dataset.slotMinutes, 10) },

    // Chargement des créneaux depuis notre API
    events: (info, success, failure) => {
      const params = new URLSearchParams({
        start: info.startStr.slice(0, 10),
        end: info.endStr.slice(0, 10),
      });
      fetch(`${el.dataset.eventsUrl}?${params}`)
        .then((r) => (r.ok ? r.json() : Promise.reject(new Error("Erreur de chargement"))))
        .then(success)
        .catch(failure);
    },

    // Clic sur un créneau
    eventClick: async (info) => {
      const { type, slot, bookingId } = info.event.extendedProps;
      const when = info.event.start.toLocaleString("fr-FR", {
        dateStyle: "full",
        timeStyle: "short",
      });

      if (type === "available") {
        if (!authenticated) return goToLogin();
        if (!confirm(`Réserver ce créneau : ${when} ?`)) return;
        const { ok, status, data } = await post(el.dataset.bookUrl, { slot });
        if (status === 401) return goToLogin();
        if (ok) {
          window.reservationSync.publish({
            type: "booking-created",
            placeId: el.dataset.placeId,
          });
        }
        showMessage(
          ok ? "Réservation confirmée." : data.error || "Une erreur est survenue.",
          ok ? "success" : "danger"
        );
      } else if (type === "mine") {
        if (!confirm(`Annuler votre réservation du ${when} ?`)) return;
        const url = el.dataset.cancelUrl.replace("/0/", `/${bookingId}/`);
        const { ok, data } = await post(url);
        if (ok) {
          window.reservationSync.publish({
            type: "booking-cancelled",
            placeId: el.dataset.placeId,
          });
        }
        showMessage(
          ok ? "Réservation annulée." : data.error || "Une erreur est survenue.",
          ok ? "success" : "danger"
        );
      } else {
        showMessage("Ce créneau est déjà réservé.", "warning");
        return;
      }

    },
  });

  calendar.render();
  window.reservationSync.subscribe((update) => {
    if (!update.placeId || String(update.placeId) === el.dataset.placeId) {
      calendar.refetchEvents();
    }
  });
  window.setInterval(() => {
    if (document.visibilityState === "visible") calendar.refetchEvents();
  }, 30000);
});