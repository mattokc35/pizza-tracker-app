"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { createPizzeria } from "@/lib/api";

export default function NewPizzeriaPage() {
  const router = useRouter();
  const [name, setName] = useState("");
  const [address, setAddress] = useState("");
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    try {
      const pizzeria = await createPizzeria({
        name,
        address: address || undefined,
      });
      router.push(`/pizzerias/${pizzeria.id}`);
    } catch {
      setError("Failed to create pizzeria.");
    }
  }

  return (
    <div className="space-y-4 max-w-md">
      <h1 className="text-2xl font-semibold">Add a Pizzeria</h1>
      <form onSubmit={handleSubmit} className="space-y-3">
        <div>
          <label htmlFor="name" className="block text-sm mb-1">
            Name
          </label>
          <input
            id="name"
            required
            value={name}
            onChange={(e) => setName(e.target.value)}
            className="w-full border rounded p-2 text-sm"
          />
        </div>
        <div>
          <label htmlFor="address" className="block text-sm mb-1">
            Address
          </label>
          <input
            id="address"
            value={address}
            onChange={(e) => setAddress(e.target.value)}
            className="w-full border rounded p-2 text-sm"
          />
        </div>
        {error && <p className="text-red-600 text-sm">{error}</p>}
        <button
          type="submit"
          className="bg-blue-600 text-white px-4 py-2 rounded text-sm"
        >
          Create Pizzeria
        </button>
      </form>
    </div>
  );
}
