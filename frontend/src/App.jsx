import { useEffect, useState } from "react";
import { getCrops } from "./services/api.js";

export default function App() {
  const [status, setStatus] = useState("cargando...");

  useEffect(() => {
    getCrops()
      .then(({ crops }) => setStatus(`OK (${crops.length} cultivos en el catálogo)`))
      .catch((error) => setStatus(error.message));
  }, []);

  return (
    <main style={{ fontFamily: "sans-serif", padding: 24 }}>
      <h1>JuxtaCrop</h1>
      <p>Backend: {status}</p>
    </main>
  );
}
