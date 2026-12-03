const propertyGrid = document.querySelector("#property-grid");
const resultsCount = document.querySelector("#results-count");
const emptyState = document.querySelector("#empty-state");
const errorState = document.querySelector("#error-state");
const searchForm = document.querySelector("#search-form");
const cityFilter = document.querySelector("#city-filter");
const typeFilter = document.querySelector("#type-filter");
const clearFilters = document.querySelector("#clear-filters");
const inquiryDialog = document.querySelector("#inquiry-dialog");
const inquiryForm = document.querySelector("#inquiry-form");
const formFeedback = document.querySelector("#form-feedback");

document.querySelector("#year").textContent = new Date().getFullYear();

function formatPrice(price, currency) {
  return new Intl.NumberFormat("en-GB", {
    style: "currency",
    currency,
    maximumFractionDigits: 0,
  }).format(Number(price));
}

function propertyCard(property) {
  const card = document.createElement("article");
  card.className = "property-card";

  const imageWrap = document.createElement("div");
  imageWrap.className = "card-image-wrap";
  const image = document.createElement("img");
  image.className = "card-image";
  image.src = property.image_url;
  image.alt = property.title;
  image.loading = "lazy";
  image.decoding = "async";
  imageWrap.append(image);

  const badge = document.createElement("span");
  badge.className = "card-badge";
  badge.textContent = property.featured ? "Janora edit" : property.property_type;
  imageWrap.append(badge);

  const favorite = document.createElement("button");
  favorite.className = "favorite-button";
  favorite.type = "button";
  favorite.setAttribute("aria-label", `Save ${property.title} to favourites`);
  favorite.setAttribute("aria-pressed", String(getFavorites().includes(property.slug)));
  favorite.innerHTML = "♡";
  favorite.addEventListener("click", () => toggleFavorite(property.slug, favorite));
  imageWrap.append(favorite);
  card.append(imageWrap);

  const meta = document.createElement("div");
  meta.className = "card-meta";
  meta.innerHTML = `<span>${escapeHtml(property.neighborhood)}</span><span>${escapeHtml(property.country)}</span>`;
  card.append(meta);

  const title = document.createElement("span");
  title.className = "card-title";
  title.textContent = property.title;
  card.append(title);

  const location = document.createElement("p");
  location.className = "card-location";
  location.textContent = `${property.city}, ${property.country}`;
  card.append(location);

  const details = document.createElement("div");
  details.className = "card-details";
  details.innerHTML = `<span>${property.bedrooms} beds</span><span>${property.area_sqm} m²</span>`;
  const price = document.createElement("span");
  price.className = "card-price";
  price.textContent = formatPrice(property.price, property.currency);
  details.append(price);
  card.append(details);

  const contact = document.createElement("button");
  contact.className = "card-contact";
  contact.type = "button";
  contact.textContent = "Enquire about this home ↗";
  contact.addEventListener("click", () => openInquiry(property));
  card.append(contact);
  return card;
}

function escapeHtml(value) {
  const element = document.createElement("span");
  element.textContent = value;
  return element.innerHTML;
}

function getFavorites() {
  try {
    const stored = JSON.parse(localStorage.getItem("janora-favourites") || "[]");
    return Array.isArray(stored) ? stored : [];
  } catch {
    return [];
  }
}

function toggleFavorite(slug, button) {
  const favorites = getFavorites();
  const isSaved = favorites.includes(slug);
  const next = isSaved ? favorites.filter((item) => item !== slug) : [...favorites, slug];
  localStorage.setItem("janora-favourites", JSON.stringify(next));
  button.setAttribute("aria-pressed", String(!isSaved));
  button.setAttribute("aria-label", `${isSaved ? "Save" : "Remove"} this home ${isSaved ? "to" : "from"} favourites`);
  button.innerHTML = isSaved ? "♡" : "♥";
}

