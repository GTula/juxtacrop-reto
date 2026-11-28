export const formatHa = (hectares) =>
  `${hectares.toLocaleString("es-UY", { minimumFractionDigits: 1, maximumFractionDigits: 1 })} ha`;
