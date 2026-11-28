// @ts-check
/** @typedef {import("../types/api")} Api */

const BASE_URL = import.meta.env.VITE_API_URL;

export class ApiError extends Error {
  /**
   * @param {number} status 0 si no hubo respuesta
   * @param {string} code
   * @param {string} detail
   * @param {string} [field]
   */
  constructor(status, code, detail, field) {
    super(detail);
    this.status = status;
    this.code = code;
    this.field = field;
  }
}

/**
 * @param {string} path
 * @param {unknown} [body] si se envía, el pedido es POST
 * @returns {Promise<any>}
 */
async function request(path, body) {
  const options = body
    ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }
    : undefined;

  let response;
  try {
    response = await fetch(`${BASE_URL}/api/v1${path}`, options);
  } catch {
    throw new ApiError(0, "network_error", "No se pudo conectar con el servidor");
  }

  if (!response.ok) {
    const error = await response.json().catch(() => ({}));
    throw new ApiError(response.status, error.code ?? "unknown_error", error.detail ?? response.statusText, error.field);
  }
  return response.json();
}

/** @returns {Promise<Api.CropCatalog>} */
export const getCrops = () => request("/crops");

/** @param {string} query @returns {Promise<Api.LocationSearchResponse>} */
export const searchLocations = (query) => request(`/locations/search?q=${encodeURIComponent(query)}`);

/** @param {Api.FieldRequest} body @returns {Promise<Api.ConditionsResponse>} */
export const getConditions = (body) => request("/conditions", body);

/** @param {Api.PlanComparisonRequest} body @returns {Promise<Api.PlanComparisonResponse>} */
export const comparePlans = (body) => request("/plan-comparisons", body);

/** @param {Api.RotationSuggestionRequest} body @returns {Promise<Api.RotationSuggestionResponse>} */
export const suggestRotations = (body) => request("/rotation-suggestions", body);
