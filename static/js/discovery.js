document.addEventListener("DOMContentLoaded", () => {
  const queryInput = document.getElementById("place-query");
  const categorySelect = document.getElementById("place-category");
  const favoritesFilter = document.getElementById("favorites-filter");
  const sortSelect = document.getElementById("place-sort");
  const resultsCount = document.getElementById("results-count");
  const favoriteCount = document.getElementById("favorite-count");
  const emptyState = document.getElementById("live-empty-state");
  const list = document.querySelector(".list-group");
  const items = Array.from(document.querySelectorAll(".place-item"));
  let favorites = window.placeFavorites.all();
  let favoritesOnly = false;

  const normalize = (value) => value
    .toLocaleLowerCase("fr")
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "");

  function updateFavoriteCount() {
    let visibleFavorites = 0;
    items.forEach((item) => {
      if (favorites.has(item.dataset.id)) visibleFavorites += 1;
    });
    favoriteCount.textContent = visibleFavorites;
  }

  function applyFilters() {
    const query = normalize(queryInput.value.trim());
    const category = categorySelect.value;
    let visibleCount = 0;

    items.forEach((item) => {
      const searchableText = normalize(
        `${item.querySelector(".place-name").textContent} ${item.querySelector(".place-meta").textContent}`
      );
      const matches = searchableText.includes(query)
        && (!category || item.dataset.category === category)
        && (!favoritesOnly || favorites.has(item.dataset.id));

      item.classList.toggle("is-filtered-out", !matches);
      if (matches) visibleCount += 1;

      const marker = window.placeMarkers && window.placeMarkers[item.dataset.id];
      if (marker && window.placeMap) {
        if (matches && !window.placeMap.hasLayer(marker)) marker.addTo(window.placeMap);
        if (!matches && window.placeMap.hasLayer(marker)) window.placeMap.removeLayer(marker);
      }
    });

    emptyState.classList.toggle("d-none", visibleCount > 0);
    resultsCount.textContent = `${visibleCount} lieu${visibleCount === 1 ? "" : "x"} affiché${visibleCount === 1 ? "" : "s"}`;
  }

  function sortPlaces() {
    const sortByRating = sortSelect.value === "rating";
    items.sort((a, b) => {
      if (sortByRating) {
        const ratingDifference = Number(b.dataset.rating) - Number(a.dataset.rating);
        if (ratingDifference) return ratingDifference;
      }
      return a.dataset.name.localeCompare(b.dataset.name, "fr");
    });
    items.forEach((item) => list.appendChild(item));
  }

  queryInput.addEventListener("input", applyFilters);
  categorySelect.addEventListener("change", applyFilters);
  sortSelect.addEventListener("change", () => {
    sortPlaces();
    applyFilters();
  });
  favoritesFilter.addEventListener("click", () => {
    favoritesOnly = !favoritesOnly;
    favoritesFilter.setAttribute("aria-pressed", String(favoritesOnly));
    applyFilters();
  });

  window.placeFavorites.subscribe((updatedFavorites) => {
    favorites = updatedFavorites;
    updateFavoriteCount();
    applyFilters();
  });
  updateFavoriteCount();
  applyFilters();
});
