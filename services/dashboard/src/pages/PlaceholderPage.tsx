/**
 * Placeholder page — replaced by real page components in plan 05-04.
 * Exists so the router can mount 5 routes in Wave 1 and 05-04 can run
 * tests against the router shell without needing real data hooks.
 */
export function PlaceholderPage({ title }: { title: string }) {
  return (
    <div className="p-6">
      <h1 className="text-2xl font-bold">{title}</h1>
      <p className="text-gray-600 mt-2">This page will be implemented in plan 05-04.</p>
    </div>
  )
}
