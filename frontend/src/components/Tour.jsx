import { useEffect, useLayoutEffect, useRef, useState } from "react";

/**
 * Tutorial guiado (como el de la demo): resalta una parte de la pantalla y explica qué hacer.
 * Cada paso puede esperar a que el usuario haga algo (`ready`) antes de habilitar "Siguiente".
 */
export default function Tour({ steps, onClose }) {
  const [index, setIndex] = useState(0);
  const [box, setBox] = useState(null);
  const [, tick] = useState(0);
  const card = useRef(null);
  const step = steps[index];
  const done = step.ready ? step.ready() : true;

  useEffect(() => { step.enter?.(); }, [index]); // eslint-disable-line react-hooks/exhaustive-deps

  // Sigue al elemento resaltado (se mueve o aparece después) y reevalúa si el paso está listo
  useEffect(() => {
    const timer = setInterval(() => {
      const el = document.querySelector(step.target);
      const r = el?.getBoundingClientRect();
      setBox(r && r.width > 0 ? { x: r.left, y: r.top, w: r.width, h: r.height } : null);
      tick((n) => n + 1);
    }, 250);
    return () => clearInterval(timer);
  }, [step.target]);

  const [pos, setPos] = useState({ left: 12, top: 12 });
  useLayoutEffect(() => {
    const w = innerWidth, h = innerHeight, c = card.current;
    if (!c) return;
    const cw = c.offsetWidth, ch = c.offsetHeight;
    let left = (w - cw) / 2, top = (h - ch) / 2;
    if (box && w > 1000) {
      const right = box.x + box.w;
      left = right + cw + 24 < w ? right + 16 : box.x - cw - 16 > 0 ? box.x - cw - 16 : (w - cw) / 2;
      top = Math.max(12, Math.min(h - ch - 12, box.y));
      if (left < right && left + cw > box.x) top = box.y + box.h + ch + 24 < h ? box.y + box.h + 16 : Math.max(12, box.y - ch - 16);
    } else if (box) { top = h - ch - 12; }
    setPos({ left: Math.max(12, left), top: Math.max(12, top) });
  }, [box, index]);

  const pad = 6;
  const hole = box && { x: box.x - pad, y: box.y - pad, w: box.w + pad * 2, h: box.h + pad * 2 };
  return (
    <div className="tour-root">
      <svg style={{ position: "absolute", inset: 0, width: "100%", height: "100%", pointerEvents: "none" }} aria-hidden="true">
        <defs><mask id="tourMask"><rect width="100%" height="100%" fill="white" />
          {hole && <rect x={hole.x} y={hole.y} width={hole.w} height={hole.h} rx="10" fill="black" />}</mask></defs>
        <rect width="100%" height="100%" fill="rgba(12,29,22,.6)" mask="url(#tourMask)" />
      </svg>
      {hole && <div className="tour-ring" style={{ left: hole.x, top: hole.y, width: hole.w, height: hole.h }} />}
      <section className="tour-card" role="dialog" aria-label="Tutorial guiado" ref={card} style={{ left: pos.left, top: pos.top, pointerEvents: "auto" }}>
        <div className="tour-kicker"><span>Paso {index + 1} de {steps.length}</span>
          <button className="tour-close" type="button" onClick={onClose} aria-label="Cerrar el tutorial">Cerrar</button></div>
        <h2>{step.title}</h2>
        <p>{step.text}</p>
        {step.ready && <p className="tour-status">{done ? "Listo. Seguí cuando quieras." : step.waiting ?? "Hacelo en la pantalla para seguir."}</p>}
        <div className="tour-progress"><i style={{ width: `${((index + 1) / steps.length) * 100}%` }} /></div>
        <div className="tour-foot">
          <button className="btn ghost" type="button" disabled={index === 0} onClick={() => setIndex(index - 1)}>Atrás</button>
          <button className="btn primary" type="button" disabled={!done && !step.optional}
            onClick={() => (index === steps.length - 1 ? onClose() : setIndex(index + 1))}>
            {index === steps.length - 1 ? "Terminar" : "Siguiente"}
          </button>
        </div>
      </section>
    </div>
  );
}
