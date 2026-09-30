interface StripExam {
  id: string;
  thumbnail: string;
  type: string;
  eye: string;
  time?: string;
}

interface ThumbnailStripProps {
  exams: StripExam[];
  selectedId: string;
  onSelect: (id: string) => void;
}

export default function ThumbnailStrip({ exams, selectedId, onSelect }: ThumbnailStripProps) {
  return (
    <div className="flex items-center gap-1 overflow-x-auto border-t border-foreground-800/60 bg-foreground-900 px-2 py-1.5">
      {exams.map((ex) => (
        <button
          key={ex.id}
          type="button"
          onClick={() => onSelect(ex.id)}
          className={`group relative shrink-0 overflow-hidden rounded border transition-colors ${
            selectedId === ex.id
              ? "border-accent-500 ring-1 ring-accent-500"
              : "border-foreground-700 hover:border-foreground-500"
          }`}
        >
          <div className="h-14 w-[72px] overflow-hidden">
            <img
              src={ex.thumbnail}
              alt={ex.type}
              className="h-full w-full object-cover"
            />
          </div>
          <span className="absolute right-0.5 top-0.5 flex h-3.5 w-3.5 items-center justify-center rounded-full bg-foreground-950/70 text-[7px] font-bold text-background-50">
            {ex.eye}
          </span>
          {ex.time && (
            <span className="absolute bottom-0 left-0 right-0 bg-foreground-950/50 px-0.5 py-[1px] text-[7px] text-background-50">
              {ex.time}
            </span>
          )}
        </button>
      ))}
    </div>
  );
}