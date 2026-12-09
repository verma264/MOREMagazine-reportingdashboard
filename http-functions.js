// Wix Velo: backend/http-functions.js
// Read-only JSON API so Power BI can pull CMS collections.
//
//   GET https://<your-domain>/_functions/ping
//   GET https://<your-domain>/_functions/collection/<key>?skip=0&limit=500
//
// Every request must send the header  x-api-key: <value of the POWERBI_API_KEY secret>
// Setup: turn on Dev Mode, add the secret in Secrets Manager, paste this file, PUBLISH the site.

import { ok, forbidden, notFound, serverError } from 'wix-http-functions';
import wixData from 'wix-data';
import { getSecret } from 'wix-secrets-backend';

// ---- EDIT THIS: the only collections Power BI may read ----------------------
// key          name used in the URL
// collectionId the collection ID shown in the Content Manager
// fields       ONLY these are returned. Never list emails, names or phone numbers.
const EXPOSED = {
  articles: {
    collectionId: 'Articles', // <-- replace with your real collection ID
    fields: ['slug', 'title', 'publish_date', 'vertical', 'format', 'author'],
    sortBy: '_createdDate',
  },
  // signups: {
  //   collectionId: 'NewsletterSignups',
  //   fields: ['_createdDate', 'source_page'],
  //   sortBy: '_createdDate',
  // },
};
// -----------------------------------------------------------------------------

const MAX_LIMIT = 1000; // Wix's per-query maximum
const JSON_HEADERS = { 'Content-Type': 'application/json' };

function headerValue(request, name) {
  const headers = request.headers || {};
  const key = Object.keys(headers).find((k) => k.toLowerCase() === name);
  const value = key ? headers[key] : undefined;
  return Array.isArray(value) ? value[0] : value;
}

async function isAuthorized(request) {
  const expected = await getSecret('POWERBI_API_KEY');
  const given = headerValue(request, 'x-api-key');
  return Boolean(expected) && given === expected;
}

export async function get_ping(request) {
  try {
    if (!(await isAuthorized(request))) {
      return forbidden({ headers: JSON_HEADERS, body: { error: 'Invalid or missing API key' } });
    }
    return ok({ headers: JSON_HEADERS, body: { status: 'ok', collections: Object.keys(EXPOSED) } });
  } catch (e) {
    return serverError({ headers: JSON_HEADERS, body: { error: String((e && e.message) || e) } });
  }
}

export async function get_collection(request) {
  try {
    if (!(await isAuthorized(request))) {
      return forbidden({ headers: JSON_HEADERS, body: { error: 'Invalid or missing API key' } });
    }

    const key = request.path[0];
    if (!key || !Object.prototype.hasOwnProperty.call(EXPOSED, key)) {
      return notFound({ headers: JSON_HEADERS, body: { error: `Unknown collection: ${key}` } });
    }
    const cfg = EXPOSED[key];

    const q = request.query || {};
    const skip = Math.max(parseInt(q.skip, 10) || 0, 0);
    const limit = Math.min(Math.max(parseInt(q.limit, 10) || 500, 1), MAX_LIMIT);

    // suppressAuth: the caller is anonymous, so the API key check above is the gate.
    const result = await wixData
      .query(cfg.collectionId)
      .ascending(cfg.sortBy || '_createdDate')
      .skip(skip)
      .limit(limit)
      .find({ suppressAuth: true });

    const items = result.items.map((item) => {
      const out = {};
      cfg.fields.forEach((f) => {
        out[f] = item[f] === undefined ? null : item[f];
      });
      return out;
    });

    return ok({
      headers: JSON_HEADERS,
      body: { collection: key, totalCount: result.totalCount, skip, limit, items },
    });
  } catch (e) {
    return serverError({ headers: JSON_HEADERS, body: { error: String((e && e.message) || e) } });
  }
}
