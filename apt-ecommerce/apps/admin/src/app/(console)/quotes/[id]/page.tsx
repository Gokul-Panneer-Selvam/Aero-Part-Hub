import { QuoteDetail } from "@/features/Operations";

type Props = { params: Promise<{ id: string }> };

export default async function Page({ params }: Props) {
  const { id } = await params;
  return <QuoteDetail quoteId={decodeURIComponent(id)} />;
}
