/** Corazón que late una vez al aparecer en pantalla y suelta unas pocas chispas. */
import { motion, useReducedMotion } from "framer-motion";

const CHISPAS = Array.from({ length: 6 }, (_, i) => (Math.PI * 2 * i) / 6);

export default function Heart() {
  const calma = useReducedMotion();
  return (
    <span aria-hidden="true" style={{ position: "relative", display: "inline-block", marginLeft: 12, color: "#1DB954" }}>
      <motion.span
        style={{ display: "inline-block" }}
        whileInView={calma ? undefined : { scale: [1, 1.15, 1] }}
        viewport={{ once: true }}
        transition={{ duration: 0.45, delay: 0.3 }}
      >
        ♥
      </motion.span>
      {!calma && CHISPAS.map((a) => (
        <motion.span
          key={a}
          style={{ position: "absolute", left: "50%", top: "50%", width: 5, height: 5, borderRadius: "50%", background: "#1DB954" }}
          initial={{ opacity: 0 }}
          whileInView={{ x: Math.cos(a) * 26, y: Math.sin(a) * 26, opacity: [0, 1, 0] }}
          viewport={{ once: true }}
          transition={{ duration: 0.6, delay: 0.45 }}
        />
      ))}
    </span>
  );
}
