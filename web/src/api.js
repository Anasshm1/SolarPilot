// Every call to the FastAPI server. The session is an HttpOnly cookie: this code never sees it.
import { useEffect, useState } from "react";

async function call(method, url, body, isForm = false) {
  if (isForm) {
    // an empty file field means "no file": send nothing for it
    for (const [key, value] of [...body.entries()]) if (value instanceof File && !value.name) body.delete(key);
  }
  const res = await fetch(url, {
    method,
    credentials: "same-origin",
    // the API refuses writes that are not JSON, or a file form with this header (another website cannot add it)
    headers: method === "GET" ? {} : isForm ? { "X-SolarPilot": "1" } : { "Content-Type": "application/json" },
    body: method === "GET" ? undefined : isForm ? body : JSON.stringify(body ?? {}),
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    // A CRM session closed on the server (12 h, password changed, account off): back to the login card.
    if (res.status === 401 && !url.startsWith("/api/space") && !url.startsWith("/api/login")) {
      window.dispatchEvent(new Event("sp:logout"));
    }
    const error = new Error(typeof data.detail === "string" ? data.detail : "Une erreur est survenue. Réessayez.");
    error.status = res.status;
    throw error;
  }
  return data;
}

export const api = {
  get: (url) => call("GET", url),
  post: (url, body) => call("POST", url, body),
  put: (url, body) => call("PUT", url, body),
  upload: (url, form) => call("POST", url, form, true),     // a FormData with photos or PDFs
};

// Data of one screen: [data, reload, error]. An older answer never replaces a newer one (fast typing).
export function useLoad(url) {
  const [state, setState] = useState({ data: null, error: "" });
  const [tick, setTick] = useState(0);
  useEffect(() => {
    let live = true;
    api.get(url)
      .then((data) => live && setState({ data, error: "" }))
      .catch((e) => live && setState((s) => ({ ...s, error: e.message })));
    return () => { live = false; };
  }, [url, tick]);
  return [state.data, () => setTick((t) => t + 1), state.error];
}

// CRM screens end with "· SolarPilot"; the customer space carries only the installer's name (brand = false).
export function useTitle(title, brand = true) {
  useEffect(() => { document.title = brand ? `${title} · SolarPilot` : title; }, [title, brand]);
}
