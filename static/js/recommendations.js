(() => {
  const csrfToken = document.querySelector("[name=csrfmiddlewaretoken]")?.value;

  function addRecommendedMarker(widget, result, position) {
    if (!window.placeMap || !window.L || !Number.isFinite(result.latitude) ||
        !Number.isFinite(result.longitude)) return;
    const markers = window.recommendationMarkers || (window.recommendationMarkers = {});
    if (markers[result.place_id]) return;

    const marker = window.L.circleMarker([result.latitude, result.longitude], {
      radius: 9,
      color: "#5a43cc",
      fillColor: "#b197fc",
      fillOpacity: 0.95,
      weight: 3
    }).addTo(window.placeMap);
    const popup = document.createElement("div");
    const title = document.createElement("strong");
    title.textContent = result.name;
    const link = document.createElement("a");
    link.href = result.url;
    link.textContent = "Réserver";
    link.className = "d-block mt-1";
    link.addEventListener("click", () => recordClick(widget, result, position));
    popup.append(title, link);
    marker.bindPopup(popup);
    markers[result.place_id] = marker;
  }

  function recordClick(widget, result, position) {
    fetch(widget.dataset.clickEndpoint, {
      method: "POST",
      credentials: "same-origin",
      keepalive: true,
      headers: {
        "Content-Type": "application/json",
        "X-CSRFToken": csrfToken || ""
      },
      body: JSON.stringify({ place_id: result.place_id, position })
    }).then(response => {
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
    }).catch(error => {
      console.error("Impossible d’enregistrer le clic de recommandation.", error);
    });
  }

  function createCard(widget, result, position) {
    const card = document.createElement("article");
    card.className = "recommendation-card";
    const details = document.createElement("div");
    const badge = document.createElement("span");
    badge.className = "badge rounded-pill bg-primary-subtle text-primary-emphasis";
    badge.textContent = result.category;
    const title = document.createElement("h3");
    title.textContent = result.name;
    const rating = document.createElement("p");
    rating.textContent = result.rating === null
      ? "Nouveau · pas encore d’avis"
      : `★ ${result.rating.toFixed(1)}${result.review_count ? ` (${result.review_count})` : ""}`;
    const distance = result.distance_km === null
      ? null
      : document.createElement("p");
    if (distance) distance.textContent = `À ${result.distance_km.toFixed(1)} km`;
    const reason = document.createElement("p");
    reason.className = "recommendation-reason";
    reason.textContent = (result.reasons || [])
      .filter(item => result.distance_km === null || !item.startsWith("À "))
      .join(" · ");
    details.append(badge, title, rating);
    if (distance) details.append(distance);
    details.append(reason);

    const link = document.createElement("a");
    link.href = result.url;
    link.className = "btn btn-sm btn-primary align-self-start";
    link.textContent = "Réserver";
    link.addEventListener("click", () => recordClick(widget, result, position));
    card.append(details, link);
    return card;
  }

  async function loadRecommendations(widget) {
    const message = widget.querySelector("[data-recommendation-message]");
    const spinner = widget.querySelector("[data-recommendation-spinner]");
    const container = widget.querySelector("[data-recommendation-cards]");
    const endpoint = new URL(widget.dataset.endpoint, window.location.origin);
    endpoint.searchParams.set("k", widget.dataset.k || "6");
    if (widget.dataset.lat && widget.dataset.lng) {
      endpoint.searchParams.set("lat", widget.dataset.lat);
      endpoint.searchParams.set("lng", widget.dataset.lng);
    }

    try {
      const response = await fetch(endpoint, { headers: { Accept: "application/json" } });
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.error || `HTTP ${response.status}`);
      const results = payload.results || [];
      if (!results.length) {
        spinner.hidden = true;
        message.textContent = "Aucun lieu recommandé n’a de créneau libre dans les 7 prochains jours.";
        return;
      }
      const cards = document.createDocumentFragment();
      results.forEach((result, index) => {
        cards.append(createCard(widget, result, index + 1));
        addRecommendedMarker(widget, result, index + 1);
      });
      container.replaceChildren(cards);
      spinner.hidden = true;
      message.textContent = "Des lieux choisis selon vos préférences, vos avis et les disponibilités.";
    } catch (error) {
      spinner.hidden = true;
      message.textContent = "Les recommandations sont momentanément indisponibles.";
      console.error("Échec du chargement des recommandations.", error);
    }
  }

  document.querySelectorAll("[data-recommendation-widget]").forEach(loadRecommendations);
})();
