(() => {
  const excludedPath = /(?:^|\/)(?:print|pdf|login|logout|signup|otp|verify|password-reset)(?:\/|$)/i;
  const explicitSubtitles = {
    "product list": "Product catalog, stock status and quick actions.",
    "add product": "Product details, pricing and inventory setup.",
    "add warehouse": "Storage location, capacity and warehouse setup.",
    "warehouse list": "Storage locations, stock overview and available actions.",
    "unit conversion": "Conversion ratios and measurement settings.",
    "customer list": "Customer records, activity and available actions.",
    "invoice list": "Billing records, payment status and available actions.",
    "order list": "Order status, records and available actions.",
    "crm dashboard": "Customer relationships, sales activity and team workspaces.",
  };
  const entities = [
    ["unit conversion", "unit conversion", "unit conversions"],
    ["material center", "material", "materials"],
    ["dark store", "dark store", "dark stores"],
    ["item group", "item group", "item groups"],
    ["business snapshot", "business snapshot", "business performance"],
    ["customer 360", "customer profile", "customer profiles"],
    ["follow-up", "follow-up", "follow-ups"],
    ["followup", "follow-up", "follow-ups"],
    ["quotation", "quotation", "quotations"],
    ["invoice", "invoice", "invoices"],
    ["payment", "payment", "payments"],
    ["warehouse", "warehouse", "warehouses"],
    ["category", "category", "categories"],
    ["product", "product", "products"],
    ["customer", "customer", "customers"],
    ["seller", "seller", "sellers"],
    ["supplier", "supplier", "suppliers"],
    ["party", "party", "parties"],
    ["lead", "lead", "leads"],
    ["expense", "expense", "expenses"],
    ["ledger", "ledger entry", "ledger entries"],
    ["order", "order", "orders"],
    ["item", "item", "items"],
    ["unit", "unit", "units"],
    ["team", "team member", "team members"],
    ["support", "support request", "support requests"],
    ["call", "call", "calls"],
    ["note", "note", "notes"],
    ["deal", "deal", "deals"],
    ["pipeline", "pipeline", "pipelines"],
    ["billing", "billing", "billing"],
  ];
  const routeWords = {
    products: "product",
    warehouses: "warehouse",
    customers: "customer",
    sellers: "seller",
    suppliers: "supplier",
    parties: "party",
    leads: "lead",
    invoices: "invoice",
    payments: "payment",
    quotations: "quotation",
    orders: "order",
    expenses: "expense",
    categories: "category",
    units: "unit",
    items: "item",
    deals: "deal",
    calls: "call",
    notes: "note",
    followups: "follow-up",
    "follow-ups": "follow-up",
    "unit-conversions": "unit conversion",
    "material-center": "material center",
    "dark-stores": "dark store",
    "business-snapshot": "business snapshot",
  };

  const cleanText = (value) => (value || "").replace(/\s+/g, " ").trim();

  function _tr(text) {
    if (window.django && typeof window.django.gettext === "function") {
      return window.django.gettext(text);
    }
    return text;
  }

  function subtitleFor(title) {
    const normalized = cleanText(title).toLowerCase().replace(/[^\p{L}\p{N}\s-]/gu, "");
    if (explicitSubtitles[normalized]) return _tr(explicitSubtitles[normalized]);

    const entityMatch = entities.find(([term]) => normalized.includes(term));
    const entity = entityMatch ? entityMatch[1] : normalized.replace(/^(add|create|edit|update|view|details?|list|dashboard|manage|new)\s+/, "");
    const plural = entityMatch ? entityMatch[2] : entity;
    if (!entity || !plural) return "";

    if (/\b(add|create|new)\b/.test(normalized)) {
      return _tr(`Enter the ${entity} details and save the record.`);
    }
    if (/\b(edit|update)\b/.test(normalized)) {
      return _tr(`Review and update the selected ${entity} record.`);
    }
    if (/\b(list|inbox)\b/.test(normalized)) {
      return _tr(`Browse ${plural} and review the available page controls.`);
    }
    if (/\b(detail|view|360)\b/.test(normalized)) {
      return _tr(`Review the selected ${entity} record and related information.`);
    }
    if (/\bdashboard\b/.test(normalized)) {
      return _tr(`Review ${plural} activity and access related work.`);
    }
    return _tr(`Review ${entity} information and available options.`);
  }

  function titleFromPath() {
    const segments = window.location.pathname.split("/").filter(Boolean);
    if (segments.length < 2) return "";
    const endpoint = segments[segments.length - 1].toLowerCase();
    const previous = segments[segments.length - 2].toLowerCase();
    const prefixedAction = /^(add|create|new|edit|update|view|detail|dashboard|list)-(.+)$/.exec(endpoint);
    let action = prefixedAction?.[1] || /^(add|create|new|edit|update|view|detail|dashboard|list)$/.exec(endpoint)?.[1];
    let resource = prefixedAction ? prefixedAction[2] : action ? previous : endpoint;
    if (/^\d+$/.test(endpoint)) {
      const priorAction = /^(add|create|new|edit|update|view|detail)$/.exec(previous)?.[1];
      action = priorAction || "detail";
      resource = segments[segments.length - (priorAction ? 3 : 2)] || "";
    } else if (/^\d+$/.test(resource)) {
      resource = segments[segments.length - 3] || "";
    }
    const normalizedResource = resource.toLowerCase();
    const matchedRouteWord = Object.keys(routeWords)
      .sort((left, right) => right.length - left.length)
      .find((word) => normalizedResource.includes(word));
    const entity = matchedRouteWord ? routeWords[matchedRouteWord] : normalizedResource
      .replace(/[-_]/g, " ")
      .replace(/s$/, "");
    if (!entity || /^\d+$/.test(entity)) return "";
    const formattedEntity = entity.replace(/\b\w/g, (letter) => letter.toUpperCase());
    if (action === "add" || action === "create" || action === "new") return _tr(`Add ${formattedEntity}`);
    if (action === "edit" || action === "update") return _tr(`Edit ${formattedEntity}`);
    if (action === "view" || action === "detail") return _tr(`${formattedEntity} Details`);
    if (action === "dashboard") return _tr(`${formattedEntity} Dashboard`);
    return _tr(`${formattedEntity} List`);
  }

  function hasSubtitle(heading) {
    const parent = heading.parentElement;
    if (!parent) return false;
    const next = heading.nextElementSibling;
    if (next && next.matches("p, small, .small, .text-muted, .subtitle, [class*='subtitle'], [data-page-subtitle]")) {
      return Boolean(cleanText(next.textContent));
    }
    const header = parent.closest(".ds-toolbar, .page-header, .crm-hero-banner, .card-header");
    return Boolean(header && header.querySelector(".ds-toolbar-subtitle, .page-subtitle, [data-page-subtitle]"));
  }

  function enhancePageHeader() {
    const main = document.querySelector("main.page-content, main, .global-page-main, .wrap");
    if (!main || excludedPath.test(window.location.pathname)) return;

    const headings = Array.from(main.querySelectorAll("h1, h2, h3"))
      .filter((element) => element.getClientRects().length && !element.closest(".modal, [aria-hidden='true'], nav"));
    const heading = headings.find((element) => element.tagName === "H1")
      || headings.find((element) => element.tagName === "H2")
      || headings[0];
    if (heading?.closest("[data-no-page-header]")) return;

    const title = heading ? cleanText(heading.textContent) : titleFromPath();
    const subtitle = subtitleFor(title);
    if (!subtitle) return;

    let pageHeading = heading;
    if (!pageHeading) {
      const header = document.createElement("header");
      header.className = "global-page-header";
      pageHeading = document.createElement("h1");
      pageHeading.textContent = title;
      header.appendChild(pageHeading);
      main.insertAdjacentElement("afterbegin", header);
    }

    pageHeading.classList.add("global-page-title");
    if (pageHeading.tagName !== "H1") {
      pageHeading.setAttribute("role", "heading");
      pageHeading.setAttribute("aria-level", "1");
    }
    pageHeading.parentElement?.classList.add("global-page-heading-block");

    if (!heading || !hasSubtitle(pageHeading)) {
      const description = document.createElement("p");
      description.className = "global-page-subtitle";
      description.textContent = subtitle;
      description.setAttribute("data-page-subtitle", "");
      pageHeading.insertAdjacentElement("afterend", description);
    }
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", enhancePageHeader, { once: true });
  } else {
    enhancePageHeader();
  }
})();
