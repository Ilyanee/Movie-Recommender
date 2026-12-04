/* FilmLane - Recherche, notation, recommandations (optimisé) */
document.addEventListener("DOMContentLoaded", () => {
  const searchInput = document.getElementById("search-input");
  const btnMic = document.getElementById("btn-mic");
  const moviesContainer = document.getElementById("movies-grid");
  const searchEmpty = document.getElementById("search-empty");
  const autocompleteList = document.getElementById("autocomplete-list");
  const overlayRating = document.getElementById("overlay-rating");
  const overlayReco   = document.getElementById("overlay-reco");
  const closeRating = document.getElementById("close-rating");
  const closeReco   = document.getElementById("close-reco");
  const btnSeeReco  = document.getElementById("btn-see-reco");
  const starsContainer = document.getElementById("stars");
  const ratingResult   = document.getElementById("rating-result");
  const currentMovieTitle = document.getElementById("current-movie-title");
  const currentMovieImg   = document.getElementById("current-movie-img");
  const recoGrid   = document.getElementById("reco-grid");
  const recoTitle  = document.getElementById("reco-title");
  const recoMovie  = document.getElementById("reco-movie");
  const recoRating = document.getElementById("reco-rating");

  let selectedRating = 0;
  let currentMovie   = null;
  let debounceTimer  = null;

  // ---------- Render avec DocumentFragment (performance) ----------
  function renderMovies(films) {
    if (!moviesContainer) return; // page sans grille (movie-detail.html)
    moviesContainer.innerHTML = "";
    if (films.length === 0) {
      if (searchEmpty) searchEmpty.style.display = "block";
      if (autocompleteList) autocompleteList.classList.remove("show");
      return;
    }
    if (searchEmpty) searchEmpty.style.display = "none";
    if (autocompleteList) autocompleteList.classList.remove("show");

    const fragment = document.createDocumentFragment();
    films.forEach((film) => {
      const card = document.createElement("article");
      card.className = "movie-card-dynamic";
      card.innerHTML = `<div class="card-img"><img src="${film.image}" alt="${film.title}" loading="lazy" onerror="this.src='images/movie-1.png'"></div><div class="card-info"><h3 class="card-title">${film.title}</h3><div class="card-meta"><span>${film.year}</span><span class="card-rating">${film.rating} / 5</span></div><span style="font-size:12px;color:#bdbdbd;display:block;margin-top:4px;">${film.genre}</span></div>`;
      card.style.cursor = "pointer";
      card.addEventListener("click", () => openRatingModal(film));
      fragment.appendChild(card);
    });
    moviesContainer.appendChild(fragment);
  }

  // ---------- Afficher l'autocomplete ----------
  function showAutocomplete(films, q) {
    if (!autocompleteList) return;
    autocompleteList.innerHTML = "";
    if (!q || films.length === 0) {
      autocompleteList.classList.remove("show");
      return;
    }
    const top = films.slice(0, 6);
    const fragment = document.createDocumentFragment();
    top.forEach((film) => {
      const li = document.createElement("li");
      li.className = "autocomplete-item";
      li.innerHTML = `<img src="${film.image}" alt="${film.title}" loading="lazy" onerror="this.src='images/movie-1.png'"><div class="autocomplete-item-info"><div class="autocomplete-item-title">${film.title}</div><div class="autocomplete-item-meta">${film.genre} &#8226; ${film.year}</div></div>`;
      li.addEventListener("click", (ev) => {
        ev.preventDefault();
        ev.stopPropagation();
        if (searchInput) searchInput.value = film.title;
        autocompleteList.classList.remove("show");
        renderMovies([film]);
      });
      fragment.appendChild(li);
    });
    autocompleteList.appendChild(fragment);
    autocompleteList.classList.add("show");
  }

  // ---------- Fermer autocomplete au clic dehors ----------
  document.addEventListener("click", (e) => {
    if (!autocompleteList) return;
    if (!searchInput.contains(e.target) && !autocompleteList.contains(e.target)) {
      autocompleteList.classList.remove("show");
    }
  });

  // ---------- Recherche texte avec debounce ----------
  if (searchInput) {
    searchInput.addEventListener("input", (e) => {
      const q = e.target.value.toLowerCase().trim();
      clearTimeout(debounceTimer);
      debounceTimer = setTimeout(() => {
        if (!q) {
          renderMovies(FILMS);
          if (autocompleteList) autocompleteList.classList.remove("show");
          return;
        }
        const filtered = FILMS.filter(f =>
          f.title.toLowerCase().includes(q) ||
          f.genre.toLowerCase().includes(q)
        );
        renderMovies(filtered);
        showAutocomplete(filtered, q);
      }, 150);
    });
  }

  // ---------- Recherche vocale (Web Speech API) ----------
  const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  let recognition = null;
  if (SpeechRecognition && btnMic) {
    recognition = new SpeechRecognition();
    recognition.lang = "fr-FR";
    recognition.interimResults = false;
    recognition.maxAlternatives = 1;
    btnMic.addEventListener("click", () => {
      if (recognition) {
        recognition.start();
        btnMic.classList.add("listening");
        btnMic.title = "Dites le titre du film...";
      }
    });
    recognition.onresult = (event) => {
      const transcript = event.results[0][0].transcript;
      if (searchInput) searchInput.value = transcript;
      const q = transcript.toLowerCase().trim();
      clearTimeout(debounceTimer);
      debounceTimer = setTimeout(() => {
        const filtered = FILMS.filter(f =>
          f.title.toLowerCase().includes(q) ||
          f.genre.toLowerCase().includes(q)
        );
        renderMovies(filtered);
        showAutocomplete(filtered, q);
      }, 150);
    };
    recognition.onend = () => { if (btnMic) btnMic.classList.remove("listening"); };
    recognition.onerror = () => { if (btnMic) btnMic.classList.remove("listening"); };
  } else if (btnMic) {
    btnMic.style.display = "none";
    if (searchInput) searchInput.placeholder = "Rechercher... (micro non supporte)";
  }

  // ---------- Modal notation 5 etoiles ----------
  function openRatingModal(film) {
    currentMovie = film;
    selectedRating = 0;
    if (currentMovieTitle) currentMovieTitle.textContent = film.title;
    if (currentMovieImg) { currentMovieImg.src = film.image; currentMovieImg.alt = film.title; }
    if (ratingResult) ratingResult.textContent = "Aucune note selectionnee";
    if (starsContainer) {
      starsContainer.querySelectorAll("input[type='radio']").forEach(r => r.checked = false);
      starsContainer.querySelectorAll("label").forEach(l => {
        l.style.color = "#444";
        l.style.textShadow = "none";
      });
    }
    if (overlayRating) overlayRating.classList.add("open");
  }

  function setupStars() {
    if (!starsContainer) return;
    const radios = starsContainer.querySelectorAll("input[type='radio']");
    const labels = starsContainer.querySelectorAll("label");

    function updateStars(rating) {
      labels.forEach((l, i) => {
        const on = i < rating;
        l.style.color = on ? "#e2d703" : "#444";
        l.style.textShadow = on ? "0 0 10px rgba(226,215,3,0.8)" : "none";
      });
    }

    radios.forEach((radio, idx) => {
      radio.addEventListener("change", () => {
        selectedRating = parseInt(radio.value, 10);
        if (ratingResult) ratingResult.textContent = "Note selectionnee : " + selectedRating + " etoile" + (selectedRating > 1 ? "s" : "");
        updateStars(selectedRating);
      });
      radio.addEventListener("mouseenter", () => updateStars(idx + 1));
      radio.addEventListener("mouseleave", () => updateStars(selectedRating));
    });

    updateStars(0);
  }

  if (closeRating && overlayRating) {
    closeRating.addEventListener("click", () => {
      overlayRating.classList.remove("open");
      currentMovie = null;
    });
  }

  if (btnSeeReco) {
    btnSeeReco.addEventListener("click", () => {
      if (!currentMovie || selectedRating === 0) {
        alert("Veuillez selectionner une note avant de continuer.");
        return;
      }
      if (overlayRating) overlayRating.classList.remove("open");
      showRecommendations(currentMovie, selectedRating);
    });
  }

  if (overlayRating) overlayRating.addEventListener("click", (e) => {
    if (e.target === overlayRating) overlayRating.classList.remove("open");
  });
  if (overlayReco) overlayReco.addEventListener("click", (e) => {
    if (e.target === overlayReco) overlayReco.classList.remove("open");
  });
  if (closeReco) closeReco.addEventListener("click", () => overlayReco.classList.remove("open"));

  // ---------- Modal recommandations Top-K ----------
  function showRecommendations(movie, userRating) {
    const K = 8;
    const candidates = FILMS.filter(f => f.id !== movie.id && f.genre === movie.genre);
    candidates.sort((a, b) => b.rating - a.rating);
    const topK = candidates.slice(0, K);

    if (recoTitle) recoTitle.textContent = "Puisque vous avez note \"" + movie.title + "\" " + userRating + " etoile" + (userRating > 1 ? "s" : "") + ", voici des recommandations :";
    if (recoMovie) recoMovie.textContent = movie.title;
    if (recoRating) recoRating.textContent = "Votre note : " + userRating + " / 5";

    if (!recoGrid) return;
    recoGrid.innerHTML = "";
    if (topK.length === 0) {
      recoGrid.innerHTML = "<p style='color:#cecaca;grid-column:1/-1;text-align:center;'>Aucune recommandation trouvee.</p>";
    } else {
      const fragment = document.createDocumentFragment();
      topK.forEach((film) => {
        const card = document.createElement("article");
        card.className = "reco-card";
        card.innerHTML = `<img src="${film.image}" alt="${film.title}" loading="lazy" onerror="this.src='images/movie-1.png'"><div class="reco-title">${film.title}</div><div class="reco-rating">${film.rating} / 5 &#9733;</div>`;
        card.style.cursor = "pointer";
        card.addEventListener("click", () => openRatingModal(film));
        fragment.appendChild(card);
      });
      recoGrid.appendChild(fragment);
    }
    if (overlayReco) overlayReco.classList.add("open");
  }

  // ---------- Clic sur le film de la page movie-detail.html ----------
  const detailImg = document.querySelector(".movie-detail .img img");
  if (detailImg && FILMS.length > 0) {
    detailImg.style.cursor = "pointer";
    detailImg.addEventListener("click", (e) => {
      e.preventDefault();
      e.stopPropagation();
      openRatingModal(FILMS[3]); // Free Guy (4e film de la liste)
    });
  }

  // ---------- Initialisation ----------
  // ---------- Intercepter les clics sur les liens movie-detail.html (sections statiques) ----------
  document.addEventListener("click", function(e) {
    const link = e.target.closest('a[href="movie-detail.html"]');
    if (!link) return;
    e.preventDefault();
    e.stopPropagation();

    // Trouver le film par le titre du h4 le plus proche dans la carte
    const card = link.closest(".card") || link.closest(".movie-card") || link.closest("li");
    let film = null;
    if (card) {
      const titleEl = card.querySelector("h4");
      if (titleEl) {
        film = FILMS.find(f => f.title === titleEl.textContent.trim());
      }
    }
    if (!film && FILMS.length > 0) film = FILMS[0];
    if (film) openRatingModal(film);
  }, true);

  renderMovies(FILMS);
  setupStars();
});
