/** Primer año con historial sincronizado en el DWH. */
const FIRST_YEAR = 2026;

/** Año en curso en hora de Colombia, igual que el filtro del backend. */
export function currentYear(): number {
  return Number(new Intl.DateTimeFormat("en-US", { timeZone: "America/Bogota", year: "numeric" }).format(new Date()));
}

/** Años que se pueden consultar: 2026, 2027... hasta el año en curso. */
export function availableYears(): number[] {
  const last = Math.max(currentYear(), FIRST_YEAR);
  return Array.from({ length: last - FIRST_YEAR + 1 }, (_, i) => FIRST_YEAR + i);
}
