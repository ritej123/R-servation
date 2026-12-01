document.addEventListener("DOMContentLoaded", () => {
  const section = document.getElementById("reviews");
  const form = document.getElementById("review-form");
  if (!section || !form) return; // visiteur non connecté : rien à faire

  const stars = [...form.querySelectorAll(".star-btn")];
  const comment = document.getElementById("review-comment");
  const submit = document.getElementById("review-submit");
  const deleteBtn = document.getElementById("review-delete");
  const title = document.getElementById("review-title");
  const feedback = document.getElementById("review-feedback");
  const list = document.getElementById("review-list");
  const myId = form.dataset.userId;
  let rating = parseInt(form.dataset.rating, 10) || 0;

  function goToLogin() {
    const next = encodeURIComponent(window.location.pathname);
    window.location.href = `${section.dataset.loginUrl}?next=${next}`;
  }

  async function post(url, body) {
    const res = await fetch(url, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-CSRFToken": section.dataset.csrf,
      },
      body: JSON.stringify(body || {}),
    });
    const data = await res.json().catch(() => ({}));
    return { ok: res.ok, status: res.status, data };
  }

  function setFeedback(text, kind) {
    feedback.className = `small mt-2 text-${kind}`;
    feedback.textContent = text;
  }

  // Colore les étoiles jusqu'à la valeur donnée
  function paint(value) {
    stars.forEach((s) =>
      s.classList.toggle("active", parseInt(s.dataset.value, 10) <= value)
    );
  }

  // Adapte le formulaire selon que l'utilisateur a déjà un avis ou non
  function setHasReview(has) {
    submit.textContent = has ? "Mettre à jour" : "Publier";
    title.textContent = has ? "Modifier votre avis" : "Donner votre avis";
    deleteBtn.hidden = !has;
  }

  // Moyenne et compteur en direct
  function updateStats(data) {
    document.getElementById("avg-stars").style.setProperty("--rating", data.average);
    document.getElementById("avg-value").textContent = data.count
      ? data.average.toFixed(1).replace(".", ",")
      : "–";
    document.getElementById("review-count").textContent = data.count;
  }

  // Construit un avis dans la liste (textContent : pas d'injection HTML)
  function renderReview(r) {
    const item = document.createElement("div");
    item.className = "border-bottom py-3 review-item";
    item.dataset.userId = r.userId;

    const head = document.createElement("div");
    head.className = "d-flex align-items-center gap-2";

    const name = document.createElement("strong");
    name.textContent = r.username;

    const starsEl = document.createElement("span");
    starsEl.className = "stars";
    starsEl.style.setProperty("--rating", r.rating);

    const date = document.createElement("small");
    date.className = "text-muted";
    date.textContent = r.date;

    head.append(name, starsEl, date);
    item.append(head);

    if (r.comment) {
      const p = document.createElement("p");
      p.className = "mb-0 mt-1";
      p.style.whiteSpace = "pre-line";
      p.textContent = r.comment;
      item.append(p);
    }
    return item;
  }

  // --- Étoiles cliquables ---
  paint(rating);
  submit.disabled = rating === 0;

  stars.forEach((s) => {
    const value = parseInt(s.dataset.value, 10);
    s.addEventListener("mouseenter", () => paint(value)); // aperçu au survol
    s.addEventListener("mouseleave", () => paint(rating));
    s.addEventListener("click", () => {
      rating = value;
      paint(rating);
      submit.disabled = false;
    });
  });

  // --- Publier / mettre à jour ---
  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    submit.disabled = true;
    setFeedback("Envoi…", "muted");

    try {
      const { ok, status, data } = await post(section.dataset.reviewUrl, {
        rating,
        comment: comment.value,
      });
      if (status === 401) return goToLogin();
      if (!ok) throw new Error(data.error || "Une erreur est survenue.");

      updateStats(data);
      document.getElementById("no-reviews")?.remove();
      list.querySelector(`.review-item[data-user-id="${data.review.userId}"]`)?.remove();
      list.prepend(renderReview(data.review));

      setHasReview(true);
      setFeedback(
        data.created ? "Merci pour votre avis !" : "Votre avis a été mis à jour.",
        "success"
      );
    } catch (err) {
      setFeedback(err.message, "danger");
    } finally {
      submit.disabled = false;
    }
  });

  // --- Supprimer mon avis ---
  deleteBtn.addEventListener("click", async () => {
    if (!confirm("Supprimer votre avis ?")) return;

    const { ok, status, data } = await post(section.dataset.deleteUrl);
    if (status === 401) return goToLogin();
    if (!ok) return setFeedback(data.error || "Une erreur est survenue.", "danger");

    updateStats(data);
    list.querySelector(`.review-item[data-user-id="${myId}"]`)?.remove();
    if (!list.querySelector(".review-item")) {
      const p = document.createElement("p");
      p.id = "no-reviews";
      p.className = "text-muted";
      p.textContent = "Aucun avis pour le moment.";
      list.append(p);
    }

    // Réinitialise le formulaire
    rating = 0;
    paint(0);
    comment.value = "";
    submit.disabled = true;
    setHasReview(false);
    setFeedback("Votre avis a été supprimé.", "success");
  });
});