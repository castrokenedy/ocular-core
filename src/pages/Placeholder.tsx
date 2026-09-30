import { Link } from "react-router-dom";

interface PlaceholderProps {
  title: string;
  description: string;
}

export default function Placeholder({ title, description }: PlaceholderProps) {
  return (
    <div className="flex min-h-[60vh] flex-col items-center justify-center text-center">
      <div className="flex h-16 w-16 items-center justify-center rounded-2xl bg-primary-100 text-primary-600">
        <i className="ri-tools-line text-3xl" />
      </div>
      <h1 className="mt-5 text-xl font-bold text-foreground-950">{title}</h1>
      <p className="mt-2 max-w-md text-sm text-foreground-500">{description}</p>
      <Link
        to="/dashboard"
        className="mt-6 whitespace-nowrap rounded-md bg-primary-500 px-4 py-2 text-sm font-semibold text-background-50 hover:bg-primary-600"
      >
        Voltar ao Painel
      </Link>
    </div>
  );
}