async function loadProperties() {
  propertyGrid.hidden = false;
  propertyGrid.setAttribute("aria-busy", "true");
  propertyGrid.replaceChildren(
    ...Array.from({ length: 3 }, () => {
      const skeleton = document.createElement("div");
      skeleton.className = "loading-card";
      return skeleton;
    }),
  );
  emptyState.hidden = true;
  errorState.hidden = true;
  const params = new URLSearchParams();
  if (cityFilter.value) params.set("city", cityFilter.value);
  if (typeFilter.value) params.set("property_type", typeFilter.value);
  const query = params.size ? `?${params.toString()}` : "";
  clearFilters.hidden = !params.size;

  try {
    const response = await fetch(`/api/properties${query}`, {
      headers: { Accept: "application/json" },
    });
    if (!response.ok) throw new Error(`Property request failed (${response.status})`);
    const properties = await response.json();
    propertyGrid.replaceChildren(...properties.map(propertyCard));
    propertyGrid.hidden = properties.length === 0;
    emptyState.hidden = properties.length !== 0;
    resultsCount.textContent = `${properties.length} ${properties.length === 1 ? "thoughtful place" : "thoughtful places"}`;
  } catch (error) {
    console.error("Could not load property collection", error);
    propertyGrid.hidden = true;
    errorState.hidden = false;
    resultsCount.textContent = "Collection temporarily unavailable";
  } finally {
    propertyGrid.setAttribute("aria-busy", "false");
  }
}

function openInquiry(property) {
  document.querySelector("#dialog-property").textContent = `${property.title} · ${property.city}`;
  document.querySelector("#inquiry-property-id").value = property.id;
  formFeedback.textContent = "";
  formFeedback.classList.remove("error");
  inquiryForm.reset();
  document.querySelector("#inquiry-property-id").value = property.id;
  inquiryDialog.showModal();
  inquiryDialog.querySelector("input[name='full_name']").focus();
}

searchForm.addEventListener("submit", (event) => {
  event.preventDefault();
  loadProperties();
  document.querySelector("#collection").scrollIntoView({ behavior: "smooth" });
});

clearFilters.addEventListener("click", () => {
  cityFilter.value = "";
  typeFilter.value = "";
  loadProperties();
});
document.querySelector("#empty-reset").addEventListener("click", () => {
  cityFilter.value = "";
  typeFilter.value = "";
  loadProperties();
});
document.querySelector("#retry-load").addEventListener("click", loadProperties);
document.querySelector("#dialog-close").addEventListener("click", () => inquiryDialog.close());
inquiryDialog.addEventListener("click", (event) => {
  if (event.target === inquiryDialog) inquiryDialog.close();
});
document.querySelectorAll(".city-list a").forEach((link) => {
  link.addEventListener("click", () => {
    cityFilter.value = link.dataset.city;
    loadProperties();
  });
});

inquiryForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const submitButton = inquiryForm.querySelector("button[type='submit']");
  const payload = Object.fromEntries(new FormData(inquiryForm).entries());
  payload.property_id = Number(payload.property_id);
  payload.consent_to_contact = payload.consent_to_contact === "on";
  submitButton.disabled = true;
  formFeedback.classList.remove("error");
  formFeedback.textContent = "Sending your enquiry…";
  try {
    const response = await fetch("/api/inquiries", {
      method: "POST",
      headers: { "Content-Type": "application/json", Accept: "application/json" },
      body: JSON.stringify(payload),
    });
    const result = await response.json();
    if (!response.ok) throw new Error(result.detail || "Your enquiry could not be sent.");
    formFeedback.textContent = result.message;
    inquiryForm.reset();
  } catch (error) {
    formFeedback.classList.add("error");
    formFeedback.textContent = error.message || "Your enquiry could not be sent. Please try again.";
  } finally {
    submitButton.disabled = false;
  }
});

const menuToggle = document.querySelector(".menu-toggle");
menuToggle.addEventListener("click", () => {
  const isExpanded = menuToggle.getAttribute("aria-expanded") === "true";
  menuToggle.setAttribute("aria-expanded", String(!isExpanded));
  document.querySelector(".main-nav").classList.toggle("is-open", !isExpanded);
});
document.querySelectorAll(".main-nav a").forEach((link) => {
  link.addEventListener("click", () => {
    menuToggle.setAttribute("aria-expanded", "false");
    document.querySelector(".main-nav").classList.remove("is-open");
  });
});

loadProperties();
