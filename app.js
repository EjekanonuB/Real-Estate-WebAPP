function formatPrice(price, currency) {
  return new Intl.NumberFormat("en-GB", {
    style: "currency",
    currency,
    maximumFractionDigits: 0,
  }).format(Number(price));
}

function initPlanCatalog() {
  const catalogs = document.querySelectorAll("[data-plan-catalog]");
  if (!catalogs.length) return;
  fetch("/api/billing/plans", { headers: { Accept: "application/json" } })
    .then(responseMessage)
    .then((plans) => {
      catalogs.forEach((catalog) => {
        plans.forEach((plan) => {
          const card = catalog.querySelector(`[data-plan-card="${plan.key}"]`);
          if (!card) return;
          const priceText = plan.price_eur_monthly === 0
            ? "€0 / month"
            : `€${plan.price_eur_monthly} / month`;
          card.querySelector(".plan-price").textContent = priceText;
          const dashboardPrice = document.querySelector(
            `.billing-panel [data-plan="${plan.key}"]`,
          );
          if (dashboardPrice) {
            dashboardPrice.closest("article").querySelector("p").textContent = priceText;
          }
          card.querySelector(".plan-limit").textContent =
            plan.active_listing_limit === null
              ? "Unlimited active listings"
              : `${plan.active_listing_limit} active listings`;
          const dashboardAllowance = document.querySelector(
            `.billing-panel [data-plan="${plan.key}"]`,
          );
          if (dashboardAllowance) {
            dashboardAllowance.closest("article").querySelectorAll("p")[1].textContent =
              card.querySelector(".plan-limit").textContent;
          }
        });
      });
    })
    .catch((error) => {
      console.error("Could not sync subscription plan details", error);
      catalogs.forEach((catalog) => {
        catalog.setAttribute("aria-label", "Subscription plans; showing saved pricing details");
      });
    });
}

function getFavorites() {
  try {
    const stored = JSON.parse(localStorage.getItem("janora-favourites") || "[]");
    return Array.isArray(stored) ? stored : [];
  } catch {
    return [];
  }
}

function setFavorite(slug, button) {
  const favorites = getFavorites();
  const isSaved = favorites.includes(slug);
  const updated = isSaved
    ? favorites.filter((favorite) => favorite !== slug)
    : [...favorites, slug];
  try {
    localStorage.setItem("janora-favourites", JSON.stringify(updated));
  } catch {
    return;
  }
  button.setAttribute("aria-pressed", String(!isSaved));
  button.setAttribute("aria-label", `${isSaved ? "Save" : "Remove"} this home ${isSaved ? "to" : "from"} favourites`);
  button.textContent = isSaved ? "♡" : "♥";
}

function openInquiry(property) {
  const dialog = document.querySelector("#inquiry-dialog");
  if (!dialog) return;
  const form = document.querySelector("#inquiry-form");
  form.reset();
  document.querySelector("#dialog-property").textContent = `${property.title} · ${property.city}`;
  document.querySelector("#inquiry-property-id").value = property.id;
  const feedback = document.querySelector("#form-feedback");
  feedback.textContent = "";
  feedback.classList.remove("error");
  dialog.showModal();
  dialog.querySelector("input[name='full_name']").focus();
}

