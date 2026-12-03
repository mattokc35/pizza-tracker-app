import { RatingForm } from "@/components/RatingForm";

export default function RateSlicePage({ params }: { params: { id: string } }) {
  return (
    <div className="space-y-4 max-w-xl">
      <h1 className="text-2xl font-semibold">Rate this Slice</h1>
      <RatingForm sliceId={params.id} />
    </div>
  );
}
