/** YearSelector.tsx — Botones para ver las estadísticas de un solo año. */
import { availableYears } from "@/lib/years";

export default function YearSelector({ year, onChange }: { year: number; onChange: (year: number) => void }) {
  return (
    <div role="group" aria-label="Año" className="flex flex-wrap gap-2 mb-4">
      {availableYears().map((option) => {
        const active = option === year;
        return (
          <button
            key={option}
            type="button"
            aria-pressed={active}
            onClick={() => onChange(option)}
            className={`rounded-full border px-5 py-2 text-sm font-bold transition-colors ${
              active
                ? "border-[#1DB954] bg-[#1DB954] text-black"
                : "border-white/10 bg-white/5 text-white/60 hover:text-white"
            }`}
          >
            {option}
          </button>
        );
      })}
    </div>
  );
}
