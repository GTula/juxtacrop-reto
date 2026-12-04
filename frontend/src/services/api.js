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
async function request(path, body, method = "POST", asBlob = false) {
  const options = body
    ? { method, headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }
    : undefined;

  let response;
  try {
    response = await fetch(`${BASE_URL}/api/v1${path}`, options);
  } catch {
    throw new ApiError(0, "network_error", "No se pudo conectar con el servidor");
  }

  if (!response.ok) {
    const error = await response.json().catch(() => ({}));
    const detail = typeof error.detail === "string" ? error.detail : error.detail?.detail ?? response.statusText;
    throw new ApiError(response.status, error.code ?? error.detail?.code ?? "unknown_error", detail, error.field);
  }
  return asBlob ? response.blob() : response.json();
}

/** @returns {Promise<Api.CropCatalog>} */
export const getCrops = () => request("/crops");

/** @param {string} query @returns {Promise<Api.LocationSearchResponse>} */
export const searchLocations = (query) => request(`/locations/search?q=${encodeURIComponent(query)}`);

/** @param {{id?: string, geometry: Api.Polygon, plots: Array<Api.Plot & {name:string}>}} body */
export const saveField = (body) => request("/fields", body, "PUT");

/** @param {Api.FieldRequest} body @returns {Promise<Api.ConditionsResponse>} */
export const getConditions = (body) => request("/conditions", body);

/** @param {Api.FieldRequest} body @returns {Promise<Api.VegetationResponse>} */
export const getVegetation = (body) => request("/vegetation", body);

/** @param {Api.PlanComparisonRequest} body @returns {Promise<Api.PlanComparisonResponse>} */
export const comparePlans = (body) => request("/plan-comparisons", body);

/** @param {Api.RotationCheckRequest} body @returns {Promise<Api.RotationCheckResponse>} */
export const checkRotation = (body) => request("/rotation-checks", body);

/** @param {Api.SuitabilityRequest} body @returns {Promise<Api.SuitabilityResponse>} */
export const getSuitability = (body) => request("/suitability", body);

/** @param {Api.PlanCheckRequest} body @returns {Promise<Api.PlanCheckResponse>} */
export const checkPlan = (body) => request("/plan-check", body);

/** @param {Api.RotationSuggestionRequest} body @returns {Promise<Api.RotationSuggestionResponse>} */
export const suggestRotations = (body) => request("/rotation-suggestions", body);

/**
 * Informe con todos los planes, alternativas y comparaciones.
 * @param {object} body @param {"pdf" | "xlsx"} format @returns {Promise<Blob>}
 */
export const exportReport = (body, format) => request(`/reports?format=${format}`, body, "POST", true);