function showPropertyDetails(property) {
  const dialog = document.querySelector("#property-dialog");
  if (!dialog) return;
  dialog.dataset.propertyId = property.id;
  document.querySelector("#property-dialog-title").textContent = property.title;
  document.querySelector("#detail-location").textContent =
    `${property.neighborhood}, ${property.city}, ${property.country}`;
  document.querySelector("#detail-description").textContent = property.description;
  const image = document.querySelector("#detail-image");
  image.src = property.image_url;
  image.alt = property.title;
  const facts = document.querySelector("#detail-facts");
  facts.replaceChildren();
  document.querySelector("#report-form").hidden = true;
  document.querySelector("#report-form").reset();
  document.querySelector("#report-feedback").textContent = "";
  [
    property.status === "rent" ? "For rent" : "For sale",
    `${property.bedrooms} bedrooms`,
    `${property.bathrooms} bathrooms`,
    `${property.area_sqm} m²`,
    formatPrice(property.price, property.currency),
  ].forEach((fact) => {
    const item = document.createElement("span");
    item.textContent = fact;
    facts.append(item);
  });
  dialog.showModal();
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
  badge.textContent = property.status === "rent" ? "For rent" : "For sale";
  imageWrap.append(badge);

  const favorite = document.createElement("button");
  favorite.className = "favorite-button";
  favorite.type = "button";
  favorite.setAttribute("aria-pressed", String(getFavorites().includes(property.slug)));
  favorite.setAttribute("aria-label", `Save ${property.title} to favourites`);
  favorite.textContent = favorite.getAttribute("aria-pressed") === "true" ? "♥" : "♡";
  favorite.addEventListener("click", () => setFavorite(property.slug, favorite));
  imageWrap.append(favorite);
  card.append(imageWrap);

  const meta = document.createElement("div");
  meta.className = "card-meta";
  const neighborhood = document.createElement("span");
  neighborhood.textContent = property.neighborhood;
  const country = document.createElement("span");
  country.textContent = property.country;
  meta.append(neighborhood, country);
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
  const beds = document.createElement("span");
  beds.textContent = `${property.bedrooms} beds`;
  const area = document.createElement("span");
  area.textContent = `${property.area_sqm} m²`;
  const price = document.createElement("span");
  price.className = "card-price";
  price.textContent = formatPrice(property.price, property.currency);
  details.append(beds, area, price);
  card.append(details);

  const actions = document.createElement("div");
  actions.className = "card-actions";
  const view = document.createElement("button");
  view.className = "card-contact";
  view.type = "button";
  view.textContent = "View details";
  view.addEventListener("click", () => showPropertyDetails(property));
  const enquire = document.createElement("button");
  enquire.className = "card-contact";
  enquire.type = "button";
  enquire.textContent = "Enquire ↗";
  enquire.addEventListener("click", () => openInquiry(property));
  actions.append(view, enquire);
  card.append(actions);
  return card;
}

