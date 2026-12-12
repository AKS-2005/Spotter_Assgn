const API_BASE = import.meta.env.VITE_API_BASE_URL || "";

export async function analyzeRoutes(payload) {
  const response = await fetch(`${API_BASE}/api/analyze-routes/`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify(payload),
  });

  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(data.error || "Failed to analyze routes.");
  }
  return data;
}
