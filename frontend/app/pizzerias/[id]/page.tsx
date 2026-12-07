import { getPizzeria } from "@/lib/api";
import { PizzeriaDetail } from "@/components/PizzeriaDetail";

export default async function PizzeriaDetailPage({
  params,
}: {
  params: { id: string };
}) {
  const pizzeria = await getPizzeria(params.id);

  return <PizzeriaDetail pizzeria={pizzeria} slices={pizzeria.slices} />;
}
