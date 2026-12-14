(() => {
  const storageKey = "reservation-platform-favorites";
  const eventName = "place-favorites:changed";
  const channel = "BroadcastChannel" in window
    ? new BroadcastChannel("reservation-platform-favorites")
    : null;

  function readFavorites() {
    return new Set(
      (window.localStorage.getItem(storageKey) || "").split(",").filter(Boolean)
    );
  }

  function announce(ids, remote) {
    const detail = { ids, remote };
    window.dispatchEvent(new CustomEvent(eventName, { detail }));
    if (!remote && channel) channel.postMessage(ids);
  }

  if (channel) {
    channel.addEventListener("message", (event) => announce(event.data, true));
  } else {
    window.addEventListener("storage", (event) => {
      if (event.key === storageKey) {
        announce((event.newValue || "").split(",").filter(Boolean), true);
      }
    });
  }

  window.placeFavorites = {
    all: readFavorites,
    isFavorite: (id) => readFavorites().has(String(id)),
    toggle(id) {
      const favorites = readFavorites();
      const key = String(id);
      if (favorites.has(key)) {
        favorites.delete(key);
      } else {
        favorites.add(key);
      }
      const ids = Array.from(favorites);
      window.localStorage.setItem(storageKey, ids.join(","));
      announce(ids, false);
      return favorites.has(key);
    },
    subscribe(handler) {
      const listener = (event) => handler(new Set(event.detail.ids));
      window.addEventListener(eventName, listener);
      return () => window.removeEventListener(eventName, listener);
    },
  };

  document.addEventListener("DOMContentLoaded", () => {
    const buttons = document.querySelectorAll("[data-place-favorite]");

    function updateButton(button, favorites) {
      const isFavorite = favorites.has(button.dataset.placeId);
      button.setAttribute("aria-pressed", String(isFavorite));
      button.setAttribute(
        "aria-label",
        `${isFavorite ? "Retirer" : "Ajouter"} ${button.dataset.placeName} ${isFavorite ? "des" : "aux"} favoris`
      );
      button.title = isFavorite ? "Retirer des favoris" : "Ajouter aux favoris";
      button.textContent = isFavorite ? "♥" : "♡";
    }

    buttons.forEach((button) => {
      updateButton(button, readFavorites());
      button.addEventListener("click", (event) => {
        event.preventDefault();
        event.stopPropagation();
        window.placeFavorites.toggle(button.dataset.placeId);
      });
    });

    window.placeFavorites.subscribe((favorites) => {
      buttons.forEach((button) => updateButton(button, favorites));
    });
  });
})();
