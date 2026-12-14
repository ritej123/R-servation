document.addEventListener("DOMContentLoaded", () => {
  const shareButton = document.getElementById("share-place");
  if (!shareButton) return;

  const feedback = document.getElementById("share-feedback");
  const shareData = {
    title: document.title,
    text: "Découvrez ce lieu et ses créneaux disponibles.",
    url: shareButton.dataset.shareUrl,
  };

  shareButton.addEventListener("click", async () => {
    feedback.textContent = "";
    try {
      if (navigator.share) {
        await navigator.share(shareData);
        feedback.textContent = "Merci d'avoir partagé ce lieu.";
      } else if (navigator.clipboard) {
        await navigator.clipboard.writeText(shareData.url);
        feedback.textContent = "Lien copié. Partagez-le avec vos proches.";
      } else {
        feedback.textContent = `Copiez ce lien : ${shareData.url}`;
      }
    } catch (error) {
      if (error.name !== "AbortError") {
        feedback.textContent = "Le partage a échoué. Réessayez dans un instant.";
      }
    }
  });
});
