export default function DrawBar({ mode, count, onUndo, onCancel, onFinish }) {
  return (
    <div className="draw-bar" role="toolbar" aria-label="Dibujo en curso">
      <span className="draw-title">
        <i />Dibujando {mode === "field" ? "el campo" : "una parcela"} · {count} {count === 1 ? "punto" : "puntos"}
      </span>
      <button onClick={onUndo} disabled={!count} title="Backspace">↶ Deshacer</button>
      <button onClick={onCancel} title="Esc">✕ Cancelar</button>
      <button className="primary" onClick={onFinish} disabled={count < 3} title="Enter">✓ Terminar</button>
    </div>
  );
}