function initPropertySearch() {
  const grid = document.querySelector("#property-grid");
  if (!grid) return;

  const city = document.querySelector("#city-filter");
  const type = document.querySelector("#type-filter");
  const status = document.querySelector("#status-filter");
  const form = document.querySelector("#search-form");
  const clearButton = document.querySelector("#clear-filters");
  const emptyState = document.querySelector("#empty-state");
  const errorState = document.querySelector("#error-state");
  const resultsCount = document.querySelector("#results-count");
  const params = new URLSearchParams(window.location.search);
  if (city && params.has("city")) city.value = params.get("city");
  if (status && params.has("status")) status.value = params.get("status");

  async function loadProperties() {
    grid.hidden = false;
    grid.setAttribute("aria-busy", "true");
    emptyState && (emptyState.hidden = true);
    errorState && (errorState.hidden = true);
    const search = new URLSearchParams();
    if (city?.value) search.set("city", city.value);
    if (type?.value) search.set("property_type", type.value);
    if (status?.value) search.set("status", status.value);
    if (clearButton) clearButton.hidden = search.size === 0;
    grid.replaceChildren(
      ...Array.from({ length: 3 }, () => {
        const skeleton = document.createElement("div");
        skeleton.className = "loading-card";
        return skeleton;
      }),
    );

    try {
      const response = await fetch(`/api/properties${search.size ? `?${search}` : ""}`, {
        headers: { Accept: "application/json" },
      });
      if (!response.ok) throw new Error("We couldn’t load the property collection.");
      const properties = await response.json();
      window.janoraProperties = properties;
      grid.replaceChildren(...properties.map(propertyCard));
      grid.hidden = properties.length === 0;
      if (emptyState) emptyState.hidden = properties.length !== 0;
      if (resultsCount) {
        resultsCount.textContent = `${properties.length} ${properties.length === 1 ? "home" : "homes"} to discover`;
      }
    } catch (error) {
      console.error("Could not load property listings", error);
      grid.hidden = true;
      if (errorState) errorState.hidden = false;
      if (resultsCount) resultsCount.textContent = "Collection temporarily unavailable";
    } finally {
      grid.setAttribute("aria-busy", "false");
    }
  }

  form?.addEventListener("submit", (event) => {
    event.preventDefault();
    loadProperties();
    document.querySelector("#collection")?.scrollIntoView({ behavior: "smooth" });
  });
  clearButton?.addEventListener("click", () => {
    if (city) city.value = "";
    if (type) type.value = "";
    if (status) status.value = "";
    loadProperties();
  });
  document.querySelector("#empty-reset")?.addEventListener("click", () => {
    if (city) city.value = "";
    if (type) type.value = "";
    if (status) status.value = "";
    loadProperties();
  });
  document.querySelector("#retry-load")?.addEventListener("click", loadProperties);
  document.querySelectorAll(".city-list a[data-city]").forEach((link) => {
    link.addEventListener("click", () => {
      if (city) city.value = link.dataset.city;
      loadProperties();
    });
  });
  document.querySelector("#dialog-close")?.addEventListener("click", () => {
    document.querySelector("#inquiry-dialog")?.close();
  });
  document.querySelector("#inquiry-dialog")?.addEventListener("click", (event) => {
    if (event.target === event.currentTarget) event.currentTarget.close();
  });
  document.querySelector("[data-close-property]")?.addEventListener("click", () => {
    document.querySelector("#property-dialog")?.close();
  });
  document.querySelector("#property-dialog")?.addEventListener("click", (event) => {
    if (event.target === event.currentTarget) event.currentTarget.close();
  });
  document.querySelector("#detail-enquire")?.addEventListener("click", () => {
    const id = Number(document.querySelector("#property-dialog")?.dataset.propertyId);
    const property = window.janoraProperties?.find((item) => item.id === id);
    document.querySelector("#property-dialog")?.close();
    if (property) openInquiry(property);
  });
  document.querySelector("#report-toggle")?.addEventListener("click", () => {
    const form = document.querySelector("#report-form");
    form.hidden = !form.hidden;
    if (!form.hidden) form.elements.reason.focus();
  });
  document.querySelector("#report-form")?.addEventListener("submit", async (event) => {
    event.preventDefault();
    const form = event.currentTarget;
    const propertyId = document.querySelector("#property-dialog").dataset.propertyId;
    const feedback = document.querySelector("#report-feedback");
    const button = form.querySelector("button[type='submit']");
    button.disabled = true;
    try {
      const response = await fetch(`/api/properties/${propertyId}/reports`, {
        method: "POST",
        headers: { "Content-Type": "application/json", Accept: "application/json" },
        body: JSON.stringify(Object.fromEntries(new FormData(form).entries())),
      });
      const result = await responseMessage(response);
      setFeedback(feedback, result.message);
      form.reset();
    } catch (error) {
      setFeedback(feedback, error.message, true);
    } finally {
      button.disabled = false;
    }
  });
  document.querySelector("#inquiry-form")?.addEventListener("submit", async (event) => {
    event.preventDefault();
    const inquiryForm = event.currentTarget;
    const feedback = document.querySelector("#form-feedback");
    const button = inquiryForm.querySelector("button[type='submit']");
    const payload = Object.fromEntries(new FormData(inquiryForm).entries());
    payload.property_id = Number(payload.property_id);
    payload.consent_to_contact = payload.consent_to_contact === "on";
    button.disabled = true;
    feedback.classList.remove("error");
    feedback.textContent = "Sending your enquiry…";
    try {
      const response = await fetch("/api/inquiries", {
        method: "POST",
        headers: { "Content-Type": "application/json", Accept: "application/json" },
        body: JSON.stringify(payload),
      });
      const result = await response.json();
      if (!response.ok) throw new Error(result.detail || "Your enquiry could not be sent.");
      feedback.textContent = result.message;
      inquiryForm.reset();
    } catch (error) {
      feedback.classList.add("error");
      feedback.textContent = error.message || "Your enquiry could not be sent. Please try again.";
    } finally {
      button.disabled = false;
    }
  });
  loadProperties();
}

