interface Props {
  type: "docx" | "pptx";
  pageNumber: number;
  text: string;
}

export default function TextPage({ type, pageNumber, text }: Props) {
  if (type === "pptx") {
    return (
      <div className="flex aspect-video w-full max-w-3xl flex-col gap-3 overflow-auto rounded-xl border border-slate-200 bg-white p-10 shadow-md">
        <p className="text-xs font-semibold uppercase tracking-wide text-accent-600">
          Slide {pageNumber}
        </p>
        <div className="whitespace-pre-wrap text-lg leading-relaxed text-slate-800">
          {text}
        </div>
      </div>
    );
  }

  return (
    <div className="w-full max-w-2xl rounded-xl border border-slate-200 bg-white p-10 shadow-md">
      <p className="mb-4 text-xs font-semibold uppercase tracking-wide text-slate-400">
        Page {pageNumber}
      </p>
      <div className="whitespace-pre-wrap text-[15px] leading-relaxed text-slate-800">
        {text}
      </div>
    </div>
  );
}
