/* UzPaC central terminology loader.
 * This module exposes explicit term lookup; it does not rewrite page text.
 */
(function (global) {
  "use strict";

  if (global.UzPaCI18n) return;

  var DEFAULT_URL = "/i18n/terms.json";
  var catalogPromise = null;
  var catalog = null;
  var termsById = Object.create(null);

  function validateCatalog(data) {
    if (!data || typeof data !== "object" || Array.isArray(data)) {
      throw new Error("UzPaC i18n: catalog must be a JSON object.");
    }
    if (!Array.isArray(data.language_pair) ||
        data.language_pair.indexOf("uz") === -1 ||
        data.language_pair.indexOf("en") === -1) {
      throw new Error("UzPaC i18n: catalog must support Uzbek and English.");
    }
    if (!Array.isArray(data.terms)) {
      throw new Error("UzPaC i18n: catalog.terms must be an array.");
    }

    var index = Object.create(null);
    data.terms.forEach(function (term) {
      if (!term || typeof term.term_id !== "string" || !term.term_id.trim()) {
        throw new Error("UzPaC i18n: every term must have a term_id.");
      }
      if (Object.prototype.hasOwnProperty.call(index, term.term_id)) {
        throw new Error("UzPaC i18n: duplicate term_id: " + term.term_id);
      }
      if (!term.preferred || typeof term.preferred.uz !== "string" ||
          typeof term.preferred.en !== "string") {
        throw new Error("UzPaC i18n: bilingual preferred labels required for " + term.term_id);
      }
      index[term.term_id] = term;
    });

    return index;
  }

  function loadCatalog(url) {
    var requestUrl = url || DEFAULT_URL;
    if (catalog && catalog.url === requestUrl) {
      return Promise.resolve(catalog.data);
    }
    if (catalogPromise && catalogPromise.url === requestUrl) {
      return catalogPromise;
    }

    var request = global.fetch(requestUrl, {
      method: "GET",
      headers: { "Accept": "application/json" },
      cache: "no-cache"
    }).then(function (response) {
      if (!response.ok) {
        throw new Error("UzPaC i18n: catalog request failed (" + response.status + ").");
      }
      return response.json();
    }).then(function (data) {
      var index = validateCatalog(data);
      catalog = { url: requestUrl, data: data };
      termsById = index;
      return data;
    }).catch(function (error) {
      if (catalogPromise === request) catalogPromise = null;
      throw error;
    });

    request.url = requestUrl;
    catalogPromise = request;
    return request;
  }

  function getTerm(termId, options) {
    var settings = options || {};
    var term = termsById[termId];
    if (!term) return null;
    if (settings.approvedOnly !== false && term.status !== "approved") return null;
    return term;
  }

  function translate(termId, language, options) {
    var lang = language === "en" ? "en" : "uz";
    var term = getTerm(termId, options);
    return term ? term.preferred[lang] : null;
  }

  function getDefinition(termId, language, options) {
    var lang = language === "en" ? "en" : "uz";
    var term = getTerm(termId, options);
    return term && term.definitions && typeof term.definitions[lang] === "string"
      ? term.definitions[lang]
      : null;
  }

  function getGuidance(termId, language, options) {
    var lang = language === "en" ? "en" : "uz";
    var term = getTerm(termId, options);
    if (!term || !term.ai_guidance) return null;
    var key = lang === "en" ? "explanation_en" : "explanation_uz";
    return typeof term.ai_guidance[key] === "string" ? term.ai_guidance[key] : null;
  }

  function getCatalogVersion() {
    return catalog ? catalog.data.catalog_version || null : null;
  }

  function reset() {
    catalogPromise = null;
    catalog = null;
    termsById = Object.create(null);
  }

  global.UzPaCI18n = Object.freeze({
    load: loadCatalog,
    getTerm: getTerm,
    translate: translate,
    getDefinition: getDefinition,
    getGuidance: getGuidance,
    getCatalogVersion: getCatalogVersion,
    reset: reset
  });
})(window);