function setFeedback(element, message, isError = false) {
  if (!element) return;
  element.textContent = message;
  element.classList.toggle("error", isError);
}

async function responseMessage(response) {
  const body = await response.json().catch(() => ({}));
  if (!response.ok) {
    const detail = Array.isArray(body.detail)
      ? body.detail.map((item) => item.msg).join(", ")
      : body.detail;
    throw new Error(detail || "Something went wrong. Please try again.");
  }
  return body;
}

function initAccount() {
  const registerForm = document.querySelector("#register-form");
  const loginForm = document.querySelector("#login-form");
  if (!registerForm || !loginForm) return;

  const authPanel = document.querySelector("#auth-panel");
  const dashboard = document.querySelector("#dashboard-panel");
  const listingForm = document.querySelector("#listing-form");
  const listingFeedback = document.querySelector("#listing-feedback");
  const listingGrid = document.querySelector("#owner-listings");
  const resetRequestForm = document.querySelector("#reset-request-form");
  const resetPasswordForm = document.querySelector("#reset-password-form");
  const authTabs = document.querySelector(".auth-tabs");
  let editingImageUrl = "";

  function showDashboard(account) {
    authPanel.hidden = true;
    dashboard.hidden = false;
    document.querySelector("#account-name").textContent = account.full_name;
    document.querySelector("#account-role").textContent =
      `${account.role}${account.company ? ` · ${account.company}` : ""}`;
    const planNames = { free: "Free", pro: "Pro", agency: "Agency" };
    document.querySelector("#billing-title").textContent =
      `${planNames[account.plan_key] || "Free"} plan`;
    const listingAllowance = account.listing_limit === null
      ? "Unlimited active listings"
      : `${account.listing_limit} active listings`;
    document.querySelector("#billing-summary").textContent =
      `${listingAllowance} · subscription ${account.subscription_status}`;
    document.querySelector("#manage-billing").hidden = !account.has_billing_profile;
    document.querySelectorAll("[data-plan]").forEach((button) => {
      button.hidden = button.dataset.plan === account.plan_key;
    });
    document.querySelector("#admin-panel").hidden = !account.is_admin;
    loadOwnerListings();
    if (account.is_admin) loadModeration();
  }

  function showAuth() {
    dashboard.hidden = true;
    authPanel.hidden = false;
  }

  function displayListings(properties) {
    const count = document.querySelector("#listing-count");
    count.textContent = `${properties.length} ${properties.length === 1 ? "listing" : "listings"}`;
    listingGrid.replaceChildren();
    if (!properties.length) {
      const empty = document.createElement("p");
      empty.className = "dashboard-empty";
      empty.textContent = "Your portfolio is ready for its first property.";
      listingGrid.append(empty);
      return;
    }
    properties.forEach((property) => {
      const item = document.createElement("article");
      item.className = "owner-listing";
      const image = document.createElement("img");
      image.src = property.image_url;
      image.alt = "";
      const description = document.createElement("div");
      const title = document.createElement("h4");
      title.textContent = property.title;
      const detail = document.createElement("p");
      detail.textContent = `${property.city} · ${formatPrice(property.price, property.currency)} · `;
      const state = document.createElement("span");
      state.className = "listing-state";
      state.textContent = property.publication_status;
      detail.append(state);
      if (property.moderation_note) {
        const note = document.createElement("p");
        note.className = "moderation-note";
        note.textContent = `Moderator note: ${property.moderation_note}`;
        description.append(title, detail, note);
      } else {
        description.append(title, detail);
      }
      const actions = document.createElement("div");
      actions.className = "owner-listing-actions";
      const edit = document.createElement("button");
      edit.type = "button";
      edit.textContent = "Edit";
      edit.addEventListener("click", () => editListing(property));
      actions.append(edit);
      if (property.publication_status !== "archived") {
        const archive = document.createElement("button");
        archive.type = "button";
        archive.textContent = "Archive";
        archive.addEventListener("click", () => archiveListing(property));
        actions.append(archive);
      }
      item.append(image, description, actions);
      listingGrid.append(item);
    });
  }

  async function loadOwnerListings() {
    try {
      const response = await fetch("/api/my/properties", { headers: { Accept: "application/json" } });
      const properties = await responseMessage(response);
      displayListings(properties);
    } catch (error) {
      setFeedback(listingFeedback, error.message, true);
    }
  }

  async function loadModeration() {
    const feedback = document.querySelector("#moderation-feedback");
    const queue = document.querySelector("#moderation-queue");
    const reports = document.querySelector("#moderation-reports");
    try {
      const [queueResponse, reportsResponse] = await Promise.all([
        fetch("/api/admin/properties?status=pending_review"),
        fetch("/api/admin/reports?status=open"),
      ]);
      const [properties, reportItems] = await Promise.all([
        responseMessage(queueResponse),
        responseMessage(reportsResponse),
      ]);
      queue.replaceChildren();
      reports.replaceChildren();
      if (!properties.length) {
        const empty = document.createElement("p");
        empty.className = "dashboard-empty";
        empty.textContent = "No listings are waiting for review.";
        queue.append(empty);
      }
      properties.forEach((property) => {
        const item = document.createElement("article");
        item.className = "owner-listing";
        const title = document.createElement("h4");
        title.textContent = property.title;
        const detail = document.createElement("p");
        detail.textContent = `${property.city} · ${property.status}`;
        const actions = document.createElement("div");
        actions.className = "moderation-actions";
        [["approve", "Approve"], ["reject", "Reject"]].forEach(([action, label]) => {
          const button = document.createElement("button");
          button.type = "button";
          button.textContent = label;
          button.addEventListener("click", () => moderateListing(property, action));
          actions.append(button);
        });
        item.append(title, detail, actions);
        queue.append(item);
      });
      if (!reportItems.length) {
        const empty = document.createElement("p");
        empty.className = "dashboard-empty";
        empty.textContent = "No open listing reports.";
        reports.append(empty);
      }
      reportItems.forEach((report) => {
        const item = document.createElement("article");
        item.className = "owner-listing";
        const details = document.createElement("div");
        details.className = "report-details";
        const title = document.createElement("h4");
        title.textContent = report.property_title;
        const text = document.createElement("p");
        text.textContent = `${report.reason} · ${report.reporter_email} · ${report.details}`;
        const actions = document.createElement("div");
        actions.className = "moderation-actions";
        [["resolved", "Resolve"], ["dismissed", "Dismiss"]].forEach(([status, label]) => {
          const button = document.createElement("button");
          button.type = "button";
          button.textContent = label;
          button.addEventListener("click", () => reviewReport(report, status));
          actions.append(button);
        });
        const suspend = document.createElement("button");
        suspend.type = "button";
        suspend.textContent = "Suspend listing";
        suspend.addEventListener("click", () => moderateListing(
          { id: report.property_id, title: report.property_title },
          "suspend",
        ));
        actions.append(suspend);
        details.append(title, text);
        item.append(details, actions);
        reports.append(item);
      });
      setFeedback(feedback, "");
    } catch (error) {
      setFeedback(feedback, error.message, true);
    }
  }

  async function moderateListing(property, action) {
    const note = action === "reject" || action === "suspend"
      ? window.prompt("Optional note for the listing owner:") || ""
      : "";
    try {
      const response = await fetch(`/api/admin/properties/${property.id}/moderate`, {
        method: "POST",
        headers: { "Content-Type": "application/json", Accept: "application/json" },
        body: JSON.stringify({ action, note }),
      });
      await responseMessage(response);
      setFeedback(document.querySelector("#moderation-feedback"), "Moderation decision saved.");
      await loadModeration();
      await loadOwnerListings();
    } catch (error) {
      setFeedback(document.querySelector("#moderation-feedback"), error.message, true);
    }
  }

  async function reviewReport(report, status) {
    try {
      const response = await fetch(`/api/admin/reports/${report.id}/review`, {
        method: "POST",
        headers: { "Content-Type": "application/json", Accept: "application/json" },
        body: JSON.stringify({ status }),
      });
      await responseMessage(response);
      setFeedback(document.querySelector("#moderation-feedback"), "Report review saved.");
      await loadModeration();
    } catch (error) {
      setFeedback(document.querySelector("#moderation-feedback"), error.message, true);
    }
  }

  function editListing(property) {
    const fields = listingForm.elements;
    fields.property_id.value = property.id;
    fields.title.value = property.title;
    fields.city.value = property.city;
    fields.country.value = property.country;
    fields.neighborhood.value = property.neighborhood;
    fields.property_type.value = property.property_type;
    fields.status.value = property.status;
    fields.price.value = property.price;
    fields.currency.value = property.currency;
    fields.bedrooms.value = property.bedrooms;
    fields.bathrooms.value = property.bathrooms;
    fields.area_sqm.value = property.area_sqm;
    fields.description.value = property.description;
    fields.image.value = "";
    editingImageUrl = property.image_url;
    document.querySelector("#listing-form-title").textContent = "Edit your listing";
    document.querySelector("#save-listing-button").innerHTML = "Save changes <span aria-hidden='true'>↗</span>";
    document.querySelector("#cancel-edit").hidden = false;
    document.querySelector("#image-hint").textContent = "Leave empty to keep the current photo.";
    listingForm.scrollIntoView({ behavior: "smooth", block: "start" });
  }

  function resetListingForm() {
    listingForm.reset();
    listingForm.elements.property_id.value = "";
    editingImageUrl = "";
    document.querySelector("#listing-form-title").textContent = "Add a property";
    document.querySelector("#save-listing-button").innerHTML = "Submit for review <span aria-hidden='true'>↗</span>";
    document.querySelector("#cancel-edit").hidden = true;
    document.querySelector("#image-hint").textContent = "Choose a clear, representative photo.";
  }

  async function archiveListing(property) {
    if (!window.confirm(`Archive “${property.title}”? It will no longer appear in public search.`)) return;
    try {
      const response = await fetch(`/api/my/properties/${property.id}`, { method: "DELETE" });
      await responseMessage(response);
      setFeedback(listingFeedback, "Listing archived.");
      await loadOwnerListings();
    } catch (error) {
      setFeedback(listingFeedback, error.message, true);
    }
  }

  document.querySelector("#show-register").addEventListener("click", () => {
    registerForm.hidden = false;
    loginForm.hidden = true;
    resetRequestForm.hidden = true;
    resetPasswordForm.hidden = true;
    document.querySelector("#show-register").classList.add("is-active");
    document.querySelector("#show-login").classList.remove("is-active");
    document.querySelector("#show-register").setAttribute("aria-selected", "true");
    document.querySelector("#show-login").setAttribute("aria-selected", "false");
  });
  document.querySelector("#show-login").addEventListener("click", () => {
    registerForm.hidden = true;
    loginForm.hidden = false;
    resetRequestForm.hidden = true;
    resetPasswordForm.hidden = true;
    document.querySelector("#show-login").classList.add("is-active");
    document.querySelector("#show-register").classList.remove("is-active");
    document.querySelector("#show-login").setAttribute("aria-selected", "true");
    document.querySelector("#show-register").setAttribute("aria-selected", "false");
  });

  registerForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    const feedback = document.querySelector("#register-feedback");
    const button = registerForm.querySelector("button[type='submit']");
    const data = Object.fromEntries(new FormData(registerForm).entries());
    data.terms_accepted = data.terms_accepted === "on";
    button.disabled = true;
    setFeedback(feedback, "Creating your account…");
    try {
      await responseMessage(await fetch("/api/accounts/register", {
        method: "POST",
        headers: { "Content-Type": "application/json", Accept: "application/json" },
        body: JSON.stringify(data),
      }));
      setFeedback(
        feedback,
        "Account created. Check your email for a verification link before signing in.",
      );
      loginForm.elements.email.value = data.email;
    } catch (error) {
      setFeedback(feedback, error.message, true);
    } finally {
      button.disabled = false;
    }
  });

  loginForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    const feedback = document.querySelector("#login-feedback");
    const button = loginForm.querySelector("button[type='submit']");
    button.disabled = true;
    setFeedback(feedback, "Signing in…");
    try {
      const response = await fetch("/api/accounts/login", {
        method: "POST",
        headers: { "Content-Type": "application/json", Accept: "application/json" },
        body: JSON.stringify(Object.fromEntries(new FormData(loginForm).entries())),
      });
      showDashboard(await responseMessage(response));
    } catch (error) {
      setFeedback(feedback, error.message, true);
    } finally {
      button.disabled = false;
    }
  });

  document.querySelector("#forgot-password").addEventListener("click", () => {
    resetRequestForm.elements.email.value = loginForm.elements.email.value;
    registerForm.hidden = true;
    loginForm.hidden = true;
    resetRequestForm.hidden = false;
    resetPasswordForm.hidden = true;
  });
  document.querySelectorAll("[data-auth-back]").forEach((button) => {
    button.addEventListener("click", () => document.querySelector("#show-login").click());
  });
  document.querySelector("#resend-verification").addEventListener("click", async () => {
    const email = loginForm.elements.email.value;
    if (!email) {
      setFeedback(document.querySelector("#login-feedback"), "Enter your email address first.", true);
      return;
    }
    try {
      const response = await fetch("/api/accounts/resend-verification", {
        method: "POST",
        headers: { "Content-Type": "application/json", Accept: "application/json" },
        body: JSON.stringify({ email }),
      });
      const result = await responseMessage(response);
      setFeedback(document.querySelector("#login-feedback"), result.message);
    } catch (error) {
      setFeedback(document.querySelector("#login-feedback"), error.message, true);
    }
  });
  resetRequestForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    const feedback = document.querySelector("#reset-request-feedback");
    try {
      const response = await fetch("/api/accounts/password-reset", {
        method: "POST",
        headers: { "Content-Type": "application/json", Accept: "application/json" },
        body: JSON.stringify(Object.fromEntries(new FormData(resetRequestForm).entries())),
      });
      const result = await responseMessage(response);
      setFeedback(feedback, result.message);
    } catch (error) {
      setFeedback(feedback, error.message, true);
    }
  });
  resetPasswordForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    const feedback = document.querySelector("#reset-password-feedback");
    const values = Object.fromEntries(new FormData(resetPasswordForm).entries());
    try {
      const response = await fetch("/api/accounts/password-reset/complete", {
        method: "POST",
        headers: { "Content-Type": "application/json", Accept: "application/json" },
        body: JSON.stringify(values),
      });
      const result = await responseMessage(response);
      resetPasswordForm.reset();
      resetPasswordForm.hidden = true;
      authTabs.hidden = false;
      document.querySelector("#show-login").click();
      setFeedback(document.querySelector("#login-feedback"), result.message);
      history.replaceState(null, "", "/register");
    } catch (error) {
      setFeedback(feedback, error.message, true);
    }
  });

  listingForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    const button = document.querySelector("#save-listing-button");
    const values = new FormData(listingForm);
    const propertyId = values.get("property_id");
    const photo = values.get("image");
    button.disabled = true;
    setFeedback(listingFeedback, "Saving your listing…");
    try {
      let imageUrl = editingImageUrl;
      if (photo instanceof File && photo.size) {
        const upload = new FormData();
        upload.append("file", photo);
        const imageResponse = await fetch("/api/my/media", { method: "POST", body: upload });
        imageUrl = (await responseMessage(imageResponse)).image_url;
      }
      if (!imageUrl) throw new Error("Choose a property photo before publishing.");
      const payload = {
        title: values.get("title"),
        city: values.get("city"),
        country: values.get("country"),
        neighborhood: values.get("neighborhood"),
        property_type: values.get("property_type"),
        status: values.get("status"),
        price: values.get("price"),
        currency: values.get("currency"),
        bedrooms: values.get("bedrooms"),
        bathrooms: values.get("bathrooms"),
        area_sqm: values.get("area_sqm"),
        image_url: imageUrl,
        description: values.get("description"),
      };
      const response = await fetch(
        propertyId ? `/api/my/properties/${propertyId}` : "/api/my/properties",
        {
          method: propertyId ? "PUT" : "POST",
          headers: { "Content-Type": "application/json", Accept: "application/json" },
          body: JSON.stringify(payload),
        },
      );
      const savedListing = await responseMessage(response);
      resetListingForm();
      setFeedback(
        listingFeedback,
        propertyId
          ? "Your changes were submitted for review."
          : `Your listing is ${savedListing.publication_status === "pending_review" ? "queued for moderation" : "saved"}.`,
      );
      await loadOwnerListings();
    } catch (error) {
      setFeedback(listingFeedback, error.message, true);
    } finally {
      button.disabled = false;
    }
  });

  document.querySelector("#cancel-edit").addEventListener("click", resetListingForm);
  document.querySelector("#refresh-moderation").addEventListener("click", loadModeration);
  document.querySelectorAll("[data-plan]").forEach((button) => {
    button.addEventListener("click", async () => {
      const feedback = document.querySelector("#billing-feedback");
      button.disabled = true;
      setFeedback(feedback, "Opening secure checkout…");
      try {
        const response = await fetch("/api/billing/checkout", {
          method: "POST",
          headers: { "Content-Type": "application/json", Accept: "application/json" },
          body: JSON.stringify({ plan: button.dataset.plan }),
        });
        const result = await responseMessage(response);
        window.location.assign(result.checkout_url);
      } catch (error) {
        setFeedback(feedback, error.message, true);
      } finally {
        button.disabled = false;
      }
    });
  });
  document.querySelector("#manage-billing").addEventListener("click", async () => {
    const feedback = document.querySelector("#billing-feedback");
    try {
      const response = await fetch("/api/billing/portal", { method: "POST" });
      const result = await responseMessage(response);
      window.location.assign(result.portal_url);
    } catch (error) {
      setFeedback(feedback, error.message, true);
    }
  });
  document.querySelector("#logout-button").addEventListener("click", async () => {
    await fetch("/api/accounts/logout", { method: "POST" });
    showAuth();
  });

  async function initializeAccount() {
    const params = new URLSearchParams(window.location.search);
    const verifyToken = params.get("verify");
    const resetToken = params.get("reset");
    const billingState = params.get("billing");
    if (verifyToken) {
      try {
        const response = await fetch("/api/accounts/verify-email", {
          method: "POST",
          headers: { "Content-Type": "application/json", Accept: "application/json" },
          body: JSON.stringify({ token: verifyToken }),
        });
        const result = await responseMessage(response);
        history.replaceState(null, "", "/register");
        showDashboard(result.account);
        setFeedback(document.querySelector("#billing-feedback"), "Email verified. Welcome to Janora.");
        return;
      } catch (error) {
        setFeedback(document.querySelector("#account-link-feedback"), error.message, true);
      }
    }
    if (resetToken) {
      registerForm.hidden = true;
      loginForm.hidden = true;
      authTabs.hidden = true;
      resetRequestForm.hidden = true;
      resetPasswordForm.hidden = false;
      resetPasswordForm.elements.token.value = resetToken;
      return;
    }
    const response = await fetch("/api/accounts/me", { headers: { Accept: "application/json" } });
    if (response.ok) {
      showDashboard(await responseMessage(response));
      if (billingState === "success") {
        setFeedback(
          document.querySelector("#billing-feedback"),
          "Checkout completed. Your subscription will be available once payment confirmation is received.",
        );
      } else if (billingState === "cancelled") {
        setFeedback(document.querySelector("#billing-feedback"), "Checkout was cancelled.");
      }
    }
  }
  initializeAccount().catch((error) =>
    setFeedback(document.querySelector("#account-link-feedback"), error.message, true));
}

document.querySelectorAll(".js-year").forEach((element) => {
  element.textContent = new Date().getFullYear();
});
initPlanCatalog();
initPropertySearch();
initAccount();
